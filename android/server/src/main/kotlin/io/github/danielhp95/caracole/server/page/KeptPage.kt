package io.github.danielhp95.caracole.server.page

import io.github.danielhp95.caracole.core.json.Canonical
import io.github.danielhp95.caracole.core.web.Inline
import kotlinx.serialization.json.JsonObject
import java.util.concurrent.locks.ReentrantLock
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
 * same. A build that fails keeps nothing. Nothing is written: the data is in memory, and gone with the process.
 * [clock]: the time in ms.
 */
class KeptPage(val clock: () -> Long = System::currentTimeMillis) {
    /** The page's data as built once: under its [fingerprint], [at] the clock's time it was begun, its [members]
     * (name, JSON text) in the page's order, the `server` member's place among them held with no text. */
    data class Kept(val fingerprint: List<Any?>, val at: Long, val members: List<Pair<String, String>>)

    private val lock = ReentrantLock()
    @Volatile private var kept: Kept? = null
    @Volatile private var built = 0L

    /** How many times the data was built (each build, kept or failed): the tests' and the bench's count. */
    val builds: Long get() = built

    /** The data kept, when it was kept under [fingerprint] at most [KEPT_MILLIS] ago, else [build]'s (the page's
     * data but its `server`), kept. One build at a time: a request that comes during one waits for it. */
    fun kept(fingerprint: List<Any?>, build: () -> JsonObject): Kept = lock.withLock {
        val now = clock()
        kept?.let { if (it.fingerprint == fingerprint && now - it.at in 0..KEPT_MILLIS) return it }
        kept = null
        built++
        val data = build()
        val members = LibraryPage.serverOrder(data.keys).map { name ->
            name to if (name == LibraryPage.SERVER) "" else Inline.jsonText(data.getValue(name))
        }
        Kept(fingerprint, now, members).also { kept = it }
    }

    /** Drop the data kept: the next request builds it. */
    fun forget() = lock.withLock { kept = null }

    /** Whether a request waits for another's build (the tests'). */
    internal fun waiting(): Boolean = lock.hasQueuedThreads()

    companion object {
        /** The kept data is used this long at most, whatever its fingerprint says: five minutes. */
        const val KEPT_MILLIS = 300_000L

        /** The library page's token (its `server.page`, and `/jobs.json?page=1`'s `page`; library_kept.page_token): the
         * first 16 hex digits of the SHA-256 of the text of [fingerprint] and [changes] (the queue's: JobQueue.changes),
         * equal while neither moved. It says nothing of the library, only whether it moved. */
        fun token(fingerprint: List<Any?>, changes: Long): String =
            Canonical.sha256Hex((fingerprint to changes).toString().toByteArray()).substring(0, 16)

        /** The page's data as JSON (LibraryPage.served takes it so): the kept members, with [server] in its place. */
        fun payload(kept: Kept, server: JsonObject): String = Inline.jsonMembers(kept.members.map { (name, text) ->
            if (name == LibraryPage.SERVER) name to Inline.jsonText(server) else name to text
        })
    }
}
