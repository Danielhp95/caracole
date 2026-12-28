package io.github.danielhp95.caracole.core.debug

import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.health.Health
import io.github.danielhp95.caracole.core.health.ProviderState
import io.github.danielhp95.caracole.core.health.Strptime
import io.github.danielhp95.caracole.core.index.IndexTransfer
import io.github.danielhp95.caracole.core.index.TabCounts
import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.library.internal.SongKv
import io.github.danielhp95.caracole.core.lookup.Pace
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.time.Instant

/**
 * What web/debug_export.py reads of the database for a debugging file, on the phone, to the byte (server/jobs'
 * DebugExport writes the files; tests/conformance/vectors/web/debug_export.jsonl): each provider's facts ([sites]), the
 * library's songs by status ([library]), a request's song ([songRow], [song]) and what the indexes hold under its keys
 * ([known]). Every read is a read: nothing is written, nothing asked of a site.
 */
object DebugRecords {
    /** debug_export.KNOWN_ROWS: rows of a table given at most. */
    const val KNOWN_ROWS = 200

    /** debug_export.PROVIDERS: config.py's providers, in its order. */
    val PROVIDERS = listOf("ug", "lrclib", "megalobiz", "azlyrics", "lacuerda", "gtptabs", "harptabs", "gametabs",
                           "ireal", "youtube", "ytimg", "itunes", "spotify", "tidal", "youtube-oembed", "covers")

    /** debug_export.KNOWN: a name, its table, which rows (its marks: `artists`, `songs`, `compact`), who reads them. */
    class Known(val name: String, val table: String, val where: String, val readBy: String)

    val KNOWN = listOf(
        Known("ug_index", "ug_index", "artist_key IN ({artists}) AND song_key IN ({songs})", "fetch"),
        Known("ug_index of the artist", "ug_index", "artist_key IN ({artists})", "search"),
        Known("ug_artist_tabs", "ug_artist_tabs", "artist_key IN ({artists})", "fetch"),
        Known("ug_directory", "ug_directory", "artist_key IN ({artists})", "fetch"),
        Known("lacuerda_index", "lacuerda_index", "artist_key IN ({artists})", "fetch"),
        Known("gtptabs_index", "gtptabs_index", "artist_key IN ({artists})", "fetch"),
        Known("harptabs_index", "harptabs_index", "key IN ({compact})", "fetch"),
        Known("harptabs_artist_tabs", "harptabs_artist_tabs", "song_key IN ({songs})", "fetch"),
        Known("gametabs_index", "gametabs_index", "key IN ({compact}) OR slug_key IN ({compact})", "fetch"),
        Known("gametabs_game_tabs", "gametabs_game_tabs", "title_key IN ({songs})", "fetch"),
        Known("ireal_index", "ireal_index", "key IN ({compact})", "fetch"),
        Known("ireal_charts", "ireal_charts", "title_key IN ({songs})", "fetch"),
    )

    private const val ARTIST_URL = "ug:artist_url:"

    /** debug_export.sites: each provider, [on] its switch, its health (null for none), what it was sent as the
     * politeness counts it at [now], and its index's newest read and rows. */
    fun sites(db: Db, on: (String) -> Boolean, now: Instant): JsonArray {
        val newest = IndexTransfer.newest(db)
        val rows = TabCounts.of(db)
        return JsonArray(PROVIDERS.map { name ->
            val state = Health.state(db, name)
            val health = if (state == ProviderState(name)) JsonNull else obj(
                "strikes" to JsonPrimitive(state.strikes), "cooldown_until" to stamp(state.cooldownUntil),
                "last_ok" to stamp(state.lastOk), "last_error" to text(state.lastError),
                "last_error_at" to stamp(state.lastErrorAt))
            obj("site" to JsonPrimitive(name), "on" to JsonPrimitive(on(name)), "health" to health,
                "sent" to obj("lookups_hour" to JsonPrimitive(Pace.lookupRequestsUsed(db, name, now)),
                              "today" to JsonPrimitive(Pace.requestsToday(db, name, now))),
                "index" to (rows[name]?.let { n -> obj("newest" to text(newest[name]), "rows" to JsonPrimitive(n)) }
                    ?: JsonNull))
        })
    }

