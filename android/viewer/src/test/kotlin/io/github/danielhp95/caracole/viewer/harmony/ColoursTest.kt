package io.github.danielhp95.caracole.viewer.harmony

import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.viewer.testing.replays.HarmonyReadReplay
import org.junit.Test
import kotlin.test.assertTrue

/** viewer.harmony.Colours answers as viewer/colours.py: every record of vectors/harmony/colours.jsonl
 * (HarmonyReadReplay), and the chips read from harmony.json. */
class ColoursTest {
    @Test fun everyRecordIsColoursPys() {
        val misses = Misses("harmony-read")
        HarmonyReadReplay.replayColours(misses)
        misses.assertNone()
    }

    @Test fun theChipsAreHarmonyJsons() {
        assertTrue(Colours.CHIPS.all { id -> Colours.COLOURS.any { it.id == id } })
        assertTrue(Colours.CHIPS.none { it in Colours.STRUCK })
        assertTrue("axis" in Colours.CHIPS && "flat-seven" in Colours.STRUCK)
    }
}
