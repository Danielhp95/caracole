package io.github.danielhp95.caracole

import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class PageLoadTest {
    /** A [PageLoad] on a fake clock: what it posted runs as the clock passes its time, and what it did is listed. */
    private class Timed {
        var now = 0L
        val done = ArrayList<String>()
        private val posted = ArrayList<Pair<Long, () -> Unit>>()
        val load = PageLoad(clock = { now }, post = { delay, run -> posted += (now + delay) to run },
                            show = { done += "show at $now" }, hide = { done += "hide at $now" })

        fun time(ms: Long) {
            val until = now + ms
            while (true) {
                val next = posted.filter { it.first <= until }.minByOrNull { it.first } ?: break
                posted.remove(next)
                now = next.first
                next.second()
            }
            now = until
        }
    }

    @Test
    fun showsAfterTheDelayAndHidesAtTheEnd() {
        val t = Timed()
        t.load.start()
        t.time(PageLoad.DELAY_MS - 1)
        assertEquals(emptyList(), t.done)
        t.time(1)
        assertEquals(listOf("show at ${PageLoad.DELAY_MS}"), t.done)
        assertTrue(t.load.running)
        t.time(400)
        t.load.end()
        assertEquals(listOf("show at 100", "hide at 500"), t.done)
        assertFalse(t.load.running)
        t.time(PageLoad.LIMIT_MS)
        assertEquals(listOf("show at 100", "hide at 500"), t.done, "nothing more once it ended")
    }

    @Test
    fun aQuickLoadNeverShows() {
        val t = Timed()
        t.load.start()
        t.time(60)
        t.load.end()
        t.time(PageLoad.LIMIT_MS)
        assertEquals(emptyList(), t.done)
    }

    @Test
    fun aSecondStartChangesNothing() {
        val t = Timed()
        t.load.start()
        t.time(80)
        t.load.start()  // a Back's and then its onPageStarted, say: still the first one's 100 ms
        t.time(20)
        assertEquals(listOf("show at 100"), t.done)
        t.time(PageLoad.LIMIT_MS - 100)
        assertEquals(listOf("show at 100", "hide at ${PageLoad.LIMIT_MS}"), t.done, "the first start's 30 s")
    }

    @Test
    fun stopsAtThirtySeconds() {
        val t = Timed()
        t.load.start()
        t.time(PageLoad.LIMIT_MS - 1)
        assertEquals(listOf("show at 100"), t.done)
        t.time(1)
        assertEquals(listOf("show at 100", "hide at ${PageLoad.LIMIT_MS}"), t.done)
        assertFalse(t.load.running)
        t.load.end()
        assertEquals(2, t.done.size, "an end after the stop hides nothing more")
    }

    @Test
    fun anEndedLoadsLateTimersTouchTheNextOne() {
        val t = Timed()
        t.load.start()
        t.time(50)
        t.load.end()
        t.time(30)
        t.load.start()  // at 80: its own 100 ms, never the first one's
        t.time(50)
        assertEquals(emptyList(), t.done)
        t.time(50)
        assertEquals(listOf("show at 180"), t.done)
        t.time(PageLoad.LIMIT_MS - 100 - 1)
        assertEquals(listOf("show at 180"), t.done, "the first one's 30 s stops nothing")
        t.time(1)
        assertEquals(listOf("show at 180", "hide at ${80 + PageLoad.LIMIT_MS}"), t.done)
    }

    @Test
    fun startedStartsOnlyWhenNoneRuns() {
        val t = Timed()
        // An onPageStarted no start saw begin (a script's history.back()): it starts one.
        t.load.started()
        t.time(PageLoad.DELAY_MS)
        assertEquals(listOf("show at 100"), t.done)
        // The onPageStarted of a load already running changes nothing.
        t.load.end()
        t.load.start()
        t.time(70)
        t.load.started()
        t.time(30)
        assertEquals(listOf("show at 100", "hide at 100", "show at 200"), t.done)
    }

    @Test
    fun itSaysWhenItStartedAndShowed() {
        val t = Timed()
        t.time(1_000)
        t.load.start()
        assertEquals(1_000, t.load.startedAt)
        assertEquals(-1, t.load.shownAt)
        assertEquals(-1, t.load.endedAt)
        t.time(PageLoad.DELAY_MS)
        assertEquals(1_100, t.load.shownAt)
        t.time(250)
        t.load.end()
        assertEquals(1_350, t.load.endedAt)
        t.load.start()
        assertEquals(-1, t.load.shownAt, "a new load, not yet shown")
        assertEquals(-1, t.load.endedAt, "nor ended")
    }

    @Test
    fun sameDocumentIgnoresTheFragmentAlone() {
        assertTrue(PageLoad.sameDocument("http://127.0.0.1:8739/x#a", "http://127.0.0.1:8739/x#b"))
        assertTrue(PageLoad.sameDocument("http://127.0.0.1:8739/x", "http://127.0.0.1:8739/x#panel"))
        assertTrue(PageLoad.sameDocument("http://127.0.0.1:8739/x?t=2#a", "http://127.0.0.1:8739/x?t=2"))
        assertFalse(PageLoad.sameDocument("http://127.0.0.1:8739/x", "http://127.0.0.1:8739/y"))
        assertFalse(PageLoad.sameDocument("http://127.0.0.1:8739/x?t=1", "http://127.0.0.1:8739/x?t=2"))
        // The server answers both, and the WebView loads each.
        assertFalse(PageLoad.sameDocument("http://127.0.0.1:8739/", "http://127.0.0.1:8739/index.html"))
        assertFalse(PageLoad.sameDocument(null, "http://127.0.0.1:8739/"))
        assertFalse(PageLoad.sameDocument("http://127.0.0.1:8739/", null))
    }

    @Test
    fun aFragmentNavigationIsOneToAnAddressWithAFragment() {
        val o = "http://127.0.0.1:8739"
        // To another fragment of the page shown, or to one from none: the document stays.
        assertTrue(PageLoad.fragmentNavigation("$o/x#b", "$o/x#a"))
        assertTrue(PageLoad.fragmentNavigation("$o/#sheet=sync", "$o/"))
        assertTrue(PageLoad.fragmentNavigation("$o/x#a", "$o/x#a"))
        // To an address with no fragment, the document loads again (the HTML standard's navigate): `/` from `/#q=muse`.
        assertFalse(PageLoad.fragmentNavigation("$o/", "$o/#q=muse"))
        assertFalse(PageLoad.fragmentNavigation("$o/x", "$o/x"))
        // Another document.
        assertFalse(PageLoad.fragmentNavigation("$o/y#a", "$o/x#a"))
        assertFalse(PageLoad.fragmentNavigation("$o/#a", null))
        assertFalse(PageLoad.fragmentNavigation(null, "$o/"))
    }
}
