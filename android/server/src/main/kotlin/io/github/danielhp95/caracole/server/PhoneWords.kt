package io.github.danielhp95.caracole.server

import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.lacuerda.LaCuerda
import io.github.danielhp95.caracole.core.lookup.LookupWords
import io.github.danielhp95.caracole.core.lookup.sites.GameTabsStage
import io.github.danielhp95.caracole.core.lookup.sites.GtpTabsStage
import io.github.danielhp95.caracole.core.lookup.sites.HarpTabsCommands
import io.github.danielhp95.caracole.core.lookup.sites.HarpTabsStage
import io.github.danielhp95.caracole.core.lookup.sites.LaCuerdaStage
import io.github.danielhp95.caracole.core.lookup.sites.LyricsPickCommands
import io.github.danielhp95.caracole.core.lookup.sites.MatchStage
import io.github.danielhp95.caracole.core.lookup.sites.UgSheetStage
import io.github.danielhp95.caracole.core.py.PyText
import io.github.danielhp95.caracole.core.py.PyUnicode
import io.github.danielhp95.caracole.server.http.Words
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.Outcome
import io.github.danielhp95.caracole.server.jobs.Outcomes
import io.github.danielhp95.caracole.server.jobs.Status
import io.github.danielhp95.caracole.server.lookups.ReviewRunner
import io.github.danielhp95.caracole.server.lookups.YouTubeAuto
import io.github.danielhp95.caracole.server.page.LibraryPage
import io.github.danielhp95.caracole.server.pages.VersionsPage
import io.github.danielhp95.caracole.server.routes.lookup.LookupForms
import io.github.danielhp95.caracole.server.routes.search.Looked
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.time.Instant

/**
 * Where the phone speaks otherwise than the computer: every sentence of the ports' (Python's, to the byte) that is
 * false or a dead end on a phone, beside the phone's own, and the fact that chooses it.
 *
 * The ports keep Python's words, and the corpus's replays hold them so. The phone's are said at the last step, as the
 * phone serves a page or an answer: the App passes every route's JSON and HTML through [Speaker] (a JSON answer's
 * strings, an HTML page's text and its data), so no route's sentence is missed, and a file of the library is never
 * touched. Two places add what a text can't carry: the Journal's outcome for a lookup that met no Ultimate Guitar
 * catalogue ([outcome], RequestsRoutes'), and the search's fold for an artist UG names by number alone ([search],
 * SearchRoutes', which library_assets/rows.js draws as `unseen.said` where the computer's answer has none).
 *
 * Each [Swap] names the port's constant itself (never a copy of its words), so that a change of Python's words is
 * the phone's at once; PhoneWordsTest fails when a port no longer says what a swap names.
 *
 * What chooses the words ([Facts]):
 * - the phone holds a site's catalogue or not ([Facts.holds]): with none, nothing was asked of it, and the way on is
 *   Settings › Download the site catalogues, or a sync;
 * - the phone is paired with a computer ([Facts.paired]: a sync within [YouTubeAuto.PAIRED_DAYS] days), whose nightly
 *   run does, after a sync, what "tonight" promises; alone, nothing happens by itself, and the way on is Fetch;
 * - the phone has no terminal, no overrides.toml, no caracole.toml and no lookup page: its ways are the card's own
 *   buttons (Fetch, Pick), the search box (a pasted Ultimate Guitar link), Settings, and a sync.
 */
object PhoneWords {
    /** The way to the site catalogues, on the phone. */
    const val CATALOGUES = "Settings › Download the site catalogues, or a sync"

    /** The phone's own words for no Ultimate Guitar catalogue (Looked.UG_EMPTY's, and the share page's). */
    const val NO_INDEX = "No Ultimate Guitar catalogue on the phone yet: Settings › Download the site catalogues " +
        "brings it, or a sync with your computer."

    /** `GET /lookup`, the computer's lookup page, which the phone has none of for good (Stubs). */
    const val LOOKUP_PAGE = "The lookup page is the computer's alone: on the phone, the search box does its work."

    /** The search's fold for an artist Ultimate Guitar's sitemaps name by number alone (rows.js's `unseen.said`, in
     * place of its overrides.toml entry and the nightly run): a link pasted into the search box reads their page. */
    fun unseenSaid(query: String): String =
        "UG's sitemaps name some artists by a number only (often names with accents or non-Latin letters), so we " +
            "can't see their tabs. If “$query” is one, paste a link to their page on Ultimate Guitar, or to one of " +
            "their tabs, into the search box."

    // --- the Sites tab (SitesTab, its phone's side): sites.py's words where they aren't true on a phone ---------------

