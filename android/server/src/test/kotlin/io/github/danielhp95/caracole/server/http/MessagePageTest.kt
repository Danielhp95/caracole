package io.github.danielhp95.caracole.server.http

import io.github.danielhp95.caracole.core.testing.InlineHashes
import org.junit.Test
import kotlin.test.assertEquals

/** The message pages (MessagePage: an error said plainly, a page of the phone's own in its frame, the share's, a
 * review's, a removal's question): their policy allows the style they inline by that text's hash under style-src, and
 * they inline no script. The corpus masks every hash (Masked), so only this sees one made of other bytes. */
class MessagePageTest {
    @Test fun aMessagePagesPolicyAllowsTheStyleItInlinesByItsOwnHash() {
        val response = MessagePage.page(404, "Not here", "No such song.", "/x" to "Elsewhere", LibraryName.phone("Desk"))
        val html = (response.body as Body.Bytes).bytes.toString(Charsets.UTF_8)
        val policy = response.headers.single { it.first == "Content-Security-Policy" }.second
        val inlined = InlineHashes.inlined(html)
        assertEquals(1, inlined.styles.size)
        assertEquals(emptyList(), inlined.scripts)
        assertEquals(emptyList(), InlineHashes.unallowed(html, policy))
    }

    /** pages.message_page's, byte for byte in the corpus where a route answers one with no link (web/routing.jsonl). */
    @Test fun aMessageLeadsToTheSheetItNamesThenToTheLibrary() {
        val html = (MessagePage.page(404, "Not here", "No <such> song.", "/a?b&c" to "Open it").body as Body.Bytes).bytes
            .toString(Charsets.UTF_8)
        val main = html.substringAfter("<main class=\"in msg\">\n").substringBefore("\n</main>")
        assertEquals("<span class=\"msg-ico\">${Parts.glyph("sheet")}</span>\n<h1>Not here</h1>\n<p>No &lt;such&gt; song.</p>\n" +
            "<div class=\"wides\"><a class=\"wide\" href=\"/a?b&amp;c\">${Parts.glyph("sheet")}Open it</a>" +
            "<a class=\"wide second\" href=\"/\">Back to your library</a></div>", main)
        assertEquals("<a class=\"close\" href=\"/\" aria-label=\"Close\" title=\"Close\">${Parts.glyph("close")}</a>",
                     html.substringAfter("<header class=\"head\">").substringBefore("</header>"), "no heading, no badge")
    }

    @Test fun aPageOfThePhonesOwnInTheFrameIsAllowedSoToo() {
        val html = MessagePage.html("Shared", "<p>A song</p>", LibraryName.phone(null))
        assertEquals(emptyList(), InlineHashes.unallowed(html, MessagePage.csp))
        assertEquals(1, InlineHashes.inlined(html).styles.size)
    }
}
