package io.github.danielhp95.caracole.viewer.harmony

import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.viewer.testing.replays.HarmonyReadReplay
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

/** viewer.harmony.Sections answers as viewer/sections.py: every record of vectors/harmony/sections.jsonl
 * (HarmonyReadReplay), and tests/test_viewer_sections.py's cases, by hand. */
class SectionsTest {
    @Test fun everyRecordIsSectionsPys() {
        val misses = Misses("harmony-read")
        HarmonyReadReplay.replaySections(misses)
        misses.assertNone()
    }

    @Test fun aLabelIsItsKindAndNumber() {
        for ((label, want) in listOf(
            "Verse 2" to ("verse" to 2L), "2nd Verse" to ("verse" to 2L), "CORO 2:" to ("chorus" to 2L),
            "Chorus x2" to ("chorus" to null), "Pré-Refrão" to ("pre-chorus" to null), "サビ" to ("chorus" to null),
            "Middle 8" to ("bridge" to null), "A" to ("A" to null), "Ending 1" to ("ending" to 1L),
            "ODYSSEUS" to (null to null), "Final Chorus" to ("chorus" to null), "Final 2" to ("outro" to 2L),
            "Chorus (2x)" to ("chorus" to null),
        )) {
            assertEquals(want, Sections.sectionKind(label) to Sections.sectionNumber(label), label)
        }
        assertNull(Sections.sectionKind(null))
    }

    @Test fun fillsAndForms() {
        assertEquals(listOf(null, null, 0, null),
                     Sections.fillFrom(listOf("Verse 1" to true, "Chorus" to true, "Verse 2" to false, "ODYSSEUS" to false)))
        assertEquals("AABA", Sections.songForm(listOf("A", "Ending 1", "Ending 2", "B", "A"), List(5) { null }))
        assertEquals("ABAC", Sections.songForm(listOf("A", "B", "A", "C"), List(4) { null }))
        assertEquals("12-bar", Sections.songForm(listOf("Verse"), listOf("the 12-bar blues")))
        assertNull(Sections.songForm(listOf("Verse", "Chorus"), listOf(null, null)))
    }

    @Test fun aHeadingAloneStaysAsWrittenAndRepeatedOnesAreNumbered() {
        assertEquals(listOf("Intro", "Chorus 1", "Verse 1", "chorus 2", "Section 5", "CHORUS 3", "Section 7"),
                     Sections.partNames(listOf("Intro", "Chorus", "Verse 1", " chorus ", null, "CHORUS", "")))
    }

    @Test fun aGroupThatWouldMeetAnotherNameOrEndsInADigitTakesBrackets() {
        assertEquals(listOf("Chorus (1)", "Chorus (2)", "Chorus 2"), Sections.partNames(listOf("Chorus", "Chorus", "Chorus 2")))
        assertEquals(listOf("Verse 1 (1)", "Verse 1 (2)", "Bridge"), Sections.partNames(listOf("Verse 1", "Verse 1", "Bridge")))
    }

    @Test fun aChineseHeadingIsNeverTurnedToTheOtherScript() {
        assertEquals(listOf("副歌 1", "主歌", "副歌 2"), Sections.partNames(listOf("副歌", "主歌", "副歌")))
    }

    @Test fun everyNameIsItsOwn() {
        val names = Sections.partNames(listOf("Chorus", "Chorus 1", "Chorus", "Bridge", "Bridge"))
        assertEquals(names.size, names.map(Normalize::fold).toSet().size)
    }
}
