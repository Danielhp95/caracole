package io.github.danielhp95.caracole.viewer.sung

import io.github.danielhp95.caracole.core.fuzz.Fuzz
import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.py.PyFormat
import io.github.danielhp95.caracole.viewer.autochords.ChordSegment
import io.github.danielhp95.caracole.viewer.pages.internal.PageConstants

/**
 * viewer/sung.py: the song's timed lyrics matched to its sheet's lines, so the page can light the line being sung, its
 * data's `sung` (SheetPage.build), function for function: [lineKey] is `line_key`, [lines] `sung_lines`, and
 * [heardChords] `heard_chords`, an auto sheet's chords heard on the lyrics' clock (the data's `heard`). Its numbers
 * are page.json's `sung` (PageConstants), sung.py's own.
 *
 * Each timed line `(seconds, text)` from 0 to under [MAX_SECONDS] is the sheet line it is sung on, by its index among
 * the lines the page draws (SheetView.drawnLines), or null: read top to bottom (a monotone match), of all such matches
 * the one that pairs the most lines, each paired as early as it can be; two lines meet when their keys are
 * Fuzz.ratio (rapidfuzz's) [LINE_MATCH] or more alike, a line with no words meeting none. A match of fewer than
 * [MIN_LINES] lines, or of fewer than [MIN_SHARE] of the sheet's lines with words, is none. A time is in milliseconds as
 * Python's round() makes them, half to even. Normalize and Fuzz are core.py's Unicode, never the JDK's.
 */
object Sung {
    /** sung.LINE_MATCH: Fuzz.ratio of two lines' keys for the one to be sung on the other. */
    val LINE_MATCH: Double get() = PageConstants.SUNG_LINE_MATCH

    /** sung.MIN_SHARE: of the sheet's lines with words, the share a match must light. */
    val MIN_SHARE: Double get() = PageConstants.SUNG_MIN_SHARE

    /** sung.MIN_LINES: the lines a match must light at least. */
    val MIN_LINES: Int get() = PageConstants.SUNG_MIN_LINES

    /** sung.MAX_SECONDS: a timed line at a day or more is no song's. */
    val MAX_SECONDS: Double get() = PageConstants.SUNG_MAX_SECONDS

    /** line_key: a line's words as the match compares them: a line that holds Chinese in its pinyin
     * (Normalize.romanize), then as Normalize.nameWords cuts them, one space between; "" for a line with none. */
    fun lineKey(text: String): String = Normalize.nameWords(Normalize.romanize(text)).joinToString(" ")

    /** sung_lines: for each timed line of [timed] from 0 to under [MAX_SECONDS], in the order given, its time in
     * milliseconds and the index in [drawn] of the sheet line it is sung on, or null; null for the whole when fewer
     * than [MIN_LINES], or fewer than [MIN_SHARE] of [drawn]'s lines with words, are matched. */
    fun lines(drawn: List<String>, timed: List<Pair<Double, String>>): List<Pair<Long, Int?>>? {
        val sung = timed.filter { (s, _) -> 0.0 <= s && s < MAX_SECONDS }
            .map { (s, t) -> PyFormat.roundHalfEven(s * 1000) to lineKey(t) }
        if (sung.size < MIN_LINES) return null
        val keys = drawn.map(::lineKey)
        val n = keys.size
        val m = sung.size
        val fits = Array(n) { i ->
            val a = keys[i]
            BooleanArray(m) { j ->
                val b = sung[j].second
                a.isNotEmpty() && b.isNotEmpty() && Fuzz.ratio(a, b) >= LINE_MATCH
            }
        }
        // best[i][j]: the most pairs matchable from sheet line i and timed line j on (0 past either's end)
        val best = Array(n + 1) { IntArray(m + 1) }
        for (i in n - 1 downTo 0) {
            val row = best[i]
            val below = best[i + 1]
            for (j in m - 1 downTo 0) {
                row[j] = maxOf(below[j], row[j + 1], if (fits[i][j]) 1 + below[j + 1] else 0)
            }
        }
        val on = arrayOfNulls<Int>(m)
        var i = 0
        var j = 0
        while (i < n && j < m) {
            if (fits[i][j] && best[i][j] == 1 + best[i + 1][j + 1]) {
                on[j] = i
                i++
                j++
            } else if (best[i][j + 1] >= best[i + 1][j]) {
                j++ // a timed line this sheet line isn't sung on
            } else {
                i++
            }
        }
        val matched = best[0][0]
        if (matched < MIN_LINES || matched < MIN_SHARE * keys.count { it.isNotEmpty() }) return null
        return sung.mapIndexed { k, (ms, _) -> ms to on[k] }
    }