    /** debug_export.library: the songs, in all and by status. */
    fun library(db: Db): JsonObject {
        val by = db.query("SELECT status, COUNT(*) FROM songs GROUP BY status ORDER BY status") {
            it.text(0) to it.long(1)!!
        }
        return obj("songs" to JsonPrimitive(by.sumOf { it.second }),
                   "status" to JsonObject(by.associateTo(LinkedHashMap()) { (s, n) -> (s ?: "null") to JsonPrimitive(n) }))
    }

    /** A song's row as [song] and [known] read it: its whole row, and the columns they look at. */
    class SongRecord(val row: JsonObject, val id: Long, val key: String, val artist: String, val title: String,
                     val matchArtistKey: String?, val matchSongKey: String?)

    /** debug_export.song_row: the song a request names, by the id it said ([songId]), else by its song's identity key
     * [key] (the server's DebugExport.songRow gives it as JobCommands.songKeyOf reads it from the job's key). */
    fun songRow(db: Db, songId: Long?, key: String): SongRecord? {
        val row = songId?.let { rows(db, "songs", "id = ?", listOf(it), "id").first.firstOrNull() }
            ?: rows(db, "songs", "key = ?", listOf(key), "id").first.firstOrNull() ?: return null
        fun col(name: String) = (row[name] as? JsonPrimitive)?.takeIf { it.isString }?.content
        return SongRecord(row, (row.getValue("id") as JsonPrimitive).content.toLong(), col("key").orEmpty(),
                          col("artist").orEmpty(), col("title").orEmpty(), col("match_artist_key"),
                          col("match_song_key"))
    }

    /** debug_export.song: the song's row, its kv (songs._PER_SONG_KV), its versions and files, and [entries], its
     * overrides entries (OverridesStore.songEntries); null for no song. */
    fun song(db: Db, record: SongRecord?, entries: JsonObject): JsonElement {
        record ?: return JsonNull
        val kv = LinkedHashMap<String, String>()
        for (prefix in SongKv.PER_SONG) {
            val own = "$prefix${record.id}"
            db.query("SELECT key, value FROM kv WHERE key = ? OR substr(key, 1, ?) = ? ORDER BY key", own,
                     own.length + 1, "$own:") { it.text(0)!! to it.text(1)!! }.forEach { (k, v) -> kv[k] = v }
        }
        return obj("row" to record.row,
                   "kv" to JsonObject(kv.entries.sortedWith { a, b -> compareCodePoints(a.key, b.key) }
                                          .associateTo(LinkedHashMap()) { it.key to JsonPrimitive(it.value) }),
                   "versions" to JsonArray(rows(db, "versions", "song_id = ?", listOf(record.id), "id").first),
                   "files" to JsonArray(rows(db, "files", "song_id = ?", listOf(record.id), "id").first),
                   "overrides" to entries)
    }

    /** debug_export.keys_of: the artist's keys (its slug, its identity, the match's) and the song's, each once in that
     * order; `compact` the song's and those without their hyphens. */
    fun keysOf(record: SongRecord): Map<String, List<String>> {
        val slash = record.key.indexOf('/')
        val artistPart = if (slash >= 0) record.key.substring(0, slash) else record.key
        val songPart = if (slash >= 0) record.key.substring(slash + 1) else ""
        val artists = once(listOf(Normalize.slugKey(record.artist), artistPart, record.matchArtistKey))
        val songs = once(listOf(Normalize.slugKey(record.title), songPart, record.matchSongKey))
        return linkedMapOf("artists" to artists, "songs" to songs,
                           "compact" to once(songs + songs.map { it.replace("-", "") }))
    }

