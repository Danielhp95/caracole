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
import io.github.danielhp95.caracole.server.lookups.AudioRunner
import io.github.danielhp95.caracole.server.lookups.ReviewRunner
import io.github.danielhp95.caracole.server.lookups.YouTubeAuto
import io.github.danielhp95.caracole.server.lookups.YouTubeSheetRunner
import io.github.danielhp95.caracole.server.page.LibraryPage
import io.github.danielhp95.caracole.server.routes.GuitarRoutes
import io.github.danielhp95.caracole.server.routes.ReviewRoutes
import io.github.danielhp95.caracole.server.routes.lookup.LookupForms
import io.github.danielhp95.caracole.server.routes.search.Looked
import kotlinx.serialization.json.JsonArray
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
 * - the phone has no terminal, no overrides.toml and no caracole.toml: its ways are the card's own
 *   buttons (Fetch, Pick), the search box (a pasted Ultimate Guitar link), Settings, and a sync.
 */
object PhoneWords {
    /** The way to the site catalogues, on the phone. */
    const val CATALOGUES = "Settings › Download the site catalogues, or a sync"

    /** The phone's own words for no Ultimate Guitar catalogue (Looked.UG_EMPTY's, and the share page's). */
    const val NO_INDEX = "No Ultimate Guitar catalogue on the phone yet: Settings › Download the site catalogues " +
        "brings it, or a sync with your computer."

    /** A lookup that kept no sheet, on a phone holding nothing of iReal Pro's forum's index: Python's lookup says nothing
     * of the forum when its index has no candidate (get.py's `_ireal`, None), so the Journal says it wasn't asked. */
    const val IREAL_UNASKED = "iReal Pro's forum wasn't asked: no catalogue of it on the phone yet (Settings › " +
        "Download the site catalogues, or a sync with your computer)."

    /** The search's mark of iReal Pro's forum on a phone holding nothing of its index, where search_routes.py gives
     * none (`_ireal_read`): its detail. */
    const val IREAL_EMPTY = "iReal Pro's forum: no catalogue of it on the phone yet: $CATALOGUES."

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
            /** The sites whose catalogue a lookup reads, and its table (iReal Pro's forum: whatever its index holds,
             * as Looked.irealRead reads it). */
            val SITES: Map<String, String> = linkedMapOf("ug" to "ug_index", "gtptabs" to "gtptabs_index",
                                                         "harptabs" to "harptabs_index", "gametabs" to "gametabs_index",
                                                         "ireal" to "ireal_index")

