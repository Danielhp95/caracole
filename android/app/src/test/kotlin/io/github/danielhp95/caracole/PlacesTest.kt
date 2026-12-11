package io.github.danielhp95.caracole

import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class PlacesTest {
    private val library = "http://127.0.0.1:8739/#"
    private val sheet = "http://127.0.0.1:8739/A/B/sheet.html"
    /** The view's width, in its pixels. */
    private val W = 1080

    /** A place waits, through a reload begun before it was put back, until it is put back: then it is gone. */
    @Test fun thePageLeftComesBackAtItsPlaceUntilItIsPutBack() {
        val places = Places()
        places.leaving(0, library, 1500, W, opensNew = true)
        assertEquals(1500, places.waiting(0, library, W))
        assertEquals(1500, places.waiting(0, library, W), "still waiting: a reload begun before it was put back")
        places.used(0)
        assertNull(places.waiting(0, library, W), "put back: a reload after it is left alone")
    }

    @Test fun anotherPageAtThatIndexGetsNoPlaceAndTakesItAway() {
        val places = Places()
        places.leaving(0, library, 1500, W, opensNew = true)
        assertNull(places.waiting(0, "http://127.0.0.1:8739/#q=muse", W))
        assertNull(places.waiting(0, library, W))
    }

    @Test fun aPageLeftAtItsTopHasNoPlaceToPutBack() {
        val places = Places()
        places.leaving(0, library, 0, W, opensNew = true)
        assertNull(places.waiting(0, library, W))
        assertEquals(emptyMap(), places.held)
    }

    /** Back from a sheet scrolled down, then the same sheet opened again from the library: the new page at index 1
     * gets no place, as opening it drops the forward history the old one was in. */
    @Test fun aNewEntryDropsThePlacesPastThePageLeft() {
        val places = Places()
        places.leaving(0, library, 1500, W, opensNew = true)  // the library, to the sheet
        places.leaving(1, sheet, 900, W, opensNew = false)     // Back from the sheet
        assertEquals(1500, places.waiting(0, library, W))
        places.used(0)
        places.leaving(0, library, 1500, W, opensNew = true)  // the same sheet again
        assertEquals(mapOf(0 to 1500), places.held)
        assertNull(places.waiting(1, sheet, W))
    }

    /** Back keeps the forward history: a place past the page left stays. */
    @Test fun backKeepsThePlacesAhead() {
        val places = Places()
        places.leaving(2, sheet, 300, W, opensNew = false)
        places.leaving(1, library, 1500, W, opensNew = false)
        assertEquals(mapOf(2 to 300, 1 to 1500), places.held)
    }

    @Test fun atMostAHistorysWorthOfPlacesAreHeldTheOldestLeftGoingFirst() {
        val places = Places()
        for (i in 0 until Places.MOST + 5) places.leaving(i, "$library$i", 100 + i, W, opensNew = false)
        assertEquals(Places.MOST, places.held.size)
        assertNull(places.waiting(0, "${library}0", W))
        assertEquals(100 + Places.MOST + 4, places.waiting(Places.MOST + 4, "$library${Places.MOST + 4}", W))
    }

    /** A place is in pixels of the width it was noted at: the screen turned or resized since, the page reflowed, and
     * the place is dropped (the WebView's own restoration stands), never converted. */
    @Test fun aPlaceNotedAtAnotherWidthIsDropped() {
        val places = Places()
        places.leaving(0, library, 1500, 1080, opensNew = true)
        assertNull(places.waiting(0, library, 2400))
        assertEquals(emptyMap(), places.held)
        assertNull(places.waiting(0, library, 1080), "gone, not waiting for the width to come back")
    }

    /** How a page committed with a place waiting came: restored, a history step's load, a reload: put back. */
    @Test fun aRestoreABackForwardLoadOrAReloadPutsThePlaceBack() {
        for ((restored, type, how) in listOf(Triple(true, "navigate", "restored"), Triple(false, "back_forward", "loaded"),
                                              Triple(false, "reload", "reloaded"))) {
            val places = Places()
            places.leaving(0, library, 1500, W, opensNew = true)
            assertEquals(how, places.committed(0, restored, type, complete = !restored))
            assertEquals(1500, places.waiting(0, library, W), "still waiting until it is put back")
        }
    }

    /** The page opened anew at the index and address of a place (a same-address link, the app's own showLibrary): the
     * place is used up, so a later reload of the new page (from its top) is never pulled to it. */
    @Test fun aPageOpenedAnewUsesThePlaceUp() {
        val places = Places()
        places.leaving(0, library, 1500, W, opensNew = true)
        assertNull(places.committed(0, restored = false, type = "navigate", complete = false))
        assertNull(places.waiting(0, library, W))
    }

    /** A restored page whose own reload asked for the page before its commit was heard reads as opened anew, but whole
     * at its commit: the place waits for that reload. */
    @Test fun aPageReadAsOpenedAnewButWholeAtItsCommitKeepsThePlace() {
        val places = Places()
        places.leaving(0, library, 1500, W, opensNew = true)
        assertNull(places.committed(0, restored = false, type = "navigate", complete = true))
        assertEquals(1500, places.waiting(0, library, W))
        assertEquals("reloaded", places.committed(0, restored = false, type = "reload", complete = false))
    }
}
