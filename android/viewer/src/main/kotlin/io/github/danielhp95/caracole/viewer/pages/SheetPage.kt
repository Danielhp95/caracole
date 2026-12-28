package io.github.danielhp95.caracole.viewer.pages

import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.py.PyStr
import io.github.danielhp95.caracole.core.py.PyText
import io.github.danielhp95.caracole.core.web.DownloadNames
import io.github.danielhp95.caracole.core.web.Inline
import io.github.danielhp95.caracole.viewer.ViewerAssets
import io.github.danielhp95.caracole.viewer.autochords.AutoSheet
import io.github.danielhp95.caracole.viewer.autochords.Heard
import io.github.danielhp95.caracole.viewer.chinese.Hanzi
import io.github.danielhp95.caracole.viewer.chinese.ViewerPinyin
import io.github.danielhp95.caracole.viewer.pages.internal.PageConstants
import io.github.danielhp95.caracole.viewer.pages.internal.PageData
import io.github.danielhp95.caracole.viewer.pages.internal.PageFrame
import io.github.danielhp95.caracole.viewer.pages.internal.PageHtml
import io.github.danielhp95.caracole.viewer.sheet.ChordRow
import io.github.danielhp95.caracole.viewer.sheet.Section
import io.github.danielhp95.caracole.viewer.sheet.Sheet
import io.github.danielhp95.caracole.viewer.sheet.SheetView
import io.github.danielhp95.caracole.viewer.sheet.Sheets
import io.github.danielhp95.caracole.viewer.sung.Sung
import io.github.danielhp95.caracole.viewer.theory.Key
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.math.BigInteger

/** page.build_viewer's arguments, in its order. [kinds] is render._kinds_data's: what else the song keeps to play
 * from, which the data holds right after its `versions`; [timed] render._timed_lyrics': the song's timed lyrics,
 * Lyrics.syncedLines' `(seconds, text)`, which the page matches to its lines (Sung, the data's `sung`); [heard] what
 * was heard in an auto sheet's audio and [shift] its lyrics' shift (`raw["lyrics_shift"]`, null for none), whose
 * chords the page plays along with the song (Sung.heardChords, the data's `heard`); [model] the model that heard an
 * auto sheet's chords, as its record names it (SheetHalf.chordModel), which its head's facts say: null, this
 * build's own. */
data class ViewerInputs(val cho: String, val key: String? = null, val keySource: String? = null, val transpose: Int = 0,
                        val start: String? = null, val pdf: String? = null, val export: Boolean = true,
                        val versions: JsonObject? = null, val guitar: List<String> = emptyList(),
                        val harmonica: List<JsonObject> = emptyList(), val pdfTraditional: String? = null,
                        val video: JsonObject? = null, val kinds: JsonObject? = null,
                        val timed: List<Pair<Double, String>> = emptyList(), val heard: Heard? = null,
                        val shift: Double? = null, val model: String? = null)

/** page._read_song: a sheet as its page shows it: the sheet read, the key of its shapes and where it came from in
 * words, and the data its block gives the script, which a caller may change before the page is written (book.py
 * takes the winds' data out of each song's). */
class ReadSong(val sheet: Sheet, val key: Key?, val origin: String?, val data: LinkedHashMap<String, JsonElement>)

/**
 * viewer/page.py: a sheet's page (sheet.html, and a kept version's page), byte for byte as `build_viewer` writes it
 * for the same inputs, and the page's frame book.py and harptab_page.py reuse (`_page`, `_read_song`, `_song_html`,
 * `facts_html`, `_footer`, `names_table`, `zh_attr`, `artist_line`, `pdf_line`, `_words`, `_CONTROLS`), each named after
 * Python's. Its HTML and constants are page.py's own, from data/caracole/viewer/page.json, which
 * tests/test_conformance_viewer_pages.py writes from the module; its stylesheets and scripts viewer/'s files, inlined
 * as page.py inlines them (ViewerAssets.Page.SHEET). A names table ([namesTable]) is `{"simplified": {name: as
 * shown}, "traditional": {…}}`, Hanzi.names'. build_version is Python's alone: the phone never embeds or compares it.
 */
