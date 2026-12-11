package io.github.danielhp95.caracole.core.sites.internal.ireal

import io.github.danielhp95.caracole.core.config.RankPolicy
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.http.Client
import io.github.danielhp95.caracole.core.http.HttpRules
import io.github.danielhp95.caracole.core.http.IRealParseError
import io.github.danielhp95.caracole.core.http.RobotsClosed
import io.github.danielhp95.caracole.core.index.Stamps
import io.github.danielhp95.caracole.core.ireal.IReal
import io.github.danielhp95.caracole.core.ireal.IRealNames
import io.github.danielhp95.caracole.core.ireal.IRealThreadPage
import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.lacuerda.internal.fetch.ToTry
import io.github.danielhp95.caracole.core.library.IRealPick
import io.github.danielhp95.caracole.core.library.Kept
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.library.Overrides
import io.github.danielhp95.caracole.core.library.Passes
import io.github.danielhp95.caracole.core.library.SharedFolder
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.library.VersionRow
import io.github.danielhp95.caracole.core.library.Versions
import io.github.danielhp95.caracole.core.lyrics.lyricsFromJson
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.sites.IRealChart
import io.github.danielhp95.caracole.core.sites.IRealFetch
import io.github.danielhp95.caracole.core.sites.IRealIndex
import io.github.danielhp95.caracole.core.sites.IRealStats
import io.github.danielhp95.caracole.core.ug.Coverage
import io.github.danielhp95.caracole.core.ug.Rank
import io.github.danielhp95.caracole.core.ug.UgPage
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.time.Instant

/** ireal_fetch.py for a lookup's song, its helpers' names kept (IRealFetch's docstring says what it does). */
internal object Lookups {
    private const val PROVIDER = IReal.PROVIDER
    private const val KEPT = "kept"
    private const val MISSING = "missing"
    private const val HUMAN_SHEET = "sheet.txt"
    private const val AUTO_SHEET = "sheet (auto).txt"
    private val SHEET_DOCS = listOf("sheet.json", HUMAN_SHEET)  // what keeping a sheet writes, in that order
    private val ACCEPT = setOf(200, 404)

    fun irealSheets(db: Db, client: Client, lib: LibraryStore, rank: RankPolicy, now: Instant, overrides: Overrides,
                    only: Set<Long>): IRealStats {
        val stats = IRealStats()
        IRealIndex.ensureCurrentKeys(db)
        val wanting = songsOf(db, only).filter { toTry(db, lib, now, overrides, it) }
        if (wanting.isEmpty()) return stats
        val run = Pass(db, client, lib, rank, now)
        // as_now: each song read again just before its turn, passed over once gone or no longer due; then its pick or
        // a candidate (no handoff on the phone: overrides.toml as the lookup read it).
        val songs = wanting.asSequence()
            .mapNotNull { Songs.byId(db, it.id)?.takeIf { s -> s.key == it.key && toTry(db, lib, now, overrides, s) } }
            .filter { pick(overrides, it) != null || candidates(db, it).isNotEmpty() }
        for ((_, outcome) in Passes.eachSong(songs, stats, "iReal Pro's forum") { song ->
            lookUp(run, song, pick(overrides, song))
        }) {
            when (outcome) {
                is SharedFolder -> stats.shared += outcome
                KEPT -> stats.kept++
                MISSING -> stats.missing++
            }
        }
        return stats
    }

    /** list_songs' order (`added_at DESC, id DESC`, SQLite's text order a code point's) of the songs [only] names:
     * Python filters `only` after, and the predicate only reads, so no other song is read. */
    private fun songsOf(db: Db, only: Set<Long>): List<SongRow> = only.mapNotNull { Songs.byId(db, it) }.sortedWith { a, b ->
        Py.CODE_POINT_ORDER.compare(b.addedAt, a.addedAt).takeIf { it != 0 } ?: b.id.compareTo(a.id)
    }

    // --- which songs -------------------------------------------------------------------------------------------

    fun wantsAChart(db: Db, lib: LibraryStore, now: Instant, overrides: Overrides, song: SongRow): Boolean {
        IRealIndex.ensureCurrentKeys(db)
        return toTry(db, lib, now, overrides, song) && (pick(overrides, song) != null || candidates(db, song).isNotEmpty())
    }

    private fun pick(overrides: Overrides, song: SongRow): IRealPick? = overrides.ireal[song.key]

    /** `_lost`: whether a file of the song's kept chart is no longer in the library as kept. */
    private fun lost(db: Db, lib: LibraryStore, song: SongRow): Boolean = Kept.keptFiles(db, song.id).any { f ->
        f.name in SHEET_DOCS && Versions.get(db, f.versionId)?.provider == PROVIDER &&
            !Kept.holds(db, lib, song, f.name, f.sha256)
    }

