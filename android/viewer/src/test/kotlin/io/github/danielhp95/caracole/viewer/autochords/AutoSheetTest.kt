package io.github.danielhp95.caracole.viewer.autochords

import io.github.danielhp95.caracole.core.testing.ForbiddenApis
import io.github.danielhp95.caracole.viewer.testing.replays.AutochordsReplay
import org.junit.Test
import java.io.File
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNull

/** viewer.autochords lays a sheet out as merge.py does: every record of vectors/autochords-sheet/merge.jsonl
 * (AutochordsReplay); here what it can't hold: no JDK text API, and the errors Lrc throws on a time too long. */
class AutoSheetTest {
    @Test fun everyRecordIsMergePys() = AutochordsReplay.merge()

    @Test fun viewerAutochordsNeverAsksTheJdkAboutText() {
        val found = ForbiddenApis.check(File("src/main/kotlin/io/github/danielhp95/caracole/viewer/autochords"))
        assertEquals(emptyList(), found)
    }

    @Test fun lrcIsReadAsMergePyReadsIt() {
        val lines = Lrc.parseWords("[offset:+500]\n[00:16.00] <00:16.00> Hel<00:16.40>lo <00:17.00>world\n[00:18.00]\n")
        assertEquals(listOf(LrcLine(15.5, "Hello world", listOf(WordStart(15.5, 0), WordStart(15.9, 3), WordStart(16.5, 6))),
                            LrcLine(17.5, "", null)), lines)
        assertEquals(listOf(12.5 to "x"), Lrc.parse("[٠٠:١٢.٥٠]x"))
        assertNull(Lrc.parseWords("[00:01]no words").single().words)
        assertFailsWith<IllegalArgumentException> { Lrc.parse("[0" + "9".repeat(5000) + ":01]x") }
        assertFailsWith<ArithmeticException> { Lrc.parse("[" + "9".repeat(400) + ":01]x") }
    }
}
