package io.github.danielhp95.caracole.core.sites

import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.ireal.IReal
import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.py.PyRe
import io.github.danielhp95.caracole.core.py.PyRegex
import io.github.danielhp95.caracole.core.py.PyUnicode
import io.github.danielhp95.caracole.core.search.Queries
import io.github.danielhp95.caracole.core.search.SearchLimits.MIN_SCORE
import io.github.danielhp95.caracole.core.search.SearchLimits.SITE_ROWS
import io.github.danielhp95.caracole.core.search.SearchLimits.SITE_ROWS_READ
import io.github.danielhp95.caracole.core.search.SiteHit
import io.github.danielhp95.caracole.core.search.ThreadHit

/**
 * search.py's iReal Pro's forum on the phone: the charts of the thread pages caracole read ([searchIreal]) and the
 * threads its sitemaps name that it never read, by their names alone ([searchIrealThreads]), as search.py searches
 * them (its `search_ireal` … `_thread_hit`), over the same tables with the same SQL. Its index comes from the computer
 * or the published catalogues (index_transfer.SITES' `ireal`); it reads the tables alone, asks the forum nothing and
 * takes no lock. tests/conformance/vectors/search/sites.jsonl holds it to Python's answers (SiteSearchTest).
 */
object IRealSearch {
    /** search.THREAD_ROWS: the threads [searchIrealThreads] names by their name alone, at most. */
    const val THREAD_ROWS = 8

    /** search.THREAD_ELSEWHERE: the score of a thread whose name holds the query after its first words. */
    const val THREAD_ELSEWHERE = 90.0

    /** search._thread_hit's split of a slug into its words. */
    private val SLUG_PARTS = PyRegex.compile("[-_]+")

    /** ireal._TRAILING_ARTICLE, re.IGNORECASE: a title iReal Pro writes with its article last. */
    private val TRAILING_ARTICLE = PyRegex.compile("(?i)^(.*\\S)\\s*,\\s*(the|a|an)\\s*$")

    /** search._article_first: a title iReal Pro writes with its article last ("Girl From Ipanema, The"), as people
     * write it. */
    private fun articleFirst(title: String): String {
        val m = PyRe.match(TRAILING_ARTICLE, title) ?: return title
        return "${m.groupValues[2]} ${m.groupValues[1]}"
    }

    /**
     * search.search_ireal: the charts that match [q], best first, by any reading, as the index's songs are scored:
     * the charts of one title by one composer a hit (`uploads` counts them), the composer as its artist, first name
     * first, the title as people write it; its `url` the thread's at the post of its best chart (the curated
     * playlist's, else the oldest thread's latest post), `page` that thread's path. Ties go to the most charts.
     */
    fun searchIreal(db: Db, q: String, limit: Int = SITE_ROWS): List<SiteHit> {
        val patterns = Queries.patterns(Normalize.nameWords(q))
        val queries = Queries.of(q)
        if (patterns.isEmpty() || queries.isEmpty()) return emptyList()
        val likes = patterns.joinToString(" OR ") { "c.title_key LIKE ? OR c.composer_key LIKE ?" }
        val groups = LinkedHashMap<Pair<String, String>, MutableList<Chart>>()
        db.query(
            "SELECT c.page, t.thread, c.post, c.place, c.title, c.title_key, c.composer FROM ireal_charts c " +
                "JOIN ireal_threads t ON t.path = c.page WHERE $likes ORDER BY +c.page LIMIT ?",
            *patterns.flatMap { listOf(it, it) }.toTypedArray(), SITE_ROWS_READ,
        ) { Chart(it.text(0)!!, it.long(1)!!, it.long(2)!!, it.long(3)!!, it.text(4)!!, it.text(5)!!, it.text(6)!!) }
            .forEach { groups.getOrPut(it.key to it.composer) { ArrayList() }.add(it) }
        val scored = ArrayList<Scored>()
        for ((group, charts) in groups) {
            val (key, composer) = group
            val best = charts.minWith(CHART_ORDER)
            val name = IReal.composerName(composer)
            val shown = articleFirst(best.title)
            val artists = if (composer.isNotEmpty()) LinkedHashSet(listOf(name, composer)).toList() else listOf("")
            val reading = Queries.namesReading(queries, artists, shown)
            if (reading.score >= MIN_SCORE) {
                scored.add(Scored(Py.round(reading.score, 1), charts.size, shown, name, key, best.page, best.post,
                                  reading.via))
            }
        }
        val ordered = scored.sortedWith(
            compareBy<Scored>({ -it.score }, { -it.charts })
                .thenComparing({ it.title }, Py.CODE_POINT_ORDER).thenComparing({ it.name }, Py.CODE_POINT_ORDER),
        )
        return ordered.take(maxOf(limit, 0)).map { s ->
            SiteHit("ireal", s.title, "${IReal.pageUrl(s.page)}#post-${s.post}", s.score, artist = s.name,
                    artistKey = Normalize.identityKey(s.name, "").substringBefore('/'), titleKey = s.key,
                    uploads = s.charts, via = s.via, page = s.page)
        }
    }