    /** `_held_by_another_choice`: the kept sheet is a UG tab you pinned, or a LaCuerda sheet you picked. */
    private fun heldByAnotherChoice(overrides: Overrides, song: SongRow, kept: VersionRow): Boolean {
        if (kept.provider == "ug" && ToTry.isDigits(kept.tabId)) return ToTry.pinned(overrides, song, kept)
        val pick = overrides.lacuerda[song.key]
        return kept.provider == "lacuerda" && pick != null && pick.holds(kept.tabId)
    }

    /** `_to_try`: whether the forum is worth asking about the song now; never a request. */
    private fun toTry(db: Db, lib: LibraryStore, now: Instant, overrides: Overrides, song: SongRow): Boolean {
        if (song.status == "ignored" || song.key in overrides.ignore) return false
        val kept = ToTry.keptSheet(db, song.id)
        val lost = kept != null && kept.provider == PROVIDER && lost(db, lib, song)
        val checkedAt = db.kvGet("${IRealFetch.CHECKED_PREFIX}${song.id}")
        val checked = !before(checkedAt, Stamps.micros(now.minus(IRealFetch.RECHECK_AFTER)))
        val pick = pick(overrides, song)
        if (pick != null) {
            if (kept != null && !lost &&
                ((kept.provider == PROVIDER && pick.holds(kept.tabId)) || heldByAnotherChoice(overrides, song, kept))) {
                return false
            }
            return lost || !checked || db.kvGet("${IRealFetch.CHECKED_PREFIX}${song.id}${IRealFetch.PICKED}") != pick.url
        }
        if (kept != null && !lost) return false
        return lost || !checked
    }

    /** stamps.before: whether a stored time is older than [cutoff]; a missing or unreadable one is. */
    private fun before(value: String?, cutoff: Long): Boolean {
        val at = Stamps.parse(value)
        return at == null || at < cutoff
    }

    // --- the candidates ----------------------------------------------------------------------------------------

    /** A chart's place among a song's (`_order`): the lower, the better. */
    private data class Order(val notComposer: Boolean, val notCurated: Boolean, val slugNotComposer: Boolean,
                             val thread: Long, val negPost: Long, val place: Int)

    private val ORDER: Comparator<Order> = compareBy<Order>({ it.notComposer }, { it.notCurated }, { it.slugNotComposer },
                                                            { it.thread }, { it.negPost }, { it.place })

    private fun order(song: SongRow, page: String, thread: Long, post: Long, place: Int, composer: String,
                      rest: List<String>): Order =
        Order(!IRealNames.composerFits(song, composer), page != IReal.JAZZ_1460,
              rest.toSet().intersect(IReal.composerWords(composer)).isEmpty(), thread, -post, place)

    /** `_matching`: one of its artists is the chart's composer or the name its thread's slug gives after the title,
     * or the chart is the Jazz 1460 Standards'. */
    private fun matching(song: SongRow, page: String, composer: String, rest: List<String>): Boolean =
        page == IReal.JAZZ_1460 || IRealNames.composerFits(song, composer) ||
            IRealNames.namesAnArtist(song, rest, rest.takeLast(1))

    /** `_slug_rest`: the words of a thread's slug after the title's, when its slug begins with it; none else. */
    private fun slugRest(db: Db, page: String, key: String): List<String> {
        val slug = db.one("SELECT key FROM ireal_index WHERE path = ?", page) { it.text(0) } ?: ""
        return if (IReal.beginsWith(slug, key)) words(Py.slice(slug, Py.len(key), null)) else emptyList()
    }

    /** `split("-")`'s parts that aren't empty. */
    private fun words(rest: String): List<String> = rest.split("-").filter { it.isNotEmpty() }

