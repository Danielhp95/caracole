package io.github.danielhp95.caracole.server.routes.share

import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.lyrics.Lrclib
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.server.routes.search.text
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.doubleOrNull
import kotlinx.serialization.json.longOrNull

/** A site a song is on, as the page says it (icons.py's): its [name], and the [letters] of its mark. */
internal enum class Site(val source: String, val letters: String, val shown: String) {
    UG("ug", "UG", "UG"), LACUERDA("lacuerda", "LC", "LaCuerda"), IREAL("ireal", "IR", "iReal Pro"),
    GTPTABS("gtptabs", "GT", "gtptabs"), HARPTABS("harptabs", "HT", "harptabs"), GAMETABS("gametabs", "GM", "gametabs");

    companion object {
        /** "3 sites", or the one site's name. */
        fun said(sites: Collection<Site>): String = sites.singleOrNull()?.shown ?: "${sites.size} sites"
    }
}

/** One version of a song on a [site]: its [name] there and what you'd choose it by ([note]), its page ([url]), and what
 * its Fetch adds to the song's own fields to keep that one ([pick]; null: there is nothing to keep). */
internal class SiteVersion(val site: Site, val name: String, val note: String, val url: String,
                           val pick: List<Pair<String, String>>?)

/** A kind of thing the sites have of a song, its card's tile of it: its [glyph] and [name], how many there are
 * ([count], in [unit]s) on which [sites], and its [versions]; none for a kind whose site is one [page] to open. */
internal class SiteKind(val glyph: String, val name: String, val unit: String, val count: Long,
                        val versions: List<SiteVersion>, val page: SiteVersion? = null) {
    val sites: List<Site> get() = (versions + listOfNotNull(page)).map { it.site }.distinct()

    /** "3 versions", "1 tab". */
    val said: String get() = many(count, unit)
}

/** "1 version", "12,406 views". */
internal fun many(n: Long, word: String): String = "%,d".format(java.util.Locale.ROOT, n) + " $word" + if (n == 1L) "" else "s"

/**
 * One song of a search's answer (/api/search's, SearchRoutes.answer), every site's row of it on one line, as the library
 * page puts them on one (library.js `mergeSites`, rows.js `indexLine`): by the two parts of its identity key ([key],
 * `artist_key/title_key`), your song ([mine]: its id, names, status and card's links) and each index's row of it.
 */
internal class SongLine(val key: String) {
    var mine: JsonObject? = null
    var ug: JsonObject? = null
    var lacuerda: JsonObject? = null
    var gtptabs: JsonObject? = null
    var harptabs: JsonObject? = null
    var gametabs: JsonObject? = null
    var ireal: JsonObject? = null

    /** The first site's row of it, whose names a Fetch of a song new to the library takes (indexLine's `first`). */
    private val first: JsonObject? get() = ug ?: lacuerda ?: gtptabs ?: harptabs ?: gametabs ?: ireal

    /** Your song's id, else null. */
    val songId: Long? get() = (mine?.get("id") as? JsonPrimitive)?.longOrNull

    /** Its artist and its title: your song's, else as the first site writes them. */
    val artist: String get() = mine?.text("artist")?.takeIf { it.isNotEmpty() } ?: first?.text("artist").orEmpty()
    val title: String get() = mine?.text("title")?.takeIf { it.isNotEmpty() } ?: first?.text("title").orEmpty()

    /** Whether caracole found your song a sheet (rows.js `held`): its Open is what the owner likely wants. */
    val held: Boolean get() = mine?.text("status") == "found"

