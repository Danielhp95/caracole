package io.github.danielhp95.caracole.viewer.shapes

import io.github.danielhp95.caracole.viewer.ViewerData
import io.github.danielhp95.caracole.viewer.testing.replays.ShapesReplay
import io.github.danielhp95.caracole.viewer.theory.Theory
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/** viewer.shapes.Voicings answers as viewer/voicings.py: every record of vectors/viewer/voicings.jsonl
 * (ShapesReplay); here its tuning read from the data, what notesOf refuses, a base fret as big as Python's int, and
 * its LRU cache. */
class VoicingsTest {
    @Test fun everyRecordIsVoicingsPys() = ShapesReplay.voicings()

    private fun ch(name: String) = Theory.parseChord(name)!!
    private fun p(frets: String, fingers: String = "000000", base: Int = 1, barres: List<Int> = emptyList()) =
        Voicings.position(frets, fingers, base, barres)

    @Test fun theTuningIsTheDatas() {
        val data = ViewerData.table("instruments").getValue("voicings").jsonObject
        assertEquals(data.getValue("TUNING").jsonArray.map { it.jsonPrimitive.int }, Voicings.TUNING)
        assertEquals(4, Voicings.MAX_POSITIONS)
    }

    @Test fun positionsAreReadAsTheNotesTheySound() {
        assertEquals(listOf(48, 52, 55, 60, 64), Voicings.notesOf(p("x32010", "032010")))
        assertEquals(listOf(48, 55, 60, 64, 67), Voicings.notesOf(p("x13331", "012341", 3, listOf(1))))
        assertEquals(listOf(48, 52, 55, 60, 64), Voicings.notesOf(p("x３２０１０")))  // fullwidth digits are digits
        assertFailsWith<IllegalArgumentException> { Voicings.notesOf(p("x320100")) }  // seven strings: zip(strict)
    }

    @Test fun aDefinesBaseFretIsKeptWholeAsPythonsInt() {
        // 10**20 + 9: a base fret of 1 an octave's multiple up, so its open G is the lowest note and C plays C/G
        val (c, big) = Voicings.parseDefine("C base-fret 100000000000000000009 frets x 3 2 0 1 0")!!
        assertEquals(ch("C"), c)
        assertEquals("100000000000000000009", big[2].jsonPrimitive.content)
        assertTrue(Voicings.plays(big, ch("C")))
        assertTrue(Voicings.plays(big, ch("C/G")))
        assertFalse(Voicings.plays(p("x32010"), ch("C/G")))
        assertFailsWith<ArithmeticException> { Voicings.notesOf(big) }  // the skeleton's Ints
        val shapes = Voicings.sheetShapes(listOf(ch("C") to big, ch("C") to p("x32010"), ch("C") to big))
        assertEquals(2, shapes.getValue("0,,").jsonObject.getValue("mine").jsonPrimitive.int)
        assertEquals(big, shapes.getValue("0,,").jsonObject.getValue("list").jsonArray[0])
        assertFailsWith<IllegalArgumentException> { Voicings.parseDefine("C base-fret ${"9".repeat(4301)} frets x 3 2 0 1 0") }
    }

    @Test fun answersAreKeptAsPythonsCacheKeepsThemNoMore() {
        val kept = Kept<Int, String>(2)
        var made = 0
        fun ask(n: Int) = kept.getOrPut(n) { made++; "answer $n" }
        assertEquals("answer 1", ask(1))
        ask(2)
        ask(1)  // the least recently used is now 2
        ask(3)
        assertEquals(3, made)
        ask(1)
        assertEquals(3, made)  // kept
        ask(2)
        assertEquals(4, made)  // let go for 3, made again
    }
}
