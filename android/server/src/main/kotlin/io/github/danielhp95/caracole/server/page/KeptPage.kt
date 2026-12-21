package io.github.danielhp95.caracole.server.page

import io.github.danielhp95.caracole.core.json.Canonical
import io.github.danielhp95.caracole.core.web.Inline
import kotlinx.serialization.json.JsonObject
import java.io.File
import java.util.concurrent.atomic.AtomicReference
import java.util.concurrent.locks.ReentrantLock
import java.util.logging.Level
import java.util.logging.Logger
import kotlin.concurrent.withLock

/**
 * web/library_kept.py on the phone: the library page's data kept between requests, and built again only once something
 * it reads has changed.
 *
 * The page's data but its `server` member (every song's card, the mirror's data, the songbooks, the Sites tab) takes
 * seconds on a phone with a library of 2,000 songs, and is the same from one request to the next until the library
 * changes. So PageRoutes keeps it, as JSON text member by member ([Kept], Inline.jsonText), and writes each page around
 * it with the request's own `server` member put in where LibraryPage.withServer puts it ([payload]): the requests of
 * now, never those of the request that built it; byte for byte the page built afresh at the moment the data was.
 *
 * It is built again when its fingerprint moved (the caller's, taken before the build: a write during a build is read
 * by it, and builds the next page again), after [KEPT_MILLIS] whatever the fingerprint says (the buy list's ages, the
 * Sites tab's days, a file edited in place in a folder whose time didn't move), or once [forget] dropped it. One build
 * at a time: a request that comes while another builds waits for it, and takes its data when its fingerprint is the
 * same. A build that fails keeps nothing. [clock]: the time in ms.
 *
 * Across the app's starts ([file], the phone's; none, nothing written): each build is written there whole, under the
 * caller's stamp (what survives a process of what the data is read from: the Phone's), by [later] (the Phone's
 * background; the newest build alone, never an older one after it). A process's first request, nothing kept yet,
 * reads it once ([KeptFile]) when its stamp is the caller's: the page then builds nothing. Such data is not
 * [Kept.vouched]: the stamp can't see every write (one to the database alone, made after the last build by a process
 * Android then ended), so [vouch] builds once to see (the page's check, PageRoutes.token). A file cut short, changed, of
 * another format or another stamp is never served: the page is built, and written again.
 *
 * Each Kept says its [Kept.basis], what the page's token is made of (PageRoutes, [token]): the fingerprint it was
 * built under; data read from [file], that fingerprint marked as the file's ([FROM_FILE]), so a vouch that finds other
 * data under the same fingerprint moves the token; and a build, or a vouch, that found the library the data before it
 * showed ([sameLibrary]: its songs, their cards, its songbooks; never its time or its Sites tab) keeps that data's
 * basis (another fingerprint perhaps, a write of nothing the library shows meanwhile: a kv record, a lookup's
 * request), so the page served from it stays current and isn't loaded again for nothing. The data built is what is
 * served next, and written to [file]: a page kept so shows its Sites tab and its time as they were when it was served,
 * until it is next loaded.
 */
