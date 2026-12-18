package io.github.danielhp95.caracole.viewer.pages

import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.viewer.testing.replays.PagesReplay
import org.junit.Test

/** viewer.pages.SheetPage is viewer/page.py: every record of vectors/viewer/pages_parts.jsonl, pages-*.jsonl and
 * page_whole.json (PagesReplay), the pages compared with their inlined stylesheets and scripts masked. */
class SheetPageTest {
    @Test fun everyPartOfThePagesFrameIsPagePys() = each("viewer/pages_parts.jsonl", PagesReplay::everyPartIsPagePys)

    @Test fun everyPageIsPagePys() = each("viewer/pages-*.jsonl", PagesReplay::everyPageIsPagePys)

    @Test fun theSmallPageIsPagePysWhole() = each("viewer/page_whole.json", PagesReplay::theWholePageIsPagePys)

    private fun each(name: String, replay: (Misses) -> Unit) {
        val misses = Misses(name)
        replay(misses)
        misses.assertNone()
    }
}
