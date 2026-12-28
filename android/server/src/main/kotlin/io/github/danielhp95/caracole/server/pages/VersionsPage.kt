package io.github.danielhp95.caracole.server.pages

import io.github.danielhp95.caracole.core.config.RankPolicy
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.keys.SafeName
import io.github.danielhp95.caracole.core.library.Kept
import io.github.danielhp95.caracole.core.library.Overrides
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.library.Versions
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.py.PyFormat
import io.github.danielhp95.caracole.core.py.PyUrl
import io.github.danielhp95.caracole.core.ug.SheetVersion
import io.github.danielhp95.caracole.core.ug.SheetVersions
import io.github.danielhp95.caracole.mirror.Mirror
import io.github.danielhp95.caracole.server.http.LibraryName
import io.github.danielhp95.caracole.server.http.MessagePage
import io.github.danielhp95.caracole.server.http.Parts
import io.github.danielhp95.caracole.server.http.Refused
import io.github.danielhp95.caracole.server.http.Response
import io.github.danielhp95.caracole.server.jobs.Command
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.JobCommands
import io.github.danielhp95.caracole.server.jobs.Status
import io.github.danielhp95.caracole.server.pages.Choices.quote
import io.github.danielhp95.caracole.server.routes.lookup.LookupForms
import io.github.danielhp95.caracole.server.routes.search.Looked
import io.github.danielhp95.caracole.viewer.render.RenderNames

/** What the song opens with now, as its tile says it (versions_routes._Now): its name, a line under it, the letters of the
 * site it is from ("" for none), its viewer page beside the songs, and whether it is the auto-chords sheet. */
internal class OpensNow(val name: String, val said: String, val letters: String, val page: String, val auto: Boolean = false)

/**
 * What a versions page or post names (versions_routes._Asked): the song, the viewer it came from (its library path;
 * a post by song, the song's sheet.html) and its folder (as a quoted address), the version (null for Let caracole
 * pick), every version, what the song's sheet is now ([theOne]), the song's `[pin]` tabs that
 * choose its sheet ([sheetPins], those `caracole versions --clear` takes out) and every one it has ([pins]), the tabs
 * under `[block]`, the viewer Back to the sheet opens ([back]), the versions a keep may still keep ([toKeep]), and why
 * nothing is asked for it, an ignored song ([ignored]).
 */
internal class VersionsAsked(val song: SongRow, val sheet: String, val folder: String, val version: SheetVersion?,
                             val versions: List<SheetVersion>, val theOne: OpensNow?, val sheetPins: List<Long>,
                             val pins: List<Long>, val blocked: Set<Long>, val back: String,
                             val toKeep: List<SheetVersion>, val ignored: String?) {
    val pinned: Boolean get() = sheetPins.isNotEmpty()
}

/**
 * caracole serve's versions page on the phone (web/versions_routes.py), in its words: one of Ultimate Guitar's chords
 * versions of a song's sheet, made the one, kept beside the sheet, or the song taken back to caracole's pick. The
 * page is the server's own, with no script, its one form posting with the form token; with `&job=`, how the request
 * goes, read again from the song's state once it is done, never from the command's exit.
 *
 * A viewer is the library's where caracole wrote it, on the phone or on the computer ([Choices.written]): a path of any
 * other names no sheet (404).
 */
internal object VersionsPage {
    /** versions_routes.DOINGS: the versions page's. */
    val DOINGS = listOf("choose", "keep", "clear")

    /** versions_routes.TABLESS: what names no version. */
    val TABLESS = setOf("clear", "keep-more")

    /** versions_routes.MAX_TAB: digits (UG's tab ids are seven or eight). */
    const val MAX_TAB = 12

    private val NO_SHEET get() = Refused(404, "Not found", "No such sheet in the library.")

    /** songs.SHEET_OUTPUTS' viewers: render.HUMAN_OUTPUTS[2] and AUTO_OUTPUTS[2]. */
    private val VIEWERS = setOf(RenderNames.HUMAN_OUTPUTS[2], RenderNames.AUTO_OUTPUTS[2])

    private val SOURCES = mapOf("lacuerda" to ("LaCuerda's sheet" to "LC"), "auto" to ("Auto chords" to ""))

