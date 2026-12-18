package io.github.danielhp95.caracole.viewer.harmony

import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.viewer.testing.replays.HarmonyReplay
import io.github.danielhp95.caracole.viewer.theory.Chord
import io.github.danielhp95.caracole.viewer.theory.Key
import io.github.danielhp95.caracole.viewer.theory.Theory
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertTrue

/** viewer.harmony's chord half answers as viewer/harmony.py: every record of vectors/viewer/harmony_chords.jsonl
 * (HarmonyReplay); here that what it keeps and hands out no caller can change, and Python's capitalize. */
class HarmonyTest {
    private val c = Key(0, "ionian")

    @Test fun everyRecordIsHarmonyPys() {
        val misses = Misses("harmony")
        HarmonyReplay.chords(misses)
        misses.assertNone()
    }

    private fun ch(name: String): Chord = Theory.parseChord(name) ?: throw AssertionError("no chord $name")

    @Test fun answersAreKeptAndAListHandedOutIsACopy() {
        val first = Harmony.glossary(listOf(ch("C"), ch("G")), c)
        (first as MutableList).clear()
        assertTrue(Harmony.glossary(listOf(ch("C"), ch("G")), c).isNotEmpty())
        val tones = Harmony.chordTones(ch("C"), c)
        (tones as MutableList).add("X" to "?")
        assertEquals(listOf("C" to "R", "E" to "3", "G" to "5"), Harmony.chordTones(ch("C"), c))
        val scale = Harmony.soloScale(ch("C"), c).second
        (scale as MutableList).clear()
        assertEquals(7, Harmony.soloScale(ch("C"), c).second.size)
        val chords = mutableListOf(ch("C"), ch("G"))
        val before = Harmony.glossary(chords, c)
        chords.add(ch("Bb"))  // the list asked with, changed after, changes nothing kept
        assertEquals(before, Harmony.glossary(listOf(ch("C"), ch("G")), c))
        assertEquals(Harmony.explain(ch("D"), c, ch("G")), Harmony.explain(ch("D"), c, ch("G")))
    }

    @Test fun whatTheChordHalfKeepsNoCallerCanChange() {
        // harmony-progressions' tables call HarmonyChords itself, past Harmony's copies: what it keeps is as frozen
        // as Python's tuples.
        val kept = listOf(
            HarmonyChords.glossary(listOf(ch("C"), ch("G7")), c),
            HarmonyChords.chordTones(ch("G7"), c),
            HarmonyChords.soloScale(ch("G7"), c).second,
        )
        for (list in kept) {
            assertFailsWith<UnsupportedOperationException> { (list as MutableList<*>).clear() }
        }
        assertFailsWith<UnsupportedOperationException> {
            @Suppress("UNCHECKED_CAST")
            (HarmonyChords.toneNames(ch("G7")) as MutableMap<Int, String>).clear()
        }
    }

    @Test fun aModeHarmonyHasNoWordForIsCapitalizedAsPythonDoes() {
        assertEquals("Dorian", HarmonyChords.modeWord("dorian"))
        // str.capitalize's title case (U+01C5, Python's "ǆorian".capitalize()), never the upper case U+01C4
        assertEquals("\u01C5orian", HarmonyChords.modeWord("\u01C6orian"))
    }
}
