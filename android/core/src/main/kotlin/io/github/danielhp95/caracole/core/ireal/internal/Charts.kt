package io.github.danielhp95.caracole.core.ireal.internal

import io.github.danielhp95.caracole.core.http.IRealParseError
import io.github.danielhp95.caracole.core.ireal.IReal
import io.github.danielhp95.caracole.core.ireal.IRealTune
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.py.PyRe
import io.github.danielhp95.caracole.core.py.PyRegex
import io.github.danielhp95.caracole.core.py.PyUnicode

/**
 * ireal.py's tune read: `unscramble`, `decoded`, `chord_name`, `_Reader` and `Tune.chart`, their names kept. A Python
 * index is a code point's: the reader steps over the music by code point (a UTF-16 index that never splits a pair),
 * and `unscramble`'s blocks are 50 code points.
 */
internal object Charts {
    // What a chord's quality is made of, after its root: a sign first, then numbers, alterations, "alt", "add" and
    // "sus" in any order.
    private const val QUALITY = """(?:-\^|\^|-|h|o|\+)?(?:[0-9]+|alt|add[0-9]*|sus[0-9]*|[b#][0-9]+|\^[0-9]*)*"""
    val CHORD: Regex by lazy { PyRegex.compile("""([A-GW][b#]?)($QUALITY)(?:\*($QUALITY)\*)?(?:/([A-G][b#]?))?""") }
    private val SIGNS = listOf("-^" to "mmaj", "^" to "maj", "-" to "m", "h" to "m7b5", "o" to "dim", "+" to "aug")
    private val NOTE_POSITION by lazy { PyRegex.compile("""^\*[0-9]{2}""") }

    // --- the scramble ----------------------------------------------------------------------------------------------

    private fun obfuscate(block: IntArray): IntArray {
        val out = block.copyOf()
        for (i in (0 until 5) + (10 until 24)) {
            out[49 - i] = block[i]
            out[i] = block[49 - i]
        }
        return out
    }

    /** unscramble: each block of 50 code points swapped end for end in two runs, but the last, and one with fewer
     * than two after it. */
    fun unscramble(music: String): String {
        val cps = Py.codePoints(music)
        val out = IntArray(cps.size)
        var at = 0
        while (cps.size - at > 50) {
            val block = cps.copyOfRange(at, at + 50)
            at += 50
            (if (cps.size - at < 2) block else obfuscate(block)).copyInto(out, at - 50)
        }
        cps.copyInto(out, at, at, cps.size)
        return Py.string(out)
    }

    fun decoded(music: String, scheme: String): String {
        var m = music
        if (scheme == "irealb" && m.startsWith(IReal.MAGIC)) m = unscramble(m.substring(IReal.MAGIC.length))
        return m.replace("XyQ", "   ").replace("LZ", " |").replace("Kcl", "| x")
    }

    // --- a chord ---------------------------------------------------------------------------------------------------

    fun chordName(token: String): String {
        val m = PyRe.fullmatch(CHORD, token) ?: return token
        val root = m.groups[1]!!.value
        val quality = m.groups[2]?.value ?: ""
        val own = m.groups[3]?.value ?: ""
        val bass = m.groups[4]?.value
        return root + quality(quality + own) + (if (!bass.isNullOrEmpty()) "/$bass" else "")
    }

    private fun quality(quality: String): String {
        if (quality == "^") return "maj7"
        if (quality == "-^") return "mmaj7"
        if (quality == "h" || quality == "h7") return "m7b5"
        for ((sign, name) in SIGNS) {
            if (quality.startsWith(sign)) {
                val rest = quality.substring(sign.length).replace("^", "maj")
                if (sign == "h") return "m${rest}b5"
                return name + rest
            }
        }
        return quality.replace("^", "maj")
    }

    // --- a chart ---------------------------------------------------------------------------------------------------

    /** Tune._read: its music read; IRealParseError when none of it reads as a chord or it is garbled, the one error
     * it raises (a runtime error of the reader, which no input should make, said in its words). */
    private fun read(t: IRealTune): Reader {
        val reader = try {
            Reader(decoded(t.music, t.scheme))
        } catch (e: RuntimeException) {
            throw IRealParseError("the chart of “${t.title}” won't read: ${e.message}")
        }
        if (reader.chords == 0) throw IRealParseError("no chord in the chart of “${t.title}”")
        if (reader.unread > IReal.UNREAD_MOST) {
            throw IRealParseError("the chart of “${t.title}” is garbled: ${reader.unread} characters read as no chord or mark")
        }
        return reader
    }

