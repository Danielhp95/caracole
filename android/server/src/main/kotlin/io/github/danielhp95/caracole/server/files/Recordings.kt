package io.github.danielhp95.caracole.server.files

import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.library.AudioStore
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.py.PyUrl
import java.io.File
import java.io.IOException
import java.nio.file.Files
import java.nio.file.attribute.BasicFileAttributes
import java.security.MessageDigest
import java.security.SecureRandom
import java.util.concurrent.TimeUnit
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

/**
 * A song's recording on its sheet (web/recording.py, on the phone): the one audio its record names (`audio_path`: a
 * file given, a video's sound), where it is there and a browser plays it ([playable]).
 *
 * A sheet runs in a sandbox, an origin of its own, so its request for the audio comes with no cookie of the launch's:
 * its address carries a **key** ([keyOf]), which only a page this server sent knows: an HMAC of the song, its file's
 * path, time and size, under a secret made as the server starts (never the launch's own, which no page holds). It is
 * void once the file is another, so no page lights one recording's beats over another.
 */
class Recordings(private val database: Database) {
    private val secret = ByteArray(32).also(SecureRandom()::nextBytes)

    /** A recording's file, and what the disk says of it now: its time in nanoseconds and its size. */
    class Playable(val file: File, val modifiedNs: Long, val size: Long)

    /** recording.playable: null for a song with none, for one whose file is gone, and for a kind no browser plays. */
    fun playable(song: SongRow): Playable? {
        val file = song.audioPath?.ifEmpty { null }?.let(::File)?.takeIf { AudioStore.typeOf(it.name) != null } ?: return null
        val found = try {
            Files.readAttributes(file.toPath(), BasicFileAttributes::class.java)
        } catch (_: IOException) {
            return null
        }
        if (!found.isRegularFile) return null
        return Playable(file, found.lastModifiedTime().to(TimeUnit.NANOSECONDS), found.size())
    }

    /** recording.key_of: the key of the recording's address, another once the song's file is. */
    fun keyOf(song: SongRow, played: Playable): String {
        val said = listOf(song.id, played.file.path, played.modifiedNs, played.size).joinToString("\u0000")
        val mac = Mac.getInstance("HmacSHA256").apply { init(SecretKeySpec(secret, "HmacSHA256")) }
        return mac.doFinal(said.toByteArray()).joinToString("") { "%02x".format(it) }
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
}