object SheetPage {
    /** page.LIBRARY_PAGE: the library's index.html relative to a song's page. */
    val LIBRARY_PAGE: String get() = PageConstants.LIBRARY_PAGE

    /** page._CONTROLS: the bar, the settings and the chord card a songbook shares with a sheet. */
    val CONTROLS: String get() = PageConstants.CONTROLS

    /** build_viewer: the page of a ChordPro sheet as caracole writes it ([ViewerInputs] says each input). */
    fun build(i: ViewerInputs): String {
        val read = readSong(i.cho, i.key, i.keySource, i.transpose)
        val sheet = read.sheet
        val data = read.data
        data["start"] = i.start?.let(::JsonPrimitive) ?: JsonNull
        if (i.versions != null) data["versions"] = i.versions
        if (i.kinds != null) data["kinds"] = i.kinds
        if (i.video != null) data["video"] = i.video
        if (i.harmonica.isNotEmpty()) {
            data["harmonicaTabs"] = JsonArray(i.harmonica.map { tab -> JsonObject(tab.filterKeys { it != "harp" }) })
            val harps = i.harmonica.mapNotNull { pyInt(it["harp"]) }
            if (read.key != null && harps.isNotEmpty()) {
                // a harmonica takes no capo: the key the song sounds in
                val sounds = BigInteger.valueOf(read.key.tonic.toLong() + (sheet.capo ?: 0))
                data["harpTabs"] = JsonArray(harps.map { (it - sounds).mod(TWELVE).toInt() }.distinct().map(::JsonPrimitive))
            }
        }
        if (i.guitar.isNotEmpty()) {
            data["guitar"] = JsonArray(i.guitar.map(::JsonPrimitive))
            val clean = Normalize.cleanTitle(sheet.title)
            data["guitarDownload"] = JsonArray(i.guitar.map { JsonPrimitive(DownloadNames.downloadName(sheet.artist, clean, it)) })
        }
        if (i.heard != null) {
            // an auto sheet's chords heard, snapped to the beats, on the lyrics' clock: each one's time and its chord
            Sung.heardChords(sheet.chords, AutoSheet.snapToBeats(i.heard.chords, i.heard.beats), i.shift ?: 0.0)?.let {
                data["heard"] = JsonArray(it.map { (ms, c) ->
                    JsonArray(listOf(JsonPrimitive(ms), c?.let(::JsonPrimitive) ?: JsonNull))
                })
            }
        }
        // the last member: each timed line's time in ms and the drawn line it is sung on, or null; an auto sheet's chart
        // rows timed bar by bar among them
        var sung = if (i.timed.isNotEmpty()) Sung.lines(SheetView.drawnLines(sheet), i.timed) else null
        if (i.heard != null) sung = withChart(sheet, i.heard, i.shift ?: 0.0, i.timed, sung)
        sung?.let {
            data["sung"] = JsonArray(it.map { (ms, n) ->
                JsonArray(listOf(JsonPrimitive(ms), n?.let(::JsonPrimitive) ?: JsonNull))
            })
        }
        val title = sheet.title.ifEmpty { "Untitled" }
        val pageTitle = if (sheet.artist.isNotEmpty()) "$title · ${sheet.artist}" else title
        val names = namesTable("hanzi" in data, listOf(title, sheet.artist, pageTitle))
        val tuning = (data["tuningName"] as? JsonPrimitive)?.content
        val body = body(sheet, title, read.key, read.origin, i.pdf, tuning, export = i.export, guitar = i.guitar.isNotEmpty() && !listsGuitar(i.kinds),
                        names = names, pdfTraditional = i.pdfTraditional, credit = i.video != null, model = i.model) +
            Inline.jsonBlock("song", JsonObject(data)) +
            (if (names != null) Inline.jsonBlock("song-names", PageData.names(names)) else "") +
            PageConstants.RECORDING_PLACE // empty: the computer alone fills it, as it sends the page
        return page(pageTitle, body, ViewerAssets.styles(ViewerAssets.Page.SHEET),
                    ViewerAssets.scripts(ViewerAssets.Page.SHEET), names,
                    ViewerAssets.headScripts(ViewerAssets.Page.SHEET), media = true)
    }