    /**
     * What the sites have of it, a kind each, in the order of a song of yours' tiles (rows.js indexLine's `kinds`): its
     * chords (Ultimate Guitar's versions, LaCuerda's song, iReal Pro's chart or its thread not read yet), a Guitar Pro
     * file, tabs, ukulele chords, harmonica tabs and tabs of game music. [SiteKind.count] is all there are; the versions,
     * those a row lists.
     */
    val kinds: List<SiteKind> by lazy {
        val u = ug
        val lc = lacuerda
        val ir = ireal
        val gt = gtptabs
        fun ofType(type: String) = ((u?.get("counts") as? JsonObject)?.get(type) as? JsonPrimitive)?.longOrNull ?: 0
        fun rows(of: JsonObject?) = (of?.get("tabs") as? JsonArray).orEmpty().filterIsInstance<JsonObject>()
        fun ugVersions(type: String) = rows(u).filter { it.text("type") == type }.mapIndexed { n, t ->
            SiteVersion(Site.UG, "Version ${n + 1}", t.text("label"), t.text("url"),
                        listOf("ug" to u!!.text("ug"), "tab" to t.text("url")))
        }
        fun views(t: JsonObject) = ((t["views"] as? JsonPrimitive)?.doubleOrNull?.toLong() ?: 0).takeIf { it > 0 }?.let { many(it, "view") }
        fun texts(t: JsonObject, name: String) = (t[name] as? JsonArray).orEmpty().mapNotNull { (it as? JsonPrimitive)?.content }
        val lcCount = lc?.let { count(it, "versions") } ?: 0
        val unread = (ir?.get("read") as? JsonPrimitive)?.booleanOrNull == false
        val chords = ugVersions("chords") + listOfNotNull(
            lc?.let { SiteVersion(Site.LACUERDA, "LaCuerda", if (chords()) many(lcCount, "version") else "no chords", it.text("url"),
                                  if (chords()) listOf("lacuerda" to it.text("url")) else null) },
            ir?.let { SiteVersion(Site.IREAL, if (unread) "iReal Pro thread" else "iReal Pro chart",
                                  if (unread) "not read yet" else "", it.text("url"), chart()) },
        )
        val harps = rows(harptabs).filter { https(it.text("url")) }.map { t ->
            SiteVersion(Site.HARPTABS, t.text("title"),
                        listOfNotNull(t.text("key").takeIf { it.isNotEmpty() }?.let { "key $it" }, views(t)).joinToString(" · "),
                        t.text("url"), listOf("harptabs" to t.text("url")))
        }
        val games = rows(gametabs).filter { https(it.text("url")) }.mapIndexed { n, t ->
            SiteVersion(Site.GAMETABS, "Tab ${n + 1}", (texts(t, "instruments") + texts(t, "composers").map { "by $it" } +
                            listOfNotNull(views(t))).joinToString(" · "),
                        t.text("url"), listOf("gametabs" to t.text("url")))
        }
        val file = gt?.let { SiteVersion(Site.GTPTABS, "Guitar Pro", "", it.text("url"), null) }
        listOf(
            SiteKind("sheet", "Chords", "version", ofType("chords") + lcCount + (ir?.let { count(it, "uploads") } ?: 0), chords),
            SiteKind("guitarpro", "Guitar Pro", "file", gt?.let { count(it, "uploads") } ?: 0, emptyList(), file),
            SiteKind("tab", "Tabs", "version", ofType("tabs"), ugVersions("tabs")),
            SiteKind("ukulele", "Ukulele", "version", ofType("ukulele"), ugVersions("ukulele")),
            SiteKind("harmonica", "Harmonica", "tab", harps.size.toLong(), harps),
            SiteKind("gametab", "Game tab", "tab", games.size.toLong(), games),
        ).filter { it.versions.isNotEmpty() || it.page != null }
    }

    /** How many of them there are, whatever their kind, and the sites they are on. */
    val count: Long get() = kinds.sumOf { it.count }
    val sites: List<Site> get() = kinds.flatMap { it.sites }.distinct().sorted()

    /**
     * The fields of its Fetch, POST /lookup's as the library page's line posts them (indexLine's `pick`): your song by its
     * id and the identity its page had, else the first site's names; then what is kept of it: [of]'s, a version's own, else
     * Ultimate Guitar's song, else LaCuerda's sheet, iReal Pro's chart, harptabs.com's tab or gametabs.net's.
     */
    fun pick(of: SiteVersion? = null): List<Pair<String, String>> = buildList {
        addAll(yours() ?: first?.let { listOf("artist" to it.text("artist"), "title" to it.text("title")) }.orEmpty())
        val ugSong = ug?.text("ug").orEmpty()
        val harp = harptabs?.text("url").orEmpty()
        val game = gametabs?.text("url").orEmpty()
        val chart = chart()
        when {
            of != null -> addAll(of.pick.orEmpty())
            ugSong.isNotEmpty() -> add("ug" to ugSong)
            chords() -> add("lacuerda" to lacuerda!!.text("url"))
            chart != null -> addAll(chart)
            https(harp) -> add("harptabs" to harp)
            https(game) -> add("gametabs" to game)
        }
    }

    /** The fields that name your song to a form, whatever names the page was asked for: its id and the identity its page
     * had; null for a song that isn't yours. */
    fun yours(): List<Pair<String, String>>? = songId?.let { id ->
        listOfNotNull("song" to id.toString(), mine?.text("identity")?.takeIf { it.isNotEmpty() }?.let { "identity" to it })
    }

    /** iReal Pro's chart, kept as the song's sheet; null for none. */
    private fun chart(): List<Pair<String, String>>? =
        ireal?.text("url")?.takeIf { https(it) }?.let { listOf("ireal" to it) }

