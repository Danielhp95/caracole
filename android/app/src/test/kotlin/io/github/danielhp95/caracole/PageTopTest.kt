package io.github.danielhp95.caracole

import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** The status bar's strip under the page shown: the page's own background, read from the WebView, and its icons. */
class PageTopTest {
    @Test
    fun `the page's own colour is read from what the WebView answers`() {
        assertEquals(0xFFF6F5F1.toInt(), PageTop.of("\"rgb(246, 245, 241)\""))
        assertEquals(0xFF131312.toInt(), PageTop.of("\"rgb(19, 19, 18)\""))
        assertEquals(0xFF131312.toInt(), PageTop.of("\"rgba(19, 19, 18, 1)\""))
        assertNull(PageTop.of("\"rgba(0, 0, 0, 0)\""), "a page with no background of its own")
        assertNull(PageTop.of("\"rgba(19, 19, 18, 0.5)\""))
        assertNull(PageTop.of("null"))
        assertNull(PageTop.of(null))
        assertNull(PageTop.of("\"red\""))
    }

    @Test
    fun `dark icons over a light page, light over a dark one`() {
        assertTrue(PageTop.lightIcons(0xFFF6F5F1.toInt()))
        assertTrue(PageTop.lightIcons(0xFFF7F6F3.toInt()))
        assertFalse(PageTop.lightIcons(0xFF131312.toInt()))
    }
}
