package io.github.danielhp95.caracole.viewer.pages.internal

import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.py.PyText
import io.github.danielhp95.caracole.core.py.PyUnicode
import io.github.danielhp95.caracole.core.py.PyUrl
import io.github.danielhp95.caracole.viewer.autochords.SheetHalf
import io.github.danielhp95.caracole.viewer.shapes.Instruments
import io.github.danielhp95.caracole.viewer.sheet.Bars
import io.github.danielhp95.caracole.viewer.sheet.Blank
import io.github.danielhp95.caracole.viewer.sheet.ChordRow
import io.github.danielhp95.caracole.viewer.sheet.Item
import io.github.danielhp95.caracole.viewer.sheet.Line
import io.github.danielhp95.caracole.viewer.sheet.Lyrics
import io.github.danielhp95.caracole.viewer.sheet.Section
import io.github.danielhp95.caracole.viewer.sheet.Sheet
import io.github.danielhp95.caracole.viewer.sheet.SheetView
import io.github.danielhp95.caracole.viewer.sheet.Sheets
import io.github.danielhp95.caracole.viewer.sheet.Tab
import io.github.danielhp95.caracole.viewer.sheet.Text
import io.github.danielhp95.caracole.viewer.theory.Key
import io.github.danielhp95.caracole.viewer.theory.Theory

/** A page's names table (page.names_table's): each name in Simplified and in Traditional characters, by the name. */
internal typealias Names = Map<String, Map<String, String>>

/**
 * viewer/page.py's markup, function by function: the sheet as static HTML (each text escaped as html.escape does),
 * the song's facts, the artist's line, the files' links and the footer. Lengths, spaces and widths are Python's, in code
 * points (PyUnicode).
 */
internal object PageHtml {
    private fun escape(s: String): String = PyText.escape(s)

    /** zh_attr: ` data-zh="…"`, the name [text] as written, on an element that shows it, where [names] convert it. */
    fun zhAttr(text: String, names: Names?): String {
        if (names == null || names.values.none { text in it }) return ""
        return " data-zh=\"${escape(text)}\""
    }

    /** pdf_line: the links to the files beside a page, each (name, label, its twin in Traditional characters). */
    fun pdfLine(files: List<Triple<String, String, String?>>): String = buildString {
        for ((name, label, twin) in files) {
            append("<a class=\"pdf\" href=\"").append(escape(PyUrl.quote(name))).append('"')
            if (!twin.isNullOrEmpty()) append(" data-trad=\"").append(escape(PyUrl.quote(twin))).append('"')
            append('>').append(label).append("</a>\n")
        }
    }

    /** byline: the head's second line, the artist ([artistLine]) and the version line side by side. */
    fun byline(artist: String, names: Names? = null): String =
        "<div class=\"byline\">" + artistLine(artist, names) + PageConstants.VERSIONS + "</div>\n"

    /** artist_line: the artist's line under a song's title, a link to the library page on their songs. */
    fun artistLine(artist: String, names: Names? = null): String {
        if (artist.isEmpty()) return ""
        val href = "${PageConstants.LIBRARY_PAGE}#by=${PyUrl.quote(artist, safe = "")}"
        return "<p class=\"artist\"><a href=\"${escape(href)}\" title=\"${escape("Songs by $artist")}\">" +
            "<span${zhAttr(artist, names)}>${escape(artist)}</span></a></p>\n"
    }

    /** GUITAR_STRINGS: the guitar's open strings, low to high, as the Tuning line names them ("E A D G B E"). */
    val GUITAR_STRINGS: String by lazy {
        val names = Theory.spelling(null)
        Instruments.GUITAR.tuning.joinToString(" ") { names[Math.floorMod(it, 12)] }
    }