    // --- what a page or a post names ------------------------------------------------------------------------------

    /** _a_tab: Refused (400) when [doing] names a version and [tab] names no UG tab. */
    fun aTab(tab: String, doing: String) {
        if (doing !in TABLESS && !Choices.digits(tab, MAX_TAB)) {
            throw Refused(400, "Not a version", "The address names no version of Ultimate Guitar's.")
        }
    }

    /** web.app.version_page_tab: the UG tab of a kept version's viewer page by its name ("version-39144.html"). */
    fun versionPageTab(name: String): String? =
        SheetVersions.tabOf(name)?.takeIf { SheetVersions.versionNames(it).third == name }

    /**
     * _asked: the song a viewer's library path names, as caracole wrote that viewer for it (the phone, or the computer in
     * the pages of [mirror]), and its version [tab] (none for clear); [job], the request its page follows; Refused. What
     * was asked for may have put the viewer it was asked from away: a version's, once it is the one (its viewer is
     * sheet.html then); an auto sheet's, once a version is kept as the sheet; sheet.html, once no pin chooses it and
     * caracole has no pick. The page still says how that went, and leads to the sheet there is.
     */
    fun asked(db: Db, readOverrides: () -> Overrides, rank: RankPolicy, sheet: String, tab: String, doing: String,
              mirror: Mirror?, job: Job? = null): VersionsAsked {
        aTab(tab, doing)
        val parts = sheet.split('/')
        if (parts.size < 2 || parts.any { it == "" || it == "." || it == ".." } ||
            !(parts.last() in VIEWERS || versionPageTab(parts.last()) != null)) {
            throw NO_SHEET
        }
        val overrides = readOverrides()
        val pageTab = versionPageTab(parts.last())
        val folder = parts.dropLast(1)
        val songs = Choices.songsInFolder(db, folder)
        val viewed = songs.firstOrNull { Choices.written(db, it, parts.last(), mirror) }
        val song = viewed ?: songs.firstOrNull { s ->
            job?.key == s.key ||
                pageTab != null && SheetVersions.inLibrary(db, s.id, rank).any { it.tabId == pageTab && it.chosen }
        } ?: throw NO_SHEET
        return of(db, overrides, rank, song, tab, doing, sheet, folder.joinToString("/") { quote(it) },
                  if (viewed != null) sheet else null, opens = true)
    }

    /** _asked_song: the song a post names by its id (the library page's card), and its version [tab]; Refused. */
    fun askedSong(db: Db, overrides: Overrides, rank: RankPolicy, song: SongRow, tab: String, doing: String): VersionsAsked {
        val folder = SafeName.songFolder(song.artist, song.title).toList()
        val sheet = (folder + SheetVersions.SHEET_PAGE).joinToString("/")
        return of(db, overrides, rank, song, tab, doing, sheet, folder.joinToString("/") { quote(it) }, sheet)
    }

    /** _of: what a page or a post names once its song is found, [back] null for the sheet it opens with now; Refused for
     * a [tab] that is none of the song's versions (404), or one it had before its match changed (409, but the one you
     * choose, which changed it), its page leading to [back] where that is a viewer caracole wrote ([opens]). */
    private fun of(db: Db, overrides: Overrides, rank: RankPolicy, song: SongRow, tab: String, doing: String,
                   sheet: String, folder: String, back: String?, opens: Boolean = false): VersionsAsked {
        val versions = SheetVersions.inLibrary(db, song.id, rank)
        // Your pin is a new match, and Ultimate Guitar's versions are its own only once a page of theirs is read: until
        // then the one you chose, and the sheet, are among those the match before found
        val held = SheetVersions.inLibrary(db, song.id, rank, stale = true)
        val theOne = theOne(db, song.id, held)
        val leads = back ?: theOne?.let { "${sheet.substringBeforeLast('/')}/${it.page}" }.orEmpty()
        val songPins = overrides.pin[song.key].orEmpty()
        val sheetPins = SheetVersions.sheetPins(db, song.id, songPins)
        val toKeep = SheetVersions.mayKeep(db, song.id, versions, overrides.block)
        val version = if (doing in TABLESS) null else versions.firstOrNull { it.tabId == tab } ?: run {
            val before = held.firstOrNull { it.tabId == tab }
            if (before != null && doing == "choose" && tabNumber(before) in songPins) return@run before
            val title = Normalize.cleanTitle(song.title)
            if (before != null) {
                throw Refused(409, "Fetch it first", "Ultimate Guitar's versions of $title are read again at its next " +
                                  "fetch. Fetch it on its card, then choose.",
                              link = "/#song=${song.id}" to "Back to the song")
            }
            val link = if (opens) leads(song, leads) else null
            throw Refused(404, "That version is gone", "Ultimate Guitar doesn't have it any more." +
                              if (link != null) " Your own sheet of $title is still here." else "", link = link)
        }
        return VersionsAsked(song, sheet, folder, version, versions, theOne, sheetPins, songPins, overrides.block, leads,
                             toKeep, LookupForms.ignored(song, overrides))
    }

