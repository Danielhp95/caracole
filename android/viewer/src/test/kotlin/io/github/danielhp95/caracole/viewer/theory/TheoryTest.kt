package io.github.danielhp95.caracole.viewer.theory

import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.viewer.testing.replays.TheoryReplay
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNotEquals
import kotlin.test.assertTrue

/** viewer.theory answers as viewer/theory.py: every record of vectors/viewer/theory.jsonl (TheoryReplay); here a
 * capo past an Int's frets, that chords and keys are frozen and every list handed out a copy, and Python's errors. */
class TheoryTest {
    @Test fun everyRecordIsTheoryPys() {
        val misses = Misses("theory")
        TheoryReplay.replay(misses)
        misses.assertNone(required = false)
    }

    @Test fun aCapoHintForACapoPastAnyFretIsFoundFromFretZeroUpAndNoFurther() {
        // a sheet's capo has no upper bound: the hints are those of a capo that sounds the same, found at once
        assertEquals(listOf(0 to "A", 2 to "G"),
                     Theory.capoHints(Key(5, "ionian"), capo = Int.MAX_VALUE - 3).map { it.first to Theory.keyName(it.second) })
    }

    @Test fun chordsAndKeysAreFrozenAndEveryListHandedOutIsACopy() {
        val tones = mutableSetOf(0, 4, 7, 11)
        val chord = Chord(0, "x", tones = tones)
        tones += 2
        assertEquals(setOf(0, 4, 7, 11), chord.tones)
        assertFailsWith<UnsupportedOperationException> { (chord.tones as MutableSet<Int>).add(5) }
        assertFailsWith<UnsupportedOperationException> { (chord.intervals as MutableSet<Int>).add(5) }
        assertFailsWith<UnsupportedOperationException> { (chord.pitchClasses as MutableSet<Int>).add(5) }
        assertFailsWith<UnsupportedOperationException> { (Theory.QUALITIES as MutableMap<String, Set<Int>>).clear() }
        assertFailsWith<UnsupportedOperationException> { (Theory.QUALITIES.getValue("m") as MutableSet<Int>).clear() }
        assertFailsWith<UnsupportedOperationException> { (Theory.MODES as MutableList<String>).clear() }
        assertFailsWith<UnsupportedOperationException> { (Theory.SCALES.getValue("ionian") as MutableList<Int>).clear() }
        assertEquals(Chord(0, "x", null, null, setOf(11, 7, 4, 0)), chord)
        assertEquals(chord.hashCode(), Chord(0, "x", tones = linkedSetOf(11, 7, 4, 0)).hashCode())
        assertNotEquals(Chord(0, "maj7", shown = "M7"), Chord(0, "maj7", shown = "maj7"))
        assertEquals(Chord(2, "m", 5), Chord(2, "m").copy(bass = 5))

        val gMajor = Key(7, "ionian")
        val dOverFSharp = Theory.parseChord("D/F#")!!
        val alts = Theory.alternatives(dOverFSharp, gMajor)
        for (got in listOf(Theory.alternatives(dOverFSharp, gMajor), Theory.spelling(gMajor), Theory.spelling(null),
                           Theory.capoHints(Key(10, "ionian")), Theory.capoHints(Key(5, "ionian"), capo = 2))) {
            (got as MutableList<*>).clear()
        }
        assertEquals(alts, Theory.alternatives(dOverFSharp, gMajor))
        assertEquals("C C# D Eb E F F# G Ab A Bb B".split(" "), Theory.spelling(gMajor))
        assertEquals("C C# D Eb E F F# G Ab A Bb B".split(" "), Theory.spelling(null))
        assertEquals(listOf(1, 3), Theory.capoHints(Key(10, "ionian")).map { it.first })
        assertEquals(listOf(0, 3), Theory.capoHints(Key(5, "ionian"), capo = 2).map { it.first })
        assertTrue(alts.isNotEmpty())
    }

    /** Python's errors: MODES.index's ValueError an IllegalArgumentException, a dict's KeyError a
     * NoSuchElementException, a tuple's IndexError an IndexOutOfBoundsException (key_name of a tonic past B; one
     * below C indexes from the end, as the edge_of records hold). */
    @Test fun aModeNoKeyHasIsPythonsError() {
        assertFailsWith<IndexOutOfBoundsException> { Theory.keyName(Key(13, "dorian")) }
        assertEquals("B", Theory.keyName(Key(-1, "ionian")))
        assertFailsWith<IllegalArgumentException> { Theory.spelling(Key(0, "minor")) }
        assertFailsWith<NoSuchElementException> { Theory.scale(Key(0, "major")) }
        assertFailsWith<NoSuchElementException> { Chord(0, "nope").intervals }
    }
}
