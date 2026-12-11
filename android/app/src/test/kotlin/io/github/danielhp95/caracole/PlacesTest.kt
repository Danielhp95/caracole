package io.github.danielhp95.caracole

import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull
import kotlin.test.assertTrue

class PlacesTest {
    private val library = "http://127.0.0.1:8739/#"
    private val sheet = "http://127.0.0.1:8739/A/B/sheet.html"
    /** The view's width, in its pixels. */
    private val W = 1080
    /** The text size, in percent; the view's height and the page's full height then, in the view's pixels. */
    private val Z = 100
    private val V = 2_000
    private val H = 22_000

    /** A place waits, through a reload begun before it was put back, until it is put back: then it is gone. */
    @Test fun thePageLeftComesBackAtItsPlaceUntilItIsPutBack() {
        val places = Places()
        places.leaving(0, library, 1500, W, opensNew = true, zoom = Z, view = V, full = H)
        assertEquals(1500, places.waiting(0, library, W, Z)?.y)
        assertEquals(1500, places.waiting(0, library, W, Z)?.y, "still waiting: a reload begun before it was put back")
        places.used(0)
        assertNull(places.waiting(0, library, W, Z)?.y, "put back: a reload after it is left alone")
    }

    @Test fun anotherPageAtThatIndexGetsNoPlaceAndTakesItAway() {
        val places = Places()
        places.leaving(0, library, 1500, W, opensNew = true, zoom = Z, view = V, full = H)
        assertNull(places.waiting(0, "http://127.0.0.1:8739/#q=muse", W, Z)?.y)
        assertNull(places.waiting(0, library, W, Z)?.y)
    }

    @Test fun aPageLeftAtItsTopHasNoPlaceToPutBack() {
        val places = Places()
        places.leaving(0, library, 0, W, opensNew = true, zoom = Z, view = V, full = H)
        assertNull(places.waiting(0, library, W, Z)?.y)
        assertEquals(emptyMap(), places.held)
    }

    /** Back from a sheet scrolled down, then the same sheet opened again from the library: the new page at index 1
     * gets no place, as opening it drops the forward history the old one was in. */
    @Test fun aNewEntryDropsThePlacesPastThePageLeft() {
        val places = Places()
        places.leaving(0, library, 1500, W, opensNew = true, zoom = Z, view = V, full = H)  // the library, to the sheet
        places.leaving(1, sheet, 900, W, opensNew = false, zoom = Z, view = V, full = H)     // Back from the sheet
        assertEquals(1500, places.waiting(0, library, W, Z)?.y)
        places.used(0)
        places.leaving(0, library, 1500, W, opensNew = true, zoom = Z, view = V, full = H)  // the same sheet again
        assertEquals(mapOf(0 to 1500), places.held)
        assertNull(places.waiting(1, sheet, W, Z)?.y)
    }

    /** Back keeps the forward history: a place past the page left stays. */
    @Test fun backKeepsThePlacesAhead() {
        val places = Places()
        places.leaving(2, sheet, 300, W, opensNew = false, zoom = Z, view = V, full = H)
        places.leaving(1, library, 1500, W, opensNew = false, zoom = Z, view = V, full = H)
        assertEquals(mapOf(2 to 300, 1 to 1500), places.held)
    }

    @Test fun atMostAHistorysWorthOfPlacesAreHeldTheOldestLeftGoingFirst() {
        val places = Places()
        for (i in 0 until Places.MOST + 5) places.leaving(i, "$library$i", 100 + i, W, opensNew = false, zoom = Z, view = V, full = H)
        assertEquals(Places.MOST, places.held.size)
        assertNull(places.waiting(0, "${library}0", W, Z)?.y)
        assertEquals(100 + Places.MOST + 4, places.waiting(Places.MOST + 4, "$library${Places.MOST + 4}", W, Z)?.y)
    }

    /** A place is in pixels of the width it was noted at: the screen turned or resized since, the page reflowed, and
     * the place is dropped (the WebView's own restoration stands), never converted. */
    @Test fun aPlaceNotedAtAnotherWidthIsDropped() {
        val places = Places()
        places.leaving(0, library, 1500, 1080, opensNew = true, zoom = Z, view = V, full = H)
        assertNull(places.waiting(0, library, 2400, Z)?.y)
        assertEquals(emptyMap(), places.held)
        assertNull(places.waiting(0, library, 1080, Z)?.y, "gone, not waiting for the width to come back")
    }

    /** What a commit is, from the main-frame requests and the history entry alone, known at the commit: no request,
     * restored; a request at another entry than the last page's, a step; at the same entry, a page loaded over it. */
    @Test fun aCommitIsKnownByItsRequestAndItsEntry() {
        assertEquals(Places.Commit.RESTORED, Places.commitOf(asked = false, sameEntry = false))
        assertEquals(Places.Commit.RESTORED, Places.commitOf(asked = false, sameEntry = true))
        assertEquals(Places.Commit.STEPPED, Places.commitOf(asked = true, sameEntry = false))
        assertEquals(Places.Commit.SAME_ENTRY, Places.commitOf(asked = true, sameEntry = true))
    }