    /** _leads: the way on from a page that turns one down: the song's sheet, its viewer [back]; null where it keeps none. */
    fun leads(song: SongRow, back: String): Pair<String, String>? =
        if (back.isEmpty()) null else "/${quote(back)}" to "Open ${Normalize.cleanTitle(song.title)}"

    /** _the_one: the song's sheet now: its UG version, else the site or the auto-chords sheet it is; null for a song
     * that keeps no sheet. */
    private fun theOne(db: Db, songId: Long, versions: List<SheetVersion>): OpensNow? {
        versions.firstOrNull { it.chosen }?.let { return OpensNow(name(it), rated(it), "UG", SheetVersions.SHEET_PAGE) }
        val files = Kept.keptFiles(db, songId).associateBy { it.name }
        files[RenderNames.HUMAN_SHEET]?.let { file ->
            val provider = Versions.get(db, file.versionId)?.provider.orEmpty()
            val (name, letters) = SOURCES[provider] ?: ("$provider's sheet" to "")
            return OpensNow(name, "", letters, SheetVersions.SHEET_PAGE)
        }
        if (RenderNames.AUTO_SHEET !in files) return null
        val (name, letters) = SOURCES.getValue("auto")
        return OpensNow(name, "", letters, RenderNames.AUTO_OUTPUTS[2], auto = true)
    }

    private fun tabNumber(v: SheetVersion): Long? = v.tabId.toLongOrNull()

    /** _cant: why [doing] can't be done for what the page names, in one sentence; null when it can. */
    fun cant(doing: String, asked: VersionsAsked): String? {
        val v = asked.version
        if (doing == "clear") {
            return if (asked.pinned) null else "caracole picks ${asked.song.display}'s version already."
        }
        if (doing == "keep-more") {
            return if (asked.toKeep.isNotEmpty()) null else "Nothing left to keep of ${asked.song.display}: every " +
                "version is here, or can't be."
        }
        checkNotNull(v)
        if (v.gone) return "Ultimate Guitar doesn't have it any more."
        if (tabNumber(v)?.let { it in asked.blocked } == true && !v.chosen) {
            return "It's under [block] in overrides.toml, so caracole never uses it. Take it out of there first."
        }
        if (v.chosen && (doing == "choose" || (doing == "keep" && v.kept))) return "It's your default already."
        if (doing == "keep" && v.kept) return "You have it already, beside your default."
        return null
    }

    /** _steps: the command [doing] queues, `caracole versions` (web/jobs.py's version_steps). */
    fun steps(doing: String, asked: VersionsAsked): List<Command> {
        val song = asked.song
        val tab = asked.version?.tabId
        return JobCommands.versionSteps(song.artist, song.title, keep = tab.takeIf { doing == "keep" },
                                        choose = tab.takeIf { doing == "choose" }, keepMore = doing == "keep-more")
    }

    /** _runs: whether the job runs these commands (another request of the song's may have joined it). */
    fun runs(job: Job, steps: List<Command>): Boolean {
        val held = job.steps.map { it.args }.toSet()
        return steps.all { it.args in held }
    }

