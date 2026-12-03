package io.github.danielhp95.caracole

import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** The page's links to the app (`/app/…`): told at the phone's server's exact origin alone. */
class AppLinksTest {
    private val origin = "http://127.0.0.1:8738"

    @Test
    fun `the page's three app links are told at the server's origin alone`() {
        assertEquals(AppLink.Sync, AppLinks.of("$origin/app/sync", origin))
        assertEquals(AppLink.Settings("computer"), AppLinks.of("$origin/app/settings?card=computer", origin))
        assertEquals(AppLink.Settings(null), AppLinks.of("$origin/app/settings?card=x", origin))
        assertEquals(AppLink.Settings(null), AppLinks.of("$origin/app/settings", origin))
        assertEquals(AppLink.Catalogues, AppLinks.of("$origin/app/catalogues", origin))
        assertNull(AppLinks.of("http://127.0.0.1:8737/app/sync", origin), "another port is another origin")
        assertFalse(AppLinks.isApp("http://127.0.0.1:8737/app/sync", origin))
        assertNull(AppLinks.of("https://example.org/app/sync", origin))
        assertNull(AppLinks.of("$origin/app/sync", null), "no server yet: nothing is the app's")
        assertNull(AppLinks.of("$origin/app/other", origin))
        assertTrue(AppLinks.isApp("$origin/app/other", origin), "an unknown app link is swallowed, never loaded")
        assertTrue(AppLinks.isApp("$origin/app/sync", origin))
        assertFalse(AppLinks.isApp("$origin/apps", origin))
        assertFalse(AppLinks.isApp("$origin/", origin))
        assertFalse(AppLinks.isApp("$origin/Traditional/app/sheet.html", origin))
    }
}