    /** Where Open goes for your song: its line's main file (its viewer, else its PDF: rows.js `opener`), else its line
     * in the library (`#song=ID`); null for a song that isn't yours. */
    fun open(): String? {
        val id = songId ?: return null
        val main = (mine?.get("links") as? JsonArray).orEmpty().filterIsInstance<JsonObject>().firstOrNull { f ->
            (f["primary"] as? JsonPrimitive)?.booleanOrNull == true &&
                Py.asciiLower(f.text("name")).let { it.endsWith(".html") || it.endsWith(".pdf") }
        }
        val href = main?.text("href").orEmpty()
        return if (href.isNotEmpty() && !href.startsWith("/") && ':' !in href.substringBefore('/')) "/$href" else "/#song=$id"
    }

    /** Whether a site has this song's chords: Ultimate Guitar's chords or ukulele chords counted, or LaCuerda's sheet
     * (the share page's Make its sheet from this video then comes second to Fetch). */
    fun sheetOnSites(): Boolean {
        val counts = (ug?.get("counts") as? JsonObject).orEmpty()
        val ugChords = listOf("chords", "ukulele").any { ((counts[it] as? JsonPrimitive)?.longOrNull ?: 0) > 0 }
        return ugChords || chords()
    }

    /** LaCuerda's row with a sheet to keep (indexLine's `chords`). */
    private fun chords(): Boolean = lacuerda?.let { https(it.text("sheet")) && https(it.text("url")) } == true

    /** How many a site's [row] stands for, one where it doesn't say. */
    private fun count(row: JsonObject, name: String): Long = (row[name] as? JsonPrimitive)?.longOrNull?.takeIf { it > 0 } ?: 1

    companion object {
        private fun https(url: String): Boolean = url.startsWith("https://")

        /**
         * The lines of [answer] (/api/search's, or an artist's songs, SearchRoutes.theirs): your songs first, then
         * Ultimate Guitar's songs, LaCuerda's, gtptabs.com's, harptabs.com's (a tab by its title alone, no artist, is no
         * song's), gametabs.net's and iReal Pro's, each row on the line of its identity key; a site's row that is a song
         * of yours brings it to its line too.
         */
        fun of(answer: JsonObject): List<SongLine> {
            val lines = LinkedHashMap<String, SongLine>()
            fun line(key: String) = lines.getOrPut(key) { SongLine(key) }
            fun rows(name: String): List<JsonObject> = (answer[name] as? JsonArray).orEmpty().filterIsInstance<JsonObject>()
            for (row in rows("library")) {
                val key = Normalize.identityKey(row.text("artist"), row.text("title"))
                line(key).let { if (it.mine == null) it.mine = row }
            }
            for ((name, set) in listOf<Pair<String, (SongLine, JsonObject) -> Unit>>(
                "index" to { l, r -> if (l.ug == null) l.ug = r },
                "lacuerda" to { l, r -> if (l.lacuerda == null) l.lacuerda = r },
                "gtptabs" to { l, r -> if (l.gtptabs == null) l.gtptabs = r },
                "harptabs" to { l, r -> if (l.harptabs == null) l.harptabs = r },
                "gametabs" to { l, r -> if (l.gametabs == null) l.gametabs = r },
                "ireal" to { l, r -> if (l.ireal == null) l.ireal = r },
            )) {
                for (row in rows(name)) {
                    val artistKey = row.text("artist_key")
                    if (artistKey.isEmpty() && row.text("artist").isEmpty()) continue  // a title alone
                    val l = line("$artistKey/${row.text("title_key")}")
                    set(l, row)
                    if (l.mine == null) (row["library"] as? JsonObject)?.let { l.mine = it }
                }
            }
            return lines.values.toList()
        }

        /**
         * The line the answer's `best` is (a song of yours by its id, an Ultimate Guitar song by its keys), else the
         * line whose identity is the names read ([names]), else is theirs less the guests a service or a video adds, which
         * sites and libraries mostly leave out: one of its artists' alone ("Shakira, Alejandro Sanz"), its title with no
         * "ft. …"; null when none is any line's.
         */
        fun best(answer: JsonObject, lines: List<SongLine>, names: Pair<String, String>?): SongLine? {
            val best = answer["best"] as? JsonObject
            val library = (best?.get("library") as? JsonPrimitive)?.longOrNull
            val ugSong = best?.text("ug").orEmpty()
            lines.firstOrNull { library != null && it.songId == library }?.let { return it }
            lines.firstOrNull { ugSong.isNotEmpty() && it.ug?.text("ug") == ugSong }?.let { return it }
            if (names == null) return null
            val title = Normalize.withoutFeaturing(names.second)
            return (listOf(names) + Lrclib.artistPieces(names.first).map { it to title }).firstNotNullOfOrNull { (artist, of) ->
                val key = Normalize.identityKey(artist, of)
                lines.firstOrNull { it.key == key }
            }
        }
    }
}

private fun JsonObject?.orEmpty(): Map<String, JsonElement> = this ?: emptyMap()