    fun time(t: IRealTune): String = read(t).time ?: "4/4"

    fun chart(t: IRealTune): String {
        val reader = read(t)
        val head = listOf(Names.composerName(t.composer), t.style, reader.time ?: "4/4")
            .filter { it.isNotEmpty() }.joinToString(" · ")
        val out = mutableListOf(head, "")
        val lines = ArrayList<MutableList<Bar>>()
        for (bar in reader.bars) {
            if (lines.isEmpty() || bar.label != null || bar.left != "|" || lines.last().size >= IReal.BARS_A_LINE) {
                lines.add(ArrayList())
            }
            lines.last().add(bar)
        }
        for (line in lines) {
            val label = line[0].label
            if (!label.isNullOrEmpty()) out.add("[$label]")
            out.add(barsText(line))
            val notes = line.flatMap { it.notes ?: emptyList() }
            if (notes.isNotEmpty()) out += listOf("", LinkedHashSet(notes).joinToString(" · "))
        }
        return out.joinToString("\n") + "\n"
    }

    /** The bar line between two bars of a line: one bar's end and the next one's start, written once. */
    private fun separator(right: String, left: String): String = when {
        right == "|" -> left
        left == "|" -> right
        else -> right + left.trimStart('|')
    }

    private fun barsText(bars: List<Bar>): String {
        val parts = mutableListOf(bars[0].left)
        for ((n, bar) in bars.withIndex()) {
            parts.add((bar.chords ?: emptyList()).joinToString(" ") { if (it == "N.C.") it else "[ch]$it[/ch]" })
            parts.add(if (n + 1 < bars.size) separator(bar.right, bars[n + 1].left) else bar.right)
        }
        return parts.filter { it.isNotEmpty() }.joinToString(" ")
    }

    /** `_note`: a comment as a note, its position digits ("*74") and its spaces gone. */
    fun note(text: String): String = Py.split(PyRe.sub(NOTE_POSITION, text) { "" }).joinToString(" ")
}

/** ireal._Bar: the bar lines before and after it, its chords (null: none named), the label a line of its own begins
 * with, and its notes. */
internal class Bar(var left: String = "|", var right: String = "|", var chords: List<String>? = null,
                   var label: String? = null, var notes: List<String>? = null) {
    fun add(name: String) {
        chords = (chords ?: emptyList()) + name
    }

    fun note(text: String) {
        if (text.isNotEmpty()) notes = (notes ?: emptyList()) + text
    }
}

/** ireal._Reader: a tune's music read into bars, stepping by code point. */
internal class Reader(music: String) {
    val bars = ArrayList<Bar>()
    var time: String? = null  // the first time signature
    private var now: String? = null  // the one in force
    private var cur = Bar()
    private var content = false  // the bar being read holds something
    private var repeat = 0  // 1: the bar before again ("x"); 2: the two bars before ("r")
    private var blank = false  // a space read since the last bar line
    private var last = '|'  // the last bar line read
    private var skipEmpty = false  // the empty bar after an "r" is that repeat's second
    private var chord: String? = null  // the last chord named, for a bass alone ("W/C")
    var chords = 0  // the chords read (no "N.C.")
    var unread = 0  // the characters that read as nothing

    init {
        read(music)
        close("")
    }

    private fun isAsciiDigit(cp: Int) = cp in '0'.code..'9'.code

