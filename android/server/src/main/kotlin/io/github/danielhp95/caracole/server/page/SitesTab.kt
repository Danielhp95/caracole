package io.github.danielhp95.caracole.server.page

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.health.Health
import io.github.danielhp95.caracole.core.health.ProviderState
import io.github.danielhp95.caracole.core.index.ListedIndexes
import io.github.danielhp95.caracole.core.index.Stamps
import io.github.danielhp95.caracole.core.json.Canonical
import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.lacuerda.LaCuerda
import io.github.danielhp95.caracole.core.lookup.Pace
import io.github.danielhp95.caracole.core.match.Matcher
import io.github.danielhp95.caracole.core.py.PyFormat
import io.github.danielhp95.caracole.core.py.PyRe
import io.github.danielhp95.caracole.core.py.PyRegex
import io.github.danielhp95.caracole.core.sites.IRealIndex
import io.github.danielhp95.caracole.core.ug.UgDirectory
import io.github.danielhp95.caracole.core.web.Dates
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import java.math.BigInteger
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.util.concurrent.ConcurrentHashMap

/**
 * The library page's Sites tab on the phone: sites.py's `sites_data`, the page's `data["sites"]`, made of the phone's
 * own records and drawn by the computer's sites.js. Each site's words that are no record's (its role, robots.txt in
 * words, its closed paths, its terms, how it is asked) are sites.py's, read from data/caracole/page/sites.json
 * (tests/test_conformance_sites_tab.py), never retyped.
 *
 * What it computes as sites.py does, held to it by vectors/web/sites_tab.jsonl (SitesReplay), with [Side.COMPUTER]:
 *
 * - each site's catalogue as this database holds it (`index_figures`): its songs, its smaller line and how far it has
 *   got, the counts of a table read from sitemaps kept in kv `sites:counts` while the stamp of its records holds;
 * - what the library keeps from it (`_kept`), counted from the page's [cards];
 * - its status (`status_of`): off, waiting out a block until when, errors since its last good answer, keeps blocking
 *   (`keeps_blocking_words`, health.STREAK blocks in a row), cataloguing while its catalogue is read in part, OK;
 * - its pace, robots.txt in words, its terms, its last request (`events`).
 *
 * What is the phone's own, with [Side.PHONE] (SitesTabTest):
 *
 * - no nightly run: `run` and each line's `night` none, and in their place `lookups`, the requests this phone sent
 *   each site today (since UTC midnight, every run's: Pace.requestsToday) and in the last hour (its lookups', of
 *   `lookup_per_hour`: Pace.lookupRequestsUsed), YouTube's its yt-dlp runs today; and the head's, every site's but
 *   YouTube's, as sites.py's run counts its requests;
 * - each catalogue's `fresh`: when the newest of its sitemap and listing records was read (ListedIndexes.newestBySite),
 *   whoever merged it (a sync, the site catalogues' download);
 * - a site turned off is off by the computer's setting, which the phone took at a sync, and one that keeps blocking is
 *   turned off there ([PhoneSitesWords]); the pace is the phone's, a lookup's (`lookup_delay`), YouTube's its runs';
 * - YouTube's route is the phone's own ([youtubeProblem]: Phone.youtubeProblem's reasons), never the computer's.
 *
 * Reads alone, through the caller's [Db]: nothing is written, nothing is asked of any site. The counts of the tables
 * read from sitemaps are kept in memory too, by their records' stamp, so a phone holding a million and a half rows
 * counts them once a merge, not on every page: kv `sites:counts` is the computer's writer's, and the phone builds its
 * page inside a read.
 */
class SitesTab(private val side: Side = Side.PHONE, private val zone: ZoneId = ZoneId.systemDefault()) {
    enum class Side { COMPUTER, PHONE }

    /** `_counted`'s answers by site and records' stamp. */
    private val counted = ConcurrentHashMap<Pair<String, String>, List<Long>>()