    /** _with_chart: [sung] with an auto sheet's chart rows timed bar by bar (Sung.chartLines of [chartTiming]); [sung]
     * as it was where the layout run again doesn't write the sheet's rows. */
    private fun withChart(
        sheet: Sheet, heard: Heard, shift: Double, timed: List<Pair<Double, String>>, sung: List<Pair<Long, Int?>>?,
    ): List<Pair<Long, Int?>>? {
        val found = chartTiming(sheet, heard, shift, timed) ?: return sung
        return Sung.chartLines(sung, found.first, shift, found.second)
    }

    /** chart_timing: each of the sheet's lines of chords alone, its index among the lines the page draws
     * (SheetView.drawn) and the bars it stands for (AutoSheet.ChartRow), the layout run again over what was heard
     * (AutoSheet.chartRows), over the timed lyrics as it laid them out (on the audio's clock, the lyrics' plus [shift],
     * Python's round to the millisecond; none before 0), then over none; the first whose rows are the sheet's as
     * written, in order, and whether it was the whole song's chart (laid out over no timed line with words). Null
     * where neither writes the sheet's rows, or it writes none. */
    fun chartTiming(
        sheet: Sheet, heard: Heard, shift: Double, timed: List<Pair<Double, String>>,
    ): Pair<List<Pair<Int, List<Pair<Double, Double>>>>, Boolean>? {
        val writtenRows = SheetView.drawn(sheet).withIndex()
            .filter { it.value is ChordRow }.map { it.index to Sheets.written(it.value, sheet.chords) }
        val times = heard.chords.flatMap { listOf(it.start, it.end) } + heard.beats + heard.downbeats
        // a hearing no model gives (NaN, an infinity) is laid out by no rule both sides share
        if (writtenRows.isEmpty() || !times.all { it.isFinite() }) return null
        val laid = timed.map { (t, text) -> Py.round(t + shift, 3) to text }.filter { it.first >= 0 }
        for (lines in if (laid.isNotEmpty()) listOf(laid, emptyList()) else listOf(emptyList())) {
            val rows = AutoSheet.chartRows(heard.chords, heard.beats, heard.downbeats, lines)
            if (rows.map { plainChords(it.text) } == writtenRows.map { it.second }) {
                return writtenRows.zip(rows).map { (w, row) -> w.first to row.bars } to lines.none { it.second.isNotEmpty() }
            }
        }
        return null
    }

    /** page._CHORD_MARKUP's sub: [text] without its `[ch]` and `[/ch]`, left to right. */
    private fun plainChords(text: String): String {
        val out = StringBuilder()
        var i = 0
        while (i < text.length) {
            val tag = listOf("[ch]", "[/ch]").firstOrNull { text.startsWith(it, i) }
            if (tag != null) i += tag.length else out.append(text[i++])
        }
        return out.toString()
    }

    /** viewer_csp: the Content-Security-Policy a server sends with [page], a viewer caracole wrote: its own policy
     * with a sandbox, or one that runs and loads nothing for a page whose policy can't be read. */
    fun viewerCsp(page: ByteArray): String = PageFrame.viewerCsp(page)

    /** names_table: [texts] in either script, for a page whose sheet is Chinese ([chinese]); null for any other page,
     * or one whose names are the same in either script. */
    fun namesTable(chinese: Boolean, texts: List<String>): Map<String, Map<String, String>>? {
        if (!chinese) return null
        val found = Hanzi.names(texts.filter { it.isNotEmpty() })
        return if (found.values.any { it.isNotEmpty() }) found else null
    }

    /** zh_attr: ` data-zh="…"` on an element that shows [text], where [names] convert it; "" elsewhere. */
    fun zhAttr(text: String, names: Map<String, Map<String, String>>?): String = PageHtml.zhAttr(text, names)

    /** artist_line: the artist's line under a song's title, a link to the library page on their songs. */
    fun artistLine(artist: String, names: Map<String, Map<String, String>>? = null): String = PageHtml.artistLine(artist, names)

    /** byline: the artist and the version line on the head's second line. */
    fun byline(artist: String, names: Map<String, Map<String, String>>? = null): String = PageHtml.byline(artist, names)

    /** pdf_line: the links to the files beside a page, each (name, label, its twin in Traditional characters). */
    fun pdfLine(files: List<Triple<String, String, String?>>): String = PageHtml.pdfLine(files)

