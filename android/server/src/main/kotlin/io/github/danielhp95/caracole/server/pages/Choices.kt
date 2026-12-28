package io.github.danielhp95.caracole.server.pages

import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.keys.SafeName
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.py.PyText
import io.github.danielhp95.caracole.core.py.PyUrl
import io.github.danielhp95.caracole.mirror.Mirror
import io.github.danielhp95.caracole.server.http.Refused
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.viewer.render.RenderNames
import io.github.danielhp95.caracole.viewer.render.WrittenPages
import java.io.File
import java.io.IOException
import java.nio.file.Files
import java.nio.file.LinkOption
import java.nio.file.NoSuchFileException
import java.nio.file.attribute.BasicFileAttributes

/**
 * What the versions page and the page of a harmonica tab's readings share (web/versions_routes.py and
 * web/harmonica_routes.py): the reload of a page that follows a request (every [REFRESH] seconds), an address read as
 * parse_qsl reads it, the songs a library folder is, the pages caracole wrote for a song, on the phone or on the
 * computer, a kept file read, and the job a page shows; each in Python's words.
 */
internal object Choices {
    /** pages.REFRESH: seconds between reloads of a page that follows a request while it waits or runs. */
    const val REFRESH = 10

    /** The answer the address can't be read gets, for either page. */
    val NOT_AN_ADDRESS get() = Refused(400, "Not an address", "Can't read that address.")

    /** The refresh of a page that follows [job] while it waits or runs, else none. */
    fun refresh(job: Job?): String =
        if (job != null && job.active) "<meta http-equiv=\"refresh\" content=\"$REFRESH\">\n" else ""

    /** urllib.parse.quote(s): every byte but the letters, the digits, `_.-~` and `/` as %XX. */
    fun quote(s: String): String = PyUrl.quote(s)

    /**
     * `dict(parse_qsl(urlsplit(target).query, keep_blank_values=True, errors="strict", max_num_fields=10))`: each
     * field's last value; [NOT_AN_ADDRESS] for an address urlsplit refuses, more than [maxFields] fields, or an
     * escape that isn't UTF-8.
     */
    fun query(target: String, maxFields: Int = 10): Map<String, String> {
        val qs = try {
            PyUrl.urlsplit(target).query
        } catch (e: PyUrl.Invalid) {
            throw NOT_AN_ADDRESS
        }
        val fields = LinkedHashMap<String, String>()
        if (qs.isEmpty()) return fields
        if (maxFields < 1 + qs.count { it == '&' }) throw NOT_AN_ADDRESS
        for (field in qs.split('&')) {
            if (field.isEmpty()) continue
            val at = field.indexOf('=')
            val name = if (at >= 0) field.substring(0, at) else field
            val value = if (at >= 0) field.substring(at + 1) else ""
            try {
                fields[PyUrl.unquote(name.replace('+', ' '), strict = true)] =
                    PyUrl.unquote(value.replace('+', ' '), strict = true)
            } catch (e: PyUrl.Invalid) {
                throw NOT_AN_ADDRESS
            }
        }
        return fields
    }

    /** `s.isascii() and s.isdigit()`, at most [most] characters (or fewer than [fewer]). */
    fun digits(s: String, most: Int): Boolean = s.isNotEmpty() && s.length <= most && s.all { it in '0'..'9' }

    /** A page's `&job=`: none, or the job the queue has by it (null for one it hasn't); [NOT_AN_ADDRESS] for one
     * that is no number of fewer than twelve digits. */
    fun job(asked: String?, jobOf: (Int) -> Job?): Job? {
        if (asked == null) return null
        if (!digits(asked, 11)) throw NOT_AN_ADDRESS
        return asked.toIntOrNull()?.let(jobOf)
    }

    /** library.songs_in_folder: the songs whose folder (library.song_folder) is [folder], newest first; only a folder
     * of two names (artist, title) is a song's. */
    fun songsInFolder(db: Db, folder: List<String>): List<SongRow> {
        if (folder.size != 2) return emptyList()
        return Songs.list(db).filter { SafeName.songFolder(it.artist, it.title).toList() == folder }
    }

    /**
     * Whether caracole wrote the page [name] in the folder of [song]: the phone (render.written_file's record, kv
     * `render:files:<id>`), or the computer, whose pages a sync or a file left in [mirror] and its layers, listed under
     * the song's unit. Most of what a paired phone shows is the computer's: the phone makes no page of its own of a song
     * the mirror serves.
     */
    fun written(db: Db, song: SongRow, name: String, mirror: Mirror?): Boolean {
        if (WrittenPages.written(db, song.id, name) != null) return true
        if (mirror == null) return false
        val path = (SafeName.songFolder(song.artist, song.title).toList() + name).joinToString("/")
        return (listOf(mirror.lookup(path)) + mirror.layers().map { it.lookup(path) })
            .any { it?.entry?.unit == RenderNames.unitOf(song.key) }
    }

    /** library.read_regular of a kept file: its bytes, never through a symbolic link in its place, or null for
     * anything but a regular file (or one that can't be read). */
    fun readRegular(file: File): ByteArray? {
        val path = file.toPath()
        val attrs = try {
            Files.readAttributes(path, BasicFileAttributes::class.java, LinkOption.NOFOLLOW_LINKS)
        } catch (_: NoSuchFileException) {
            return null
        } catch (_: IOException) {
            return null
        }
        if (!attrs.isRegularFile) return null
        return try {
            Files.newInputStream(path, LinkOption.NOFOLLOW_LINKS).use { it.readBytes() }
        } catch (_: IOException) {
            null
        }
    }

    /** The last line a failed job said that isn't blank: the first command's that said one, its last such line
     * (versions_routes' and harmonica_routes' `last`). */
    fun lastLine(job: Job): String =
        job.steps.firstNotNullOfOrNull { step -> step.output.lastOrNull { PyText.strip(it).isNotEmpty() } } ?: ""
}