    /**
     * sites_data over [db] at [now], with [cfg]'s switches and paces; [cards] the page's songs (the phone's own, as
     * PhonePageData makes them); [youtubeProblem] why YouTube is no route here, or null.
     */
    fun data(db: Db, cfg: PhoneConfig, cards: List<JsonObject>, now: Instant, youtubeProblem: String?): JsonObject {
        val figures = indexFigures(db)
        val fresh = if (side == Side.PHONE) ListedIndexes.newestBySite(db) else emptyMap()
        val lacuerdaComplete by lazy { LaCuerda.indexState(db).complete }
        val lines = ArrayList<JsonObject>()
        var today = 0L
        var hour = 0L
        for (site in STATIC.sites) {
            val (indexed, progress) = figures.getValue(site.key)
            val partial = (if (site.key == "lacuerda") !lacuerdaComplete else progress != null && progress.done < progress.of) ||
                !whole(db, site.key)
            val status = statusOf(db, cfg, site.key, now, partial, youtubeProblem)
            val last = db.one("SELECT MAX(at) FROM events WHERE provider = ?", site.key) { it.text(0) }
            val line = linkedMapOf<String, JsonElement>(
                "key" to JsonPrimitive(site.key), "name" to JsonPrimitive(site.name), "role" to JsonPrimitive(site.role),
                "domain" to JsonPrimitive(site.domain),
                "indexed" to (indexed?.let {
                    obj("songs" to JsonPrimitive(it.songs), "unit" to JsonPrimitive(unit(it.songs, it.unit)),
                        "detail" to JsonPrimitive(it.detail))
                } ?: JsonNull),
                "asked" to text(site.asked),
                "progress" to (progress?.let {
                    obj("done" to JsonPrimitive(it.done), "of" to JsonPrimitive(it.of), "what" to JsonPrimitive(it.what))
                } ?: JsonNull),
                "kept" to kept(site.key, cards),
                "night" to JsonNull,  // the nightly run's: the phone has none
                "status" to obj("state" to JsonPrimitive(status.state), "label" to JsonPrimitive(status.label),
                                "detail" to text(status.detail)),
                "pace" to JsonPrimitive(pace(cfg, site.key)),
                "last" to text(shown(last, now)),
                "robots" to obj("text" to JsonPrimitive(robots(cfg, site)),
                                "paths" to JsonArray(site.paths.map { (p, w) -> JsonArray(listOf(JsonPrimitive(p), JsonPrimitive(w))) }),
                                "more" to JsonPrimitive(site.more)),
                "terms" to text(site.terms?.replace("{since}", Dates.day(STATIC.gametabsChosen, now, zone))),
            )
            if (side == Side.PHONE) {
                val sent = Pace.requestsToday(db, site.key, now).toLong()
                val lookups = if (site.key == YOUTUBE) null else Pace.lookupRequestsUsed(db, site.key, now).toLong()
                line["lookups"] = obj(
                    "today" to JsonPrimitive(sent), "hour" to (lookups?.let(::JsonPrimitive) ?: JsonNull),
                    "perHour" to (if (lookups == null) JsonNull else JsonPrimitive(cfg.provider(site.key).lookupPerHour)),
                    "unit" to JsonPrimitive(unit(sent, if (site.key == YOUTUBE) "yt-dlp runs" else "requests")))
                line["fresh"] = text(fresh[site.key]?.let { shown(it, now) })
                if (site.key != YOUTUBE) {
                    today += sent
                    hour += lookups ?: 0L
                }
            }
            lines.add(JsonObject(line))
        }
        val out = linkedMapOf<String, JsonElement>(
            "run" to JsonNull,  // the nightly run's: the phone has none
            "totals" to obj(
                "sites" to JsonPrimitive(STATIC.sites.size),
                "indexed" to JsonPrimitive(lines.sumOf { (it["indexed"] as? JsonObject)?.long("songs") ?: 0L }),
                // MuseScore's are links to open yourself: caracole keeps nothing of theirs
                "kept" to JsonPrimitive(lines.filter { it.string("key") != "musescore" }.sumOf {
                    it.getValue("kept").jsonObject.long("count")
                })),
            "songs" to JsonPrimitive(cards.size),
            "list" to JsonArray(lines),
        )
        if (side == Side.PHONE) out["lookups"] = obj("today" to JsonPrimitive(today), "hour" to JsonPrimitive(hour))
        return JsonObject(out)
    }

    // --- what each index holds ----------------------------------------------------------------------------------

    class Indexed(val songs: Long, val unit: String, val detail: String)
    class Progress(val done: Long, val of: Long, val what: String)