    private fun read(s: String) {
        var pos = 0
        while (pos < s.length) {
            val c = s.codePointAt(pos)
            val width = Character.charCount(c)
            val nextAt = pos + width
            val nxt = if (nextAt < s.length) s.codePointAt(nextAt) else -1
            if (c == '<'.code) {
                val found = s.indexOf('>', pos)
                val end = if (found < 0) s.length else found
                cur.note(Charts.note(s.substring(pos + 1, end)))
                pos = end + 1
                continue
            }
            if (c == '('.code) {  // an alternative chord, drawn small over the bar: a sheet leaves it out
                val end = s.indexOf(')', pos)
                pos = if (end < 0) s.length else end + 1
                continue
            }
            if (c == '*'.code && nxt >= 0 && PyUnicode.isAlpha(nxt)) {
                val letter = String(Character.toChars(nxt))
                cur.label = SECTIONS[PyUnicode.lower(letter)] ?: letter
                pos = nextAt + Character.charCount(nxt)
                continue
            }
            if (c == 'T'.code && pos + 2 < s.length && isAsciiDigit(s[pos + 1].code) && isAsciiDigit(s[pos + 2].code)) {
                val time = timeOf(s.substring(pos + 1, pos + 3))
                if (this.time == null) this.time = time else if (time != now) cur.note(time)
                now = time
                pos += 3
                continue
            }
            if (c == 'N'.code && nxt >= 0 && isAsciiDigit(nxt)) {
                if (nxt != '0'.code) cur.label = "Ending ${nxt.toChar()}"
                pos += 2
                continue
            }
            if (c < 0x80 && c.toChar() in "|[]{}Z") {
                barLine(c.toChar())
                pos += 1
                continue
            }
            val m = Charts.CHORD.matchAt(s, pos)
            if (m != null && m.range.last + 1 > pos) {
                chord(m)
                pos = m.range.last + 1
                continue
            }
            when {
                c == 'x'.code -> { repeat = 1; content = true }
                c == 'r'.code -> { repeat = 2; content = true }
                c == 'n'.code -> { cur.add("N.C."); content = true }
                c == 'Q'.code -> when {
                    content -> cur.note("To Coda")
                    cur.left == "||" || cur.left == "|:" || bars.isEmpty() -> cur.label = "Coda"
                    else -> cur.note("Coda")
                }
                c == 'S'.code -> cur.note("Segno")
                c == ' '.code -> blank = true
                c >= 0x80 || c.toChar() !in LAYOUT -> unread += 1
            }
            pos += width
        }
    }

    private fun chord(m: MatchResult) {
        val root = m.groups[1]!!.value
        val bass = m.groups[4]?.value
        val name: String
        if (root == "W") {  // a bass alone, under the chord before it
            val before = chord
            if (before == null || bass.isNullOrEmpty()) {
                unread += 1
                return
            }
            name = before.substringBefore('/') + "/$bass"
        } else {
            name = Charts.chordName(m.value.replace("**", ""))
        }
        chord = name
        chords += 1
        cur.add(name)
        content = true
    }

    private fun barLine(c: Char) {
        // The bar after two bars repeated ("r") is that repeat's second: empty, it is no bar of its own.
        val second = skipEmpty
        skipEmpty = false
        if (empty(c) && !second) {
            cur.chords = listOf((bars.last().chords?.takeIf { it.isNotEmpty() } ?: listOf("N.C.")).last())
            content = true
        }
        when (c) {
            ']', '}', 'Z' -> {
                close(when (c) { ']' -> "||"; '}' -> ":|"; else -> "||" })
                cur.left = "|"
            }
            '[', '{' -> {
                close("|")
                cur.left = if (c == '[') "||" else "|:"
            }
            else -> close("|")
        }
        last = c
        blank = false
    }

    /** Whether the bar line [c] ends an empty bar (Python's `_empty`). */
    private fun empty(c: Char): Boolean =
        !content && blank && last in "|[{" && c in "|]}Z" && bars.isNotEmpty() && !bars.last().chords.isNullOrEmpty()

    private fun close(right: String) {
        var bar = cur
        if (!content) return
        bar.right = right.ifEmpty { "|" }
        if (repeat == 1 && bars.isNotEmpty()) bar.chords = (bars.last().chords ?: emptyList()) + (bar.chords ?: emptyList())
        if (repeat == 2 && bars.size >= 2) {
            val first = bars[bars.size - 2]
            val second = bars[bars.size - 1]
            bars.add(Bar(bar.left, "|", first.chords ?: emptyList(), bar.label, bar.notes))
            bar = Bar("|", bar.right, second.chords ?: emptyList())
            skipEmpty = true
        }
        bars.add(bar)
        cur = Bar()
        content = false
        repeat = 0
    }

    private companion object {
        val SECTIONS = mapOf("i" to "Intro", "v" to "Verse")
        const val LAYOUT = ",lspYUf"  // what the app's layout alone reads: a sheet leaves it out

        fun timeOf(digits: String): String = if (digits == "12") "12/8" else "${digits[0]}/${digits[1]}"
    }
}
