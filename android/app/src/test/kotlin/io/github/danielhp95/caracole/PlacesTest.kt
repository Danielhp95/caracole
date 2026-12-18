package io.github.danielhp95.caracole

import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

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
}