    /** facts_html: the song's facts under its title, for the sheet as written on the guitar: a `dl.facts` (`#facts`,
     * a songbook's song's `#facts-N` by [suffix]), each a `div.fact` of a `dt` and a `dd`, in this order: its Key,
     * where it has one (the key alone with no capo; with one, the shapes' key and the one the song sounds in), its
     * Capo ("none", or its fret) and its Tuning ([tuning], the one the sheet's notes name, else [GUITAR_STRINGS]);
     * then what the sheet says of itself ([sheetFacts]): the [tempo] its notes state (`_TEMPO_FACT`), the [model]
     * that heard an auto sheet's chords (`_MODEL_FACT`) and, with [video], the place for the YouTube video its audio
     * came from (`_VIDEO_FACT`), which the script fills. A sheet with no [chords] (a tab alone) has its Capo line
     * alone of the first three, where it names a capo. No fact at all: "". Where the key came from ([origin]) is the
     * key list's to say, not the head's. */
    @Suppress("UNUSED_PARAMETER")
    fun factsHtml(key: Key?, origin: String?, capo: Int, tuning: String?, chords: Boolean, suffix: String = "",
                  tempo: Int? = null, model: String? = null, video: Boolean = false): String {
        val rows = ArrayList<String>()
        fun fact(name: String, label: String, value: String) =
            "<div class=\"fact\" data-fact=\"$name\"><dt>$label</dt><dd>$value</dd></div>\n"
        if (chords && key != null) {
            val said = if (capo == 0) {
                "<b>${escape(Theory.keyName(key))}</b>"
            } else {
                "<b>${escape(Theory.keyName(key))}</b> shapes · sounds " +
                    "<b>${escape(Theory.keyName(Theory.sounding(key, capo)))}</b>"
            }
            rows += fact("key", "Key", said)
        }
        if (chords) {
            rows += fact("capo", "Capo", if (capo != 0) capo.toString() else "none")
            rows += fact("tuning", "Tuning", escape(tuning?.takeIf { it.isNotEmpty() } ?: GUITAR_STRINGS))
        } else if (capo != 0) {
            rows += fact("capo", "Capo", capo.toString())
        }
        if (tempo != null) rows += PageConstants.TEMPO_FACT.replace("{}", tempo.toString())
        if (model != null) rows += PageConstants.MODEL_FACT.replace("{}", escape(model))
        if (video) rows += PageConstants.VIDEO_FACT
        if (rows.isEmpty()) return ""
        return "<dl class=\"facts\" id=\"facts$suffix\">\n" + rows.joinToString("") + "</dl>\n"
    }

    /** sheet_facts: what a sheet says of itself in its head's row, as [factsHtml] takes them: the tempo its notes
     * state (SheetView.notedTempo); for an auto sheet, the model that heard its chords: [model], as the sheet's
     * record names it (SheetHalf.chordModel), else this build's own (a songbook's song, read from its .cho); and
     * with [credit], the video's place. */
    fun sheetFacts(sheet: Sheet, model: String? = null, credit: Boolean = false): Triple<Int?, String?, Boolean> =
        Triple(SheetView.notedTempo(sheet), if (sheet.auto) model ?: SheetHalf.chordModel(null) else null, credit)

    /** _footer: the links to the files beside the page, chords-db's credit and licence, and a word on privacy. */
    fun footer(links: String): String =
        "<footer class=\"foot\">\n" + links +
            "<p>Chord shapes from <a href=\"${PageConstants.CREDIT_URL}\">chords-db</a>, © 2016 David Rubert, MIT licence.</p>\n" +
            "<details class=\"licence\"><summary>chords-db licence</summary><pre>${escape(PageConstants.CREDIT_NOTICE)}</pre></details>\n" +
            "<p>Private page: the lyrics and chords are other people's work.</p>\n" +
            "</footer>\n"