    /** written_script: "simplified" or "traditional", the characters a sheet's Chinese is written in; null for a
     * sheet in no Chinese. */
    fun writtenScript(cho: String): String? {
        val sheet = Sheets.parse(cho)
        if (!ViewerPinyin.isChinese(SheetView.drawnLines(sheet))) return null
        return if (Hanzi.writtenInTraditional(SheetView.writtenTexts(sheet))) "traditional" else "simplified"
    }

    /** is_chinese: whether a sheet's words are Chinese, as its page judges them. */
    fun isChinese(cho: String): Boolean = ViewerPinyin.isChinese(SheetView.drawnLines(Sheets.parse(cho)))

    /** _page: a whole page, [title] in its head with the icon, [styles], then [headScripts], the policy allowing them
     * and [scripts] by their hashes, and with [media] sound from the page's own server; [body]; then the scripts. */
    fun page(title: String, body: String, styles: List<String>, scripts: List<String>,
             names: Map<String, Map<String, String>>? = null, headScripts: List<String> = emptyList(),
             media: Boolean = false): String =
        PageFrame.page(title, body, styles, scripts, names, headScripts, media)

    /** _read_song: the sheet read, its key and where that came from, and its data, with `tuningName`, the tuning its
     * notes name (Sheets.splitPreamble, the PDF's rule), when they name one. */
    fun readSong(cho: String, key: String?, keySource: String?, transpose: Int): ReadSong {
        val sheet = Sheets.parse(cho)
        val chords = SheetView.chords(sheet)
        val (songKey, origin) = SheetView.songKey(sheet, chords, key, keySource)
        val data = PageData.data(sheet, chords, songKey, origin, transpose)
        Sheets.splitPreamble(PyStr.splitlines(cho)).tuning?.let { data["tuningName"] = JsonPrimitive(it) }
        return ReadSong(sheet, songKey, origin, data)
    }

    /** _song_html: what follows a song's header, on sheet.html and in a songbook alike; [suffix] tells a songbook's
     * songs apart ("-3"), [named] is what a songbook calls the song. */
    fun songHtml(sheet: Sheet, suffix: String = "", named: String = ""): String =
        PageHtml.songHtml(sheet, suffix, named)

    /** _sheet_html: the sheet as its page shows it (SheetView.shown): the notes before the song, then its sections. */
    fun sheetHtml(sheet: Sheet): String = PageHtml.sheetHtml(sheet)

    /** _preamble_html: the notes before the song, folded after their first two lines unless they are two or fewer;
     * [names] the sheet's chords. */
    fun preambleHtml(section: Section, names: List<String>): String = PageHtml.preambleHtml(section, names)

    /** _section_html: a section of the song, its label and its lines; [names] the sheet's chords. */
    fun sectionHtml(section: Section, names: List<String>): String = PageHtml.sectionHtml(section, names)

    /** GUITAR_STRINGS: the guitar's open strings, as the Tuning line names them for a sheet that names no tuning. */
    val GUITAR_STRINGS: String get() = PageHtml.GUITAR_STRINGS

    /** facts_html: the song's facts under its title, as HTML: where it has one, its Key, then its Capo and its Tuning
     * (a songbook's song's by [suffix], "-3"; for a sheet with no [chords], its Capo alone where it has one), then
     * what the sheet says of itself ([sheetFacts]): the [tempo] its notes state, the [model] that heard an auto
     * sheet's chords and, with [video], its video's place. No fact: "". */
    fun factsHtml(key: Key?, origin: String?, capo: Int, tuning: String?, chords: Boolean, suffix: String = "",
                  tempo: Int? = null, model: String? = null, video: Boolean = false): String =
        PageHtml.factsHtml(key, origin, capo, tuning, chords, suffix, tempo, model, video)

    /** sheet_facts: a sheet's tempo, its model (an auto sheet's: [model], else this build's own) and whether its
     * video has a place ([credit]), as [factsHtml] takes them. */
    fun sheetFacts(sheet: Sheet, model: String? = null, credit: Boolean = false): Triple<Int?, String?, Boolean> =
        PageHtml.sheetFacts(sheet, model, credit)

