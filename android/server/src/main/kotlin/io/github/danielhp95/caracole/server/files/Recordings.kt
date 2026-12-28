package io.github.danielhp95.caracole.server.files

import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.library.AudioStore
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.library.Versions
import io.github.danielhp95.caracole.core.py.PyUrl
import io.github.danielhp95.caracole.server.lookups.AudioRunner
import io.github.danielhp95.caracole.viewer.autochords.Relay
import io.github.danielhp95.caracole.viewer.follow.Recorded
import io.github.danielhp95.caracole.viewer.render.RenderNames
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.io.File
import java.io.IOException
import java.nio.file.Files
import java.nio.file.attribute.BasicFileAttributes
import java.nio.file.attribute.FileTime
import java.security.MessageDigest
import java.security.SecureRandom
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.TimeUnit
import java.util.logging.Level
import java.util.logging.Logger
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

/**
 * A song's recording on its sheet (web/recording.py, on the phone): the one audio its record names (`audio_path`: a
 * file given, a video's sound), where it is there and a browser plays it ([playable]).
 *
 * [filled] puts it in the empty place of a sheet's page as the page is sent, the phone's own page or the computer's: its
 * address, and what was heard in this very audio for the page to follow (viewer.follow's [Recorded]), as Python's
 * `filled` does (vectors/web/recording.jsonl). [makes]: whether this phone makes auto chords, whose card a page with no
 * beats links to.
 *
 * A sheet runs in a sandbox, an origin of its own, so its request for the audio comes with no cookie of the launch's:
 * its address carries a **key** ([keyOf]), which only a page this server sent knows: an HMAC of the song, its file's
 * path, time and size, under a secret made as the server starts (never the launch's own, which no page holds). It is
 * void once the file is another, so no page lights one recording's beats over another.
 */
class Recordings(private val database: Database, private val store: AudioStore, private val makes: () -> Boolean = { false }) {
    private val secret = ByteArray(32).also(SecureRandom()::nextBytes)
    private val digests = ConcurrentHashMap<String, String>()
    private val lengths = ConcurrentHashMap<String, Double>()

    /** A recording's file, and what the disk says of it now: its time and its size. */
    class Playable(val file: File, private val modified: FileTime, val size: Long) {
        val modifiedNs: Long get() = modified.to(TimeUnit.NANOSECONDS)

        /** Its time as a song's row keeps it (`audio_mtime`). */
        val seconds: Double get() = AudioStore.seconds(modified)

        /** The file as it is now: what was read of it is kept under this. */
        val now: String get() = listOf(file.path, modifiedNs, size).joinToString("\u0000")
    }

    // --- the page ---------------------------------------------------------------------------------------------------

    /** recording.filled: the [page] caracole wrote as [name] for the song of [unit], with the song's recording in its
     * place, or as it is: for a song with none, a page with no such place, and whatever is wrong with the recording
     * (logged): a page is always sent. */
    fun filled(unit: String?, name: String, page: ByteArray): ByteArray = try {
        Recorded.filled(page) { block(unit, name, page) }
    } catch (e: Exception) {
        log.log(Level.WARNING, "$unit: its recording can't be put in $name", e)
        page
    }

    /** What the phone's records say of a song: its auto version's raw ([elsewhere]: another caracole's), and what its
     * recording is [called]. */
    private class Said(val song: SongRow, val raw: JsonObject?, val elsewhere: Boolean, val called: String?)

    private fun block(unit: String?, name: String, page: ByteArray): Map<String, JsonElement>? {
        if (unit?.startsWith(SONG) != true) return null
        val said = database.read { db ->
            Songs.byKey(db, unit.removePrefix(SONG))?.let { song ->
                val raw = Versions.autoVersionOf(db, song.id)?.raw
                Said(song, raw, raw != null && Relay.madeElsewhere(db, raw), AudioRunner.recordingName(db, store, song))
            }
        } ?: return null
        val song = said.song
        val played = playable(song) ?: return null
        val out = linkedMapOf<String, JsonElement>(
            "src" to JsonPrimitive("/audio/song?song=${song.id}&key=${keyOf(song, played)}"),
            "type" to JsonPrimitive(AudioStore.typeOf(played.file.name)), "name" to JsonPrimitive(said.called))
        out += Recorded.of(song, said.raw?.takeIf { heardIn(said, it, played) }, page, name == RenderNames.AUTO_OUTPUTS[2]) {
            length(played)
        }
        if ("beats" !in out) out["makes"] = if (makes()) JsonPrimitive("/#song=${song.id}&open=1") else JsonNull
        return out
    }

    /** recording._heard_in: whether what the auto version keeps ([raw]) was heard in this very file: by the digest it
     * names, whoever heard it, else, a record too old to name one, while the file is the one this phone heard. */
    private fun heardIn(said: Said, raw: JsonObject, played: Playable): Boolean {
        val named = (raw["audio_sha16"] as? JsonPrimitive)?.takeIf { it.isString }?.content.orEmpty()
        if (named.isNotEmpty()) {
            return named == (AudioStore.givenSha16(played.file.path)
                ?: digests.computeIfAbsent(played.now) { AudioRunner.sha16(played.file) })
        }
        val song = said.song
        return !said.elsewhere && song.autochordsMtime != null && song.autochordsMtime == song.audioMtime &&
            song.audioMtime == played.seconds
    }

    /** recording._length: the recording's length in seconds, read once; null for one that names none. */
    private fun length(played: Playable): Double? = lengths[played.now] ?: try {
        store.formatAndLength(played.file).second.also { lengths[played.now] = it }
    } catch (_: AudioStore.AudioError) {
        null
    }

    // --- the sound --------------------------------------------------------------------------------------------------

    /** recording.playable: null for a song with none, for one whose file is gone, and for a kind no browser plays. */
    fun playable(song: SongRow): Playable? {
        val file = song.audioPath?.ifEmpty { null }?.let(::File)?.takeIf { AudioStore.typeOf(it.name) != null } ?: return null
        val found = try {
            Files.readAttributes(file.toPath(), BasicFileAttributes::class.java)
        } catch (_: IOException) {
            return null
        }
        return if (found.isRegularFile) Playable(file, found.lastModifiedTime(), found.size()) else null
    }

    /** recording.key_of: the key of the recording's address, another once the song's file is. */
    fun keyOf(song: SongRow, played: Playable): String {
        val mac = Mac.getInstance("HmacSHA256").apply { init(SecretKeySpec(secret, "HmacSHA256")) }
        return mac.doFinal("${song.id}\u0000${played.now}".toByteArray()).joinToString("") { "%02x".format(it) }
    }

    /** Whether [key] is that of the song's recording as it is now. */
    fun opens(song: SongRow, key: String): Boolean =
        playable(song)?.let { MessageDigest.isEqual(key.toByteArray(), keyOf(song, it).toByteArray()) } == true

    /** Whether the address [target] holds the key of the recording it names (Route.keyed). */
    fun knows(target: String): Boolean {
        val fields = PyUrl.query(target)
        val key = fields["key"] ?: return false
        val id = fields["song"]?.toLongOrNull() ?: return false
        return database.read { db -> Songs.byId(db, id) }?.let { opens(it, key) } == true
    }

    private companion object {
        const val SONG = "song/"
        val log: Logger = Logger.getLogger("caracole.recording")
    }
}