    /** index_figures: what each site's index holds and how far it has got, in the sites' order; (null, null) for a
     * site with no index. */
    fun indexFigures(db: Db): Map<String, Pair<Indexed?, Progress?>> {
        val kept = kvJson(db, STATIC.countsKey) as? JsonObject ?: JsonObject(emptyMap())
        val figures = LinkedHashMap<String, Pair<Indexed?, Progress?>>()
        for (site in STATIC.sites) figures[site.key] = null to null

        var (songs, tabs) = counts(db, "ug", kept)
        var progress = ugCoverage(db)
        val directory = directoryState(db)
        val inListings = if (directory.artists != 0L) " · ${grouped(directory.artists)} artists in its listings" else ""
        if (progress == null && directory.artists != 0L && !directory.complete) {
            progress = Progress(directory.lettersRead, UG_LETTERS.toLong(), "listings read whole")
        } else if (progress == null && directory.complete && directory.read < directory.bare) {
            progress = Progress(directory.read, directory.bare, "bare artists' pages read")
        }
        figures["ug"] = Indexed(songs, "songs", "${grouped(tabs)} tabs, from its sitemap$inListings") to progress

        val lacuerda = LaCuerda.indexState(db)
        val listed = one(db, "SELECT SUM(songs) FROM lacuerda_index WHERE title = ''")
        figures["lacuerda"] = Indexed(lacuerda.songs.toLong(), "songs",
                                      "of ${grouped(listed)} its listings count · ${grouped(lacuerda.artists.toLong())} artists") to
            Progress(LaCuerda.letters(db).size.toLong(), LaCuerda.LETTERS.size.toLong(), "letters read")

        counts(db, "gtptabs", kept).let { (s, t) -> songs = s; tabs = t }
        figures["gtptabs"] = Indexed(songs, "songs", "${grouped(tabs)} tabs, from its sitemaps") to null

        counts(db, "musescore", kept).let { (s, t) -> songs = s; tabs = t }
        figures["musescore"] = Indexed(songs, "songs", "titles of ${grouped(tabs)} scores, from its sitemaps") to null

        counts(db, "harptabs", kept).let { (s, t) -> songs = s; tabs = t }
        val (artists, artistsRead) = db.one(
            "SELECT COUNT(*), COUNT(a.path) FROM harptabs_index i LEFT JOIN harptabs_artists a ON a.path = i.path " +
                "WHERE i.kind = ?", "artist") { it.long(0)!! to it.long(1)!! }!!
        figures["harptabs"] = Indexed(songs, "songs", "${grouped(tabs)} tabs, from its sitemap") to
            (if (artists != 0L) Progress(artistsRead, artists, "artist pages read") else null)

        val (tracks, gameTabs, games) = counts(db, "gametabs", kept)
        val (pages, pagesRead) = db.one(
            "SELECT COUNT(*), COUNT(g.path) FROM gametabs_index i LEFT JOIN gametabs_games g ON g.path = i.path " +
                "WHERE i.kind = ?", "game") { it.long(0)!! to it.long(1)!! }!!
        figures["gametabs"] = Indexed(tracks, "tracks", "${grouped(gameTabs)} tabs of ${grouped(games)} games") to
            (if (pages != 0L) Progress(pagesRead, pages, "game pages read") else null)

        val charted = one(db, "SELECT COUNT(DISTINCT title_key) FROM ireal_charts")
        val ireal = IRealIndex.indexState(db)
        figures["ireal"] = Indexed(charted, "songs", "${grouped(ireal.charts)} charts of ${grouped(ireal.read)} threads read · " +
                                                     "${grouped(ireal.threads)} threads in its sitemaps") to
            (if (ireal.read != 0L) Progress(ireal.playlistsRead, ireal.playlists, "playlists read") else null)
        return figures
    }

    /** ug/index.py's index_coverage as index_figures reads it: while a build or refresh has sitemaps left, how many
     * of those listed it has read. */
    private fun ugCoverage(db: Db): Progress? {
        val entries = kvJson(db, UG_SITEMAPS) as? JsonObject ?: JsonObject(emptyMap())
        val listed = (kvJson(db, UG_LISTED) as? JsonArray ?: return null).map { pyStr(it) }
        val left = listed.count { it !in entries }
        return if (listed.isNotEmpty() && left > 0) Progress((listed.size - left).toLong(), listed.size.toLong(), "sitemaps read") else null
    }

