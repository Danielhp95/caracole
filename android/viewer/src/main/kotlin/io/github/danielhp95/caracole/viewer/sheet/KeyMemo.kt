package io.github.danielhp95.caracole.viewer.sheet

import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.library.Kept
import io.github.danielhp95.caracole.core.py.PyText
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.io.File
import java.io.IOException
import java.nio.file.Files
import java.nio.file.InvalidPathException
import java.nio.file.LinkOption
import java.nio.file.attribute.BasicFileAttributes
import java.util.concurrent.TimeUnit

/**
 * keys.py's `_memo` on the phone: a sheet's key kept by everything it is read from (MusicKeys' `humanKey` and
 * `autoKey` name it: the sheet's version, sheet.json's, the tab's `tonality_name` and the file's [identity]), so that
 * the library page estimates each sheet once, not on every build. At most [SIZE], the oldest kept dropped first; a
 * null answer is kept too, but never one read from a file that had no identity or couldn't be read whole
 * ([getRead]). A sheet written again, by the phone or a sync, is a new file (Kept.writeAtomic) or one of another size
 * or time, so its name changes and it is read again: the answer is what a fresh reading gives.
 *
 * Kept across the app's starts (the page-transitions spec's D2): the phone [load]s `stateDir/cache/page/keys.json`
 * as it starts and [save]s it after a page build that added to it, `{"version": V, "keys": {name: {"key": K,
 * "source": S} | null}}`, oldest first, under the app's version, since each entry is a function of its name under
 * this app's code alone. A file of another version, cut short, of another shape or that can't be read loads as
 * nothing, whole; it is written to a temporary name beside it, synced and renamed (Kept.writeAtomic), so a process
 * killed while it writes leaves the old file or the new one, and the temporary file, which the next [load] sweeps.
 */
object KeyMemo {
    /** keys.MEMO_SIZE: the sheets' keys kept, a library's worth and more. */
    const val SIZE = 8192

    private const val SEP = "\u0000"

    private val lock = Any()
    private val kept = LinkedHashMap<String, SongKey?>() // in the order kept, the oldest first
    private var added = 0L  // entries put since the process started
    private var savedAt = 0L  // [added] when the file last held every entry (a load or a save)
    private var computes = 0L
    private val saving = Any()

    /** The name a key is kept under: [parts] joined by `\u0000`, a null part empty and a given one after a `+` (so
     * that a tab's word of "" is no missing one), the first naming the kind of sheet. Lists of one kind have as many
     * parts, and at most one of them (the tab's word) may hold a `\u0000`, so two lists never give one name. */
    fun name(vararg parts: String?): String {
        val out = StringBuilder()
        for ((i, part) in parts.withIndex()) {
            if (i > 0) out.append(SEP)
            if (part != null) out.append('+').append(part)
        }
        return out.toString()
    }

    /** The key kept under [name], else [compute]'s, kept (null too). Two threads may compute one at once; both answers
     * are the same. */
    fun get(name: String, compute: () -> SongKey?): SongKey? = getRead(name) { Read(compute(), keep = true) }

    /** A key read, and whether it may be kept: not where a file it is read from had no identity, or couldn't be read
     * whole (an I/O error, a file unreadable), for that answer is no function of its name. */
    class Read(val key: SongKey?, val keep: Boolean)

    /** [get], where [read] says whether its answer may be kept: one that may not is given and kept nowhere, so the next
     * asking reads again. */
    fun getRead(name: String, read: () -> Read): SongKey? {
        synchronized(lock) {
            if (kept.containsKey(name)) return kept[name]
        }
        val found = read()
        synchronized(lock) {
            computes++
            if (found.keep && !kept.containsKey(name)) {
                put(name, found.key)
                added++
            }
        }
        return found.key
    }

    private fun put(name: String, key: SongKey?) {
        kept[name] = key
        if (kept.size > SIZE) kept.remove(kept.keys.first())
    }

    /** How many keys are kept now. */
    fun size(): Int = synchronized(lock) { kept.size }

    /** How many keys [get] computed since the process started (the tests' count of estimates). */
    internal fun computed(): Long = synchronized(lock) { computes }

