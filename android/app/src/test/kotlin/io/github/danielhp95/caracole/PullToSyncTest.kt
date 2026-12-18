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
    fun `any other page, origin or none never pulls`() {
        for (url in listOf("$origin/Eagles/Hotel%20California/sheet.html", "$origin/guitar?file=a.gp5", "$origin/share",
                           "http://127.0.0.1:9999/", "https://example.com/", "not a url", null)) {
            assertFalse(PullToSync.mayPull(url, origin, canScrollUp = false), url.toString())
        }
        assertFalse(PullToSync.mayPull("$origin/", null, canScrollUp = false))
    }

    @Test
    fun `a finger on what takes its own touches (touch-action none) never pulls`() {
        val script = PullToSync.pullableAt(10f, 20f)
        assertTrue("getComputedStyle(n).touchAction === 'none'" in script, script)
    }

    @Test
    fun `a second finger down makes the touch a pinch's, never a pull, until the gesture ends`() {
        assertTrue(PullToSync.held(downSeen = true, pullable = true, pinching = true))
        assertTrue(PullToSync.held(downSeen = false, pullable = false, pinching = true))
        assertFalse(PullToSync.held(downSeen = true, pullable = true, pinching = false))
        assertTrue(PullToSync.held(downSeen = true, pullable = false, pinching = false))  // the page said no
        assertFalse(PullToSync.held(downSeen = false, pullable = false, pinching = false))  // the down's own ask
    }
}