    /** heard_chords: for each chord of [segments] (an auto sheet's, heard and snapped to the beats, AutoSheet
     * .snapToBeats, in time order), its start on the lyrics' clock (the audio's less [shift] seconds) in milliseconds,
     * half to even, and its index in [written] (the sheet's chords as written, each once) by its name, or null for one
     * [written] lacks; a gap before it a rest (its time, null), and after the last its end (its time, null): the page's
     * data `heard`, which it plays along with the song. A chord whose start or end, shifted, is not under
     * [MAX_SECONDS] either way (NaN, an infinity) is left out; one that would start before the one before it ends
     * starts at that end, and one left with no millisecond is left out. Null when no chord is left. */
    fun heardChords(written: List<String>, segments: List<ChordSegment>, shift: Double = 0.0): List<Pair<Long, Int?>>? {
        val index = HashMap<String, Int>()
        written.forEachIndexed { i, name -> index[name] = i } // each once, as Sheet.chords holds them
        val out = ArrayList<Pair<Long, Int?>>()
        var end: Long? = null
        for (s in segments) {
            val a = s.start - shift
            val b = s.end - shift
            if (!(-MAX_SECONDS < a && a < MAX_SECONDS && -MAX_SECONDS < b && b < MAX_SECONDS)) continue
            var at = PyFormat.roundHalfEven(a * 1000)
            val to = PyFormat.roundHalfEven(b * 1000)
            if (end != null && at < end) at = end // never back
            if (to <= at) continue
            if (end != null && at > end) out += end to null // a rest
            out += at to index[s.label]
            end = to
        }
        if (end == null) return null
        out += end to null
        return out
    }

    /** chart_lines: [sung] (the [lines] answer, or null) with each bar of [rows] (a chart row's index among the lines
     * the page draws and its bars, (start, end) in the audio's seconds, in time order) as (ms, row) on the lyrics'
     * clock, the audio's less [shift], half to even, in time order, a tie keeping its place (the lyrics' entries, then
     * the bars, then the ends); a break (a null line) of [sung] inside a bar dropped, and with [whole] (a chart of the
     * whole song over plain lyrics, whose rows alone light) every entry of [sung]; after a row's last bar where nothing
     * starts within a bar of its end (the median of every bar's milliseconds), (its end, null). A bar whose start or
     * end, shifted, is not under [MAX_SECONDS] either way, or that has no millisecond, is left out. Null when nothing
     * is left. */
    fun chartLines(
        sung: List<Pair<Long, Int?>>?, rows: List<Pair<Int, List<Pair<Double, Double>>>>, shift: Double = 0.0,
        whole: Boolean = false,
    ): List<Pair<Long, Int?>>? {
        data class Bar(val at: Long, val to: Long, val n: Int)
        val bars = ArrayList<Bar>()
        val last = ArrayList<Pair<Long, Long>>() // each row's last bar
        for ((n, spans) in rows) {
            var found: Pair<Long, Long>? = null
            for ((start, end) in spans) {
                val a = start - shift
                val b = end - shift
                if (!(-MAX_SECONDS < a && a < MAX_SECONDS && -MAX_SECONDS < b && b < MAX_SECONDS)) continue
                val at = PyFormat.roundHalfEven(a * 1000)
                val to = PyFormat.roundHalfEven(b * 1000)
                if (to <= at) continue
                bars += Bar(at, to, n)
                found = at to to
            }
            if (found != null) last += found
        }
        val lyrics = if (whole || sung == null) emptyList() else sung.filter { (ms, n) ->
            n != null || bars.none { it.at <= ms && ms < it.to }
        }
        val entries = lyrics + bars.map { it.at to it.n }
        val bar = if (bars.isEmpty()) 0.0 else median(bars.map { it.to - it.at })
        val ends = last.filter { (_, to) -> entries.none { (ms, _) -> to <= ms && ms.toDouble() < to + bar } }
            .map { (_, to) -> to to (null as Int?) }
        val out = (entries + ends).sortedBy { it.first }
        return out.ifEmpty { null }
    }

    /** statistics.median of whole milliseconds: the middle one, or the mean of the middle two. */
    private fun median(xs: List<Long>): Double {
        val data = xs.sorted()
        val n = data.size
        return if (n % 2 == 1) data[n / 2].toDouble() else (data[n / 2 - 1] + data[n / 2]) / 2.0
    }
}
