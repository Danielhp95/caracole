package io.github.danielhp95.caracole.server.pages

import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.inbox.HarmonicaFile
import io.github.danielhp95.caracole.core.inbox.HarmonicaFiles
import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.library.Kept
import io.github.danielhp95.caracole.core.library.Overrides
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.py.PyRe
import io.github.danielhp95.caracole.core.py.PyText
import io.github.danielhp95.caracole.mirror.Mirror
import io.github.danielhp95.caracole.server.http.LibraryName
import io.github.danielhp95.caracole.server.http.MessagePage
import io.github.danielhp95.caracole.server.http.Parts
import io.github.danielhp95.caracole.server.http.Refused
import io.github.danielhp95.caracole.server.http.Response
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.JobCommands
import io.github.danielhp95.caracole.server.jobs.Status
import io.github.danielhp95.caracole.server.pages.Choices.quote
import io.github.danielhp95.caracole.server.routes.lookup.LookupForms
import io.github.danielhp95.caracole.viewer.harptab.HarpTabs
import io.github.danielhp95.caracole.viewer.harptab.Notation
import io.github.danielhp95.caracole.viewer.harptab.Reading
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.io.File

/**
 * What a page of a harmonica tab's readings or a post names (harmonica_routes._Asked): the song, the tab's page (its
 * library path) and its folder (quoted), the tab, its text, how overrides.toml has it read ([pin], null for caracole's
 * guess), how it is read now, and why nothing is asked for it, an ignored song ([ignored]).
 */
internal class HarmonicaAsked(val song: SongRow, val page: String, val folder: String, val tab: HarmonicaFile,
                              val text: String, val pin: JsonElement?, val now: Reading, val ignored: String?) {
    /** The tab's page, as an address of the server's. */
    val href: String get() = "/$folder/${quote(page.substringAfterLast('/'))}"
}

/**
 * caracole serve's page of how a harmonica tab is read, on the phone (web/harmonica_routes.py), in its words: the
 * ways caracole weighs for it, best first (HarpTabs.readings), a tile each with how many notes fit and Use, which pins
 * it in overrides.toml's `[harmonica]`, harptabs.com's own notation among them, and Let caracole choose for a pinned
 * tab; with `&job=`, how the request goes, read again from the overrides once it is done.
 */
internal object HarmonicaPage {
    /** harmonica_routes.COMMAND: the command a post queues. */
    const val COMMAND = "harmonica"

    private val NO_TAB get() = Refused(404, "Not found", "No such harmonica tab in the library.")
    private val NOT_A_READING get() =
        Refused(400, "Not a reading", "Read how? The form names no notation we know.")

    /** harmonica_cmd.SOURCES: where a reading came from, in words. */
    val SOURCES = mapOf("legend" to "from the tab's own legend", "pinned" to "as you set it", "guessed" to "guessed")

    // --- what a page or a post names ------------------------------------------------------------------------------

    /** _reading: the reading a form posts, a notation's name, "legend", or a table as JSON (HarpTabs.checkSpec's);
     * Refused (400) else. */
    fun reading(text: String): JsonElement {
        val spec: JsonElement = if (text.startsWith("{")) {
            try {
                PyJson.loads(text)
            } catch (_: PyJson.DecodeError) {
                throw NOT_A_READING
            }
        } else {
            JsonPrimitive(text)
        }
        try {
            HarpTabs.checkSpec(spec)
        } catch (_: IllegalArgumentException) {
            throw NOT_A_READING
        }
        return spec
    }

    /** harmonica_cmd.tab_text: the tab's text as the library holds it (read without following a link, its bytes
     * decoded with replacement), or null when it can't be read. */
    fun tabText(db: Db, libraryDir: File, song: SongRow, tab: HarmonicaFile): String? {
        val kept = Kept.keptFiles(db, song.id).firstOrNull { it.name == tab.name } ?: return null
        val bytes = Choices.readRegular(File(libraryDir, kept.path)) ?: return null
        return PyText.utf8(bytes, replace = true)
    }

