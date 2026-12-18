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

/** viewer.harmony's progressions answer as viewer/harmony.py's: every record of vectors/viewer/harmony_progressions.jsonl
 * (HarmonyReplay); here the pop progression in every turn and key, a key's code-point order, the catalogue's keys,
 * and that what it hands out no caller can change. */
class ProgressionsTest {
    private val c = Key(0, "ionian")
    private val aMinor = Key(9, "aeolian")

    @Test fun everyRecordIsHarmonyPys() {
        val misses = Misses("harmony progressions")
        HarmonyReplay.progressions(misses)
        misses.assertNone()
    }

    private fun ch(name: String): Chord = Theory.parseChord(name) ?: throw AssertionError("no chord $name")

    private fun section(names: String): List<Chord?> = names.trim().split(Regex(" +")).filter { it.isNotEmpty() }
        .map { if (it == "N.C.") null else ch(it) }

    private fun named(names: String, key: Key): Progression {
        val found = Harmony.progressions(listOf("Verse" to section(names)), key)
        assertEquals(1, found.size, names)
        return found[0].second
    }

    @Test fun thePopProgressionIsNamedInEveryTurnAndKey() {
        val pop = listOf("C", "G", "Am", "F").map(::ch)
        for (tonic in 0 until 12) {
            val chords = pop.map { Chord(Math.floorMod(it.root + tonic, 12), it.quality) }
            for (turn in 0 until 4) {
                val turned = chords.drop(turn) + chords.take(turn)
                val found = Harmony.progressions(listOf("Chorus" to turned), Key(tonic, "ionian"))
                assertEquals(listOf("Chorus" to "the pop progression"), found.map { (n, p) -> n to p.name })
            }
        }
        val minor = named("Am F C G", aMinor)
        assertEquals(listOf("i", "♭VI", "♭III", "♭VII") to "the pop progression", minor.numerals to minor.name)
    }

    @Test fun aKeyTurnsWhereItsNumeralsSortFirstByCodePoint() {
        // Python compares str by code point: U+FFFD sorts before U+1F600, which UTF-16 units would put first.
        assertEquals("� 😀", Harmony.progressionKey(listOf("😀", "�")))
    }

    @Test fun theCatalogueKeysEachReadingByItsKey() {
        val keys = Harmony.catalogue()
        assertEquals("the pop progression", keys["I V vi IV"])
        assertEquals("the pop progression", keys["i ♭VI ♭III ♭VII"])
        assertEquals("I V vi IV", keys.keys.first())
    }

    @Test fun answersAreFrozenAndAListHandedOutIsACopy() {
        val sections = listOf("Verse" to section("C G"))
        val found = Harmony.progressions(sections, c)
        (found as MutableList).clear()
        assertTrue(Harmony.progressions(sections, c).isNotEmpty())
        val p = Harmony.progressions(sections, c)[0].second
        assertFailsWith<UnsupportedOperationException> { (p.numerals as MutableList).clear() }
        val keys = Harmony.catalogue()
        (keys as MutableMap).clear()
        assertTrue(Harmony.catalogue().isNotEmpty())
        val typed = Harmony.readTyped("i VII")
        (typed as MutableList).clear()
        assertEquals(listOf("i", "♭VII"), Harmony.readTyped("i VII"))
    }
}