    /** _song_html: what follows a song's header: the rail of necks, the strip of shapes, and the sheet, marked
     * Chinese when its words or names ([named]) are. What the sheet says of itself is the head's to say
     * ([factsHtml]). */
    fun songHtml(sheet: Sheet, suffix: String = "", named: String = ""): String {
        val lang = if (Normalize.hasHan(named + sheet.title + texts(sheet).joinToString(""))) " lang=\"zh\"" else ""
        return "<aside class=\"necks\" id=\"necks$suffix\" hidden aria-label=\"Instruments\"></aside>\n" +
            "<div class=\"strip\" id=\"strip$suffix\" hidden></div>\n" +
            "<article class=\"sheet\" id=\"sheet$suffix\"$lang>\n${sheetHtml(sheet)}</article>\n"
    }

    /** _texts: the words of every section's sung lines and lines of text. */
    private fun texts(sheet: Sheet): List<String> {
        val out = ArrayList<String>()
        for (section in sheet.sections) {
            for (line in section.lines) {
                when (line) {
                    is Lyrics -> line.parts.forEach { out += it.second }
                    is Text -> out += line.text
                    else -> {}
                }
            }
        }
        return out
    }

    /** _sheet_html: the notes before the song, then each section of the song, as the page shows them. */
    fun sheetHtml(sheet: Sheet): String {
        val (pre, sections) = SheetView.shown(sheet)
        return shownHtml(sheet.chords, pre, sections)
    }

    /** _sheet_html of the sheet as page._shown shows it: [pre], the notes before the song, and [sections]. */
    fun shownHtml(names: List<String>, pre: Section?, sections: List<Section>): String =
        (if (pre != null) preambleHtml(pre, names) else "") + sections.joinToString("") { sectionHtml(it, names) }

    /** _preamble_html: the notes before the song, folded after their first two lines (a `<details>`), unless they
     * are two lines or fewer. */
    fun preambleHtml(section: Section, names: List<String>): String {
        val body = section.lines.joinToString("\n") { lineHtml(it, names) }
        val lines = SheetView.peek(section, names)
        if (lines.isEmpty()) return "<div class=\"pre\">\n$body\n</div>\n"
        val peek = lines.joinToString("<br>") { escape(it) }
        return "<details class=\"pre\">\n<summary><span class=\"peek\">$peek</span><span class=\"named\">Notes</span>" +
            "<span class=\"more\">More</span><span class=\"less\">Less</span></summary>\n" +
            "<div class=\"pre-body\">\n$body\n</div>\n</details>\n"
    }

    /** _section_html: a section of the song, its label, its lines. */
    fun sectionHtml(section: Section, names: List<String>): String {
        val out = ArrayList<String>()
        out += "<section class=\"${if (section.chorus) "sec chorus" else "sec"}\">"
        if (!section.label.isNullOrEmpty()) out += "<h2 class=\"lbl\">${escape(section.label)}</h2>"
        section.lines.forEach { out += lineHtml(it, names) }
        out += "</section>\n"
        return out.joinToString("\n")
    }

    private fun chordHtml(index: Int, names: List<String>): String =
        "<b class=\"c\" data-c=\"$index\" tabindex=\"0\" role=\"button\">${escape(names[index])}</b>"

    private fun markHtml(mark: String): String = "<i class=\"m\">${escape(mark)}</i>"

    private fun itemHtml(item: Item, names: List<String>): String = when (item) {
        is Item.Chord -> chordHtml(item.index, names)
        is Item.Mark -> markHtml(item.text)
    }

    private const val BEAT = "<span class=\"beat\" aria-hidden=\"true\">·</span>"

    /** _bars_html: a line of chords alone that writes bars, as a row of bar cells (Sheets.bars): the marks before its
     * first chord, a `barcell` for each bar, each item in it followed by a dot for each of its beats after its first
     * (an empty bar's four), then the marks after its last chord. One `p.l`, as a line of chords is. */
    fun barsHtml(bars: Bars, names: List<String>): String = buildString {
        append("<p class=\"l chords bars\">")
        bars.lead.forEach { append(markHtml(it)) }
        for (cell in bars.cells) {
            append("<span class=\"barcell\">")
            if (cell.isEmpty()) append(BEAT.repeat(Sheets.BEATS))
            for ((item, beats) in cell) append(itemHtml(item, names)).append(BEAT.repeat(beats - 1))
            append("</span>")
        }
        bars.tail.forEach { append(markHtml(it)) }
        append("</p>")
    }

