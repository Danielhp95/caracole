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
    fun showsAfterTheDelayAndHidesAtTheEnd() {
        val t = Timed()
        t.load.start("$O/x")
        t.time(PageLoad.DELAY_MS - 1)
        assertEquals(emptyList(), t.done)
        t.time(1)
        assertEquals(listOf("show at ${PageLoad.DELAY_MS}"), t.done)
        assertTrue(t.running)
        t.time(400)
        t.load.end()
        assertEquals(listOf("show at 100", "hide at 500"), t.done)
        assertFalse(t.running)
        t.time(PageLoad.LIMIT_MS)
        assertEquals(listOf("show at 100", "hide at 500"), t.done, "nothing more once it ended")
    }

    @Test
    fun aQuickLoadNeverShows() {
        val t = Timed()
        t.load.start("$O/x")
        t.time(60)
        t.load.end()
        t.time(PageLoad.LIMIT_MS)
        assertEquals(emptyList(), t.done)
    }

    @Test
    fun aSecondStartChangesNothing() {
        val t = Timed()
        t.load.start("$O/x")
        t.time(80)
        t.load.start("$O/x")  // a Back's and then its onPageStarted, say: still the first one's 100 ms
        t.time(20)
        assertEquals(listOf("show at 100"), t.done)
        t.time(PageLoad.LIMIT_MS - 100)
        assertEquals(listOf("show at 100", "hide at ${PageLoad.LIMIT_MS}"), t.done, "the first start's 30 s")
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

    @Test
    fun anEndedLoadsLateTimersTouchTheNextOne() {
        val t = Timed()
        t.load.start("$O/x")
        t.time(50)
        t.load.end()
        t.time(30)
        t.load.start("$O/x")  // at 80: its own 100 ms, never the first one's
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
    fun aPageThatBeganWithNoStartIsALoadOfItsOwn() {
        val t = Timed()
        // An onPageStarted no start saw begin (a script's history.back()): it starts one.
        t.load.began()
        t.time(PageLoad.DELAY_MS)
        assertEquals(listOf("show at 100"), t.done)
        // The onPageStarted of a load already running changes nothing of its timing.
        t.load.end()
        t.load.start("$O/x")
        t.time(70)
        t.load.began()
        t.time(30)
        assertEquals(listOf("show at 100", "hide at 100", "show at 200"), t.done)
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

    /** A press while the page shown is still on its way (it began, not yet painted): a new load, whose bar the old
     * page's paint ends not. */
    @Test
    fun aPressWhileThePageShownIsOnItsWayIsANewLoad() {
        val t = Timed()
        t.load.start("$O/")
        t.load.began()
        t.time(150)
        assertEquals(listOf("show at 100"), t.done)
        t.load.start("$O/a/sheet.html")
        t.load.arrived("$O/")  // the library painted after the press
        assertTrue(t.running, "the library's paint is not the sheet's")
        t.load.began()
        t.time(50)
        t.load.arrived("$O/a/sheet.html")
        assertEquals(listOf("show at 100", "hide at 200"), t.done, "one bar throughout, hidden once the sheet arrived")
        t.time(PageLoad.LIMIT_MS)
        assertEquals(2, t.done.size)
    }

    @Test
    fun aLoadBegunOverOneNotYetShownShowsAtTheFirstOnesTime() {
        val t = Timed()
        t.load.start("$O/")
        t.load.began()
        t.time(50)
        t.load.start("$O/a/sheet.html")
        t.time(49)
        assertEquals(emptyList(), t.done)
        t.time(1)
        assertEquals(listOf("show at 100"), t.done, "one bar, 100 ms after the first start")
        assertEquals(0, t.load.startedAt)
    }

    /** A navigation that brings no page (answered 204, or dropped) sends the WebView's onPageFinished of its address
     * and no onPageStarted: that ends it. */
    @Test
    fun theEndOfANavigationThatNeverBeganIsItsOwn() {
        val t = Timed()
        t.load.start("$O/nothing")
        t.time(150)
        t.load.arrived("$O/nothing#x")
        assertFalse(t.running)
        assertEquals(listOf("show at 100", "hide at 150"), t.done)
    }

    /** A second press before the first page began: the first navigation is dropped, and its onPageFinished ends not
     * the second's load, which ends at its own page. */
    @Test
    fun theEndOfANavigationDroppedForAnotherPressEndsNotTheOther() {
        val t = Timed()
        t.load.start("$O/a/sheet.html")
        t.time(50)
        t.load.start("$O/")
        t.load.arrived("$O/a/sheet.html")  // the sheet's navigation, dropped for the library's
        assertTrue(t.running, "the dropped navigation's end is not the library's")
        t.time(100)
        assertEquals(listOf("show at 100"), t.done, "the bar at the first press's time")
        t.load.began()
        t.load.arrived("$O/")
        assertEquals(listOf("show at 100", "hide at 150"), t.done)
    }

    /** A load whose page began ends at any page's arrival: a redirect's, an error page's. */
    @Test
    fun aLoadThatBeganEndsAtTheArrivalOfWhateverCame() {
        val t = Timed()
        t.load.start("$O/x")
        t.load.began()
        t.load.arrived("$O/y")
        assertFalse(t.running)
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

    /** A link the app takes over at its first hop started no load: one running (a page on its way) goes on. */
    @Test
    fun aLinkTheAppTakesOverAtItsFirstHopEndsNoLoad() {
        val t = Timed()
        t.load.start("$O/a/sheet.html")
        t.time(20)
        t.load.takenOver(redirect = false)
        assertTrue(t.running, "the sheet still on its way")
    }

    @Test
    fun itSaysWhenItStartedAndShowed() {
        val t = Timed()
        t.time(1_000)
        t.load.start("$O/x")
        assertEquals(1_000, t.load.startedAt)
        assertEquals(-1, t.load.shownAt)
        assertEquals(-1, t.load.endedAt)
        t.time(PageLoad.DELAY_MS)
        assertEquals(1_100, t.load.shownAt)
        t.time(250)
        t.load.end()
        assertEquals(1_350, t.load.endedAt)
        t.load.start("$O/x")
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
