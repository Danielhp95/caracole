package io.github.danielhp95.caracole

import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/** Where on the library page an intent opens it: a sheet's flow, a tab, a song's card, or the page alone. */
class LibraryAtTest {
    private val library = "http://127.0.0.1:8738/"

    @Test
    fun `each place's address is the library page's with its fragment`() {
        assertEquals("${library}#sheet=sync", LibraryAt.address(library, "sync"))
        assertEquals("${library}#sheet=export", LibraryAt.address(library, "export"))
        assertEquals("${library}#sheet=import", LibraryAt.address(library, "import"))
        assertEquals("${library}#tab=sites", LibraryAt.address(library, "sites"))
        assertEquals("${library}#tab=requests", LibraryAt.address(library, "journal"))
        assertEquals("${library}#song=12&open=1", LibraryAt.address(library, "song:12"))  // its card open
    }

    @Test
    fun `Settings' Sync, Export and Import a file open the sheet alone, nothing else does`() {
        assertEquals("${library}#sheet=export&alone=1", LibraryAt.alone("$library#tab=songbooks", "export"))
        assertEquals("${library}#sheet=import&alone=1", LibraryAt.alone(library, "import"))
        assertEquals("${library}#sheet=sync&alone=1", LibraryAt.alone(library, "sync"))
        for (at in listOf("sites", "journal", "song:12", "", "export&tab=sites", "sync&tab=sites")) {
            assertEquals(null, LibraryAt.alone(library, at), "at $at")
        }
    }

    @Test
    fun `anything else gives the library page alone`() {
        for (at in listOf("compare", "", "sync&tab=sites", "song:12a", "song:", "song:-1", "requests", null)) {
            assertEquals(library, LibraryAt.address(library, at), "at $at")
        }
    }

    @Test
    fun `the library page's own fragment is dropped`() {
        assertEquals("${library}#sheet=sync", LibraryAt.address("$library#tab=songbooks", "sync"))
        assertEquals(library, LibraryAt.address("$library#tab=songbooks", "nothing"))
    }

    @Test
    fun `the library page is its path at the server's origin, whatever its query or fragment`() {
        val origin = "http://127.0.0.1:8738"
        assertTrue(LibraryAt.isLibrary("$origin/", origin))
        assertTrue(LibraryAt.isLibrary(origin, origin))
        assertTrue(LibraryAt.isLibrary("$origin/#tab=songbooks", origin))
        assertTrue(LibraryAt.isLibrary("$origin/index.html?x=1", origin))
        assertFalse(LibraryAt.isLibrary("$origin/share?text=x", origin))
        assertFalse(LibraryAt.isLibrary("$origin/Traditional/Greensleeves/sheet.html", origin))
        assertFalse(LibraryAt.isLibrary("http://127.0.0.1:8737/", origin))
        assertFalse(LibraryAt.isLibrary("$origin/", null))
        assertFalse(LibraryAt.isLibrary(null, origin))
    }
}
