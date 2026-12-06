package io.github.danielhp95.caracole.server.routes.search

import io.github.danielhp95.caracole.core.py.PyUnicode
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.lacuerda.LaCuerda
import io.github.danielhp95.caracole.core.sites.IRealIndex
import io.github.danielhp95.caracole.core.sites.SiteKeys
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.intOrNull
import kotlinx.serialization.json.longOrNull

/** A site a search left out (`skipped`) or searched in part (`partial`), and why, worded to follow its name. */
internal data class Left(val source: String, val name: String, val why: String) {
    fun json(): JsonObject = obj("source" to source, "name" to name, "why" to why)
}

/**
 * Where a search looked, as search_routes.py says it: the sites it left out and why (`_skipped`), those it searched
 * in part, and a mark a site (`_looked`), read from the indexes' tables and their records alone. A site is on when
 * [enabled] names it (caracole.toml's `enabled`: gtptabs.com, MuseScore, harptabs.com and gametabs.net can be turned
 * off; LaCuerda and Ultimate Guitar can't). MuseScore blocking caracole is its kv `provider:musescore`'s strikes,
 * which the phone, sending no request, never records: there, nothing cools down.
 */
internal class Looked(private val db: Db, private val enabled: Set<String>) {
    /** search_routes._skipped: the sites left out, and those searched only in part. */
    fun skipped(): Pair<List<Left>, List<Left>> {
        val left = ArrayList<Left>()
        for ((source, name, table) in listOf(Triple("gtptabs", "gtptabs.com", "gtptabs_index"),
                                             Triple("musescore", "MuseScore", "musescore_index"))) {
            val why = when {
                source !in enabled -> OFF
                holds(table) -> continue
                source == "musescore" && strikes(source) != 0L -> "MuseScore turned us back: its catalogue is empty"
                else -> "its $SITEMAPS_EMPTY"
            }
            left.add(Left(source, name, why))
        }
        val partial = ArrayList<Left>()
        LaCuerda.lacuerdaLeftOut(db)?.let { (kind, why) ->
            (if (kind == "empty") left else partial).add(Left("lacuerda", "LaCuerda", "its $why"))
        }
        harptabsLeftOut()?.let { (kind, why) ->
            (if (kind == "partial") partial else left).add(Left("harptabs", "harptabs.com", why))
        }
        return left to partial
    }

    /** search_routes._harptabs_left_out: ("off", …), ("empty", …) before its sitemap is read, ("partial", …) while
     * its artist pages aren't all read; null once every one is. */
    private fun harptabsLeftOut(): Pair<String, String>? {
        if ("harptabs" !in enabled) return "off" to OFF
        if (!holds("harptabs_index")) return "empty" to "its $SITEMAP_EMPTY"
        val (read, artists) = harptabsState()
        if (read >= artists) return null
        return "partial" to ("its artist pages are being read: ${grouped(read)} of ${grouped(artists)} artists " +
            "so far; ${indexReadsRest("harptabs")}")
    }

    /** search_routes._looked: a mark a site, Ultimate Guitar's index, gtptabs.com's, LaCuerda's, MuseScore's,
     * harptabs.com's and gametabs.net's, and iReal Pro's forum's once its index holds anything: its `state`, its
     * `label` and its `detail`. */
    fun looked(skipped: List<Left>, partial: List<Left>): List<JsonObject> {
        val said = LinkedHashMap<String, Left>()
        for (s in skipped + partial) said[s.source] = s
        val inPart = partial.toSet()
        val looked = ArrayList<JsonObject>()
        val ugEmpty = !holds("ug_index")
        looked.add(mark("ug", "Ultimate Guitar", if (ugEmpty) "empty" else "done", if (ugEmpty) "UG: empty" else "UG ✓",
                        if (ugEmpty) UG_EMPTY else "UG: our copy of its catalogue, searched whole."))
        for ((source, name) in listOf("gtptabs" to "gtptabs.com", "lacuerda" to "LaCuerda", "musescore" to "MuseScore",
                                      "harptabs" to "harptabs.com")) {
            val s = said[source]
            val why = s?.why ?: ""
            if (source == "harptabs" && s != null && s in inPart) {
                val (read, artists) = harptabsState()
                looked.add(mark(source, name, "partial", "$name: ${grouped(read)} of ${grouped(artists)} artists",
                                "$name's ${why.removePrefix("its ")}."))
                continue
            }
            looked.add(when {
                s == null -> mark(source, name, "done", "$name ✓", "$name: our copy of its catalogue, searched whole.")
                why.startsWith("off ") -> mark(source, name, "off", "$name: off", "$name is $OFF.")
                "turned us back" in why -> mark(source, name, "blocked", "$name turned us back", upperFirst(why) + ".")
                s in inPart -> {
                    val read = LaCuerda.letters(db)
                    val letters = LaCuerda.LETTERS
                    var run = 0
                    while (run < read.size && run < letters.size && read[run] == letters[run]) run++
                    val label = when {
                        run == read.size && run > 0 -> "$name: up to ${LaCuerda.lettersText(read.subList(run - 1, run))}"
                        read.isNotEmpty() -> "$name: ${LaCuerda.lettersText(read)} only"
                        else -> "$name: in part"
                    }
                    mark(source, name, "partial", label, "$name's ${why.removePrefix("its ")}.")
                }
                else -> mark(source, name, "empty", "$name: empty", "$name's ${why.removePrefix("its ")}.")
            })
        }
        looked.add(gametabs())
        if (irealRead(db)) looked.add(ireal())
        return looked
    }