    /** debug_export.known: what the indexes hold under the song's keys ([KNOWN]), and its artist's page as learned
     * and as `[artist_url]` names it ([artistUrls], by key); null for no song. */
    fun known(db: Db, record: SongRecord?, artistUrls: Map<String, String>): JsonElement {
        record ?: return JsonNull
        val keys = keysOf(record)
        val tables = LinkedHashMap<String, JsonElement>()
        for (known in KNOWN) {
            val params = ArrayList<Any?>()
            var clause = known.where
            while ('{' in clause) {
                val start = clause.indexOf('{')
                val end = clause.indexOf('}', start)
                val mark = clause.substring(start + 1, end)
                val values = keys.getValue(mark)
                params.addAll(values)
                clause = clause.substring(0, start) + values.joinToString(", ") { "?" } + clause.substring(end + 1)
            }
            val (found, more) = if (keys.values.all { it.isNotEmpty() }) rows(db, known.table, clause, params, "rowid")
                else emptyList<JsonObject>() to false
            tables[known.name] = obj("table" to JsonPrimitive(known.table), "read_by" to JsonPrimitive(known.readBy),
                                     "rows" to JsonArray(found), "more" to JsonPrimitive(more))
        }
        val learned = LinkedHashMap<String, JsonElement>()
        for (artist in keys.getValue("artists")) db.kvGet(ARTIST_URL + artist)?.let { learned[artist] = JsonPrimitive(it) }
        val named = LinkedHashMap<String, JsonElement>()
        for (artist in keys.getValue("artists")) artistUrls[artist]?.let { named[artist] = JsonPrimitive(it) }
        return obj("keys" to JsonObject(keys.mapValuesTo(LinkedHashMap()) { (_, v) -> JsonArray(v.map(::JsonPrimitive)) }),
                   "tables" to JsonObject(tables),
                   "artist_url" to obj("learned" to JsonObject(learned), "overrides" to JsonObject(named)))
    }

    /** debug_export._rows: [table]'s rows (every column, in its order) where [where] holds, [KNOWN_ROWS] at most, and
     * whether there were more; each value as Python's sqlite3 gives it to json.dumps (a blob its hex). */
    fun rows(db: Db, table: String, where: String, params: List<Any?>, order: String): Pair<List<JsonObject>, Boolean> {
        val columns = db.query("PRAGMA table_info($table)") { it.text(1)!! }
        val picks = columns.joinToString(", ") { c ->
            "typeof(\"$c\"), CASE typeof(\"$c\") WHEN 'blob' THEN lower(hex(\"$c\")) ELSE \"$c\" END"
        }
        val found = db.query("SELECT $picks FROM $table WHERE $where ORDER BY $order LIMIT ${KNOWN_ROWS + 1}",
                             *params.toTypedArray()) { r ->
            JsonObject(columns.withIndex().associateTo(LinkedHashMap()) { (i, c) ->
                c to when (r.text(2 * i)) {
                    "integer" -> JsonPrimitive(r.long(2 * i + 1)!!)
                    "real" -> PyJson.float(r.double(2 * i + 1)!!)
                    "null" -> JsonNull
                    else -> JsonPrimitive(r.text(2 * i + 1)!!)
                }
            })
        }
        return found.take(KNOWN_ROWS) to (found.size > KNOWN_ROWS)
    }

    private fun once(values: List<String?>): List<String> {
        val seen = ArrayList<String>()
        for (v in values) if (!v.isNullOrEmpty() && v !in seen) seen += v
        return seen
    }

    /** Python's order of two texts: by code point. */
    private fun compareCodePoints(a: String, b: String): Int {
        var i = 0
        var j = 0
        while (i < a.length && j < b.length) {
            val x = a.codePointAt(i)
            val y = b.codePointAt(j)
            if (x != y) return x.compareTo(y)
            i += Character.charCount(x)
            j += Character.charCount(y)
        }
        return (a.length - i).compareTo(b.length - j)
    }

    private fun stamp(at: Instant?): JsonElement = at?.let { JsonPrimitive(Strptime.format(it)) } ?: JsonNull
    private fun text(value: String?): JsonElement = value?.let(::JsonPrimitive) ?: JsonNull
    private fun obj(vararg members: Pair<String, JsonElement>): JsonObject = JsonObject(linkedMapOf(*members))
}