class KeptPage(val clock: () -> Long = System::currentTimeMillis, val file: File? = null,
               val later: (Runnable) -> Unit = Runnable::run) {
    /** The page's data as built once: under its [fingerprint], [at] the clock's time it was begun (or read), its
     * [members] (name, JSON text) in the page's order, the `server` member's place among them held with no text; the
     * token's [basis]; and whether a build of this process made it or found it the same ([vouched]), or it was read
     * from [file] alone. */
    data class Kept(val fingerprint: List<Any?>, val at: Long, val members: List<Pair<String, String>>,
                    val basis: List<Any?> = fingerprint, val vouched: Boolean = true)

    private val lock = ReentrantLock()
    @Volatile private var kept: Kept? = null
    @Volatile private var built = 0L
    /** Whether [file] was read (once a process: a forgotten page is built, as the next page after a change is). */
    private var read = false
    /** The newest build to write to [file], and its stamp, until [later] writes it. */
    private val unsaved = AtomicReference<Pair<String, Kept>?>(null)
    private val saving = Any()

    /** How many times the data was built (each build, kept or failed): the tests' and the bench's count. */
    val builds: Long get() = built

    /** The data kept, when it was kept under [fingerprint] at most [KEPT_MILLIS] ago; else, nothing kept yet in this
     * process, [file]'s when it was written under [stamp]; else [build]'s (the page's data but its `server`), kept
     * and written to [file] under [stamp]. One build at a time: a request that comes during one waits for it. */
    fun kept(fingerprint: List<Any?>, stamp: String? = null, build: () -> JsonObject): Kept = lock.withLock {
        val now = clock()
        val before = kept
        if (before != null && before.fingerprint == fingerprint && now - before.at in 0..KEPT_MILLIS) return before
        if (before == null && !read && file != null && stamp != null) {
            read = true
            KeptFile.read(file, stamp)?.let { members ->
                return Kept(fingerprint, now, members, basis = fingerprint + FROM_FILE, vouched = false).also { kept = it }
            }
        }
        made(fingerprint, stamp, before, now, build)
    }

    /**
     * The data kept, vouched for under [fingerprint]: what a build of this process made under it, as it is; else (data
     * read from [file], or built under a fingerprint since moved: a write after the page was served) built once under
     * it, its [Kept.basis] kept when it found the same library ([sameLibrary]), else the build's own, so the page's
     * token moves, and written again. Null when nothing is kept. A build that fails keeps nothing.
     */
    fun vouch(fingerprint: List<Any?>, stamp: String? = null, build: () -> JsonObject): Kept? = lock.withLock {
        val before = kept ?: return null
        if (before.vouched && before.fingerprint == fingerprint) return before
        made(fingerprint, stamp, before, clock(), build)
    }

    /** The data kept now, if any. */
    fun current(): Kept? = kept

    /** [build]'s data kept under [fingerprint], and written to [file] under [stamp]; its basis [vouching]'s (the data
     * kept before it) when it found the same library ([sameLibrary]), else [fingerprint]. */
    private fun made(fingerprint: List<Any?>, stamp: String?, vouching: Kept?, now: Long, build: () -> JsonObject): Kept {
        kept = null
        built++
        val data = build()
        val members = LibraryPage.serverOrder(data.keys).map { name ->
            name to if (name == LibraryPage.SERVER) "" else Inline.jsonText(data.getValue(name))
        }
        val basis = if (vouching != null && sameLibrary(vouching.members, members)) vouching.basis else fingerprint
        return Kept(fingerprint, now, members, basis).also {
            kept = it
            if (file != null && stamp != null) save(file, stamp, it)
        }
    }

    /** [made] written to [file] by [later]: the newest build alone, each write whole or not at all (KeptFile.write). */
    private fun save(file: File, stamp: String, made: Kept) {
        unsaved.set(stamp to made)
        later(Runnable { flush() })
    }

    /** The newest build not yet written to [file], written now (what [later] runs; a test's next process reads it). A
     * write that fails is logged: the page is answered all the same, and the next start builds it. */
    fun flush() = synchronized(saving) {
        val (stamp, made) = unsaved.getAndSet(null) ?: return@synchronized
        val to = file ?: return@synchronized
        try {
            KeptFile.write(to, stamp, made.members)
        } catch (e: Exception) {
            log.log(Level.WARNING, "caracole: the library page's data couldn't be kept on disk (${e.message})", e)
        }
    }

    /** Drop the data kept: the next request builds it ([file] isn't read again). */
    fun forget() = lock.withLock { kept = null }

    /** Whether a request waits for another's build (the tests'). */
    internal fun waiting(): Boolean = lock.hasQueuedThreads()

    companion object {
        /** The kept data is used this long at most, whatever its fingerprint says: five minutes. */
        const val KEPT_MILLIS = 300_000L

        /** The mark of a basis read from the file ([Kept.basis]). */
        const val FROM_FILE = "read from the file"

        private val log: Logger = Logger.getLogger("caracole.page")

        /** The page's members whose differences alone never move its token ([sameLibrary]): its time (`generated`,
         * the build's own on a phone with no computer's page) and its Sites tab (`sites`: the requests of today and of
         * the last hour, cooldowns and days said as of the build's time), which move with the clock and with a
         * lookup's requests while the library stays as it was. */
        val UNSHOWN: Set<String> = setOf("generated", "sites")

        /** Whether two data's [members] show the same library: equal but for [UNSHOWN]'s. */
        fun sameLibrary(a: List<Pair<String, String>>, b: List<Pair<String, String>>): Boolean =
            a.filter { it.first !in UNSHOWN } == b.filter { it.first !in UNSHOWN }

        /** The library page's token (its `server.page`, and `/jobs.json?page=1`'s `page`; library_kept.page_token): the
         * first 16 hex digits of the SHA-256 of the text of [fingerprint] (a Kept's [Kept.basis]) and [changes] (the
         * queue's: JobQueue.changes), equal while neither moved. It says nothing of the library, only whether it
         * moved. */
        fun token(fingerprint: List<Any?>, changes: Long): String =
            Canonical.sha256Hex((fingerprint to changes).toString().toByteArray()).substring(0, 16)

        /** The page's data as JSON (LibraryPage.served takes it so): the kept members, with [server] in its place. */
        fun payload(kept: Kept, server: JsonObject): String = Inline.jsonMembers(kept.members.map { (name, text) ->
            if (name == LibraryPage.SERVER) name to Inline.jsonText(server) else name to text
        })
    }
}

