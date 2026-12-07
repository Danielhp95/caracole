package io.github.danielhp95.caracole.viewer.sung

import io.github.danielhp95.caracole.viewer.autochords.ChordSegment
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

/** viewer.sung.Sung is viewer/sung.py: tests/test_viewer_sung.py's cases by hand, beside the corpus's records of
 * line_key and sung_lines (PagesReplay). */
class SungTest {
    private val drawn = listOf("Synthetic morning on the river", "", "Paper boats are drifting slowly",
                               "Nobody counts the hours", "Sing it back to me", "Over the hills and home")
    private val five = drawn.filter { it.isNotEmpty() }

    private fun lrc(vararg lines: String, start: Double = 8.0, gap: Double = 4.0): List<Pair<Double, String>> =
        lines.mapIndexed { k, text -> start + gap * k to text }

    @Test fun itsNumbersAreTheOnesPythonsSungFollows() {
        assertEquals(listOf(80.0, 0.5, 4.0, 86400.0),
                     listOf(Sung.LINE_MATCH, Sung.MIN_SHARE, Sung.MIN_LINES.toDouble(), Sung.MAX_SECONDS))
    }

    @Test fun aLinesKeyIsItsWordsAndAChineseLinesItsPinyin() {
        assertEquals("paper boats are drifting", Sung.lineKey("Paper Boats, are drifting!"))
        assertEquals("ban ma ban ma", Sung.lineKey("斑馬，斑馬"))
        assertEquals("ban ma ban ma", Sung.lineKey("斑 马 斑 马"))
        assertEquals("wo men love you", Sung.lineKey("我们 love you"))
        assertEquals(listOf("", "", ""), listOf("", "  ", "(…)").map(Sung::lineKey))
    }

    @Test fun eachTimedLineLightsTheSheetLineItIsSungOn() {
        assertEquals(listOf(8000L to 0, 12000L to 2, 16000L to 3, 20000L to 4, 24000L to 5),
                     Sung.lines(drawn, lrc(*five.toTypedArray())))
    }

    @Test fun aChorusTheSheetWritesOnceIsLitTheFirstTimeAlone() {
        val timed = lrc(drawn[0], drawn[2], drawn[3], drawn[4], drawn[5], drawn[4], drawn[5])
        assertEquals(listOf(0, 2, 3, 4, 5, null, null), Sung.lines(drawn, timed)!!.map { it.second })
    }

    @Test fun tooFewMatchesGiveNoHighlight() {
        assertNull(Sung.lines(drawn, lrc(*five.take(3).toTypedArray(), "Other words", "And more of them")))
        assertEquals(4, Sung.lines(drawn, lrc(*five.take(4).toTypedArray()))!!.size)
        assertNull(Sung.lines(drawn, emptyList()))
        assertNull(Sung.lines(emptyList(), lrc(*five.toTypedArray())))
    }

    @Test fun aTimePastADayIsLeftOut() {
        val timed = listOf(0.0 to five[0], 1.5 to five[1], 2.5 to five[2], 86399.999 to five[3], 86400.0 to five[4],
                           1e300 to five[4], -0.5 to five[4], Double.NaN to five[4])
        assertEquals(listOf(0L to 0, 1500L to 2, 2500L to 3, 86399999L to 4), Sung.lines(drawn, timed))
    }

    // --- the chords heard (an auto sheet's): test_viewer_sung.py's cases ---

    private val written = listOf("G", "D", "Em", "C")

    private fun seg(start: Double, end: Double, label: String) = ChordSegment(start, end, label)

    @Test fun eachChordHeardIsItsTimeAndTheWrittenChordItIs() {
        assertEquals(listOf(500L to 0, 2500L to 1, 4500L to 2, 6000L to null),
                     Sung.heardChords(written, listOf(seg(0.5, 2.5, "G"), seg(2.5, 4.5, "D"), seg(4.5, 6.0, "Em"))))
    }

    @Test fun aGapBetweenTwoChordsIsARestAndAChordTheSheetNeverWritesIsNone() {
        assertEquals(listOf(1000L to 0, 2000L to null, 3000L to null, 4000L to 3, 5000L to null),
                     Sung.heardChords(written, listOf(seg(1.0, 2.0, "G"), seg(3.0, 4.0, "F#m7"), seg(4.0, 5.0, "C"))))
    }