    /** status_of's detail for a site off, `[providers.X] enabled = false`: the switch is the computer's, taken at a
     * sync, as the phone says it of a site off everywhere ([SWAPS]' search-off and lookup-off). Always. */
    fun siteOff(provider: String): String =
        "Off in the computer's settings, taken at the last sync ([providers.$provider] enabled = false there)"

    /** keeps_blocking_words' "…: caracole asks it again after each wait; to stop asking it, set [providers.X] enabled =
     * false in caracole.toml", after [said]: the phone has no caracole.toml, and takes the computer's switches at a
     * sync. Always. */
    fun siteKeepsBlocking(said: String, provider: String): String =
        "$said: the phone asks it again after each wait; to stop asking it, turn it off in your computer's settings " +
            "([providers.$provider] enabled = false), which the phone takes at a sync"

    /** status_of's [SitesTab.CATALOGUING][io.github.danielhp95.caracole.server.page.SitesTab.CATALOGUING], with no
     * detail, for a catalogue not read whole: a phone catalogues nothing, it holds what a sync or the catalogues'
     * download gave it. Chosen by whether the phone holds any of that site's catalogue ([holdsAny]): its label, and
     * the tab's opened line. */
    fun cataloguing(holdsAny: Boolean): Pair<String, String> =
        if (holdsAny) "In part" to "The phone holds part of its catalogue: a sync or newer catalogues bring the rest."
        else "No catalogue" to "No catalogue of it on the phone yet: $CATALOGUES."

    /** What is true of this phone, which chooses its words: [paired] with a computer, and the sites whose catalogue
     * it holds ([held], of [SITES]). */
    class Facts(val paired: Boolean, val held: Set<String>) {
        fun holds(site: String): Boolean = site in held

        companion object {
            /** The sites whose catalogue a lookup reads, and its table. */
            val SITES: Map<String, String> = linkedMapOf("ug" to "ug_index", "gtptabs" to "gtptabs_index",
                                                         "harptabs" to "harptabs_index", "gametabs" to "gametabs_index")

            fun of(db: Db, now: Instant): Facts = Facts(
                YouTubeAuto.paired(db, now),
                SITES.filterValues { table -> db.one("SELECT 1 FROM $table LIMIT 1") { true } != null }.keys,
            )
        }
    }

    /**
     * One of the ports' sentences (or the part of one) the phone says otherwise: [computer], the port's words; with
     * [after], a sentence that names a song between them, `computer"Artist - Title"after`, said whole in the phone's
     * words. [chosenBy], the fact that chooses, in words; [words], the phone's for [Facts], or null where the
     * computer's stand. A sentence that begins with the words begins with the phone's, capital for capital.
     */
    class Swap(val name: String, val computer: String, val chosenBy: String, val after: String? = null,
               val words: (Facts) -> String?)

    private fun always(words: String): (Facts) -> String? = { words }
    private fun byPairing(paired: String, alone: String): (Facts) -> String? = { if (it.paired) paired else alone }
    private fun noCatalogue(site: String, words: String): (Facts) -> String? = { if (it.holds(site)) null else words }

    private const val ALWAYS = "always: the phone has no terminal, no caracole.toml, no overrides.toml, no lookup page"
    private const val SAID_EMPTY = "always: the port says it only of a catalogue that holds nothing"
    private const val PAIRED = "paired (a sync within 14 days): the computer's nightly run does it after a sync; " +
        "alone: nothing does it by itself"
    private fun noCatalogueOf(site: String) = "the phone holds no ${LookupWords.name(site)} catalogue: nothing was asked"