    /** _asked: the song and the harmonica tab a page's library path names, as caracole wrote that page for it (the
     * phone, or the computer in the pages of [mirror]); Refused (404) for anything else. */
    fun asked(db: Db, readOverrides: () -> Overrides, libraryDir: File, page: String, mirror: Mirror?): HarmonicaAsked {
        val parts = page.split('/')
        if (parts.size != 3 || parts.any { it == "" || it == "." || it == ".." } ||
            PyRe.fullmatch(HarmonicaFiles.PAGE, parts.last()) == null) {
            throw NO_TAB
        }
        val overrides = readOverrides()
        val song = Choices.songsInFolder(db, parts.dropLast(1))
            .firstOrNull { Choices.written(db, it, parts.last(), mirror) } ?: throw NO_TAB
        val tab = HarmonicaFiles.of(db, song.id).firstOrNull { it.page == parts.last() }
            ?: throw NO_TAB
        val text = tabText(db, libraryDir, song, tab) ?: throw NO_TAB
        val pin = overrides.harmonica[song.key]?.get(tab.name)
        val notation: Notation? = pin?.let {
            try {
                HarpTabs.pinned(it, text)
            } catch (_: IllegalArgumentException) {
                null
            }
        }
        val now = HarpTabs.parse(text, tab.harp, notation).reading
        return HarmonicaAsked(song, page, parts.dropLast(1).joinToString("/") { quote(it) }, tab, text, pin, now,
                              LookupForms.ignored(song, overrides))
    }

    /** Whether [job] is a request of this page's: the tab's reading (its key's prefix), `caracole harmonica`. */
    fun ofPage(job: Job, asked: HarmonicaAsked): Boolean =
        job.key.startsWith("${JobCommands.READING}${asked.song.key}:${asked.tab.name}:") &&
            job.steps.isNotEmpty() && job.steps[0].args.firstOrNull() == COMMAND

    // --- the page -------------------------------------------------------------------------------------------------

    private fun isText(spec: JsonElement): Boolean = spec is JsonPrimitive && spec.isString

    /** A reading as a form posts it: a notation's name as it is, a table as `json.dumps(spec, ensure_ascii=False)`. */
    fun posted(spec: JsonElement): String = if (isText(spec)) (spec as JsonPrimitive).content else PyJson.dumps(spec)

    /** _fits: how much of the tab a reading explains as notes a harmonica plays (its Q), in tenths of its notes. */
    private fun fits(q: Double): String = when {
        q >= .995 -> "Every note fits"
        q < .005 -> "No note fits"
        else -> "${(q * 10 + .5).toInt().coerceIn(1, 9)} of 10 notes fit"
    }

