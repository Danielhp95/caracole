package io.github.danielhp95.caracole.core.sites

import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.http.BudgetExhausted
import io.github.danielhp95.caracole.core.http.Client
import io.github.danielhp95.caracole.core.http.HttpRules
import io.github.danielhp95.caracole.core.http.IRealParseError
import io.github.danielhp95.caracole.core.index.Reads
import io.github.danielhp95.caracole.core.index.Stamps
import io.github.danielhp95.caracole.core.ireal.IReal
import io.github.danielhp95.caracole.core.ireal.IRealThreadPage
import io.github.danielhp95.caracole.core.json.Canonical
import io.github.danielhp95.caracole.core.json.CanonicalError
import io.github.danielhp95.caracole.core.keys.Normalize
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.time.Duration
import java.time.Instant

/**
 * ireal_index.py's tables on the phone, as far as the phone reads them: iReal Pro's forum's index comes from the
 * computer (a sync's index stage, a `.caracole` file) or the published catalogues (IndexTransfer's merge), never from
 * the forum, whose sitemaps and playlists the computer alone reads. So: its charts' keys made current after a merge
 * ([ensureCurrentKeys], as index_transfer._current_keys runs it), how far the index has got ([indexState]), which
 * the search's mark for it says (search_routes._ireal_looked), and a thread page a lookup reads stored
 * ([readThread], [storeThreadPage]), noted for the computer at the next push. A request only through [readThread]'s
 * client, a lookup's.
 */
object IRealIndex {
    /** ireal_index.KEYS_KEY: the KEY_VERSION the charts' title keys were made with. */
    const val KEYS_KEY = "ireal:charts:keys"

    /** ireal_index.FORUMS_KEY: `{forum path: {"read_at": stamp, "sticky": [thread paths]}}`. */
    const val FORUMS_KEY = "ireal:forums"

    /** ireal_index.ensure_current_keys: every chart's title key (ireal.title_key) and composer's key
     * (normalize.slug_key) made again from its title and composer after a change to caracole's keys, once, in one
     * savepoint; nothing written while the index holds no chart. How many rows changed. */
    fun ensureCurrentKeys(db: Db): Int {
        val version = Normalize.KEY_VERSION.toString()
        if (db.kvGet(KEYS_KEY) == version || db.one("SELECT 1 FROM ireal_charts LIMIT 1") { true } == null) return 0
        return db.savepoint("ireal_chart_keys") {
            var changed = 0
            val rows = db.query("SELECT page, post, place, title, title_key, composer, composer_key FROM ireal_charts") {
                Chart(it.text(0)!!, it.long(1)!!, it.long(2)!!, it.text(3)!!, it.text(4)!!, it.text(5)!!, it.text(6)!!)
            }
            for (c in rows) {
                val title = IReal.titleKey(c.title)
                val composer = Normalize.slugKey(c.composer)
                if (title != c.titleKey || composer != c.composerKey) {
                    db.execute("UPDATE ireal_charts SET title_key = ?, composer_key = ? WHERE page = ? AND post = ? " +
                                   "AND place = ?", title, composer, c.page, c.post, c.place)
                    changed++
                }
            }
            db.kvSet(KEYS_KEY, version)
            changed
        }
    }

    private class Chart(val page: String, val post: Long, val place: Long, val title: String, val titleKey: String,
                        val composer: String, val composerKey: String)

    /** ireal_index._ACCEPT: a 404 is an answer, the thread gone. */
    private val ACCEPT = setOf(200, 404)

    /** ireal_index.store_thread_page: a thread page's charts into the index, in place of those it gave before, in one
     * savepoint, stored at [now]; the page noted for the next push to the computer ([Reads.note], site `ireal`, its
     * path, at the same stamp). */
    fun storeThreadPage(db: Db, page: IRealThreadPage, now: Instant) = store(db, page, Stamps.of(now))

    /** ireal_index.store_gone: a thread page that answered 404: no chart, no title, and when it answered. */
    fun storeGone(db: Db, path: String, now: Instant) = store(db, gone(path), Stamps.of(now))

    private fun gone(path: String) = IRealThreadPage(path, IReal.threadOf(path) ?: 0L, "", "", emptyList())

    private fun store(db: Db, page: IRealThreadPage, stamp: String) {
        ensureCurrentKeys(db)
        val rows = page.charts().map { (post, place, tune) ->
            arrayOf<Any?>(page.path, post.post, place.toLong(), tune.title, IReal.titleKey(tune.title), tune.composer,
                          Normalize.slugKey(tune.composer), tune.style, tune.key, tune.playlist)
        }
        db.savepoint("ireal_thread_page") {
            db.execute("DELETE FROM ireal_charts WHERE page = ?", page.path)
            db.execute("INSERT OR REPLACE INTO ireal_threads (path, thread, title, forum, charts, read_at) " +
                           "VALUES (?, ?, ?, ?, ?, ?)", page.path, page.thread, page.title, page.forum,
                       rows.size.toLong(), stamp)
            for (row in rows) {
                db.execute("INSERT OR REPLACE INTO ireal_charts (page, post, place, title, title_key, composer, " +
                               "composer_key, style, key, playlist) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", *row)
            }
        }
        Reads.note(db, IReal.PROVIDER, page.path, stamp)
    }

