package io.github.danielhp95.caracole

import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class PlacesTest {
    private val library = "http://127.0.0.1:8739/#"
    private val sheet = "http://127.0.0.1:8739/A/B/sheet.html"
    /** The view's width, in its pixels. */
    private val W = 1080
    /** The text size, in percent, and the page's scrollable height then, in the view's pixels. */
    private val Z = 100
    private val M = 20_000

    /** A place waits, through a reload begun before it was put back, until it is put back: then it is gone. */
    @Test fun thePageLeftComesBackAtItsPlaceUntilItIsPutBack() {
        val places = Places()
        places.leaving(0, library, 1500, W, opensNew = true, zoom = Z, most = M)
        assertEquals(1500, places.waiting(0, library, W, Z)?.y)
        assertEquals(1500, places.waiting(0, library, W, Z)?.y, "still waiting: a reload begun before it was put back")
        places.used(0)
        assertNull(places.waiting(0, library, W, Z)?.y, "put back: a reload after it is left alone")
    }

    @Test fun anotherPageAtThatIndexGetsNoPlaceAndTakesItAway() {
        val places = Places()
        places.leaving(0, library, 1500, W, opensNew = true, zoom = Z, most = M)
        assertNull(places.waiting(0, "http://127.0.0.1:8739/#q=muse", W, Z)?.y)
        assertNull(places.waiting(0, library, W, Z)?.y)
    }

    @Test fun aPageLeftAtItsTopHasNoPlaceToPutBack() {
        val places = Places()
        places.leaving(0, library, 0, W, opensNew = true, zoom = Z, most = M)
        assertNull(places.waiting(0, library, W, Z)?.y)
        assertEquals(emptyMap(), places.held)
    }

    /** Back from a sheet scrolled down, then the same sheet opened again from the library: the new page at index 1
     * gets no place, as opening it drops the forward history the old one was in. */
    @Test fun aNewEntryDropsThePlacesPastThePageLeft() {
        val places = Places()
        places.leaving(0, library, 1500, W, opensNew = true, zoom = Z, most = M)  // the library, to the sheet
        places.leaving(1, sheet, 900, W, opensNew = false, zoom = Z, most = M)     // Back from the sheet
        assertEquals(1500, places.waiting(0, library, W, Z)?.y)
        places.used(0)
        places.leaving(0, library, 1500, W, opensNew = true, zoom = Z, most = M)  // the same sheet again
        assertEquals(mapOf(0 to 1500), places.held)
        assertNull(places.waiting(1, sheet, W, Z)?.y)
    }

    /** Back keeps the forward history: a place past the page left stays. */
    @Test fun backKeepsThePlacesAhead() {
        val places = Places()
        places.leaving(2, sheet, 300, W, opensNew = false, zoom = Z, most = M)
        places.leaving(1, library, 1500, W, opensNew = false, zoom = Z, most = M)
        assertEquals(mapOf(2 to 300, 1 to 1500), places.held)
    }

    @Test fun atMostAHistorysWorthOfPlacesAreHeldTheOldestLeftGoingFirst() {
        val places = Places()
        for (i in 0 until Places.MOST + 5) places.leaving(i, "$library$i", 100 + i, W, opensNew = false, zoom = Z, most = M)
        assertEquals(Places.MOST, places.held.size)
        assertNull(places.waiting(0, "${library}0", W, Z)?.y)
        assertEquals(100 + Places.MOST + 4, places.waiting(Places.MOST + 4, "$library${Places.MOST + 4}", W, Z)?.y)
    }

    /** A place is in pixels of the width it was noted at: the screen turned or resized since, the page reflowed, and
     * the place is dropped (the WebView's own restoration stands), never converted. */
    @Test fun aPlaceNotedAtAnotherWidthIsDropped() {
        val places = Places()
        places.leaving(0, library, 1500, 1080, opensNew = true, zoom = Z, most = M)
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
        places.leaving(0, library, 1500, W, opensNew = true, zoom = Z, most = M)
        assertEquals("restored", places.committed(0, Places.Commit.RESTORED, type = null))
        assertEquals(1500, places.waiting(0, library, W, Z)?.y, "still waiting until it is put back")
    }

    /** A history step's load and a reload are placed by their navigation's type. */
    @Test fun aBackForwardLoadOrAReloadPutsThePlaceBack() {
        for ((commit, type, how) in listOf(Triple(Places.Commit.STEPPED, "back_forward", "loaded"),
                                            Triple(Places.Commit.SAME_ENTRY, "reload", "reloaded"))) {
            val places = Places()
            places.leaving(0, library, 1500, W, opensNew = true, zoom = Z, most = M)
            assertEquals(how, places.committed(0, commit, type))
            assertEquals(1500, places.waiting(0, library, W, Z)?.y, "still waiting until it is put back")
        }
    }

    /** The page opened anew at the index and address of a place (a same-address link, the app's own page), whole
     * already or not when its commit is heard: the place is used up, so a later reload of the new page (from its top)
     * is never pulled to it. */
    @Test fun aPageOpenedAnewOverTheOneShownUsesThePlaceUp() {
        val places = Places()
        places.leaving(0, library, 1500, W, opensNew = true, zoom = Z, most = M)
        assertNull(places.committed(0, Places.Commit.SAME_ENTRY, type = "navigate"))
        assertNull(places.waiting(0, library, W, Z)?.y)
    }

    /** A history step back to a restored page whose own reload asked for it before its commit was heard: asked for, at
     * another entry, its navigation the one it was first loaded by. The place waits for that reload, which puts it
     * back. */
    @Test fun aStepToAPageReloadingItselfKeepsThePlaceForThatReload() {
        val places = Places()
        places.leaving(0, library, 1500, W, opensNew = true, zoom = Z, most = M)
        assertNull(places.committed(0, Places.Commit.STEPPED, type = "navigate"))
        assertEquals(1500, places.waiting(0, library, W, Z)?.y)
        assertEquals("reloaded", places.committed(0, Places.Commit.SAME_ENTRY, type = "reload"))
    }

    /** The text size changed since the place was noted (a pinch on the sheet left over it): every line is taller or
     * shorter, and the page's height with them, so the place, in pixels, is scaled by the ratio of the scrollable
     * heights once the page's height has settled (the same at two steps), clamped to the page. */
    @Test fun aPlaceNotedAtAnotherTextSizeIsScaledByTheHeights() {
        val places = Places()
        places.leaving(0, library, 1500, W, opensNew = true, zoom = 100, most = 10_000)
        val spot = places.waiting(0, library, W, 125)!!
        assertEquals(1500, spot.y)
        assertNull(spot.at(most = 4_000, before = -1), "the page still growing: not yet")
        assertNull(spot.at(most = 9_000, before = 4_000), "not yet settled")
        assertEquals(1875, spot.at(most = 12_500, before = 12_500))
        assertEquals(150, spot.at(most = 1_000, before = 1_000))
        assertNull(spot.at(most = 0, before = 0), "a page with nothing to scroll: nowhere")
        assertEquals(1500, places.waiting(0, library, W, 125)?.y, "still waiting until it is put back")
    }

    /** At the text size it was noted at, the place is its pixel, once the page is tall enough for it. */
    @Test fun aPlaceAtTheSameTextSizeIsItsPixelOnceThePageIsTallEnough() {
        val places = Places()
        places.leaving(0, library, 1500, W, opensNew = true, zoom = 100, most = 10_000)
        val spot = places.waiting(0, library, W, 100)!!
        assertNull(spot.at(most = 1_499, before = 1_499))
        assertEquals(1500, spot.at(most = 1_500, before = -1))
        assertEquals(1500, spot.at(most = 30_000, before = 2_000), "another height alone (rows added): the pixel")
    }

    @Test fun theScaleIsClampedToThePage() {
        assertEquals(800, Places.scaled(y = 1_000, then = 1_000, now = 800))
        assertEquals(800, Places.scaled(y = 1_200, then = 1_000, now = 800))
        assertEquals(0, Places.scaled(y = 500, then = 0, now = 800))
    }
}