    /** _body: the ways to read the tab, best first, a tile each: how it writes a hole blown and one drawn, how many
     * notes fit, and Use, which pins it (its form carrying [csrf]); the one it is read by now in green. With one pinned,
     * a row that takes the pin out. While a request waits or runs ([job], the one the page follows, if any), the reading
     * it is for says so, caracole's own best for one that takes the pin out. The library is named as [name]. */
    fun page(asked: HarmonicaAsked, job: Job?, csrf: String, name: LibraryName): Response {
        val song = asked.song
        val tab = asked.tab
        val listed = HarpTabs.readings(asked.text, tab.harp).toMutableList()
        val specs = listed.map { HarpTabs.specOf(it) }.toMutableList()
        val best = specs[0]
        val current = asked.pin ?: best
        if (asked.pin != null && asked.pin !in specs) {  // a pin of yours caracole weighs no candidate for
            listed.add(0, asked.now)
            specs.add(0, asked.pin)
        }
        val signs = JsonPrimitive("signs")
        if (signs !in specs) {  // harptabs.com's own key, always offered: a reading alike, but less common, took its place
            listed += HarpTabs.parse(asked.text, tab.harp, HarpTabs.pinned(signs, asked.text)).reading
            specs += signs
        }
        val running = job != null && job.active
        var wanted = if (running) job!!.key else ""
        if (wanted == key(asked, null)) wanted = key(asked, best)
        val waits = if (job?.state == Job.QUEUED) "Waiting for its turn" else "Reading it this way"
        val tiles = listed.zip(specs).map { (reading, spec) ->
            val said = listOf(fits(reading.q), reading.others()).filter { it.isNotEmpty() }.joinToString(" · ")
            when {
                key(asked, spec) == wanted -> Parts.tile("harmonica", reading.written(), waits, Parts.bar())
                spec == current -> Parts.tile("harmonica", reading.written(), said, Parts.state("Now"), cls = "on")
                else -> Parts.tile("harmonica", reading.written(), said, if (running || asked.ignored != null) "" else Parts.form(
                    "/harmonica/pin", listOf("csrf" to csrf, "page" to asked.page, "as" to posted(spec)),
                    "<button class=\"btn\" type=\"submit\">Use</button>"))
            }
        }
        val said = mutableListOf(
            Parts.who(song.artist, Normalize.cleanTitle(song.title)),
            Parts.lead("People write harmonica tabs in different ways. If the notes look wrong, try another."),
            if (job != null && !running) cameTo(asked, job) else "",
            Parts.section("Ways to read it", Parts.tiles(tiles), held = "best first"),
        )
        if (running) {
            said += Parts.lead("You can go back to the tab. It goes on by itself.")
        } else if (asked.ignored != null) {
            said += Parts.lead(asked.ignored)
        } else if (asked.pin != null) {
            said += Parts.form("/harmonica/clear", listOf("csrf" to csrf, "page" to asked.page), Parts.rows(Parts.row(
                "undo", "Let caracole choose", "It takes the one that fits best", submit = "clear" to "1")))
        }
        return MessagePage.answer(200, MessagePage.html(
            "How it's read · ${song.display}", said.filter { it.isNotEmpty() }.joinToString("\n"), name,
            heading = "How it's read", close = asked.href, head = Choices.refresh(job)))
    }

    /** _came_to: a box that says a request that is over didn't do what it was for, the overrides read again; "" for one
     * that did: the tile it is read by now says it. */
    private fun cameTo(asked: HarmonicaAsked, job: Job): String {
        val output = "/${Status.detailsHref(job.id)}"
        if (job.state != Job.DONE) return Parts.stopped(job.state, Choices.lastLine(job), output)
        val cleared = "--clear" in job.steps[0].args
        if (cleared == (asked.pin == null)) return ""
        return Parts.rows(Parts.row("info", if (cleared) "Your choice is still there" else "It isn't read that way yet",
                                    "See what it did", href = output, cls = "failed"))
    }

    /** The command a post queues, its title, its label, and the reading its key names: `caracole harmonica --tab=…
     * --as=… [--symbol=…]` or `--clear`. */
    fun command(asked: HarmonicaAsked, spec: JsonElement?): Triple<String, String, List<String>> {
        val song = asked.song
        val tab = asked.tab
        if (spec == null) {
            return Triple("Let caracole read ${tab.name} of ${song.display}", "Choosing how to read it again",
                          listOf("--clear"))
        }
        val options = if (isText(spec)) {
            listOf("--as=${(spec as JsonPrimitive).content}")
        } else {
            val table = spec as JsonObject
            listOf("--as=${(table["as"] as? JsonPrimitive)?.content ?: "signs"}") +
                table.filterKeys { it != "as" }.map { (k, v) -> "--symbol=$k=${(v as JsonPrimitive).content}" }
        }
        return Triple("Read ${tab.name} of ${song.display} as you set it", "Reading the tab as you set it",
                      options)
    }

    /** The job's key: jobs.READING, the song's key, the tab, the reading as `json.dumps(spec, sort_keys=True,
     * ensure_ascii=False)` ("clear" for none), then jobs.MINE. */
    fun key(asked: HarmonicaAsked, spec: JsonElement?): String {
        val said = if (spec == null) "clear" else PyJson.dumps(spec, sortKeys = true)
        return "${JobCommands.READING}${asked.song.key}:${asked.tab.name}:$said${JobCommands.MINE}"
    }
}
