package io.github.danielhp95.caracole

import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** What an intent may ask the library screen to show, which any app can send one: a share's pages and the tuner. */
class AskedPageTest {
    private val origin = "http://127.0.0.1:8738"

    @Test
    fun `an intent may ask for a share's page or the tuner`() {
        for (page in listOf("/tuner", "/share", "/share?text=x", "/share/audio?upload=0123456789abcdef")) {
            assertEquals(page, AskedPage.of(page))
        }
    }

    @Test
    fun `and for nothing else, the tuner with words of the sender's among them`() {
        for (page in listOf(null, "", "/", "tuner", "/tuner/", "/tuner?x=1", "/tuner#from=%2FA%2FB%2Fsheet.html", "/tunerx",
                            "/Tuner", "/tuner/../lookup", " /tuner", "//evil.example/tuner", "@evil.example/tuner",
                            "$origin/tuner", "https://evil.example/tuner", "javascript:alert(1)", "/share/cancel",
                            "/A/B/sheet.html", "/#tab=sync")) {
            assertNull(AskedPage.of(page), "$page")
        }
    }

    @Test
    fun `the tuner that is open already is known, whichever sheet opened it`() {
        for (url in listOf("$origin/tuner", "$origin/tuner#from=%2FA%2FB%2Fsheet.html&tuning=E+A+D+G+B+E")) {
            assertTrue(AskedPage.isOpen(AskedPage.TUNER, url, origin), url)
        }
        for (url in listOf(null, "", "$origin/", "$origin/A/B/sheet.html#t=2", "$origin/tuner/", "$origin/#/tuner",
                           "http://127.0.0.1:8737/tuner")) {
            assertFalse(AskedPage.isOpen(AskedPage.TUNER, url, origin), "$url")
        }
        assertFalse(AskedPage.isOpen(AskedPage.TUNER, "$origin/tuner", null), "no server yet")
    }

    @Test
    fun `a share is always a new one, its page open or not`() {
        assertFalse(AskedPage.isOpen("/share?text=x", "$origin/share?text=x", origin))
    }
}