    private class Directory(val artists: Long, val bare: Long, val read: Long, val lettersRead: Long) {
        val complete: Boolean get() = lettersRead == UG_LETTERS.toLong()
    }

    /** ug/directory.py's index_state, what index_figures reads of it. */
    private fun directoryState(db: Db): Directory {
        val held = kvJson(db, UgDirectory.LETTERS_KEY) as? JsonObject ?: JsonObject(emptyMap())
        // Each of ug/bands.LETTERS' 27 whose round is done (directory.letters: `done` a text, not empty).
        val read = UG_LETTER_NAMES.count { letter ->
            val v = (held[letter] as? JsonObject)?.get("done")
            v is JsonPrimitive && v.isString && v.content.isNotEmpty()
        }
        return db.one("SELECT COUNT(*), COALESCE(SUM(slug = ''), 0), COALESCE(SUM(slug = '' AND read_at != ''), 0) " +
                      "FROM ug_directory") { Directory(it.long(0)!!, it.long(1)!!, it.long(2)!!, read.toLong()) }!!
    }

    // --- counts kept ---------------------------------------------------------------------------------------------

    /** `_counts`: a site's counts as kv `sites:counts` keeps them for its records as they are now, else counted. */
    private fun counts(db: Db, key: String, kept: JsonObject): List<Long> {
        val stamp = stamp(db, key)
        return stored(key, kept[key], stamp) ?: counted.getOrPut(key to stamp) { count(db, key) }
    }

    /** `_counted`: a site's songs, its rows, and gametabs.net's games. */
    private fun count(db: Db, key: String): List<Long> = when (key) {
        "ug" -> listOf(one(db, "SELECT COUNT(*) FROM (SELECT DISTINCT artist_key, song_key FROM ug_index)"),
                       one(db, "SELECT COUNT(*) FROM ug_index"))
        "gtptabs" -> listOf(one(db, "SELECT COUNT(*) FROM (SELECT DISTINCT artist_key, title_key FROM gtptabs_index)"),
                            one(db, "SELECT COUNT(*) FROM gtptabs_index"))
        "musescore" -> listOf(one(db, "SELECT COUNT(DISTINCT title_key) FROM musescore_index"),
                              one(db, "SELECT COUNT(*) FROM musescore_index"))
        "harptabs" -> db.one("SELECT COUNT(DISTINCT key), COUNT(*) FROM harptabs_index WHERE kind = ?", "tab") {
            listOf(it.long(0)!!, it.long(1)!!)
        }!!
        else -> db.one("SELECT COUNT(*), COALESCE(SUM(n), 0) FROM (SELECT COUNT(*) AS n FROM gametabs_index " +
                       "WHERE kind = ? GROUP BY game, key)", "tab") { listOf(it.long(0)!!, it.long(1)!!) }!! +
            one(db, "SELECT COUNT(*) FROM gametabs_index WHERE kind = 'game'")
    }

    /** `_stamp`: the SHA-256 of `json.dumps([COUNTS_VERSION, [[key, value], …]])` of the site's records, by key. */
    private fun stamp(db: Db, key: String): String {
        val records = STATIC.records.getValue(key)
        val rows = db.query("SELECT key, value FROM kv WHERE key IN (${records.joinToString(",") { "?" }}) ORDER BY key",
                            *records.toTypedArray()) { JsonArray(listOf(JsonPrimitive(it.text(0)!!), JsonPrimitive(it.text(1)))) }
        val text = PyJson.dumps(JsonArray(listOf(JsonPrimitive(STATIC.countsVersion), JsonArray(rows))), indent = null,
                                ensureAscii = true)
        return Canonical.sha256Hex(text.toByteArray(Charsets.UTF_8))
    }

    /** `_stored`: the counts kept for [stamp], of the shape `_counted` gives; null for any other entry. */
    private fun stored(key: String, entry: JsonElement?, stamp: String): List<Long>? {
        val e = entry as? JsonObject ?: return null
        val s = e["stamp"]
        if (s !is JsonPrimitive || !s.isString || s.content != stamp) return null
        val counts = e["counts"] as? JsonArray ?: return null
        if (counts.size != (if (key == "gametabs") 3 else 2)) return null
        return counts.map { n -> (n as? JsonPrimitive)?.takeIf { !it.isString && INT.matches(it.content) }?.content?.toLongOrNull() ?: return null }
    }