            fun of(db: Db, now: Instant): Facts = Facts(
                YouTubeAuto.paired(db, now),
                SITES.filter { (site, table) ->
                    if (site == "ireal") Looked.irealRead(db) else db.one("SELECT 1 FROM $table LIMIT 1") { true } != null
                }.keys,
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

    private const val ALWAYS = "always: the phone has no terminal, no caracole.toml, no overrides.toml"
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
        Swap("lyrics-asked-again", LyricsPickCommands.AGAIN_WHEN, PAIRED,
             words = byPairing("after a sync or at a lookup", "at your next Fetch")),
        Swap("review-fetch-now", ReviewRunner.FETCH_SONG, PAIRED, after = ReviewRunner.FETCH_OR_NIGHTLY,
             words = byPairing("Fetch now on its card fetches it, or your computer after a sync.",
                               "Fetch now on its card fetches it.")),
        Swap("youtube-gave-up", YouTubeSheetRunner.GAVE_UP_SEARCHED, "always: the phone's own pass, or a tap, is its next",
             words = always("the next try picks another")),
        Swap("lyrics-unread", AudioRunner.Words.text("picked_unread").substringAfter("({record}): "), PAIRED,
             words = byPairing("your computer reads it after a sync, or Fetch does", "Fetch reads it")),
        Swap("guitar-file-gone", GuitarRoutes.FILE_AGAIN, PAIRED,
             words = byPairing("A sync with your computer or Fetch on its card may bring it again.",
                               "Fetch on its card may bring it again.")),
        Swap("guitar-tab-gone", GuitarRoutes.TAB_AGAIN, PAIRED,
             words = byPairing("A sync with your computer or Fetch on its card may bring it again.",
                               "Fetch on its card may bring it again.")),
        Swap("queue-full", LookupForms.RUN_LOOKS, PAIRED,
             words = byPairing("Your computer looks for it after a sync, or ask again once the queue empties.",
                               "Ask again once the queue empties.")),
        // a review: the card's Pick, and its page's None of these
        Swap("review-keeps-looking", ReviewRoutes.KEEPS_LOOKING, PAIRED,
             words = byPairing("Your computer keeps looking, after a sync", "Fetch on its card looks again")),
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

    /**
     * The members of an answer that carry caracole's own words, the only ones said in the phone's: a stage's or a
     * mark's or a status's detail, an outcome's reason, why a site was left out, a hint, a refusal's error, a step's
     * found, the lyrics search's notes on the song's lyrics; a request's line (`says` and `line`'s `text`) and a
     * step's chip (`steps`' `name`). Never a title, an artist, a name, a query, a lyric, a command's printed lines
     * (the Journal's, which [printed] says where they are caracole's own sentences) or a site's own text, whatever
     * words they hold.
     */
    private val OWN: Set<String> = setOf("detail", "reason", "why", "hint", "error", "found", "lyrics_note",
                                         "picked_why", "picked_note")
    private val OWN_IN: Map<String, Set<String>> = mapOf("text" to setOf("says", "line"), "name" to setOf("steps"))

    /** Whether the member [key] of an object that is its parent's [parent] carries caracole's own words. */
    fun carries(key: String?, parent: String?): Boolean =
        key != null && (key in OWN || OWN_IN[key]?.contains(parent) == true)

    /** [text], a sentence (or several) as a port said it, in the phone's words for [facts]; what it quotes between
     * “ and ” (a title, a name typed) is left as it is. */
    fun say(text: String, facts: Facts): String {
        if ('\u201c' !in text) return sayed(text, facts)
        val out = StringBuilder()
        var from = 0
        while (from < text.length) {
            val open = text.indexOf('\u201c', from)
            if (open < 0) break
            val close = text.indexOf('\u201d', open + 1)
            if (close < 0) break
            out.append(sayed(text.substring(from, open), facts)).append(text, open, close + 1)
            from = close + 1
        }
        return out.append(sayed(text.substring(from), facts)).toString()
    }

    /** How a line a command prints begins where what follows is caracole's own words, never a name a site or the owner
     * wrote: a lookup's line of a stage, a pick's or a clear's, a review's. */
    private val PRINTED: List<String> = LookupWords.SHORT.values.map { "$it: " } + listOf(
        "${LyricsPickCommands.NOTHING_KEPT_LINE}: ", LyricsPickCommands.CLEARED, ReviewRunner.MATCHED, ReviewRunner.IN_REVIEW)

    /**
     * [line], one a command of [job] printed, in the phone's words for [facts] where it is caracole's own:
     * - a stage's detail after a colon ("harptabs.com: failed: …; tried again tonight."), the detail said as the stage
     *   itself is;
     * - a site's index not read ([HarpTabsCommands.NOT_READ]), whole;
     * - one that begins as [PRINTED] does, the swap's words it ends with.
     * Any other line (a search's rows, a song's name) is left as it is, whatever words it holds.
     */
    fun printed(job: Job, line: String, facts: () -> Facts): String {
        if (!touches(line)) return line
        if (line.startsWith(HarpTabsCommands.NOT_READ)) return say(line, facts())
        val bare = line.removeSuffix(".")
        val detail = job.stages.map { it.detail.removeSuffix(".") }
            .filter { it.isNotEmpty() && bare.endsWith(": $it") }.maxByOrNull { it.length }
        if (detail != null) {
            return bare.removeSuffix(detail) + say(detail, facts()) + line.substring(bare.length)
        }
        if (PRINTED.none { line.startsWith(it) }) return line
        for (swap in SWAPS) {
            val at = line.lastIndexOf(swap.computer)
            if (at < 0) continue
            val rest = line.substring(at + swap.computer.length)
            val ends = if (swap.after == null) rest == "." || rest.isEmpty()
                       else rest.startsWith("\"") && rest.indexOf("\"${swap.after}", 1) > 0
            if (ends) return line.substring(0, at) + sayed(line.substring(at), facts())
        }
        return line
    }

    private fun sayed(text: String, facts: Facts): String {
        var said = text
        for (swap in SWAPS) {
            if (swap.computer !in said && capital(swap.computer) !in said) continue
            val words = swap.words(facts) ?: continue
            said = if (swap.after != null) quoted(said, swap.computer, swap.after, words)
                   else said.replace(swap.computer, words).replace(capital(swap.computer), capital(words))
        }
        return said
    }

    /** One level of a JSON text being read: an array, or an object and the member it is at. */
    private class Level(val array: Boolean, val key: String?) {
        var member: String? = null
        var expectsKey = !array
    }

    /**
     * A JSON answer as it is written, the strings of the members that carry caracole's own words ([carries]) in the
     * phone's; the rest byte for byte. [html]: a page's data block, each `<` of a string said again written `\u003c`.
     */
    fun json(body: String, facts: () -> Facts, html: Boolean = false): String {
        if (!touches(body)) return body
        val known by lazy(facts)
        val out = StringBuilder(body.length + 64)
        val levels = ArrayList<Level>()
        fun valueKey(): String? = levels.lastOrNull()?.let { if (it.array) it.key else it.member }
        var i = 0
        while (i < body.length) {
            val c = body[i]
            if (c != '"') {
                when (c) {
                    '{' -> levels.add(Level(false, valueKey()))
                    '[' -> levels.add(Level(true, valueKey()))
                    '}', ']' -> if (levels.isNotEmpty()) levels.removeAt(levels.size - 1)
                    ':' -> levels.lastOrNull()?.expectsKey = false
                    ',' -> levels.lastOrNull()?.let { if (!it.array) it.expectsKey = true }
                }
                out.append(c)
                i++
                continue
            }
            var end = i + 1
            while (end < body.length && body[end] != '"') end += if (body[end] == '\\') 2 else 1
            val literal = body.substring(i, minOf(end + 1, body.length))
            i = end + 1
            val top = levels.lastOrNull()
            if (top != null && !top.array && top.expectsKey) {
                top.member = (PyJson.loads(literal) as JsonPrimitive).content
                out.append(literal)
                continue
            }
            val ours = top != null && !top.array && carries(top.member, top.key)
            if (!ours || !touches(literal)) {
                out.append(literal)
                continue
            }
            val text = (PyJson.loads(literal) as JsonPrimitive).content
            val said = say(text, known)
            if (said == text) {
                out.append(literal)
            } else {
                val written = PyJson.dumps(JsonPrimitive(said))
                out.append(if (html) written.replace("<", "\\u003c") else written)
            }
        }
        return out.toString()
    }

    /** The page text the phone says in its own words, html-escaped, where no data carries it: the refusals' pages, and
     * the page a match is picked on. */
    private val PAGE_TEXT = setOf("fetch-review-first", "guitar-file-gone", "guitar-tab-gone", "queue-full",
                                  "review-keeps-looking")

    /**
     * An HTML page as it is written: each JSON data block (`<script type="application/json"…>`) as [json] says its
     * members, and of the page's own text only [PAGE_TEXT]'s sentences (html-escaped); nothing else.
     */
    fun html(body: String, facts: () -> Facts): String {
        if (!touches(body)) return body
        val known by lazy(facts)
        val out = StringBuilder(body.length + 64)
        var from = 0
        while (true) {
            val open = body.indexOf(DATA_BLOCK, from)
            val start = if (open < 0) -1 else body.indexOf('>', open)
            val close = if (start < 0) -1 else body.indexOf("</script>", start)
            if (close < 0) break
            out.append(pageText(body.substring(from, start + 1), known))
                .append(json(body.substring(start + 1, close), { known }, html = true))
            from = close
        }
        return out.append(pageText(body.substring(from), known)).toString()
    }

    private const val DATA_BLOCK = "<script type=\"application/json\""

    /** [PAGE_TEXT]'s swaps, as [SWAPS] orders them. */
    private val PAGE_SWAPS: List<Swap> = SWAPS.filter { it.name in PAGE_TEXT }

    /** [text], the page's own, with [PAGE_TEXT]'s sentences in the phone's words: looked for alone, never every
     * swap's words (a page's scripts and styles are most of a megabyte, read once a sentence). */
    private fun pageText(text: String, facts: Facts): String {
        var said = text
        for (swap in PAGE_SWAPS) {
            val computer = PyText.escape(swap.computer)
            if (computer !in said) continue
            val words = swap.words(facts) ?: continue
            said = said.replace(computer, PyText.escape(words))
        }
        return said
    }

    /**
     * The Journal's outcome of a lookup, in the phone's words for [facts]:
     * - one whose match met an Ultimate Guitar catalogue holding nothing (its match stage's [MatchStage.EMPTY], said
     *   as the lookup ran) waits, and says first that the catalogues are missing and how to get them, never a miss;
     * - one that kept no sheet (its sheet stage not done), waiting or not on the sites, on a phone holding nothing of
     *   iReal Pro's forum's index, says last that the forum wasn't asked ([IREAL_UNASKED]).
     */
    fun outcome(job: Job, outcome: Outcome, facts: Facts): Outcome {
        if (outcome.tone != "waiting" && outcome.tone != "missing") return outcome
        var reason = outcome.reason
        if (outcome.tone == "waiting" && job.stages.any { it.name == "match" && MatchStage.EMPTY in it.detail }) {
            reason = if (reason.isEmpty()) NO_INDEX else "$NO_INDEX $reason"
        }
        if (!facts.holds("ireal") && job.stages.any { it.name == "sheet" && it.state != Job.DONE }) {
            reason = if (reason.isEmpty()) IREAL_UNASKED else "$reason $IREAL_UNASKED"
        }
        return if (reason == outcome.reason) outcome else outcome.copy(reason = reason)
    }

    /** `/api/search`'s answer for [query] on the phone: an artist UG may name by number alone (`unseen`) gets the
     * phone's way, `said`, which the page draws in place of the computer's; its `hint` the same words. */
    fun search(answer: JsonObject, query: String): JsonObject {
        val out = LinkedHashMap(answer)
        // iReal Pro's forum, which search_routes.py marks only once its index holds anything: on the phone, a mark
        // that says it holds none, as the other sites' empty ones say
        val looked = answer["looked"] as? JsonArray
        if (looked != null && looked.none { (it as? JsonObject)?.get("source") == JsonPrimitive("ireal") }) {
            out["looked"] = JsonArray(looked + JsonObject(linkedMapOf(
                "source" to JsonPrimitive("ireal"), "name" to JsonPrimitive("iReal Pro"),
                "state" to JsonPrimitive("empty"), "label" to JsonPrimitive("iReal Pro: empty"),
                "detail" to JsonPrimitive(IREAL_EMPTY))))
        }
        val unseen = answer["unseen"] as? JsonObject
        if (unseen != null) {
            val said = unseenSaid(query)
            out["unseen"] = JsonObject(LinkedHashMap(unseen).apply { put("said", JsonPrimitive(said)) })
            if (answer["hint"] is JsonPrimitive && (answer["hint"] as JsonPrimitive).isString) out["hint"] = JsonPrimitive(said)
        }
        return JsonObject(out)
    }

    /** The App's words ([Words]) for the phone of [database]: its [Facts] read once an answer holds a swap's words,
     * at [clock]'s time. */
    class Speaker(private val database: Database, private val clock: () -> Instant = Instant::now) : Words {
        private fun facts(): Facts = database.read { db -> Facts.of(db, clock()) }

        override fun said(body: String, html: Boolean): String =
            if (html) html(body, ::facts) else json(body, ::facts)

        /** [PhoneWords.outcome] with this phone's facts now. */
        fun outcome(job: Job, outcome: Outcome): Outcome = PhoneWords.outcome(job, outcome, facts())

        /** [PhoneWords.printed] with this phone's facts now, read once a line holds a swap's words. */
        fun printed(job: Job, line: String): String = PhoneWords.printed(job, line, ::facts)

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
