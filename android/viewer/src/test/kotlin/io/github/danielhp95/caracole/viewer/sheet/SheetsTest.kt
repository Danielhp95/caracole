package io.github.danielhp95.caracole.viewer.sheet

import io.github.danielhp95.caracole.core.testing.ForbiddenApis
import io.github.danielhp95.caracole.viewer.testing.replays.SheetReplay
import org.junit.Test
import java.io.File
import kotlin.test.assertEquals
import kotlin.test.assertNull

/** viewer.sheet reads a sheet as viewer/sheet.py and page.py's reading functions do: every record of
 * vectors/viewer/sheet.jsonl (SheetReplay); here that it asks the JDK nothing about text, and lines and whitespace as
 * Python's str reads them. */
class SheetsTest {
    @Test fun everyRecordIsSheetPysAndPagePys() = SheetReplay.sheets()

    @Test fun viewerSheetNeverAsksTheJdkAboutText() {
        // as :core and :server never do (core.testing.ForbiddenApis); Gradle runs the tests in :viewer's folder
        val found = ForbiddenApis.check(File("src/main/kotlin/io/github/danielhp95/caracole/viewer/sheet"))
        assertEquals(emptyList(), found)
    }

    private fun c(i: Int) = Item.Chord(i)

    @Test fun linesArePythonsAndTheirWhitespaceToo() {
        // str.splitlines: \x0b, \x1c and U+2028 end a line; a no-break space is whitespace, a zero-width one is not
        val s = Sheets.parse("{title: T}\n[G]one\u000b[D]two\u2028three\u00a0\n\u200b\n")
        assertEquals(listOf(Lyrics(listOf(c(0) to "one")), Lyrics(listOf(c(1) to "two")), Text("three"), Text("\u200b")),
                     s.sections[0].lines)
        assertEquals("Verse", Sheets.parse("{ COMMENT :\u3000Verse\u3000}\nla\n").sections[0].label)
        assertEquals("comment" to "Verse 1", Sheets.directive("{comment: Verse 1}"))
        assertNull(Sheets.directive("[Am]la"))
    }
}