    /** `_whole`: whether a site's sitemaps were all read once (UG's index built whole, a site_index site's
     * `complete_at`); a site read otherwise is. */
    private fun whole(db: Db, key: String): Boolean = when (key) {
        "ug" -> Matcher.indexState(db) == "complete"
        "gtptabs", "musescore", "harptabs", "gametabs", "ireal" -> time(db.kvGet("$key:index:complete_at")) != null
        else -> true
    }

    // --- a site's status -----------------------------------------------------------------------------------------

    class Status(val state: String, val label: String, val detail: String? = null)

    /** status_of: off, waiting out a block, errors since its last good answer, else OK or Cataloguing. */
    fun statusOf(db: Db, cfg: PhoneConfig, provider: String, now: Instant, partial: Boolean, youtubeProblem: String?): Status {
        if (!cfg.provider(provider).enabled) {
            return Status("off", "Off", if (side == Side.PHONE) PhoneSitesWords.off(provider) else "[providers.$provider] enabled = false")
        }
        if (provider == YOUTUBE && youtubeProblem != null) return Status("off", "Off", youtubeProblem)
        val s = Health.state(db, provider)
        val note = keepsBlockingWords(s)
        val until = s.cooldownUntil
        if (until != null && now < until) {
            val blocks = "turned back ${s.strikes} time${if (s.strikes != BigInteger.ONE) "s" else ""} in a row"
            val why = listOf("Until ${Dates.said(until, now, zone)}: $blocks", s.lastError, note).filter { !it.isNullOrEmpty() }
            return Status("cooling", "Waiting out", why.joinToString(" · "))
        }
        val errorAt = s.lastErrorAt
        if (errorAt != null && (s.lastOk == null || s.lastOk!! < errorAt)) {
            val why = listOf(s.lastError, note).filter { !it.isNullOrEmpty() }.joinToString(" · ")
            return Status("errors", "Errors", why.ifEmpty { null })
        }
        return if (partial) Status("indexing", "Cataloguing") else Status("ok", "OK")
    }

    /** keeps_blocking_words: what the tab says of a provider blocked health.STREAK times in a row or more. */
    fun keepsBlockingWords(state: ProviderState): String? {
        if (state.strikes < BigInteger.valueOf(STATIC.streak)) return null
        val said = "${STATIC.providerName(state.provider)} has blocked caracole ${state.strikes} times in a row"
        if (state.provider in PhoneConfig.SWITCHABLE) {
            return if (side == Side.PHONE) PhoneSitesWords.keepsBlocking(said, state.provider) else
                "$said: caracole asks it again after each wait; to stop asking it, set " +
                    "[providers.${state.provider}] enabled = false in caracole.toml"
        }
        return "$said: caracole asks it again after each wait"
    }

    // --- what the library keeps, the pace, robots.txt ------------------------------------------------------------

    /** `_kept`: what the library keeps from a site, counted from the page's cards. */
    private fun kept(key: String, cards: List<JsonObject>): JsonObject {
        STATIC.sheets[key]?.let { units ->
            val mine = cards.filter { (it["source"] as? JsonPrimitive)?.takeIf { p -> p.isString }?.content == key }
            val count = mine.size.toLong()
            var detail: String? = null
            if (key == "ug") {
                val beside = mine.sumOf { card ->
                    val list = ((card["versions"] as? JsonObject)?.get("list") as? JsonArray).orEmpty()
                    maxOf(list.size - 1, 0).toLong()
                }
                detail = if (beside != 0L) "+ ${grouped(beside)} other versions kept beside them" else null
            }
            return keptOf(count, unit(count, units), count, detail)
        }
        if (key in LYRICS_SITES) {
            val names = cards.map { card ->
                files(card).filter { sourceOf(it) == key }.mapTo(HashSet()) { nameOf(it) }
            }
            val mine = names.filter { n -> STATIC.lyrics.any { it in n } }
            val synced = mine.count { "lyrics.lrc" in it }.toLong()
            return keptOf(mine.size.toLong(), "lyrics", mine.size.toLong(),
                          if (mine.isNotEmpty()) "${grouped(synced)} of them timed" else null)
        }
        if (key == "musescore") {
            val links = cards.map { ((it["museScore"] as? JsonArray).orEmpty()).size.toLong() }
            val sum = links.sum()
            return keptOf(sum, unit(sum, "links"), links.count { it != 0L }.toLong(), null)
        }
        val (pattern, units) = STATIC.files.getValue(key)
        val each = cards.map { card ->
            files(card).count { sourceOf(it) == key && PyRe.fullmatch(pattern, nameOf(it) ?: "") != null }.toLong()
        }
        return keptOf(each.sum(), unit(each.sum(), units), each.count { it != 0L }.toLong(), null)
    }