/**
 * The library page's data as KeptPage writes it to disk: a head of lines, then the members' texts one after another.
 *
 *     caracole-kept-page 1        the format ([FORMAT])
 *     <stamp>                     what it was built under (the Phone's)
 *     <64 hex digits>             the SHA-256 of all that follows the head
 *     <count>                     how many members
 *     <name>\t<bytes>             each member's name and its text's length in UTF-8, in the page's order
 *     <the texts>                 each member's text, its bytes, nothing between them
 *
 * Written to a name of its own beside it, then moved into its place, so a file is whole or the one before it. Read only
 * whole: its format and stamp the reader's, its digest right, its lengths summing to what follows, each text UTF-8,
 * the `server` member's place there once, empty; anything else is no file (null), never part of one.
 */
internal object KeptFile {
    const val FORMAT = "caracole-kept-page 1"

    fun write(file: File, stamp: String, members: List<Pair<String, String>>) {
        require(stamp.none { it == '\n' }) { "a stamp of one line" }
        val texts = members.map { (name, text) ->
            require(name.isNotEmpty() && name.none { it == '\t' || it == '\n' }) { "a member's name of one word" }
            text.toByteArray(Charsets.UTF_8)
        }
        val body = java.io.ByteArrayOutputStream(texts.sumOf { it.size }).apply { texts.forEach(::write) }.toByteArray()
        val head = buildString {
            append(FORMAT).append('\n').append(stamp).append('\n')
            append(Canonical.sha256Hex(body)).append('\n').append(members.size).append('\n')
            members.forEachIndexed { i, (name, _) -> append(name).append('\t').append(texts[i].size).append('\n') }
        }.toByteArray(Charsets.UTF_8)
        file.parentFile?.mkdirs()
        val part = File(file.parentFile, ".${file.name}.part")
        try {
            java.io.FileOutputStream(part).use { out ->
                out.write(head)
                out.write(body)
            }
            java.nio.file.Files.move(part.toPath(), file.toPath(), java.nio.file.StandardCopyOption.REPLACE_EXISTING,
                                     java.nio.file.StandardCopyOption.ATOMIC_MOVE)
        } finally {
            part.delete()
        }
    }

    /** The members [file] holds when it was written whole under [stamp] in this format; else null. */
    fun read(file: File, stamp: String): List<Pair<String, String>>? = try {
        if (!file.isFile) null else parse(file.readBytes(), stamp)
    } catch (e: java.io.IOException) {
        null
    }

    private fun parse(bytes: ByteArray, stamp: String): List<Pair<String, String>>? {
        var at = 0
        fun line(): String? {
            val end = (at until bytes.size).firstOrNull { bytes[it] == '\n'.code.toByte() } ?: return null
            return text(bytes, at, end)?.also { at = end + 1 }
        }
        if (line() != FORMAT || line() != stamp) return null
        val digest = line() ?: return null
        val count = line()?.toIntOrNull()?.takeIf { it in 1..10_000 } ?: return null
        val heads = (0 until count).map {
            val parts = line()?.split('\t') ?: return null
            if (parts.size != 2 || parts[0].isEmpty()) return null
            parts[0] to (parts[1].toIntOrNull()?.takeIf { n -> n >= 0 } ?: return null)
        }
        if (heads.sumOf { it.second.toLong() } != (bytes.size - at).toLong()) return null
        if (Canonical.sha256Hex(bytes.copyOfRange(at, bytes.size)) != digest) return null
        if (heads.count { it.first == LibraryPage.SERVER } != 1) return null
        return heads.map { (name, length) ->
            val text = text(bytes, at, at + length) ?: return null
            at += length
            if (name == LibraryPage.SERVER && text.isNotEmpty()) return null
            name to text
        }
    }

    /** [bytes] from [from] to [to] as UTF-8, strictly: null where they aren't. */
    private fun text(bytes: ByteArray, from: Int, to: Int): String? = try {
        Charsets.UTF_8.newDecoder()
            .onMalformedInput(java.nio.charset.CodingErrorAction.REPORT)
            .onUnmappableCharacter(java.nio.charset.CodingErrorAction.REPORT)
            .decode(java.nio.ByteBuffer.wrap(bytes, from, to - from)).toString()
    } catch (e: java.nio.charset.CharacterCodingException) {
        null
    }
}