    private class Chart(val page: String, val thread: Long, val post: Long, val place: Long, val title: String,
                        val key: String, val composer: String)

    /** The order a group's charts are ranked in (ireal_fetch.py's): the curated playlist's first, then the oldest
     * thread's latest post, its first place; then by page, post and title, as Python sorts their tuples. */
    private val CHART_ORDER: Comparator<Chart> = compareBy<Chart>({ it.page != IReal.JAZZ_1460 }, { it.thread },
                                                                 { -it.post }, { it.place })
        .thenComparing({ it.page }, Py.CODE_POINT_ORDER).thenBy { it.post }.thenComparing({ it.title }, Py.CODE_POINT_ORDER)

    private class Scored(val score: Double, val charts: Int, val title: String, val name: String, val key: String,
                         val page: String, val post: Long, val via: String)

    /**
     * search.search_ireal_threads: the threads the sitemaps name (`ireal_index`) whose name holds the query's key
     * (ireal.title_key), [limit] at most, each named from its slug ([threadHit]): those whose slug begins with it first,
     * then, for a query of two words or more, those it ends, then those it is in the middle of, every word of it a word
     * of the slug; each the oldest first. A query with no word of three letters or more (an article aside) names none,
     * and one with a shorter word only those it begins. A name once, never a thread caracole read, nor one that is a
     * chart of [charts] (the query's chart hits) again.
     */
    fun searchIrealThreads(db: Db, q: String, limit: Int = THREAD_ROWS, charts: List<SiteHit> = emptyList()): List<ThreadHit> {
        val key = IReal.titleKey(q)
        val words = key.split("-").filter { it.isNotEmpty() }
        if (limit <= 0 || words.none { Py.len(it) >= 3 && it != "the" }) return emptyList()
        val inside = words.all { Py.len(it) >= 3 }  // in the middle of a name: no short word
        // A key's words are what `[\W_]+` splits a text into: none holds a LIKE wildcard ("%" or "_").
        val holds = words.joinToString(" AND ") { "('-' || i.key || '-') LIKE ?" }
        val rows = db.query(
            "SELECT i.path, i.slug, i.key, (i.key = ? OR i.key LIKE ?) AS begins, (? AND i.key LIKE ?) AS ends " +
                "FROM ireal_index i WHERE (i.key = ? OR i.key LIKE ? OR (? AND $holds)) " +
                "AND NOT EXISTS (SELECT 1 FROM ireal_threads t WHERE t.path = i.path) " +
                "ORDER BY begins DESC, ends DESC, i.thread, i.path LIMIT ?",
            key, "$key-%", if (words.size > 1) 1 else 0, "%-$key", key, "$key-%", if (inside) 1 else 0,
            *words.map { "%-$it-%" }.toTypedArray(), SITE_ROWS_READ,
        ) { Row(it.text(0)!!, it.text(1)!!, it.text(2)!!, (it.long(3) ?: 0L) != 0L, (it.long(4) ?: 0L) != 0L) }
        val known = KnownArtists(db)
        val seen = HashSet<String>()
        val hits = ArrayList<ThreadHit>()
        for (r in rows) {
            if (hits.size >= limit) break
            if (r.named in seen || charted(r.named, charts)) continue
            seen.add(r.named)
            val how = if (r.begins) "begins" else if (r.ends) "ends" else ""
            hits.add(threadHit(r.path, r.slug, key, how, IReal.pageUrl(r.path), known))
        }
        return hits
    }

