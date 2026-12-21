package io.github.danielhp95.caracole

import org.junit.After
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

/**
 * Where a share's answer goes ([ShareRoute]): the share's own screen while it shows; closed before the answer, the
 * library page in front, else a notification, else (notifications refused) kept for the library page's next showing
 * ([PageMessages.keep]): never nowhere.
 */
class ShareRouteTest {
    private val answer = ShareAnswer("Filed in Oasis - Wonderwall", "Oasis - Wonderwall.gp5", 12)
    private val tried = mutableListOf<String>()

    @After fun forget() {
        PageMessages.taker = null
        PageMessages.kept = null
    }

    private fun route(screen: Boolean, page: Boolean, notify: Boolean): ShareRoute = ShareRoute.of(
        answer,
        onScreen = { tried += "screen"; screen },
        onPage = { tried += "page"; page },
        notify = { tried += "notification"; notify },
    )

    @Test fun `the share's screen says it while it shows, and nothing else does`() {
        assertEquals(ShareRoute.SCREEN, route(screen = true, page = true, notify = true))
        assertEquals(listOf("screen"), tried)
    }

    @Test fun `closed before the answer, the library page in front says it, else a notification`() {
        assertEquals(ShareRoute.PAGE, route(screen = false, page = true, notify = true))
        tried.clear()
        assertEquals(ShareRoute.NOTIFICATION, route(screen = false, page = false, notify = true))
        assertEquals(listOf("screen", "page", "notification"), tried)
        assertNull(PageMessages.kept)
    }

    @Test fun `with notifications refused, the library page says it the next time it shows`() {
        assertEquals(ShareRoute.KEPT, route(screen = false, page = false, notify = false))
        assertEquals(answer.message(), PageMessages.kept)
        // The library screen comes back: said once, then forgotten.
        val said = mutableListOf<PageMessage>()
        PageMessages.taker = { said += it; true }
        PageMessages.sayKept()
        PageMessages.sayKept()
        assertEquals(listOf(answer.message()), said)
        assertNull(PageMessages.kept)
    }

    @Test fun `a kept message waits while no library page takes it`() {
        PageMessages.keep(answer.message())
        PageMessages.taker = { false }  // the screen in front shows another page
        PageMessages.sayKept()
        assertEquals(answer.message(), PageMessages.kept)
    }
}