    /** A restored page is placed with nothing read of the page (no navigation type): at its commit, so no frame is drawn
     * at the top the WebView put it at before the place is back. */
    @Test fun aRestoredPageIsPlacedWithNothingReadOfThePage() {
        val places = Places()
        places.leaving(0, library, 1500, W, opensNew = true, zoom = Z, view = V, full = H)
        assertEquals("restored", places.committed(0, Places.Commit.RESTORED, type = null))
        assertEquals(1500, places.waiting(0, library, W, Z)?.y, "still waiting until it is put back")
    }

    /** A history step's load and a reload are placed by their navigation's type. */
    @Test fun aBackForwardLoadOrAReloadPutsThePlaceBack() {
        for ((commit, type, how) in listOf(Triple(Places.Commit.STEPPED, "back_forward", "loaded"),
                                            Triple(Places.Commit.SAME_ENTRY, "reload", "reloaded"))) {
            val places = Places()
            places.leaving(0, library, 1500, W, opensNew = true, zoom = Z, view = V, full = H)
            assertEquals(how, places.committed(0, commit, type))
            assertEquals(1500, places.waiting(0, library, W, Z)?.y, "still waiting until it is put back")
        }
    }

    /** The page opened anew at the index and address of a place (a same-address link, the app's own page), whole
     * already or not when its commit is heard: the place is used up, so a later reload of the new page (from its top)
     * is never pulled to it. */
    @Test fun aPageOpenedAnewOverTheOneShownUsesThePlaceUp() {
        val places = Places()
        places.leaving(0, library, 1500, W, opensNew = true, zoom = Z, view = V, full = H)
        assertNull(places.committed(0, Places.Commit.SAME_ENTRY, type = "navigate"))
        assertNull(places.waiting(0, library, W, Z)?.y)
    }

    /** A history step back to a restored page whose own reload asked for it before its commit was heard: asked for, at
     * another entry, its navigation the one it was first loaded by. The place waits for that reload, which puts it
     * back. */
    @Test fun aStepToAPageReloadingItselfKeepsThePlaceForThatReload() {
        val places = Places()
        places.leaving(0, library, 1500, W, opensNew = true, zoom = Z, view = V, full = H)
        assertNull(places.committed(0, Places.Commit.STEPPED, type = "navigate"))
        assertEquals(1500, places.waiting(0, library, W, Z)?.y)
        assertEquals("reloaded", places.committed(0, Places.Commit.SAME_ENTRY, type = "reload"))
    }

    /** The text size changed since the place was noted (a pinch on the sheet left over it): every line is taller or
     * shorter, and the page's height with them, so the place keeps the line at the screen's middle, once the page's
     * height has settled (the same at two steps), clamped to the page. */
    @Test fun aPlaceNotedAtAnotherTextSizeKeepsItsMiddleOnceThePageHasSettled() {
        val places = Places()
        places.leaving(0, library, 1500, W, opensNew = true, zoom = 100, view = 2_000, full = 12_000)
        val spot = places.waiting(0, library, W, 125)!!
        assertEquals(1500, spot.y)
        assertNull(spot.at(full = 6_000, view = 2_000, before = -1), "the page still growing: not yet")
        assertNull(spot.at(full = 11_000, view = 2_000, before = 6_000), "not yet settled")
        // The middle at 2500 of 12000, at 3125 of 15000: less half the view, 2125.
        assertEquals(2125, spot.at(full = 15_000, view = 2_000, before = 15_000))
        assertNull(spot.at(full = 0, view = 2_000, before = 0), "a page of no height: nowhere")
        assertEquals(1500, places.waiting(0, library, W, 125)?.y, "still waiting until it is put back")
    }

    /** At the text size it was noted at, the place is its pixel, once the page scrolls that far: another height alone
     * (rows a sync added or took away) is never scaled. */
    @Test fun aPlaceAtTheSameTextSizeIsItsPixelOnceThePageIsTallEnough() {
        val places = Places()
        places.leaving(0, library, 1500, W, opensNew = true, zoom = 100, view = 2_000, full = 12_000)
        val spot = places.waiting(0, library, W, 100)!!
        assertNull(spot.at(full = 3_499, view = 2_000, before = 3_499))
        assertEquals(1500, spot.at(full = 3_500, view = 2_000, before = -1))
        assertEquals(1500, spot.at(full = 32_000, view = 2_000, before = 4_000), "another height alone (rows added): the pixel")
        assertEquals(1500, spot.at(full = 12_000, view = 2_000, before = 12_000), "the same heights: the pixel")
    }

