package io.github.danielhp95.caracole.viewer.harmony

import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.viewer.sheet.MusicKeys
import io.github.danielhp95.caracole.viewer.testing.replays.HarmonyReadReplay
import io.github.danielhp95.caracole.viewer.theory.Chord
import io.github.danielhp95.caracole.viewer.theory.Key
import io.github.danielhp95.caracole.viewer.theory.Theory
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** viewer.harmony.KeyReader answers as viewer/keyread.py: every record of vectors/harmony/keyread.jsonl
 * (HarmonyReadReplay), and tests/test_viewer_keyread.py's cases, by hand. */
class KeyReaderTest {
    @Test fun everyRecordIsKeyreadPys() {
        val misses = Misses("harmony-read")
        HarmonyReadReplay.replay(misses)
        misses.assertNone()
    }

    private fun ch(name: String): Chord = Theory.parseChord(name) ?: throw AssertionError("no chord $name")

    private fun section(names: String, weight: Long = 1): List<Pair<Chord, Long>> =
        names.split(" ").filter { it.isNotEmpty() }.map { ch(it) to weight }

    @Test fun theTonicThenItsMode() {
        for ((names, want) in listOf(
            "C7 C7 C7 C7 F7 F7 C7 C7 G7 F7 C7 G7" to Triple(0, "ionian", true),
            "Dm7 G Dm7 G Dm7 G Dm7 G" to Triple(2, "dorian", false),
            "G F C G G F C G" to Triple(7, "mixolydian", false),
            "Em D C D Em D C D" to Triple(4, "aeolian", false),
            "Am D Am D" to Triple(9, "dorian", false),
            "C D C D" to Triple(0, "lydian", false),
        )) {
            val r = KeyReader.read(listOf(section(names)))!!
            assertEquals(want, Triple(r.key.tonic, r.key.mode, r.blues), names)
        }
    }

    @Test fun theScoreMarginAndDoubtAreWholeNumbers() {
        val blues = KeyReader.read(listOf(section("C7 C7 C7 C7 F7 F7 C7 C7 G7 F7 C7 G7")))!!
        assertEquals(Triple(31L, 16L, false), Triple(blues.score, blues.margin, blues.uncertain))
        val vamp = KeyReader.read(listOf(section("C F C F C F")))!!
        assertEquals(Key(5, "ionian"), vamp.key)
        assertEquals(Triple(16L, 1L, true), Triple(vamp.score, vamp.margin, vamp.uncertain))
    }

    @Test fun nothingToReadIsNull() {
        assertNull(KeyReader.read(emptyList()))
        assertNull(KeyReader.read(listOf(emptyList())))
        assertTrue(KeyReader.read(listOf(section("Bdim")))!!.uncertain)
    }

    @Test fun liftsAndASectionsOwnKey() {
        val lifted = KeyReader.read(listOf(section("C G Am F C G Am F Db Ab Bbm Gb Db Ab Bbm Gb")))!!
        assertEquals(listOf(Lift(0, 8, 1)), lifted.lifts)
        assertEquals(Key(0, "ionian"), lifted.key)
        assertEquals(listOf(Lift(1, 0, 2)), KeyReader.findLifts(listOf(section("C G Am F C G Am F"), section("D A Bm G D A Bm G"))))
        val verse = section("C Am F G C Am F G")
        val bridge = section("Eb Cm Ab Bb Eb Cm Ab Bb Eb")
        assertEquals(listOf(null, Key(3, "ionian"), null), KeyReader.read(listOf(verse, bridge, verse))!!.sections)
        assertEquals(listOf<Key?>(null), KeyReader.read(listOf(section("C Am F G C Ab Bb C")))!!.sections)
    }

    @Test fun theShippedEstimatorsReadThroughIt() {
        assertEquals(Key(0, "ionian"), Theory.estimateKey("C7 C7 C7 C7 F7 F7 C7 C7 G7 F7 C7 G7".split(" ").map(::ch)))
        assertEquals(Key(2, "dorian"), Theory.estimateKey("Dm7 G Dm7 G".split(" ").map(::ch)))
        assertEquals("C", MusicKeys.estimateKey("C7 C7 C7 C7 F7 F7 C7 C7 G7 F7 C7 G7".split(" ")))
        assertEquals("E minor", MusicKeys.estimateKey("Em C G D Em".split(" ")))
        assertEquals("C", MusicKeys.estimateWeighted(listOf("Am" to 1.0, "C" to 20.0, "G" to 4.0, "F" to 4.0, "C" to 20.0)))
        assertFalse(KeyReader.readFlat(section("C F C F C F"))!!.blues)
    }
}
