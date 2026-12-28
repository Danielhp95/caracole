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
import kotlinx.serialization.json.doubleOrNull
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
 * file given, a video's sound), where it is there and a browser plays it ([playable]); or the computer's
 * ([ComputersRecordings]). A song may have one on each side: the one its beats were heard in, else the phone's own.
 *
 * [filled] puts it in the empty place of a sheet's page as the page is sent, the phone's own page or the computer's: its
 * address, and what was heard in this very audio for the page to follow (viewer.follow's [Recorded]), as Python's
 * `filled` does (vectors/web/recording.jsonl). [makes]: whether this phone makes auto chords, whose card a page with no
 * beats links to.
 *
 * A sheet runs in a sandbox, an origin of its own, so its request for the audio comes with no cookie of the launch's:
 * its address carries a **key** ([keyOf]), which only a page this server sent knows: an HMAC of the song, its file's
 * path, time and size, under a secret made as the server starts (never the launch's own, which no page holds). It is
 * void once the file is another, so no page lights one recording's beats over another. The key of the computer's is of
 * the mark its card gives, so that a page's address is the same before its first Play, which gets it ([file]), and
 * after.
 */
class Recordings(private val database: Database, private val store: AudioStore, private val makes: () -> Boolean = { false },
                 private val computers: ComputersRecordings? = null) {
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

    /** What the phone's records say of a song: its auto version's raw ([elsewhere]: another caracole's), what its
     * recording is [called], and the computer's recording of it. */
    private class Said(val song: SongRow, val raw: JsonObject?, val elsewhere: Boolean, val called: String?,
                       val theirs: ComputersRecordings.Theirs?)

    private fun block(unit: String?, name: String, page: ByteArray): Map<String, JsonElement>? {
        if (unit?.startsWith(SONG) != true) return null
        val said = database.read { db ->
            Songs.byKey(db, unit.removePrefix(SONG))?.let { song ->
                val raw = Versions.autoVersionOf(db, song.id)?.raw
                Said(song, raw, raw != null && Relay.madeElsewhere(db, raw), AudioRunner.recordingName(db, store, song),
                     computers?.now(db)?.invoke(song))
            }
        } ?: return null
        val song = said.song
        val auto = name == RenderNames.AUTO_OUTPUTS[2]
        val own = playable(song)
        val ownHeard = if (own == null) null else said.raw?.takeIf { heardIn(said, it, own) }
        val theirs = said.theirs
        val theirsHeard = if (theirs == null) null else said.raw?.takeIf { heardThere(song, it, theirs) }
        val out: LinkedHashMap<String, JsonElement>
        if (theirs != null && (own == null || (ownHeard == null && theirsHeard != null))) {
            out = told(song, keyOf(song, theirs), theirs.file, theirs.name)
            if (!theirs.here) out["from"] = JsonPrimitive(theirs.on)
            // A bought one's card gives the song's length, not the file's: told, and no lyrics laid by it.
            val listed = theirs.said["seconds"] ?: JsonNull
            out += Recorded.of(song, theirsHeard, sheetOf(page), auto) {
                if (theirs.here) at(theirs.file)?.let(::length)
                else (listed as? JsonPrimitive)?.takeIf { theirs.said["kind"] == JsonPrimitive("youtube") }?.doubleOrNull
            }
            if (out["seconds"] is JsonNull) out["seconds"] = listed
            if ("beats" !in out) out["makes"] = JsonNull  // the computer's to make
        } else {
            out = told(song, keyOf(song, own ?: return null), own.file, said.called)
            out += Recorded.of(song, ownHeard, sheetOf(page), auto) { length(own) }
            if ("beats" !in out) out["makes"] = if (makes()) JsonPrimitive("/#song=${song.id}&open=1") else JsonNull
        }
        return out
    }

    /** What a [page]'s sheet is read back from (viewer.follow), its sections to the end of its data: a fifth of it, the
     * rest its styles, fonts and scripts, which took longer to look through than all else a sheet's opening does. The
     * whole page where its data doesn't come after its sections. */
    private fun sheetOf(page: ByteArray): ByteArray {
        val text = String(page, Charsets.ISO_8859_1)  // a character a byte
        val from = text.indexOf("<section class=\"sec")
        val data = if (from < 0) from else text.indexOf("<script type=\"application/json\" id=\"song\">", from)
        val to = if (data < 0) data else text.indexOf(END, data)
        return if (to < 0) page else page.copyOfRange(from, to + END.length)
    }

    private fun told(song: SongRow, key: String, file: File, name: String?) = linkedMapOf<String, JsonElement>(
        "src" to JsonPrimitive("/audio/song?song=${song.id}&key=$key"),
        "type" to JsonPrimitive(AudioStore.typeOf(file.name)), "name" to JsonPrimitive(name))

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

    /** Whether what the auto version keeps ([raw]) was heard in the computer's recording: the one its card says its beats
     * were heard in; where that names no digest, while the phone's is the same old record, none heard here since. */
    private fun heardThere(song: SongRow, raw: JsonObject, theirs: ComputersRecordings.Theirs): Boolean {
        val named = (raw["audio_sha16"] as? JsonPrimitive)?.takeIf { it.isString }?.content.orEmpty()
        return theirs.heard == named && (named.isNotEmpty() || song.autochordsMtime == null)
    }

    /** recording._length: the recording's length in seconds, read once; null for one that names none. */
    private fun length(played: Playable): Double? = lengths[played.now] ?: try {
        store.formatAndLength(played.file).second.also { lengths[played.now] = it }
    } catch (_: AudioStore.AudioError) {
        null
    } catch (_: IOException) {
        null
    }

    /** audio_store.given_length: how long the file you gave a song is, for its card; null for one that can't be read. */
    fun lengthOf(file: File): Double? = at(file)?.let(::length)

    // --- the sound --------------------------------------------------------------------------------------------------

    /** recording.playable: null for a song with none, for one whose file is gone, and for a kind no browser plays. */
    fun playable(song: SongRow): Playable? =
        song.audioPath?.ifEmpty { null }?.let(::File)?.takeIf { AudioStore.typeOf(it.name) != null }?.let(::at)

    /** A file as it is now, null for none. */
    private fun at(file: File): Playable? {
        val found = try {
            Files.readAttributes(file.toPath(), BasicFileAttributes::class.java)
        } catch (_: IOException) {
            return null
        }
        return if (found.isRegularFile) Playable(file, found.lastModifiedTime(), found.size()) else null
    }

    /** recording.key_of: the key of the recording's address, another once the song's file is. */
    fun keyOf(song: SongRow, played: Playable): String = keyOf(song, played.now)

    /** The key of the address of the computer's recording: another once its card's is. */
    private fun keyOf(song: SongRow, theirs: ComputersRecordings.Theirs): String = keyOf(song, "computer\u0000${theirs.mark}")

    private fun keyOf(song: SongRow, what: String): String {
        val mac = Mac.getInstance("HmacSHA256").apply { init(SecretKeySpec(secret, "HmacSHA256")) }
        return mac.doFinal("${song.id}\u0000$what".toByteArray()).joinToString("") { "%02x".format(it) }
    }

    /** The computer's recording of [song], or null. */
    private fun theirs(song: SongRow): ComputersRecordings.Theirs? =
        computers?.let { database.read { db -> it.now(db)(song) } }

    /** Whether [key] is that of the song's own recording as it is now; of the computer's ([theirs]). */
    private fun opens(song: SongRow, key: String): Boolean = playable(song)?.let { same(key, keyOf(song, it)) } == true
    private fun opens(song: SongRow, theirs: ComputersRecordings.Theirs, key: String): Boolean = same(key, keyOf(song, theirs))
    private fun same(key: String, right: String): Boolean = MessageDigest.isEqual(key.toByteArray(), right.toByteArray())

    /** The file of the recording an address of [song]'s asks for, by the [key] its sheet was given, else the [mark] its
     * card was (`v`; the song's own with none): the computer's got from it first where the phone has no copy yet
     * ([ComputersRecordings.copy], and what it throws). Null for a recording that isn't the song's any more, or gone. */
    fun file(song: SongRow, key: String?, mark: String?): File? {
        if (if (key != null) opens(song, key) else mark == null || mark == AudioStore.markOf(song)) {
            return song.audioPath?.ifEmpty { null }?.let(::File)?.takeIf { it.isFile }
        }
        return theirs(song)?.takeIf { if (key != null) opens(song, it, key) else mark == it.mark }?.let(computers!!::copy)
    }

    /** Whether the address [target] holds the key of a recording of the song it names (Route.keyed). */
    fun knows(target: String): Boolean {
        val fields = PyUrl.query(target)
        val key = fields["key"] ?: return false
        val id = fields["song"]?.toLongOrNull() ?: return false
        val song = database.read { db -> Songs.byId(db, id) } ?: return false
        return opens(song, key) || theirs(song)?.let { opens(song, it, key) } == true
    }

    /** Whether the phone keeps a copy of the computer's recording of [song], for Remove to delete. */
    fun keeps(song: SongRow): Boolean = theirs(song)?.here == true

    private companion object {
        const val SONG = "song/"
        const val END = "</script>"
        val log: Logger = Logger.getLogger("caracole.recording")
    }
}