    /** _line_html: a line of the sheet; a chord legend's line (sheet.is_legend) is a `legend`. A line of chords alone
     * that writes bars, and is no legend, is a row of bar cells ([barsHtml]). A sung line is a column for each chord
     * (`s`) and for each other word (`w`); a word a chord falls inside ([glued]) is one `span.word` of its columns. */
    fun lineHtml(line: Line, names: List<String>): String {
        val legend = if (Sheets.isLegend(line, names)) " legend" else ""
        if (line is ChordRow && legend.isEmpty()) Sheets.bars(line)?.let { return barsHtml(it, names) }
        return when (line) {
            is Lyrics -> {
                val texts = line.parts.map { it.second }
                val groups = ArrayList<ArrayList<String>>()  // the columns, a group a word
                for ((k, part) in line.parts.withIndex()) {
                    val (head, text) = part
                    val words = ArrayDeque(words(text))
                    if (head != null) {
                        val first = if (words.isNotEmpty()) escape(words.removeFirst()) else ""
                        val column = "<span class=\"s\">${itemHtml(head, names)}<span class=\"y\">$first</span></span>"
                        // the nearest texts either side of the chord, through a part with no text ("wo[G][D]rd")
                        val before = texts.subList(0, k).lastOrNull { it.isNotEmpty() } ?: ""
                        val after = texts.subList(k, texts.size).firstOrNull { it.isNotEmpty() } ?: ""
                        if (groups.isNotEmpty() && glued(before, after)) groups.last() += column
                        else groups += arrayListOf(column)
                    }
                    words.forEach { groups += arrayListOf("<span class=\"w\">${escape(it)}</span>") }
                }
                val out = groups.joinToString("") {
                    if (it.size == 1) it[0] else "<span class=\"word\">${it.joinToString("")}</span>"
                }
                "<p class=\"l$legend\">$out</p>"
            }
            is ChordRow -> "<p class=\"l chords$legend\">${line.items.joinToString(" ") { itemHtml(it, names) }}</p>"
            is Text -> "<p class=\"l\">${escape(line.text)}</p>"
            is Tab -> "<pre class=\"tab\">${escape(line.lines.joinToString("\n"))}</pre>"
            Blank -> "<div class=\"gap\"></div>"
        }
    }

    private fun wide(cp: Int): Boolean = PyUnicode.eastAsianWidth(cp).let { it == "W" || it == "F" }

    /** _glued: whether a chord between [before] and [after], the nearest texts either side of it, sits inside a word:
     * both are texts, and [words] would cut neither at the end of [before] nor at the start of [after] (no space and
     * no wide character on either side), in code points. */
    fun glued(before: String, after: String): Boolean {
        if (before.isEmpty() || after.isEmpty()) return false
        return listOf(before.codePointBefore(before.length), after.codePointAt(0)).none { PyUnicode.isSpace(it) || wide(it) }
    }

    /** _words: [text] cut where a line may wrap: after each word's trailing spaces, and around each wide (CJK)
     * character, which wraps on its own. */
    fun words(text: String): List<String> {
        val words = ArrayList<String>()
        val word = StringBuilder()
        var last = -1  // the word's last code point
        var i = 0
        while (i < text.length) {
            val cp = text.codePointAt(i)
            if (!PyUnicode.isSpace(cp) && word.isNotEmpty() && (wide(cp) || PyUnicode.isSpace(last) || wide(last))) {
                words += word.toString()
                word.setLength(0)
            }
            word.appendCodePoint(cp)
            last = cp
            i += Character.charCount(cp)
        }
        if (word.isNotEmpty()) words += word.toString()
        return words
    }
}