    /** _query: the page's own address for [doing], with its [job]. */
    fun query(doing: String, asked: VersionsAsked, job: Int? = null): String {
        val fields = mutableListOf("sheet" to asked.sheet, "tab" to (asked.version?.tabId ?: ""), "do" to doing)
        if (job != null) fields += "job" to job.toString()
        return PyUrl.urlencode(fields)
    }

    /** A post's job's title. */
    fun title(doing: String, song: SongRow): String = when (doing) {
        "choose" -> "Choose a version: ${song.display}"
        "keep" -> "Keep a version of ${song.display}"
        "clear" -> "Let caracole pick the version of ${song.display}"
        else -> "Fetch the other versions of ${song.display}"
    }

    // --- the page -------------------------------------------------------------------------------------------------

    /** _name: "Version 3", or its tab for one UG gives no number. */
    private fun name(v: SheetVersion): String =
        if (v.number != null && v.number != 0) "Version ${v.number}" else "Tab ${v.tabId}"

    /** _rated: "★ 4.86 · 408 votes", rounded as the card and the sheet's own list round it, and "New", their word, for a
     * version nobody rated yet (Ultimate Guitar says 0, of 0 votes). */
    private fun rated(v: SheetVersion): String {
        val rating = v.rating
        val votes = (v.votes ?: 0).toLong()
        if (rating == null || votes == 0L) return "New"
        return "★ ${PyFormat.fixed(rating, 2)} · ${Looked.grouped(votes)} vote${if (votes == 1L) "" else "s"}"
    }

    private val DOES = mapOf("choose" to ("Make it the default" to "check"), "keep" to ("Keep this version" to "download"),
                             "clear" to ("Let caracole pick" to "undo"))
    private val TELLS = mapOf(
        "choose" to "The song, its PDF and your songbooks open with the default.",
        "keep" to "It's fetched once from Ultimate Guitar and stays beside your default.",
        "clear" to "Your choice goes, and the song opens with the version caracole ranks first.",
    )
    private val RUNNING = mapOf("choose" to "Fetching it from Ultimate Guitar", "keep" to "Fetching it from Ultimate Guitar",
                                "clear" to "Picking again")
    private val DONE = mapOf("choose" to TELLS.getValue("choose"),
                             "keep" to "It's beside your default now, under the sheet's versions.",
                             "clear" to "caracole picks the version again.")
    private const val GOES_ON = "You can go back to the sheet. It goes on by itself."

    /** _body: the page of [doing] for what [asked] names: the version, its one button, which carries [csrf] (or why it
     * has none), and what the song opens with now; while [job], the request it follows, runs, a bar along the version's
     * tile and no button; once it is over, what it came to, read from [db] again. The library is named as [name]; a
     * version's page may be the computer's, of [mirror]. */
    fun page(db: Db, doing: String, asked: VersionsAsked, job: Job?, csrf: String, name: LibraryName,
             mirror: Mirror?): Response {
        val song = asked.song
        val v = asked.version
        val now = asked.theOne
        val running = job != null && job.active
        val kept = if (doing == "keep") keptPage(db, asked, mirror) else null
        val (did, went) = if (job != null && !running) cameTo(doing, asked, job, kept) else false to ""
        val waits = if (job != null && job.state != Job.QUEUED) RUNNING.getValue(doing) else "Waiting for its turn"
        val said = mutableListOf(Parts.who(song.artist, Normalize.cleanTitle(song.title)))
        if (v != null) {
            var state = ""
            var page = if (v.page != null && v.kept && !v.chosen) "/${asked.folder}/${quote(v.page!!)}" else ""
            if (v.chosen) {
                state = "Default"
                page = if (now != null) "/${asked.folder}/${quote(now.page)}" else ""
            } else if (did || v.kept) {
                state = if (doing == "keep") "Kept" else ""
            }
            val end = Parts.mark("UG") + when {
                running -> Parts.bar()
                state.isNotEmpty() -> Parts.state(state)
                page.isNotEmpty() -> Parts.to()
                else -> ""
            }
            val tile = Parts.tile("sheet", name(v), if (running) waits else rated(v), end, href = page,
                                  cls = if (state.isNotEmpty()) "on" else "")
            val note = v.note?.takeIf { it.isNotEmpty() }?.let { "<p class=\"quote\">${Parts.esc(it)}</p>" }.orEmpty()
            said += Parts.section("This version", Parts.tiles(tile), note)
        }
        val why = cant(doing, asked) ?: asked.ignored
        if (went.isNotEmpty()) said += went
        val made = if (did) made(doing, asked, kept) else ""
        if (made.isNotEmpty()) {
            said += Parts.wide(if (doing == "keep") "Open this version" else "Open the sheet", "sheet", href = made)
        } else if (why == null && !running) {
            val (words, ico) = DOES.getValue(doing)
            said += Parts.form("/versions/$doing", listOf("csrf" to csrf, "sheet" to asked.sheet, "tab" to (v?.tabId ?: "")),
                               Parts.wide(words, ico))
        }
        if (now != null && !(v != null && v.chosen)) {
            val alone = running && v == null  // nothing but the default's own tile to say it on
            val end = (if (now.letters.isNotEmpty()) Parts.mark(now.letters) else "") + if (alone) Parts.bar() else Parts.to()
            said += Parts.section("Your default now", Parts.tiles(Parts.tile(
                "sheet", now.name, if (alone) waits else now.said, end, href = "/${asked.folder}/${quote(now.page)}",
                cls = if (now.auto) "auto" else "")))
        }
        said += Parts.lead(when {
            running -> GOES_ON
            did -> DONE.getValue(doing)
            why != null -> why
            else -> TELLS.getValue(doing)
        })
        return MessagePage.answer(200, MessagePage.html("Another version · ${song.display}", said.joinToString("\n"), name,
                                                        heading = "Another version", close = "/${quote(asked.back)}",
                                                        head = Choices.refresh(job)))
    }