    /** _footer: [links] to the files beside the page, chords-db's credit and licence, a word on privacy. */
    fun footer(links: String): String = PageHtml.footer(links)

    /** _words: [text] cut where a line may wrap. */
    fun words(text: String): List<String> = PageHtml.words(text)

    /** _glued: whether a chord between [before] and [after], the nearest texts either side of it, sits inside a word. */
    fun glued(before: String, after: String): Boolean = PageHtml.glued(before, after)

    /** _body: the page's header (its ‹, named Library, the title, the artist, the version line, the song's facts),
     * the song, the footer, and the controls; [tuning] the one the sheet's notes name. */
    private fun body(sheet: Sheet, title: String, key: Key?, origin: String?, pdf: String?, tuning: String?,
                     export: Boolean, guitar: Boolean, names: Map<String, Map<String, String>>?, pdfTraditional: String?,
                     credit: Boolean, model: String?): String {
        val pdfLink = if (!pdf.isNullOrEmpty()) pdfLine(listOf(Triple(pdf, "PDF", pdfTraditional))) else ""
        val controls = if (export) PageConstants.SHEET_CONTROLS else PageConstants.CONTROLS
        return "<div class=\"page\">\n<header class=\"head\">\n<div class=\"title-row\">" +
            "<a class=\"back\" href=\"${PageConstants.LIBRARY_PAGE}\" aria-label=\"Library\" title=\"Library\">‹</a>\n" +
            "<h1${zhAttr(title, names)}>${PyText.escape(title)}</h1></div>\n" +
            byline(sheet.artist, names) +
            sheetFacts(sheet, model, credit).let { (tempo, said, video) ->
                factsHtml(key, origin, sheet.capo ?: 0, tuning, chords = sheet.chords.isNotEmpty(), tempo = tempo,
                          model = said, video = video)
            } +
            "</header>\n" +
            songHtml(sheet) +
            footer(pdfLink) +
            "</div>\n" +
            withPlayer(withGuitar(controls, guitar)) +
            PageConstants.VERSION_LIST
    }

    /** page.lists_guitar: whether the version list [kinds] gives the page holds a Guitar Pro group, which then links
     * the song's Guitar Pro files in place of the settings' row (one way to each file, never two and never none). */
    fun listsGuitar(kinds: JsonObject?): Boolean {
        val groups = kinds?.get("groups") as? JsonArray ?: return false
        return groups.any { g ->
            g is JsonObject && (g["kind"] as? JsonPrimitive)?.let { it.isString && it.content == "guitar" } == true &&
                (g["items"] as? JsonArray)?.isNotEmpty() == true
        }
    }

    /** _with_guitar: [controls] with the Guitar Pro row after All chord shapes, when the song has Guitar Pro files. */
    private fun withGuitar(controls: String, guitar: Boolean): String {
        if (!guitar) return controls
        val at = controls.indexOf(PageConstants.GUITAR_AFTER)
        if (at < 0) return controls
        val end = at + PageConstants.GUITAR_AFTER.length
        return controls.substring(0, end) + PageConstants.GUITAR_ROW + controls.substring(end)
    }

    /** _with_player: [controls] with a sheet's Play before Scroll and the player after them all (both out of sight in
     * the app's copy, whose recording's place stays empty). */
    private fun withPlayer(controls: String): String {
        val at = controls.indexOf(PageConstants.PLAY_BEFORE)
        val whole = if (at < 0) controls else controls.substring(0, at) + PageConstants.PLAY + controls.substring(at)
        return whole + PageConstants.PLAYER
    }

    private val TWELVE = BigInteger.valueOf(12)

    /** A JSON value Python's isinstance(value, int) holds: an integer, or a bool (True is 1); else null. */
    private fun pyInt(value: JsonElement?): BigInteger? {
        val p = value as? JsonPrimitive ?: return null
        if (p is JsonNull || p.isString) return null
        return when (val c = p.content) {
            "true" -> BigInteger.ONE
            "false" -> BigInteger.ZERO
            else -> if (c.isNotEmpty() && c.trimStart('-').let { d -> d.isNotEmpty() && d.all { it in '0'..'9' } }) BigInteger(c) else null
        }
    }
}