    fun candidates(db: Db, song: SongRow): List<String> {
        val key = IReal.titleKey(song.title)
        if (key.isEmpty()) return emptyList()
        val known = LinkedHashMap<String, Order>()
        db.query("SELECT c.page, t.thread, c.post, c.place, c.composer FROM ireal_charts c " +
                     "JOIN ireal_threads t ON t.path = c.page WHERE c.title_key = ?", key) {
            Known(it.text(0)!!, it.long(1)!!, it.long(2)!!, it.long(3)!!.toInt(), it.text(4)!!)
        }.forEach { c ->
            val rest = slugRest(db, c.page, key)
            if (!matching(song, c.page, c.composer, rest)) return@forEach
            val o = order(song, c.page, c.thread, c.post, c.place, c.composer, rest)
            val was = known[c.page]
            known[c.page] = if (was == null || ORDER.compare(o, was) < 0) o else was
        }
        val pages = known.entries.sortedWith { a, b -> ORDER.compare(a.value, b.value) }.map { it.key }
        data class Unread(val unnamed: Boolean, val thread: Long, val path: String)
        val unread = ArrayList<Unread>()
        db.query("SELECT i.path, i.thread, i.key FROM ireal_index i LEFT JOIN ireal_threads t ON t.path = i.path " +
                     "WHERE t.path IS NULL AND (i.key = ? OR (i.key >= ? AND i.key < ?))", key, "$key-", "$key.") {
            Triple(it.text(0)!!, it.long(1)!!, it.text(2)!!)
        }.forEach { (path, thread, slug) ->
            if (path in known || !IReal.beginsWith(slug, key)) return@forEach
            val rest = words(Py.slice(slug, Py.len(key), null))
            val named = IRealNames.namesAnArtist(song, rest, rest.takeLast(1))
            if (named || rest.isEmpty()) unread += Unread(!named, thread, path)
        }
        val sorted = unread.sortedWith(compareBy<Unread>({ it.unnamed }, { it.thread })
                                           .thenComparing({ it.path }, Py.CODE_POINT_ORDER)).map { it.path }
        return (pages + sorted).take(IRealFetch.CANDIDATES)
    }

    private class Known(val page: String, val thread: Long, val post: Long, val place: Int, val composer: String)

    // --- one song ----------------------------------------------------------------------------------------------

    private class Pass(val db: Db, val client: Client, val lib: LibraryStore, val rank: RankPolicy, val now: Instant) {
        val fetched = HashSet<String>()  // pages fetched from the site in this pass
        val stamp: String = Stamps.of(now)
    }

    /** `best`: the best of a song's charts. */
    private fun best(db: Db, song: SongRow, charts: List<IRealChart>): IRealChart {
        val key = IReal.titleKey(song.title)
        return charts.minWith { a, b ->
            ORDER.compare(order(song, a.page, a.thread, a.post, a.place, a.tune.composer, slugRest(db, a.page, key)),
                          order(song, b.page, b.thread, b.post, b.place, b.tune.composer, slugRest(db, b.page, key)))
        }
    }

    /** `_page`: a thread page, from the cache when it holds one (whenever it is from), else asked for, into the index;
     * null when the site no longer has it (404), or sends it where robots.txt closes. */
    private fun page(run: Pass, path: String): IRealThreadPage? = try {
        IRealIndex.readThread(run.db, run.client, path, run.now, fetched = run.fetched, maxAge = null)
    } catch (_: RobotsClosed) {
        null
    }

    /** `_post_page`: the page holding the post picked, one the first page doesn't: its address asked (each hop a
     * request) and read, out of the index; null when gone (404) or closed by robots.txt; a page without the post an
     * IRealParseError. */
    private fun postPage(run: Pass, pick: IRealPick): IRealThreadPage? {
        val url = "${IReal.pageUrl(pick.path)}post-${pick.post}"
        return try {
            HttpRules.readOnceMore(run.client, run.client.get(url, accept = ACCEPT), url, { it is IRealParseError },
                                   fetched = run.fetched, accept = ACCEPT) { resp ->
                if (resp.status == 404) null
                else IReal.parseThreadPage(resp.content, resp.url).also { page ->
                    if (page.posts.none { it.post == pick.post }) {
                        throw IRealParseError("the page the address of post ${pick.post} led to holds no such post",
                                              url = resp.url)
                    }
                }
            }
        } catch (_: RobotsClosed) {
            null
        }
    }

    /** `_charts_of`: the charts of a page that are the song's, those that read, and the parse errors of those that
     * won't. */
    private fun chartsOf(db: Db, song: SongRow, page: IRealThreadPage, key: String, pick: IRealPick?,
                         later: Boolean): Pair<List<IRealChart>, List<IRealParseError>> {
        val every = page.charts().filter { pick == null || pick.post == null || it.post.post == pick.post }
            .map { IRealChart(page.path, page.thread, it.post.post, it.place, it.tune, later) }
        val titled = every.filter { IReal.titleKey(it.tune.title) == key }
        val ours = if (pick != null) {
            titled.ifEmpty { if (every.size == 1) every else emptyList() }
        } else {
            val rest = slugRest(db, page.path, key)
            titled.filter { matching(song, it.page, it.tune.composer, rest) }
        }
        val readable = ArrayList<IRealChart>()
        val unreadable = ArrayList<IRealParseError>()
        for (c in ours) {
            try {
                c.tune.chart()
            } catch (e: IRealParseError) {
                unreadable += IRealParseError(e.msg ?: e.message.orEmpty(), url = c.url)
                continue
            }
            readable += c
        }
        return readable to unreadable
    }