    val SWAPS: List<Swap> = listOf(
        // a lookup's stages, on a phone with no catalogue of a site
        Swap("match-empty", MatchStage.EMPTY, SAID_EMPTY,
             words = always("no Ultimate Guitar catalogue on the phone yet: $CATALOGUES")),
        Swap("match-chip", Outcomes.NOT_ON_UG, noCatalogueOf("ug"),
             words = noCatalogue("ug", "Match · no UG catalogue")),
        Swap("gtptabs-unlisted", GtpTabsStage.NOT_WANTED, noCatalogueOf("gtptabs"),
             words = noCatalogue("gtptabs", "no gtptabs.com catalogue on the phone yet: $CATALOGUES")),
        Swap("harptabs-unlisted", HarpTabsStage.NOT_TRIED, noCatalogueOf("harptabs"),
             words = noCatalogue("harptabs", "no harptabs.com catalogue on the phone yet: $CATALOGUES")),
        Swap("gametabs-unlisted", GameTabsStage.NOT_ASKED, noCatalogueOf("gametabs"),
             words = noCatalogue("gametabs", "no gametabs.net catalogue on the phone yet: $CATALOGUES")),
        Swap("harptabs-artist-empty", HarpTabsCommands.EMPTY_WAY, SAID_EMPTY,
             words = always("$CATALOGUES, brings it")),
        // the search's marks, its hint and the sites it left out
        Swap("search-ug-empty", Looked.UG_EMPTY, SAID_EMPTY, words = always(NO_INDEX)),
        Swap("search-sitemaps-empty", Looked.SITEMAPS_EMPTY, SAID_EMPTY,
             words = always("catalogue isn't on the phone yet: $CATALOGUES")),
        Swap("search-sitemap-empty", Looked.SITEMAP_EMPTY, SAID_EMPTY,
             words = always("catalogue isn't on the phone yet: $CATALOGUES")),
        Swap("search-listings-empty", LaCuerda.LISTINGS_EMPTY, SAID_EMPTY,
             words = always("catalogue isn't on the phone yet: $CATALOGUES")),
        Swap("search-lacuerda-rest", LaCuerda.READS_THE_REST, ALWAYS, words = always(REST)),
        Swap("search-harptabs-rest", Looked.indexReadsRest("harptabs"), ALWAYS, words = always(REST)),
        Swap("search-gametabs-rest", Looked.indexReadsRest("gametabs"), ALWAYS, words = always(REST)),
        Swap("search-ireal-rest", Looked.indexReadsRest("ireal"), ALWAYS, words = always(REST)),
        // a site turned off: the computer's switch, which the phone took at its last sync
        Swap("search-off", Looked.OFF, ALWAYS, words = always("off in the computer's settings, taken at the last sync")),
        Swap("lookup-off", LookupWords.OFF_WHERE, ALWAYS,
             words = always("(the computer's settings, taken at the last sync)")),
        // what the nightly run was to do
        Swap("tried-again", LookupWords.TRIED_AGAIN, PAIRED,
             words = byPairing("your computer tries again after a sync", "Fetch again later")),
        Swap("run-does-rest", LookupWords.RUN_DOES_REST, PAIRED,
             words = byPairing("your computer does the rest after a sync", "Fetch again later")),
        Swap("blocked-waits", LookupWords.BLOCKED_WAITS, PAIRED,
             words = byPairing("we wait it out; your computer asks after a sync",
                               "we wait it out: Fetch again once it ends")),
        Swap("until-tonight", Outcomes.UNTIL_TONIGHT, PAIRED,
             words = byPairing("until your computer asks, after a sync.", "until you Fetch again.")),
        Swap("fetched-tonight", Status.FETCHED_TONIGHT, PAIRED,
             words = byPairing("fetched after a sync", "Fetch to get it")),
        Swap("lacuerda-pick-tonight", LaCuerdaStage.PICK_WAITS, PAIRED,
             words = byPairing("your LaCuerda pick comes after a sync", "Fetch to get your LaCuerda pick")),
        Swap("versions-pin-later", VersionsPage.NOTED_LATER, PAIRED,
             words = byPairing("your computer or a later fetch makes it the one", "a later fetch makes it the one")),
        Swap("lyrics-asked-again", LyricsPickCommands.AGAIN_WHEN, PAIRED,
             words = byPairing("after a sync or at a lookup", "at your next Fetch")),
        Swap("review-fetch-now", ReviewRunner.FETCH_SONG, PAIRED, after = ReviewRunner.FETCH_OR_NIGHTLY,
             words = byPairing("Fetch now on its card fetches it, or your computer after a sync.",
                               "Fetch now on its card fetches it.")),
        // a review: the card's Pick
        Swap("review-command", ReviewRunner.REVIEW_SONG, ALWAYS, after = "", words = always("its card's Pick")),
        Swap("ug-review", UgSheetStage.REVIEW_WAY, ALWAYS, words = always("pick it on its card (Pick)")),
        Swap("fetch-review-first", LookupForms.REVIEW_FIRST, ALWAYS, words = always("Pick it on its card first, then fetch.")),
        // words heard from audio, which the phone hears none of
        Swap("transcribe-elsewhere", LibraryPage.TRANSCRIBE_PROBLEM,
             "paired: a computer may hear them, from its own audio; alone: nothing hears them",
             words = byPairing("No lyrics site has its words. Your computer hears them, from its own audio of the song.",
                               "No lyrics site has its words, and the phone can't hear them.")),
    ).sortedByDescending { it.computer.length + (it.after?.length ?: 0) }

    private const val REST = "a sync or newer catalogues bring the rest"

    /** The swaps by name. */
    val BY_NAME: Map<String, Swap> = SWAPS.associateBy { it.name }

    /** Whether [text] holds the words of any swap, as they are or as JSON or HTML writes them. */
    fun touches(text: String): Boolean = SWAPS.any { swap ->
        swap.computer in text || capital(swap.computer) in text || PyText.escape(swap.computer) in text
    }