    /**
     * A uniform list ([rows] lines [ROW] high, in a view [view] high), its text size changed so that every line is [k]
     * times as high, the view [viewNow] high: the line at the screen's middle stays the middle line, for a reader near
     * the top, in the middle and near the bottom (the first, middle and last lines that can be at the middle on both
     * pages). The ratio of the scrollable heights put the middle (k−1)·V·(1/2 − y/(H−V)) off: rows off near either
     * end.
     */
    private fun middleKept(rows: Int, view: Int, k: Double, viewNow: Int = view): List<Int> {
        val full = rows * ROW
        val fullNow = Math.round(full * k).toInt()
        val rowNow = fullNow.toDouble() / rows
        fun mid(r: Int) = (r + 0.5) * ROW
        val can = (0 until rows).filter { r ->
            mid(r) >= view / 2.0 && mid(r) <= full - view / 2.0 &&
                mid(r) * k >= viewNow / 2.0 && mid(r) * k <= fullNow - viewNow / 2.0
        }
        assertTrue(can.isNotEmpty(), "rows=$rows k=$k: some line can be at the middle on both pages")
        val tried = listOf(can.first(), can[can.size / 2], can.last())
        for (r in tried) {
            val y = Math.round(mid(r) - view / 2.0).toInt()
            val places = Places()
            places.leaving(0, library, y, W, opensNew = true, zoom = 100, view = view, full = full)
            val spot = places.waiting(0, library, W, Math.round(100 * k).toInt())!!
            val put = spot.at(full = fullNow, view = viewNow, before = fullNow)!!
            assertTrue(put in 0..(fullNow - viewNow), "rows=$rows k=$k line $r: $put within the page")
            val middle = ((put + viewNow / 2.0) / rowNow).toInt()
            assertEquals(r, middle, "rows=$rows k=$k: line $r at the middle (y $y put back at $put)")
        }
        return tried
    }

    @Test fun theMiddleLineStaysTheMiddleLineOnALongList() {
        for (k in listOf(0.5, 1.38, 2.5)) {
            val tried = middleKept(rows = 2_000, view = 2_000, k = k)
            assertTrue(tried.first() < 30 && tried.last() > 1_970, "near the top and near the bottom: $tried")
        }
    }

    @Test fun theMiddleLineStaysTheMiddleLineOnAShortList() {
        // The page barely taller than the view: 24 lines in a view of 20. At half the text size it is shorter than the
        // view, and the page goes to its top (the clamps, below).
        for (k in listOf(1.38, 2.5)) middleKept(rows = 24, view = 2_000, k = k)
        val places = Places()
        places.leaving(0, library, 300, W, opensNew = true, zoom = 100, view = 2_000, full = 2_400)
        assertEquals(0, places.waiting(0, library, W, 50)!!.at(full = 1_200, view = 2_000, before = 1_200))
        // A page twice the view, at three quarters of the text size.
        middleKept(rows = 40, view = 2_000, k = 0.75)
    }

    /** A view of another height now (the keyboard gone, a bar hidden): half of each side's taken off. */
    @Test fun theMiddleLineStaysTheMiddleLineInAViewOfAnotherHeight() {
        for (k in listOf(0.5, 1.38, 2.5)) middleKept(rows = 2_000, view = 2_000, k = k, viewNow = 1_700)
        middleKept(rows = 40, view = 2_000, k = 1.38, viewNow = 2_300)
    }

    /** The old rule would have missed: on a long list near the top, at 1.38, by rows. */
    @Test fun theScrollableHeightsRatioWouldHaveMissedNearTheTop() {
        val (view, full, k) = Triple(2_000, 200_000, 1.38)
        val y = 1_050  // the middle at 2050: line 20
        val fullNow = (full * k).toInt()
        val byRatio = (y.toLong() * (fullNow - view) / (full - view)).toInt()
        val byMiddle = Places.anchored(y, view, full, view, fullNow)
        assertEquals(20, ((byMiddle + view / 2.0) / (ROW * k)).toInt())
        assertTrue(((byRatio + view / 2.0) / (ROW * k)).toInt() <= 17, "the ratio's middle rows short: $byRatio")
    }

    @Test fun theAnchorIsClampedToThePage() {
        assertEquals(8_000, Places.anchored(y = 9_000, viewThen = 2_000, fullThen = 11_000, viewNow = 2_000, fullNow = 10_000),
                     "past the page's foot: at its foot")
        assertEquals(0, Places.anchored(y = 100, viewThen = 2_000, fullThen = 10_000, viewNow = 2_000, fullNow = 5_000),
                     "above its top: at its top")
        assertEquals(0, Places.anchored(y = 500, viewThen = 2_000, fullThen = 3_000, viewNow = 2_000, fullNow = 1_500),
                     "a page shorter than the view now: at its top")
        assertEquals(500, Places.anchored(y = 500, viewThen = 2_000, fullThen = 0, viewNow = 2_000, fullNow = 8_000),
                     "a height then of none: the place as it is")
        assertEquals(1_500, Places.anchored(y = 1_500, viewThen = 2_000, fullThen = 12_000, viewNow = 2_000, fullNow = 12_000),
                     "the same heights: the place as it is")
    }

    private companion object {
        /** A line's height, in the view's pixels, at the text size the place was noted at. */
        const val ROW = 100
    }
}
