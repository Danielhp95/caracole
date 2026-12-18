package io.github.danielhp95.caracole.viewer.sheet

import io.github.danielhp95.caracole.core.py.PyStr
import io.github.danielhp95.caracole.viewer.testing.replays.SheetReplay
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/** viewer.sheet.ChordPro converts UG markup as chordpro.py does, with render._as_latin and ug.page.decode_twice:
 * every record of vectors/viewer/chordpro.jsonl (SheetReplay); here the KeyError a solfège name no table holds
 * raises, and display columns in code points, past UTF-16's surrogates. */
class ChordProTest {
    @Test fun everyRecordIsChordProPys() = SheetReplay.chordPro()

    @Test fun chordLinesAndChordNames() {
        for (line in listOf("[ch]G[/ch]  [ch]D[/ch]", "| [ch]G[/ch] | [ch]D[/ch] |", "[ch]Bm[/ch]-[ch]G[/ch]-[ch]D[/ch]-[ch]A[/ch](4)",
                            "[ch]G[/ch] / / / [ch]D[/ch] / / /  x2", "[ch]Dm[/ch]    Dm/F    [ch]E[/ch]")) {
            assertTrue(ChordPro.isChordLine(line), line)
        }
        for (line in listOf("Hello there my friend", "", "CHORDS:[ch]Bm[/ch], [ch]G[/ch], [ch]D[/ch]", "[Verse 1]",
                            "[ch]G[/ch] La la la", "[ch]G[/ch]  C D E F")) {
            assertFalse(ChordPro.isChordLine(line), line)
        }
        for ((typed, name) in listOf("am" to "Am", "em7" to "Em7", "dm/f" to "Dm/F", "Do#m7" to "C#m7", "Sib" to "Bb",
                                     "Mi7/Sol#" to "E7/G#", "Famaj7" to "Fmaj7", "LAm" to "Am", "Fadd9" to "Fadd9",
                                     "x2" to "x2", "capo" to "capo", "A/" to "A/", "" to "")) {
            assertEquals(name, ChordPro.normalizeChord(typed), typed)
        }
        // a solfège name sre's IGNORECASE reads but no table holds raises, as Python's KeyError does
        assertFailsWith<NoSuchElementException> { ChordPro.normalizeChord("ſol") }
    }

    @Test fun columnsAreDisplayColumns() {
        assertEquals("[C]这是一个[G]合成的例子", ChordPro.mergeChordLine("[ch]C[/ch]       [ch]G[/ch]", "这是一个合成的例子"))
        assertEquals("[Am]测试", ChordPro.mergeChordLine(" [ch]Am[/ch]", "测试"))
        assertEquals("[G]Once more[*(x2)] again", ChordPro.mergeChordLine("[ch]G[/ch]        (x2)", "Once more again"))
        assertEquals(listOf(0, 1, 2, 8, 10, 11, 11, 12), ChordPro.displayColumns("ab\t我e\u0301x"))
        // an astral character is one code point: two columns, and the chord after it where Python puts it
        assertEquals(listOf(0, 2, 3), ChordPro.displayColumns("\uD83D\uDE00a"))
        assertEquals("\uD83D\uDE00 [G]rock", ChordPro.mergeChordLine("   [ch]G[/ch]", "\uD83D\uDE00 rock"))
        assertEquals("[Em7]Today is gonn[G]a be the day",
                     PyStr.splitlines(ChordPro.toChordPro("[Verse]\n[ch]Em7[/ch]            [ch]G[/ch]\n  Today is gonna be the day\n", "T", "A")).last())
    }
}