    private fun keptOf(count: Long, unit: String, songs: Long, detail: String?) =
        obj("count" to JsonPrimitive(count), "unit" to JsonPrimitive(unit), "songs" to JsonPrimitive(songs),
            "detail" to text(detail))

    /** The delay the tab says a site is asked at: config's `delay` on the computer; on the phone a lookup's, and
     * YouTube's runs' its own. */
    private fun delay(cfg: PhoneConfig, key: String): Pair<Double, Double> =
        if (side == Side.PHONE && key != YOUTUBE) cfg.provider(key).lookupDelay else cfg.provider(key).delay

    private fun spread(cfg: PhoneConfig, key: String): String {
        val (low, high) = delay(cfg, key)
        return if (low == high) "${PyFormat.general(low)} s" else "${PyFormat.general(low)}–${PyFormat.general(high)} s"
    }

    private fun pace(cfg: PhoneConfig, key: String) = "${spread(cfg, key)} between ${if (key == YOUTUBE) "runs" else "requests"}"

    /** `_robots`: robots.txt in words, gametabs.net's and Megalobiz's with the pace kept there, and whether it is
     * quicker than they ask, by your choice. */
    private fun robots(cfg: PhoneConfig, site: Site): String {
        val asked = site.paceAsked ?: return site.robots
        val waits = "we wait ${spread(cfg, site.key)}"
        return site.robots.replace("{pace}", waits + if (delay(cfg, site.key).first < asked) ", by your choice" else "")
    }

    /** `_shown`: a stored time as the tab says it, or null. */
    private fun shown(value: String?, now: Instant): String? = time(value)?.let { Dates.said(it, now, zone) }

    private fun unit(n: Long, units: String): String = if (n == 1L) STATIC.one[units] ?: units else units

    // --- the static data ------------------------------------------------------------------------------------------

    class Site(val key: String, val name: String, val providerName: String, val role: String, val domain: String,
               val robots: String, val paths: List<Pair<String, String>>, val more: Long, val terms: String?,
               val asked: String?, val paceAsked: Double?)

    /** data/caracole/page/sites.json, read. */
    class Static(json: JsonObject) {
        val sites: List<Site> = json.getValue("sites").jsonArray.map { e ->
            val s = e.jsonObject
            Site(s.string("key")!!, s.string("name")!!, s.string("provider_name")!!, s.string("role")!!,
                 s.string("domain")!!, s.string("robots")!!,
                 s.getValue("paths").jsonArray.map { p -> p.jsonArray[0].jsonPrimitive.content to p.jsonArray[1].jsonPrimitive.content },
                 s.long("more"), s.string("terms"), s.string("asked"),
                 (s["pace_asked"] as? JsonPrimitive)?.takeIf { it !is JsonNull && !it.isString }?.content?.toDouble())
        }
        val gametabsChosen: LocalDate = LocalDate.parse(json.string("gametabs_chosen"))
        private val countsJson = json.getValue("counts").jsonObject
        val countsKey: String = countsJson.string("key")!!
        val countsVersion: Long = countsJson.long("version")
        val records: Map<String, List<String>> = countsJson.getValue("records").jsonObject.mapValues { (_, v) ->
            v.jsonArray.map { it.jsonPrimitive.content }
        }
        val one: Map<String, String> = json.getValue("one").jsonObject.mapValues { it.value.jsonPrimitive.content }
        val files: Map<String, Pair<Regex, String>> = json.getValue("files").jsonObject.mapValues { (_, v) ->
            PyRegex.compile(v.jsonArray[0].jsonPrimitive.content) to v.jsonArray[1].jsonPrimitive.content
        }
        val sheets: Map<String, String> = json.getValue("sheets").jsonObject.mapValues { it.value.jsonPrimitive.content }
        val lyrics: List<String> = json.getValue("lyrics").jsonArray.map { it.jsonPrimitive.content }
        val streak: Long = json.long("streak")

