package io.github.danielhp95.caracole.server.page

import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.web.Inline
import kotlinx.serialization.json.JsonObject
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNotSame
import kotlin.test.assertSame

/** The library page's data kept between requests (KeptPage): the page written from it is the page built afresh, byte
 * for byte, with the server's member of now; it is built again once its fingerprint moves, after five minutes, or
 * once forgotten. */
class KeptPageTest {
    private val page = LibraryPage(LibraryAssets.load())

    /** A computer's data with what JSON must escape: a '<' that would end the block, a quote, a non-ASCII name. */
    private val data = mirroredData(listOf(
        mirroredCard(4, "a/b", "Ana </script>", "Ñu \"x\""),
        mirroredCard(5, "c/d", "Café", "Hysteria"),
        mirroredCard(-1, "e/f", "Mirror", "Only"),
    ))

    private val controls = ServerControls("tok", busy = setOf(5L), active = 2, held = setOf(4L),
                                          jobs = listOf(obj("id" to 3, "title" to "Look up <b>")),
                                          start = obj("steps" to listOf("one")))

    @Test fun aKeptPayloadIsTheBytesOfThePageBuiltAfresh() {
        val kept = KeptPage().kept(listOf(1)) { page.withFetchable(data, controls.held) }
        val afresh = PyJson.dumps(page.withServer(data, controls), compact = true).replace("<", "\\u003c")
        assertEquals(afresh, KeptPage.payload(kept, page.serverMember(controls)))
        assertEquals(Inline.jsonText(page.withServer(data, controls)), KeptPage.payload(kept, page.serverMember(controls)))
        assertEquals(page.served(page.withServer(data, controls), controls, "Dani's"),
                     page.served(KeptPage.payload(kept, page.serverMember(controls)), controls, "Dani's"))
        // Data with no songbooks, and data that names a server of its own: withServer's places, the same.
        for (other in listOf(JsonObject(data - "songbooks" - "sites"),
                             JsonObject(LinkedHashMap(data).apply { put("server", obj("old" to true)); put("last", obj()) }))) {
            val keptOther = KeptPage().kept(listOf(2)) { page.withFetchable(other, controls.held) }
            assertEquals(Inline.jsonText(page.withServer(other, controls)), KeptPage.payload(keptOther, page.serverMember(controls)))
        }
    }

    @Test fun jsonMembersIsJsonTextOfTheirObject() {
        assertEquals(Inline.jsonText(data), Inline.jsonMembers(data.map { (name, value) -> name to Inline.jsonText(value) }))
        assertEquals("{}", Inline.jsonMembers(emptyList()))
        assertEquals(Inline.jsonBlock("songs", data), Inline.jsonTextBlock("songs", Inline.jsonText(data)))
    }

    @Test fun theSameFingerprintBuildsNothing() {
        var builds = 0
        val kept = KeptPage(clock = { 0L })
        val first = kept.kept(listOf("a", 1)) { builds++; data }
        val second = kept.kept(listOf("a", 1)) { builds++; data }
        assertEquals(1, builds)
        assertSame(first, second)
        assertEquals(1L, kept.builds)
    }

    @Test fun aNewFingerprintBuildsAgain() {
        var builds = 0
        val kept = KeptPage(clock = { 0L })
        val first = kept.kept(listOf("a", 1)) { builds++; data }
        val second = kept.kept(listOf("a", 2)) { builds++; data }
        assertEquals(2, builds)
        assertNotSame(first, second)
        kept.kept(listOf("a", 2)) { builds++; data }
        assertEquals(2, builds, "kept under its new fingerprint")
    }

    @Test fun fiveMinutesAtMost() {
        var now = 1_000_000L
        var builds = 0
        val kept = KeptPage(clock = { now })
        kept.kept(listOf(1)) { builds++; data }
        now += KeptPage.KEPT_MILLIS
        kept.kept(listOf(1)) { builds++; data }
        assertEquals(1, builds, "kept for five minutes")
        now += 1
        kept.kept(listOf(1)) { builds++; data }
        assertEquals(2, builds, "built again after them")
        now -= 10_000  // a clock put back: nothing kept from what reads as the future
        kept.kept(listOf(1)) { builds++; data }
        assertEquals(3, builds)
        assertEquals(300_000L, KeptPage.KEPT_MILLIS)
    }

    @Test fun forgetBuildsAgain() {
        var builds = 0
        val kept = KeptPage(clock = { 0L })
        kept.kept(listOf(1)) { builds++; data }
        kept.forget()
        kept.kept(listOf(1)) { builds++; data }
        assertEquals(2, builds)
    }

    @Test fun aBuildThatFailsKeepsNothing() {
        var builds = 0
        val kept = KeptPage(clock = { 0L })
        kept.kept(listOf(1)) { builds++; data }
        assertFailsWith<IllegalStateException> { kept.kept(listOf(2)) { builds++; error("can't read") } }
        kept.kept(listOf(1)) { builds++; data }
        assertEquals(3, builds, "the failed build dropped what was kept: the first fingerprint builds again")
    }

    @Test fun twoAskedAtOnceBuildOnce() {
        val kept = KeptPage(clock = { 0L })
        val building = java.util.concurrent.CountDownLatch(1)
        val release = java.util.concurrent.CountDownLatch(1)
        var builds = 0
        val build = {
            builds++
            building.countDown()
            release.await()
            data
        }
        val results = arrayOfNulls<KeptPage.Kept>(2)
        val first = Thread { results[0] = kept.kept(listOf(1), build) }.apply { start() }
        building.await()
        val second = Thread { results[1] = kept.kept(listOf(1), build) }.apply { start() }
        val deadline = System.nanoTime() + 10_000_000_000L
        while (!kept.waiting() && System.nanoTime() < deadline) Thread.sleep(5)
        assertEquals(true, kept.waiting(), "the second waits for the first's build")
        release.countDown()
        first.join(10_000)
        second.join(10_000)
        assertEquals(1, builds)
        assertSame(results[0], results[1])
    }
}