    /** _came_to: whether a request that is over did what it was for (a keep, the version's page [kept]), and, if it
     * didn't, a box that says so, which leads to what it printed. */
    private fun cameTo(doing: String, asked: VersionsAsked, job: Job, kept: String?): Pair<Boolean, String> {
        val output = "/${Status.detailsHref(job.id)}"
        if (job.state != Job.DONE) return false to Parts.stopped(job.state, Choices.lastLine(job), output)
        val see = "See what it did"
        fun notDone(name: String, why: String = see, ico: String = "info") =
            false to Parts.rows(Parts.row(ico, name, why, href = output, cls = if (ico == "clock") "" else "failed"))
        // caracole get exits 0 on a block, a spent budget or the hour's cap, the sheet as it was: what the job did is
        // the song's state, read again, never the command's exit.
        if (doing == "clear") return if (asked.pinned) notDone("Your choice is still there") else true to ""
        val v = checkNotNull(asked.version)
        if (doing == "keep") {
            return if (kept != null) true to "" else notDone("Not kept", stageDetail(job, "version").ifEmpty { see })
        }
        if (v.chosen) return true to ""
        val why = stageDetail(job, "sheet")
        if (tabNumber(v)?.let { it in asked.pins } == true) {
            return notDone("Noted, but not the default yet", why.ifEmpty { "The next fetch makes it the default" }, "clock")
        }
        return notDone("Still not the default", why.ifEmpty { see })
    }

    /** _kept_page: the kept version's page, once caracole wrote it. */
    private fun keptPage(db: Db, asked: VersionsAsked, mirror: Mirror?): String? =
        SheetVersions.versionNames(checkNotNull(asked.version).tabId).third
            .takeIf { Choices.written(db, asked.song, it, mirror) }

    /** _made: the address of what a request that did its work made: the sheet the song opens with now ("" for one that
     * keeps none, its choice gone and nothing to pick), or the version kept beside it, its page [kept]. */
    private fun made(doing: String, asked: VersionsAsked, kept: String?): String {
        val page = (if (doing == "keep") kept else asked.theOne?.page) ?: return ""
        return "/${asked.folder}/${quote(page)}"
    }

    /** _stage_detail: what the job's stage [stage] said when it ended, when it ended skipped or failed ("" else). */
    private fun stageDetail(job: Job, stage: String): String {
        val s = job.stages.firstOrNull { it.name == stage } ?: return ""
        return if (s.state == Job.SKIPPED || s.state == Job.FAILED) Py.strip(s.detail).trimEnd('.') else ""
    }
}
