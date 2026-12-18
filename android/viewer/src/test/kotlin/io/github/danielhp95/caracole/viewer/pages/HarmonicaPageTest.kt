package io.github.danielhp95.caracole.viewer.pages

import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.viewer.testing.replays.HarmonicaPageReplay
import org.junit.Test

/** viewer.pages.HarmonicaPage writes a harmonica tab's page as viewer/harptab_page.py does: every record of
 * vectors/viewer/harmonica_pages.jsonl and the page kept whole (HarmonicaPageReplay), and its data the module's. */
class HarmonicaPageTest {
    @Test fun theDataIsTheModules() = Misses("harmonica_page.json").let { HarmonicaPageReplay.data(it); it.assertNone() }

    @Test fun everyPageRecordIsHarptabPagePys() = HarmonicaPageReplay.pages()

    @Test fun aSmallPageIsPythonsByteForByte() = HarmonicaPageReplay.whole()
}