    @Test fun theTimesAreTheLyricsClockTheAudioLessTheShiftRoundedHalfToEven() {
        assertEquals(listOf(-500L to 0, 500L to 1, Math.rint((3.0005 - 1.5) * 1000).toLong() to null),
                     Sung.heardChords(written, listOf(seg(1.0, 2.0, "G"), seg(2.0, 3.0005, "D")), shift = 1.5))
    }

    @Test fun nothingHeardOrNothingADayHoldsIsNoMember() {
        assertNull(Sung.heardChords(written, emptyList()))
        assertNull(Sung.heardChords(written, listOf(seg(0.0, Sung.MAX_SECONDS, "G"))))
        assertEquals(listOf(1000L to 1, 2000L to null),
                     Sung.heardChords(written, listOf(seg(Double.NaN, 1.0, "G"), seg(1.0, 2.0, "D"))))
        assertNull(Sung.heardChords(written, listOf(seg(1.0, 1.0002, "G"), seg(2.0, 1.0, "D"))))
    }

    @Test fun chordsOutOfOrderNeverGoBack() {
        assertEquals(listOf(0L to 0, 2000L to 1, 3000L to null),
                     Sung.heardChords(written, listOf(seg(0.0, 2.0, "G"), seg(1.0, 3.0, "D"), seg(2.5, 2.9, "Em"))))
    }

    @Test fun aTimeIsRoundedToTheMillisecondHalfToEven() {
        val timed = listOf(0.0005 to five[0], 0.0015 to five[1], 0.0025 to five[2], 12.3456 to five[3], 20.0 to five[4])
        assertEquals(listOf(0L, 2L, 2L, 12346L, 20000L), Sung.lines(drawn, timed)!!.map { it.first })
    }

    // --- an auto sheet's chart rows, timed bar by bar (sung.py chart_lines) ---------------------------------------

    private fun bars(start: Double, n: Int, length: Double = 2.0) =
        List(n) { k -> start + length * k to start + length * (k + 1) }

    @Test fun eachBarOfAChartRowIsAnEntryOfItsLineAndARowPlayedThreeTimesEachOfItsBars() {
        val found = Sung.chartLines(null, listOf(0 to bars(0.0, 12), 2 to bars(24.0, 2)), whole = true)
        assertEquals(List(12) { 2000L * it to 0 } + listOf(24000L to 2, 26000L to 2, 28000L to null), found)
    }

    @Test fun theBarsAreOnTheLyricsClockAndLyricsLinesKeepTheirPlace() {
        val sung = listOf(0L to null, 4000L to 1, 8000L to 3)
        assertEquals(listOf(0L to null, 4000L to 1, 4000L to 2, 5000L to 2, 6000L to null, 8000L to 3),
                     Sung.chartLines(sung, listOf(2 to bars(5.5, 2, 1.0)), shift = 1.5))
    }

    @Test fun aBreakInsideABarIsDroppedNeverALineSung() {
        val sung = listOf(1000L to 0, 4500L to null, 6000L to null, 8000L to 3)
        assertEquals(listOf(1000L to 0, 4000L to 2, 6000L to 2, 8000L to 3), Sung.chartLines(sung, listOf(2 to bars(4.0, 2))))
    }

    @Test fun aWholeChartOverPlainLyricsLightsItsRowsAlone() {
        assertEquals(listOf(0L to 0, 2000L to 0, 4000L to 0, 6000L to 0, 8000L to null),
                     Sung.chartLines(listOf(1000L to 4, 5000L to 5), listOf(0 to bars(0.0, 4)), whole = true))
    }

    @Test fun theSongEndsAfterARowsLastBarOnlyWhereNothingStartsWithinABar() {
        assertEquals(listOf(0L to 0, 2000L to 0, 4000L to null, 9000L to 3, 10000L to 2, 12000L to null),
                     Sung.chartLines(listOf(9000L to 3), listOf(0 to bars(0.0, 2), 2 to bars(10.0, 1))))
        assertEquals(listOf(0L to 0, 2000L to 0, 5000L to 3), Sung.chartLines(listOf(5000L to 3), listOf(0 to bars(0.0, 2))))
        assertEquals(listOf(1000L to 1), Sung.chartLines(listOf(1000L to 1), emptyList()))
        assertNull(Sung.chartLines(null, emptyList()))
        assertNull(Sung.chartLines(null, listOf(0 to listOf(Double.NaN to 1.0, 2.0 to 2.0))))
    }
}