    /** search_routes._ireal_looked: iReal Pro's forum's mark, once its index holds anything ([irealRead]): turned
     * off, in part while some of its playlists aren't read ("1 of 7 playlists"), else whole. */
    private fun ireal(): JsonObject {
        val name = "iReal Pro"
        if ("ireal" !in enabled) return mark("ireal", name, "off", "$name: off", "iReal Pro's forum is $OFF.")
        val state = IRealIndex.indexState(db)
        if (!state.complete) {
            return mark("ireal", name, "partial",
                        "$name: ${grouped(state.playlistsRead)} of ${grouped(state.playlists)} playlists",
                        "iReal Pro's forum's playlists are being read: ${grouped(state.playlistsRead)} of " +
                            "${grouped(state.playlists)} so far; ${indexReadsRest("ireal")}.")
        }
        return mark("ireal", name, "done", "$name ✓",
                    "iReal Pro's forum: our copy of its playlists, the threads read and the names of the threads its " +
                        "sitemaps list, searched whole.")
    }

    /** search_routes._gametabs_looked: turned off, empty before its sitemaps are read, in part while its game pages
     * aren't all read, else whole. */
    private fun gametabs(): JsonObject {
        val name = "gametabs.net"
        if ("gametabs" !in enabled) {
            return mark("gametabs", name, "off", "$name: off", "$name is $OFF.")
        }
        if (!holds("gametabs_index")) {
            return mark("gametabs", name, "empty", "$name: empty",
                        "$name's $SITEMAPS_EMPTY.")
        }
        val state = SiteKeys.gametabsIndexState(db)
        val read = state.number("read")
        val pages = state.number("pages")
        if (read < pages) {
            return mark("gametabs", name, "partial", "$name: ${grouped(read)} of ${grouped(pages)} games",
                        "$name's game pages are being read: ${grouped(read)} of ${grouped(pages)} so far; " +
                            "${indexReadsRest("gametabs")}.")
        }
        return mark("gametabs", name, "done", "$name ✓", "$name: our copy of its catalogue, searched whole.")
    }

    private fun mark(source: String, name: String, state: String, label: String, detail: String): JsonObject =
        obj("source" to source, "name" to name, "state" to state, "label" to label, "detail" to detail)

    /** Whether [table] holds a row. */
    private fun holds(table: String): Boolean = db.one("SELECT 1 FROM $table LIMIT 1") { true } ?: false

    /** health.get_state(conn, source).strikes: the blocks in a row its kv records (none on the phone). */
    private fun strikes(source: String): Long =
        ((db.kvGetJson("provider:$source") as? JsonObject)?.get("strikes") as? JsonPrimitive)?.longOrNull ?: 0L

    /** harptabs_index.index_state's artist pages read, and the artists its sitemap lists. */
    private fun harptabsState(): Pair<Long, Long> =
        SiteKeys.harptabsIndexState(db).let { it.number("read") to it.number("artists") }

    private fun JsonObject.number(name: String): Long =
        (this[name] as? JsonPrimitive)?.let { it.longOrNull ?: it.intOrNull?.toLong() } ?: 0L

    companion object {
        /** search_routes._ireal_read: whether iReal Pro's forum's index holds anything a search reads, a thread page
         * read or the threads its sitemaps list: till then an answer has no `ireal` and no mark of it among `looked`. */
        fun irealRead(db: Db): Boolean =
            db.one("SELECT 1 FROM ireal_threads LIMIT 1") { true } != null ||
                db.one("SELECT 1 FROM ireal_index LIMIT 1") { true } != null

        const val UG_EMPTY = "Our copy of UG's catalogue is empty. Run caracole index build once (about 4 minutes)."

        /** search_routes.py's words for a site turned off, and for an index whose sitemaps (or sitemap) no run read. */
        const val OFF = "off in caracole.toml"
        const val SITEMAPS_EMPTY = "catalogue is empty: tonight's run reads its sitemaps"
        const val SITEMAP_EMPTY = "catalogue is empty: tonight's run reads its sitemap"

        /** search_routes.py's way to the rest of a [site]'s index being read: its `--index` command. */
        fun indexReadsRest(site: String): String = "caracole $site --index reads the rest"

        /** `f"{n:,}"`: thousands by commas. */
        fun grouped(n: Long): String {
            val digits = kotlin.math.abs(n).toString()
            val out = StringBuilder()
            for ((i, c) in digits.withIndex()) {
                if (i > 0 && (digits.length - i) % 3 == 0) out.append(',')
                out.append(c)
            }
            return (if (n < 0) "-" else "") + out
        }

        private fun upperFirst(s: String): String = if (s.isEmpty()) s else PyUnicode.upper(s.substring(0, 1)) + s.substring(1)
    }
}