    /** keys._identity: the file at [file] as a key is kept by, its `fileKey()` (the device and inode), size and
     * modification time in ns, joined by `:`, of a link itself where it is one (never followed); null where nothing
     * can be asked of it. Taken before the file is read, so that a file replaced meanwhile is read again next time. */
    fun identity(file: File): String? = try {
        val attrs = Files.readAttributes(file.toPath(), BasicFileAttributes::class.java, LinkOption.NOFOLLOW_LINKS)
        "${attrs.fileKey()}:${attrs.size()}:${attrs.lastModifiedTime().to(TimeUnit.NANOSECONDS)}"
    } catch (_: IOException) {
        null
    } catch (_: InvalidPathException) {
        null
    } catch (_: SecurityException) {
        null
    }

    /** Drop every key kept; nothing of them is left to save. */
    fun clear() = synchronized(lock) {
        kept.clear()
        savedAt = added
    }

    /** The keys [file] keeps under [version], in place of those kept now; none where it is of another version, can't
     * be read whole or is of another shape (never a link followed). The temporary files a killed [save] left beside it
     * are deleted. */
    fun load(file: File, version: String) {
        sweep(file)
        val read = read(file, version) ?: emptyList()
        synchronized(lock) {
            kept.clear()
            for ((name, key) in read) put(name, key)
            savedAt = added
        }
    }

    /** The entries of [file], oldest first, or null for a file that isn't one of [version] whole. */
    private fun read(file: File, version: String): List<Pair<String, SongKey?>>? {
        val doc = try {
            val path = file.toPath()
            val attrs = Files.readAttributes(path, BasicFileAttributes::class.java, LinkOption.NOFOLLOW_LINKS)
            if (!attrs.isRegularFile) return null
            val text = PyText.utf8(Files.newInputStream(path, LinkOption.NOFOLLOW_LINKS).use { it.readBytes() }) ?: return null
            PyJson.loads(text)
        } catch (_: IOException) {
            return null
        } catch (_: IllegalArgumentException) { // json's DecodeError and RecursionError
            return null
        } catch (_: SecurityException) {
            return null
        }
        if (doc !is JsonObject) return null
        if (string(doc["version"]) != version) return null
        val keys = doc["keys"] as? JsonObject ?: return null
        val out = ArrayList<Pair<String, SongKey?>>(keys.size)
        for ((name, value) in keys) {
            if (value is JsonNull) {
                out += name to null
                continue
            }
            if (value !is JsonObject || value.keys != ENTRY) return null
            val key = string(value["key"]) ?: return null
            val source = string(value["source"]) ?: return null
            if (source !in MusicKeys.SOURCES) return null
            out += name to SongKey(key, source)
        }
        return out
    }

    private val ENTRY = setOf("key", "source")

    private fun string(value: JsonElement?): String? = (value as? JsonPrimitive)?.takeIf { it.isString }?.content

    /** The temporary files a save killed while it wrote left beside [file] (Kept.writeAtomic's `.<name>.<hex>.tmp`). */
    private fun sweep(file: File) {
        val prefix = "." + file.name + "."
        val names = file.parentFile?.list() ?: return
        for (name in names) {
            if (!name.startsWith(prefix) || !name.endsWith(".tmp")) continue
            try {
                Files.deleteIfExists(File(file.parentFile, name).toPath())
            } catch (_: IOException) {
                // the next load tries again
            }
        }
    }

    /** The keys kept, written to [file] under [version] where any was added since the last [load] or [save]; whether
     * it wrote. A file that can't be written is no error: its keys stay to be saved the next time. */
    fun save(file: File, version: String): Boolean = synchronized(saving) {
        val (entries, at) = synchronized(lock) {
            if (added == savedAt) return false
            ArrayList(kept.entries.map { it.key to it.value }) to added
        }
        val keys = LinkedHashMap<String, JsonElement>(entries.size)
        for ((name, key) in entries) {
            keys[name] = if (key == null) JsonNull
                         else JsonObject(linkedMapOf("key" to JsonPrimitive(key.key), "source" to JsonPrimitive(key.source)))
        }
        val doc = JsonObject(linkedMapOf("version" to JsonPrimitive(version), "keys" to JsonObject(keys)))
        try {
            val path = file.toPath()
            Files.createDirectories(path.toAbsolutePath().parent)
            Kept.writeAtomic(path, PyJson.dumps(doc, compact = true).toByteArray())
        } catch (_: IOException) {
            return false
        } catch (_: InvalidPathException) {
            return false
        } catch (_: SecurityException) {
            return false
        }
        synchronized(lock) { if (at > savedAt) savedAt = at }
        true
    }
}