    /** [text], a sentence (or several) as a port said it, in the phone's words for [facts]. */
    fun say(text: String, facts: Facts): String {
        var said = text
        for (swap in SWAPS) {
            if (swap.computer !in said && capital(swap.computer) !in said) continue
            val words = swap.words(facts) ?: continue
            said = if (swap.after != null) quoted(said, swap.computer, swap.after, words)
                   else said.replace(swap.computer, words).replace(capital(swap.computer), capital(words))
        }
        return said
    }

    /** A JSON answer as it is written, each of its strings in the phone's words; the rest byte for byte. */
    fun json(body: String, facts: () -> Facts): String {
        if (!touches(body)) return body
        val known by lazy(facts)
        val out = StringBuilder(body.length + 64)
        var i = 0
        while (i < body.length) {
            val c = body[i]
            if (c != '"') {
                out.append(c)
                i++
                continue
            }
            var end = i + 1
            while (end < body.length && body[end] != '"') end += if (body[end] == '\\') 2 else 1
            val literal = body.substring(i, minOf(end + 1, body.length))
            i = end + 1
            if (!touches(literal)) {
                out.append(literal)
                continue
            }
            val text = (PyJson.loads(literal) as JsonPrimitive).content
            val said = say(text, known)
            out.append(if (said == text) literal else PyJson.dumps(JsonPrimitive(said)))
        }
        return out.toString()
    }

    /** An HTML page as it is written, its text (escaped as html.escape writes it) and its data's strings (as they are)
     * in the phone's words; a sentence that names a song between its words is a JSON answer's alone. */
    fun html(body: String, facts: () -> Facts): String {
        if (!touches(body)) return body
        val known = facts()
        var said = body
        for (swap in SWAPS) {
            if (swap.after != null) continue
            val words = swap.words(known) ?: continue
            for ((from, to) in listOf(swap.computer to words, capital(swap.computer) to capital(words))) {
                said = said.replace(from, to).replace(PyText.escape(from), PyText.escape(to))
            }
        }
        return said
    }

    /**
     * The Journal's outcome of a lookup whose match met an Ultimate Guitar catalogue holding nothing (its match
     * stage's [MatchStage.EMPTY], said as the lookup ran): it waits, and says the catalogues are missing and how to
     * get them before anything else, never a miss.
     */
    fun outcome(job: Job, outcome: Outcome): Outcome {
        if (outcome.tone != "waiting") return outcome
        if (job.stages.none { it.name == "match" && MatchStage.EMPTY in it.detail }) return outcome
        return outcome.copy(reason = if (outcome.reason.isEmpty()) NO_INDEX else "$NO_INDEX ${outcome.reason}")
    }

    /** `/api/search`'s answer for [query] on the phone: an artist UG may name by number alone (`unseen`) gets the
     * phone's way, `said`, which the page draws in place of the computer's; its `hint` the same words. */
    fun search(answer: JsonObject, query: String): JsonObject {
        val unseen = answer["unseen"] as? JsonObject ?: return answer
        val said = unseenSaid(query)
        val out = LinkedHashMap(answer)
        out["unseen"] = JsonObject(LinkedHashMap(unseen).apply { put("said", JsonPrimitive(said)) })
        if (answer["hint"] is JsonPrimitive && (answer["hint"] as JsonPrimitive).isString) out["hint"] = JsonPrimitive(said)
        return JsonObject(out)
    }

    /** The App's words ([Words]) for the phone of [database]: its [Facts] read once an answer holds a swap's words,
     * at [clock]'s time. */
    class Speaker(private val database: Database, private val clock: () -> Instant = Instant::now) : Words {
        private fun facts(): Facts = database.read { db -> Facts.of(db, clock()) }

        override fun said(body: String, html: Boolean): String =
            if (html) html(body, ::facts) else json(body, ::facts)

        /** A line said outside a page (an alert's), in the phone's words. */
        fun line(text: String): String = if (touches(text)) say(text, facts()) else text
    }

    /** `computer"…"after` in [text], each, as [words]. */
    private fun quoted(text: String, computer: String, after: String, words: String): String {
        val out = StringBuilder()
        var from = 0
        while (true) {
            val at = text.indexOf(computer, from)
            val open = at + computer.length
            if (at < 0 || open >= text.length || text[open] != '"') break
            val close = text.indexOf("\"$after", open + 1)
            if (close < 0) break
            out.append(text, from, at).append(words)
            from = close + 1 + after.length
        }
        return out.append(text, from, text.length).toString()
    }

    /** `text[:1].upper() + text[1:]`. */
    private fun capital(text: String): String {
        if (text.isEmpty()) return text
        val end = text.offsetByCodePoints(0, 1)
        return PyUnicode.upper(text.substring(0, end)) + text.substring(end)
    }
}