    private class Row(val path: String, val slug: String, val named: String, val begins: Boolean, val ends: Boolean)

    /** search._charted: whether a thread's slug ([key]) is a chart of [charts] again: it begins with the chart's
     * title and the words after it hold every word of its composer's name. */
    private fun charted(key: String, charts: List<SiteHit>): Boolean {
        for (chart in charts) {
            if (chart.source == "ireal" && IReal.beginsWith(key, chart.titleKey)) {
                val composer = IReal.composerWords(chart.artist)
                val after = Py.slice(key, Py.len(chart.titleKey), null).split("-").toSet()
                if (composer.isNotEmpty() && after.containsAll(composer)) return true
            }
        }
        return false
    }

    /**
     * search._KnownArtists: the artists caracole knows by name, whom a thread's by-line may be, asked by a run of a
     * slug's words: a composer of the charts read, by his words in any order, even of one word; else, of two words or
     * more, an artist of Ultimate Guitar's (`ug_artists`) or of your library's, by their keys. Read lazily, once a
     * search.
     */
    private class KnownArtists(private val db: Db) {
        private var composers: Set<Set<String>>? = null
        private var mine: Set<String>? = null

        operator fun invoke(parts: List<String>): Boolean {
            val found = composers ?: db.query("SELECT DISTINCT composer FROM ireal_charts WHERE composer != ''") {
                IReal.composerWords(it.text(0)!!)
            }.toSet().also { composers = it }
            if (IReal.composerWords(parts.joinToString(" ")) in found) return true
            val key = Normalize.ugSlugKey(parts.joinToString("-"))
            if (key.split("-").size < 2) return false
            val songs = mine ?: db.query("SELECT key FROM songs") { it.text(0)!!.substringBefore('/') }.toSet()
                .also { mine = it }
            return key in songs || db.one("SELECT 1 FROM ug_artists WHERE artist_key = ?", key) { true } != null
        }
    }

    /**
     * search._thread_hit: a thread named by its slug. One that begins with the query's [key]: the longest run of its
     * last words that is an artist caracole [known]s, after the query's own, its by-line, the words before it its
     * title; one the query ends: the query its by-line, read as the artist, the words before it its title, less a last
     * "by". Else, or none known, its words are its title alone. Each as the slug spells it, title-cased.
     */
    private fun threadHit(path: String, slug: String, key: String, how: String, url: String,
                          known: KnownArtists): ThreadHit {
        val parts = PyRe.split(SLUG_PARTS, slug).filterNotNull().filter { it.isNotEmpty() }
        var title = parts
        var artist = emptyList<String>()
        var via = "title"
        if (how == "begins") {
            val start = (1..parts.size).firstOrNull { IReal.slugKeyOf(parts.subList(0, it).joinToString("-")) == key }
            val cut = if (start != null) (start until parts.size).firstOrNull { known(parts.subList(it, parts.size)) }
            else null
            if (cut != null) {
                title = parts.subList(0, cut)
                artist = parts.subList(cut, parts.size)
            }
        } else if (how == "ends") {
            val cut = (parts.size - 1 downTo 1).firstOrNull {
                IReal.slugKeyOf(parts.subList(it, parts.size).joinToString("-")) == key
            }
            if (cut != null) {
                title = parts.subList(0, cut)
                artist = parts.subList(cut, parts.size)
                via = "artist"
            }
        }
        if (artist.isNotEmpty() && title.size > 1 && PyUnicode.lower(title.last()) == "by") title = title.dropLast(1)
        val shown = SiteText.titleWords(title.joinToString("-"))
        val by = SiteText.titleWords(artist.joinToString("-"))
        val identity = Normalize.identityKey(by, shown)
        return ThreadHit(shown, by, url, path, slug, if (how == "begins") 100.0 else THREAD_ELSEWHERE,
                         if (by.isNotEmpty()) identity.substringBefore('/') else "", identity.substringAfter('/', ""), via)
    }
}
