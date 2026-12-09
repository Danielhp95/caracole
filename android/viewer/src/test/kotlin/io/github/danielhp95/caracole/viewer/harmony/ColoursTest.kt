package io.github.danielhp95.caracole.viewer.harmony

import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.viewer.testing.replays.HarmonyReadReplay
import io.github.danielhp95.caracole.viewer.theory.Key
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/** viewer.harmony.Colours answers as viewer/colours.py: every record of vectors/harmony/colours.jsonl
 * (HarmonyReadReplay), a few of tests/test_viewer_colours.py's cases by hand, and the chips read from harmony.json. */
class ColoursTest {
    @Test fun everyRecordIsColoursPys() {
        val misses = Misses("harmony-read")
        HarmonyReadReplay.replayColours(misses)
        misses.assertNone()
    }

    private val c = Key(0, "ionian")
    private val am = Key(9, "aeolian")

    private fun loop(text: String, repeats: Int = 2): JsonObject {
        val numerals = text.split(" ")
        return JsonObject(mapOf("numerals" to JsonArray(numerals.map(::JsonPrimitive)), "repeats" to JsonPrimitive(repeats),
                                "key" to JsonPrimitive(HarmonyProgressions.progressionKey(numerals))))
    }

    private fun heard(text: String, key: Key = c, uncertain: Boolean = false): List<String> =
        Colours.of(JsonArray(listOf(loop(text))), key, uncertain, auto = false, ireal = false)[0]

    @Test fun aColourNeedsItsLoopPlayedTwice() {
        assertTrue("double-plagal" in heard("I ♭VII IV I"))
        assertEquals(listOf(emptyList()),
                     Colours.of(JsonArray(listOf(loop("I ♭VII IV I", 1))), c, false, false, false))
        assertEquals("flat-seven/mixolydian", heard("I ♭VII IV I")[0])
        assertTrue("aeolian-shuttle" in heard("i ♭VII ♭VI ♭VII", am))
        assertEquals(listOf("double-plagal"), heard("I ♭VII IV I", uncertain = true))
    }

    @Test fun theRulesThePrecisionCheckMended() {
        assertTrue("borrowed" in heard("I ♭VII IV I"))
        assertTrue("borrowed" !in heard("I ♭VII IV I", Key(0, "mixolydian")))
        assertTrue("deceptive" in heard("ii IV V vi") && "deceptive" !in heard("vi I V"))
        assertTrue("chromatic-mediant" !in heard("i ♭III V i", am) && "neo-riemannian" !in heard("i v V i", am))
        assertTrue("neo-riemannian" !in heard("I ii° II I"))
        assertEquals(listOf(listOf("axis")), Colours.of(JsonArray(listOf(loop("I V vi IV"))), c, false, false, false, null))
    }

    @Test fun theChipsAreHarmonyJsons() {
        assertTrue(Colours.CHIPS.all { id -> Colours.COLOURS.any { it.id == id } })
        assertTrue(Colours.CHIPS.none { it in Colours.STRUCK })
        assertTrue("axis" in Colours.CHIPS && "flat-seven" in Colours.STRUCK)
    }
}
