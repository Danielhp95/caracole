package io.github.danielhp95.caracole

import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class PageLoadTest {
    private companion object {
        const val O = "http://127.0.0.1:8739"
    }

    /** A [PageLoad] on a fake clock: what it posted runs as the clock passes its time, and what it did is listed. */
    private class Timed {
        var now = 0L
        val done = ArrayList<String>()
        private val posted = ArrayList<Pair<Long, () -> Unit>>()
        val load = PageLoad(clock = { now }, post = { delay, run -> posted += (now + delay) to run },
                            show = { done += "show at $now" }, hide = { done += "hide at $now" })

        /** Its load runs: started, not yet ended. */
        val running get() = load.startedAt >= 0 && load.endedAt < 0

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
    fun stopsAtThirtySeconds() {
        val t = Timed()
        t.load.start("$O/x")
        t.time(PageLoad.LIMIT_MS - 1)
        assertEquals(listOf("show at 100"), t.done)
        t.time(1)
        assertEquals(listOf("show at 100", "hide at ${PageLoad.LIMIT_MS}"), t.done)
        assertFalse(t.running)
        t.load.end()
        assertEquals(2, t.done.size, "an end after the stop hides nothing more")
    }

    /** The page shown, painted already, sends its onPageFinished after a press began the next load: that end is the
     * old page's, and the bar stays until the new page arrives. */
    @Test
    fun aLateFinishOfThePageLeftEndsNotTheNextLoad() {
        val t = Timed()
        t.load.start("$O/a/sheet.html")
        t.time(20)
        t.load.arrived("$O/#q=muse")  // the library's own late onPageFinished
        assertTrue(t.running, "the library's end is not the sheet's")
        t.time(PageLoad.DELAY_MS)
        assertEquals(listOf("show at 100"), t.done)
        t.load.began()  // the sheet's onPageStarted
        t.load.arrived("$O/a/sheet.html")
        assertFalse(t.running)
        assertEquals(listOf("show at 100", "hide at 120"), t.done)
    }

    /** A page route answered with a redirect the app takes over (a Guitar Pro file only the computer's pages list,
     * handed to another app; the web, a print): the redirect's navigation is cancelled, so no onPageStarted comes, and
     * any onPageFinished names another address. The hop taken over ends the load. */
    @Test
    fun aRedirectTheAppTakesOverEndsTheLoad() {
        val t = Timed()
        t.load.start("$O/guitar?file=a.gp")
        t.time(150)
        t.load.takenOver(redirect = true)
        assertFalse(t.running)
        assertEquals(listOf("show at 100", "hide at 150"), t.done)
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
