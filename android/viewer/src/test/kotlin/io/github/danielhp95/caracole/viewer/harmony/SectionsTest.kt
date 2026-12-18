package io.github.danielhp95.caracole.viewer.harmony

import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.viewer.testing.replays.HarmonyReadReplay
import org.junit.Test
import kotlin.test.assertEquals

/** viewer.harmony.Sections answers as viewer/sections.py: every record of vectors/harmony/sections.jsonl
 * (HarmonyReadReplay); here that every part name folds to a name of its own. */
class SectionsTest {
    @Test fun everyRecordIsSectionsPys() {
        val misses = Misses("harmony-read")
        HarmonyReadReplay.replaySections(misses)
        misses.assertNone()
    }

    @Test fun everyNameIsItsOwn() {
        val names = Sections.partNames(listOf("Chorus", "Chorus 1", "Chorus", "Bridge", "Bridge"))
        assertEquals(names.size, names.map(Normalize::fold).toSet().size)
    }
}