    /** `_look_up`: the song's candidates read and its best chart kept: KEPT; MISSING when none holds one; with a
     * pick, that thread alone (and its post's page, when a later one holds it). An IRealParseError when every chart
     * that would be the song's won't read; a SharedFolder kept nothing. */
    private fun lookUp(run: Pass, song: SongRow, pick: IRealPick?): Any {
        val key = IReal.titleKey(song.title)
        val found = ArrayList<IRealChart>()
        val unreadable = ArrayList<IRealParseError>()
        for (path in if (pick != null) listOf(pick.path) else candidates(run.db, song)) {
            if (pick == null && found.any { IRealNames.composerFits(song, it.tune.composer) }) break
            val page = page(run, path)
            val pages = ArrayList<IRealThreadPage>()
            if (page != null) pages += page
            if (pick?.post != null && page != null && page.posts.none { it.post == pick.post }) {
                postPage(run, pick)?.let { pages += it }  // the post is on a later page of the thread
            }
            for (each in pages) {
                val (readable, bad) = chartsOf(run.db, song, each, key, pick, later = each !== page)
                found += readable
                unreadable += bad
            }
        }
        if (found.isEmpty() && unreadable.isNotEmpty()) throw unreadable[0]
        run.db.kvSet("${IRealFetch.CHECKED_PREFIX}${song.id}", run.stamp)
        if (pick != null) run.db.kvSet("${IRealFetch.CHECKED_PREFIX}${song.id}${IRealFetch.PICKED}", pick.url)
        if (found.isEmpty()) return MISSING
        try {
            keep(run, song, found)
        } catch (e: SharedFolder) {  // nothing written over the other song's sheet: this one waits
            return e
        }
        return KEPT
    }

    /** `_keep`: every chart a version, the best kept as the song's sheet, its coverage scored. */
    private fun keep(run: Pass, song: SongRow, charts: List<IRealChart>) {
        val chosen = best(run.db, song, charts)
        val lyrics = lyricsFromJson(song.lyricsJson)
        val lines = if (lyrics != null) Coverage.lyricLines(lyrics.plain) else emptyList()
        val ids = HashMap<String, Long>()
        for (c in charts) {
            val raw = JsonObject(c.tune.raw() + linkedMapOf("thread" to JsonPrimitive(c.page),
                                                           "post" to JsonPrimitive(c.post),
                                                           "place" to JsonPrimitive(c.place)))
            ids[c.tabId] = Versions.upsert(run.db, provider = PROVIDER, tabId = c.tabId, songId = song.id,
                                           slot = "sheet", kind = IRealFetch.KIND, rating = 0.0, votes = 0,
                                           version = 1, label = null, url = c.url, raw = raw, now = run.stamp)
        }
        val vid = ids.getValue(chosen.tabId)
        val markup = chosen.tune.chart()
        val value = Coverage.coverage(markup, lines, lineMatch = run.rank.lineMatch)
        Versions.setCoverage(run.db, vid, value)
        val t = chosen.tune
        val doc = JsonObject(linkedMapOf(
            "provider" to JsonPrimitive(PROVIDER), "url" to JsonPrimitive(chosen.url), "content" to JsonPrimitive(markup),
            "tune" to JsonObject(linkedMapOf(
                "title" to JsonPrimitive(t.title), "composer" to JsonPrimitive(t.composer),
                "style" to JsonPrimitive(t.style), "key" to JsonPrimitive(t.key), "scheme" to JsonPrimitive(t.scheme),
                "music" to JsonPrimitive(t.music), "tempo" to JsonPrimitive(t.tempo),
                "playlist" to JsonPrimitive(t.playlist),
            )),
        ))
        val texts = linkedMapOf(SHEET_DOCS[0] to PyJson.dumps(doc, indent = 2, ensureAscii = false) + "\n",
                                SHEET_DOCS[1] to UgPage.stripMarkup(markup))
        for ((name, text) in texts) {
            val data = text.toByteArray(Charsets.UTF_8)
            if (!Kept.keptAlready(run.db, run.lib, song, vid, name, data)) {
                Kept.keepFile(run.db, run.lib, song, vid, name, data, rank = 1, now = run.stamp)
            }
        }
        val asked = Versions.askedFor(Versions.autoVersionOf(run.db, song.id))  // one the owner asked for stays
        if (Rank.complete(value, run.rank.coverageThreshold) && !asked) Kept.dropFile(run.db, run.lib, song, AUTO_SHEET)
        Versions.setPicks(run.db, song.id, Versions.SHEET_KINDS, listOf(vid))
        Versions.refreshStatus(run.db, song.id, ignored = false, now = run.stamp)
    }
}