        fun providerName(provider: String): String = sites.firstOrNull { it.key == provider }?.providerName ?: provider
    }

    companion object {
        /** sites.py's words and tables, on the classpath (:core's runtime data). */
        const val STATIC_PATH = "caracole/page/sites.json"

        val STATIC: Static by lazy {
            val stream = SitesTab::class.java.classLoader?.getResourceAsStream(STATIC_PATH)
                ?: throw IllegalStateException("$STATIC_PATH isn't on the classpath")
            Static(Json.parseToJsonElement(stream.use { it.readBytes().toString(Charsets.UTF_8) }).jsonObject)
        }

        private const val YOUTUBE = "youtube"
        private const val UG_SITEMAPS = "ug:sitemaps"
        private const val UG_LISTED = "ug:index:listed"
        private val LYRICS_SITES = setOf("lrclib", "megalobiz", "azlyrics")

        /** ug/bands.LETTERS: "0-9", then a to z. */
        private val UG_LETTER_NAMES: Set<String> = setOf("0-9") + ('a'..'z').map { it.toString() }
        private val UG_LETTERS = UG_LETTER_NAMES.size

        private val INT = Regex("-?[0-9]{1,18}")

        private fun obj(vararg pairs: Pair<String, JsonElement>) = JsonObject(linkedMapOf(*pairs))
        private fun text(s: String?): JsonElement = s?.let(::JsonPrimitive) ?: JsonNull
        private fun one(db: Db, sql: String): Long = db.one(sql) { it.long(0) } ?: 0L

        /** kv_get_json of [key]; null for none, or for a text that isn't JSON (the page shows what it can). */
        private fun kvJson(db: Db, key: String): JsonElement? = db.kvGet(key)?.let {
            try {
                PyJson.loads(it)
            } catch (_: Exception) {
                null
            }
        }

        /** stamps.parse: a stored time, null when it is missing, unreadable or out of range. */
        private fun time(value: String?): Instant? = try {
            Stamps.parse(value)?.let(Stamps::instant)
        } catch (_: ArithmeticException) {
            null
        }

        /** Python's `str()` of a JSON value json.loads gave: a string as it is, any other its JSON. */
        private fun pyStr(e: JsonElement): String = if (e is JsonPrimitive && e.isString) e.content else PyJson.dumps(e)

        /** `f"{n:,}"`: a whole number with a comma between each three digits. */
        fun grouped(n: Long): String {
            val digits = if (n < 0) (-n).toString() else n.toString()
            val out = StringBuilder()
            for ((i, c) in digits.withIndex()) {
                if (i > 0 && (digits.length - i) % 3 == 0) out.append(',')
                out.append(c)
            }
            return (if (n < 0) "-" else "") + out
        }

        private fun files(card: JsonObject): List<JsonObject> = (card["files"] as? JsonArray).orEmpty().filterIsInstance<JsonObject>()
        private fun nameOf(f: JsonObject): String? = (f["name"] as? JsonPrimitive)?.takeIf { it.isString }?.content
        private fun sourceOf(f: JsonObject): String? = (f["source"] as? JsonPrimitive)?.takeIf { it.isString }?.content
        private fun JsonObject.string(name: String): String? = (this[name] as? JsonPrimitive)?.takeIf { it.isString }?.content
        private fun JsonObject.long(name: String): Long = (this[name] as JsonPrimitive).content.toLong()
    }
}

/**
 * The Sites tab's sentences of the phone's own, where sites.py's aren't true on a phone (the phone's-own-words lane can
 * take them into its vocabulary): each beside the computer's it stands in for.
 */
object PhoneSitesWords {
    /** status_of's `[providers.X] enabled = false`: the setting is the computer's, which the phone took at a sync. */
    fun off(provider: String): String =
        "[providers.$provider] enabled = false in the computer's caracole.toml, which the phone took at its last sync"

    /** keeps_blocking_words' "…; to stop asking it, set [providers.X] enabled = false in caracole.toml": the phone has
     * no caracole.toml, and takes the computer's switches at a sync. */
    fun keepsBlocking(said: String, provider: String): String =
        "$said: the phone asks it again after each wait; to stop asking it, set [providers.$provider] enabled = false " +
            "in your computer's caracole.toml, which the phone takes at a sync"
}
