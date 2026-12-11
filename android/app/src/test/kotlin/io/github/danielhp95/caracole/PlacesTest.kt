package io.github.danielhp95.caracole

import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class PlacesTest {
    private val library = "http://127.0.0.1:8739/#"
    private val sheet = "http://127.0.0.1:8739/A/B/sheet.html"

    /** A place waits, through a reload begun before it was put back, until it is put back: then it is gone. */
    @Test fun thePageLeftComesBackAtItsPlaceUntilItIsPutBack() {
        val places = Places()
        places.leaving(0, library, 1500, opensNew = true)
        assertEquals(1500, places.waiting(0, library))
        assertEquals(1500, places.waiting(0, library), "still waiting: a reload begun before it was put back")
        places.used(0)
        assertNull(places.waiting(0, library), "put back: a reload after it is left alone")
    }

    @Test fun anotherPageAtThatIndexGetsNoPlaceAndTakesItAway() {
        val places = Places()
        places.leaving(0, library, 1500, opensNew = true)
        assertNull(places.waiting(0, "http://127.0.0.1:8739/#q=muse"))
        assertNull(places.waiting(0, library))
    }

    @Test fun aPageLeftAtItsTopHasNoPlaceToPutBack() {
        val places = Places()
        places.leaving(0, library, 0, opensNew = true)
        assertNull(places.waiting(0, library))
        assertEquals(emptyMap(), places.held)
    }

    /** Back from a sheet scrolled down, then the same sheet opened again from the library: the new page at index 1
     * gets no place, as opening it drops the forward history the old one was in. */
    @Test fun aNewEntryDropsThePlacesPastThePageLeft() {
        val places = Places()
        places.leaving(0, library, 1500, opensNew = true)  // the library, to the sheet
        places.leaving(1, sheet, 900, opensNew = false)     // Back from the sheet
        assertEquals(1500, places.waiting(0, library))
        places.used(0)
        places.leaving(0, library, 1500, opensNew = true)  // the same sheet again
        assertEquals(mapOf(0 to 1500), places.held)
        assertNull(places.waiting(1, sheet))
    }

    /** Back keeps the forward history: a place past the page left stays. */
    @Test fun backKeepsThePlacesAhead() {
        val places = Places()
        places.leaving(2, sheet, 300, opensNew = false)
        places.leaving(1, library, 1500, opensNew = false)
        assertEquals(mapOf(2 to 300, 1 to 1500), places.held)
    }

    @Test fun atMostAHistorysWorthOfPlacesAreHeldTheOldestLeftGoingFirst() {
        val places = Places()
        for (i in 0 until Places.MOST + 5) places.leaving(i, "$library$i", 100 + i, opensNew = false)
        assertEquals(Places.MOST, places.held.size)
        assertNull(places.waiting(0, "${library}0"))
        assertEquals(100 + Places.MOST + 4, places.waiting(Places.MOST + 4, "$library${Places.MOST + 4}"))
    }
}