    /**
     * ireal_index.read_thread: one thread page, into the index; null when the site no longer has it (404). Read once
     * in [maxAge]: a copy the cache holds from within it is read again, with no request (with null, the cache's copy,
     * whenever it is from: a lookup's). A cached copy that won't parse is asked for once more. The index stores a fresh
     * answer at [now]; a copy from the cache only where it lacks the page, at the time the copy was fetched. Provider
     * errors propagate; a spent budget is [BudgetExhausted].
     */
    fun readThread(db: Db, client: Client, path: String, now: Instant, fetched: MutableSet<String>? = null,
                   maxAge: Duration? = Duration.ofDays(30)): IRealThreadPage? {
        val url = IReal.pageUrl(path)
        val resp = client.get(url, accept = ACCEPT, maxAge = maxAge)
        if (maxAge != null && HttpRules.stale(resp, now, maxAge)) throw BudgetExhausted(IReal.PROVIDER)
        val seen = fetched ?: HashSet()
        val before = url in seen
        val page = HttpRules.readOnceMore(client, resp, url, { it is IRealParseError }, fetched = seen,
                                          accept = ACCEPT) { r ->
            if (r.status == 404) null else IReal.parseThreadPage(r.content, r.url)
        }
        val fresh = !resp.fromCache || (!before && url in seen)  // read_once_more asked for it past the cache
        var stamp = Stamps.of(now)
        if (!fresh) {
            if (db.one("SELECT 1 FROM ireal_threads WHERE path = ?", path) { true } != null) return page
            stamp = Stamps.stamp(Stamps.parse(resp.fetchedAt) ?: Stamps.micros(Instant.EPOCH))  // unknown: as old as any
        }
        store(db, page ?: gone(path), stamp)
        return page
    }

    /** ireal_index.IndexState: the threads the sitemaps list, the thread pages read, the charts they held, the playlist
     * forums' pages read, and the playlists caracole knows of and has read. */
    data class State(val threads: Long, val read: Long, val charts: Long, val forums: Long, val playlists: Long,
                     val playlistsRead: Long) {
        /** Every playlist forum's page read, and every playlist, at least once. */
        val complete: Boolean get() = forums >= IReal.PLAYLIST_FORUMS.size && playlistsRead >= playlists && playlists > 0
    }

    /** ireal_index.playlists: the curated playlist, then each playlist forum's sticky threads, in the order its page
     * lists them (those of the forums read), each once. */
    fun playlists(db: Db): List<String> {
        val forums = forums(db)
        val found = LinkedHashSet<String>()
        found.add(IReal.JAZZ_1460)
        for (forum in IReal.PLAYLIST_FORUMS) {
            val entry = forums?.get(forum) as? JsonObject ?: continue
            // `sticky or ()`: a list's items, an object's keys, as Python iterates them; a thread path alone counts.
            val sticky: List<JsonElement> = when (val s = entry["sticky"]) {
                is JsonArray -> s
                is JsonObject -> s.keys.map(::JsonPrimitive)
                else -> emptyList()
            }
            for (p in sticky) {
                val path = (p as? JsonPrimitive)?.takeIf { it.isString }?.content ?: continue
                if (IReal.threadOf(path) != null) found.add(path)
            }
        }
        return found.toList()
    }

    /** ireal_index.index_state, with no request. */
    fun indexState(db: Db): State {
        val threads = db.one("SELECT COUNT(*) FROM ireal_index") { it.long(0)!! }!!
        val (read, charts) = db.one("SELECT COUNT(*), COALESCE(SUM(charts), 0) FROM ireal_threads") {
            it.long(0)!! to it.long(1)!!
        }!!
        val forums = forums(db)
        val known = playlists(db)
        val done = db.one("SELECT COUNT(*) FROM ireal_threads WHERE path IN (${known.joinToString(", ") { "?" }})",
                          *known.toTypedArray()) { it.long(0)!! }!!
        val forumsRead = if (forums == null) 0L else IReal.PLAYLIST_FORUMS.count { it in forums }.toLong()
        return State(threads, read, charts, forumsRead, known.size.toLong(), done)
    }

    /** kv [FORUMS_KEY] as json.loads reads it, an object; null for none or anything else. */
    private fun forums(db: Db): JsonObject? = try {
        db.kvGet(FORUMS_KEY)?.let(Canonical::parse) as? JsonObject
    } catch (_: CanonicalError) {
        null
    }
}
