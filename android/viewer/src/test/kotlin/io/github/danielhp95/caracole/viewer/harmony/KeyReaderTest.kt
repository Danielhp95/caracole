package io.github.danielhp95.caracole.viewer.harmony

import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.viewer.testing.replays.HarmonyReadReplay
import io.github.danielhp95.caracole.viewer.theory.Chord
import io.github.danielhp95.caracole.viewer.theory.Theory
import org.junit.Test
import kotlin.test.assertEquals

/** viewer.harmony.KeyReader answers as viewer/keyread.py: every record of vectors/harmony/keyread.jsonl
 * (HarmonyReadReplay); here that a flat reading is the same at any weight a chord. */
class KeyReaderTest {
    @Test fun everyRecordIsKeyreadPys() {
        val misses = Misses("harmony-read")
        HarmonyReadReplay.replay(misses)
        misses.assertNone()
    }

    private fun ch(name: String): Chord = Theory.parseChord(name) ?: throw AssertionError("no chord $name")

    private fun section(names: String, weight: Long = 1): List<Pair<Chord, Long>> =
        names.split(" ").filter { it.isNotEmpty() }.map { ch(it) to weight }

    @Test fun aFlatReadingIsTheSameAtAnyWeightAChord() {
        for (names in listOf("C F C F C F", "F G Am F G Am", "C G Am F C G Am F F G Em Am F G Em Am", "Bdim")) {
            val one = KeyReader.readFlat(section(names, 1))!!
            val thousand = KeyReader.readFlat(section(names, 1000))!!
            assertEquals(Triple(one.key, one.second, one.uncertain), Triple(thousand.key, thousand.second, thousand.uncertain), names)
            assertEquals(1000 * one.score to 1000 * one.margin, thousand.score to thousand.margin, names)
        }
    }
}
