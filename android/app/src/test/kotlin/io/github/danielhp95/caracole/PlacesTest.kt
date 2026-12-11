package io.github.danielhp95.caracole

import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class PlacesTest {
    private val library = "http://127.0.0.1:8739/#"
    private val sheet = "http://127.0.0.1:8739/A/B/sheet.html"

    @Test fun thePageLeftComesBackAtItsPlaceOnce() {
        val places = Places()
        places.leaving(0, library, 1500, opensNew = true)
        assertEquals(1500, places.committed(0, library))
        assertNull(places.committed(0, library), "used once: a reload after it is left alone")
    }

    @Test fun anotherPageAtThatIndexGetsNoPlaceAndTakesItAway() {
        val places = Places()
        places.leaving(0, library, 1500, opensNew = true)
        assertNull(places.committed(0, "http://127.0.0.1:8739/#q=muse"))
        assertNull(places.committed(0, library))
    }

    @Test fun aPageLeftAtItsTopHasNoPlaceToPutBack() {
        val places = Places()
        places.leaving(0, library, 0, opensNew = true)
        assertNull(places.committed(0, library))
    }

    /** Back from a sheet scrolled down, then the same sheet opened again from the library: the new page at index 1
     * gets no place, as opening it drops the forward history the old one was in. */
    @Test fun aNewEntryDropsThePlacesPastThePageLeft() {
        val places = Places()
        places.leaving(0, library, 1500, opensNew = true)  // the library, to the sheet
        places.leaving(1, sheet, 900, opensNew = false)     // Back from the sheet
        assertEquals(1500, places.committed(0, library))
        places.leaving(0, library, 1500, opensNew = true)  // the same sheet again
        assertEquals(setOf(0), places.indexes)
        assertNull(places.committed(1, sheet))
    }

    /** Back keeps the forward history: a place past the page left stays. */
    @Test fun backKeepsThePlacesAhead() {
        val places = Places()
        places.leaving(2, sheet, 300, opensNew = false)
        places.leaving(1, library, 1500, opensNew = false)
        assertEquals(setOf(1, 2), places.indexes)
    }
}
