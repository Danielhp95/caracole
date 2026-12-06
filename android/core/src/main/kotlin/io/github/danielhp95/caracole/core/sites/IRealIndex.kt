package io.github.danielhp95.caracole.core.sites

import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.json.Canonical
import io.github.danielhp95.caracole.core.json.CanonicalError
import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.sites.internal.ireal.IRealNames
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

/**
 * ireal_index.py's tables on the phone, as far as the phone reads them: iReal Pro's forum's index comes from the
 * computer (a sync's index stage, a `.caracole` file) or the published catalogues (IndexTransfer's merge), never from
 * the forum, whose sitemaps and playlists the computer alone reads. So: its charts' keys made current after a merge
 * ([ensureCurrentKeys], as index_transfer._current_keys runs it), and how far the index has got ([indexState]), which
 * the search's mark for it says (search_routes._ireal_looked). No request.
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
                val title = IRealNames.titleKey(c.title)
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

    /** ireal_index.IndexState: the threads the sitemaps list, the thread pages read, the charts they held, the playlist
     * forums' pages read, and the playlists caracole knows of and has read. */
    data class State(val threads: Long, val read: Long, val charts: Long, val forums: Long, val playlists: Long,
                     val playlistsRead: Long) {
        /** Every playlist forum's page read, and every playlist, at least once. */
        val complete: Boolean get() = forums >= IRealNames.PLAYLIST_FORUMS.size && playlistsRead >= playlists && playlists > 0
    }

    /** ireal_index.playlists: the curated playlist, then each playlist forum's sticky threads, in the order its page
     * lists them (those of the forums read), each once. */
    fun playlists(db: Db): List<String> {
        val forums = forums(db)
        val found = LinkedHashSet<String>()
        found.add(IRealNames.JAZZ_1460)
        for (forum in IRealNames.PLAYLIST_FORUMS) {
            val entry = forums?.get(forum) as? JsonObject ?: continue
            // `sticky or ()`: a list's items, an object's keys, as Python iterates them; a thread path alone counts.
            val sticky: List<JsonElement> = when (val s = entry["sticky"]) {
                is JsonArray -> s
                is JsonObject -> s.keys.map(::JsonPrimitive)
                else -> emptyList()
            }
            for (p in sticky) {
                val path = (p as? JsonPrimitive)?.takeIf { it.isString }?.content ?: continue
                if (IRealNames.threadOf(path) != null) found.add(path)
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
        val forumsRead = if (forums == null) 0L else IRealNames.PLAYLIST_FORUMS.count { it in forums }.toLong()
        return State(threads, read, charts, forumsRead, known.size.toLong(), done)
    }

    /** kv [FORUMS_KEY] as json.loads reads it, an object; null for none or anything else. */
    private fun forums(db: Db): JsonObject? = try {
        db.kvGet(FORUMS_KEY)?.let(Canonical::parse) as? JsonObject
    } catch (_: CanonicalError) {
        null
    }
}
