package io.github.danielhp95.caracole

import org.junit.Test
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/** A pull down syncs on the library page alone, scrolled to its top (the owner's ask of 2026-11-30). */
class PullToSyncTest {
    private val origin = "http://127.0.0.1:8738"

    @Test
    fun `the library page at its top may pull`() {
        assertTrue(PullToSync.mayPull("$origin/", origin, canScrollUp = false))
        assertTrue(PullToSync.mayPull("$origin/index.html", origin, canScrollUp = false))
        assertTrue(PullToSync.mayPull("$origin/#q=x&all=1", origin, canScrollUp = false))
        assertTrue(PullToSync.mayPull("$origin/?q=x", origin, canScrollUp = false))
    }

    @Test
    fun `scrolled down, it scrolls up instead`() {
        assertFalse(PullToSync.mayPull("$origin/", origin, canScrollUp = true))
    }

    @Test
    fun `any other page, origin or none never pulls`() {
        for (url in listOf("$origin/Eagles/Hotel%20California/sheet.html", "$origin/guitar?file=a.gp5", "$origin/share",
                           "http://127.0.0.1:9999/", "https://example.com/", "not a url", null)) {
            assertFalse(PullToSync.mayPull(url, origin, canScrollUp = false), url.toString())
        }
        assertFalse(PullToSync.mayPull("$origin/", null, canScrollUp = false))
    }

    @Test
    fun `the page is asked at the finger's point, in CSS pixels`() {
        val script = PullToSync.pullableAt(120.5f, 40f)
        assertTrue("document.elementFromPoint(120.5, 40.0)" in script, script)
        assertTrue("dialog[open]" in script && "scrollTop > 0" in script, script)
    }
}
