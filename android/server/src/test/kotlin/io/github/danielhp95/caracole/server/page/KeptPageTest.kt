package io.github.danielhp95.caracole.server.page

import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.web.Inline
import kotlinx.serialization.json.JsonObject
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertNotEquals
import kotlin.test.assertNotSame
import kotlin.test.assertNull
import kotlin.test.assertSame
import kotlin.test.assertTrue

/** The library page's data kept between requests (KeptPage): the page written from it is the page built afresh, byte
 * for byte, with the server's member of now; it is built again once its fingerprint moves, after five minutes, or
 * once forgotten; and kept on disk ([KeptPage.file]) for the next process, read once while its stamp holds, never when
 * it is broken, and vouched for by a build that keeps its token when it found the same data. */
class KeptPageTest {
    @get:Rule val tmp = TemporaryFolder()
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
        val first = Thread { results[0] = kept.kept(listOf(1), build = build) }.apply { start() }
        building.await()
        val second = Thread { results[1] = kept.kept(listOf(1), build = build) }.apply { start() }
        val deadline = System.nanoTime() + 10_000_000_000L
        while (!kept.waiting() && System.nanoTime() < deadline) Thread.sleep(5)
        assertEquals(true, kept.waiting(), "the second waits for the first's build")
        release.countDown()
        first.join(10_000)
        second.join(10_000)
        assertEquals(1, builds)
        assertSame(results[0], results[1])
    }

    private fun keptFile() = File(tmp.root, "cache/page/library.kept")

    /** Another library's data: what a build finds once the library changed. */
    private val other = mirroredData(listOf(mirroredCard(6, "g/h", "Muse", "Hysteria")))

    @Test fun aKeptFileIsTheNextProcesssPageWhileItsStampHolds() {
        val file = keptFile()
        val first = KeptPage(file = file).kept(listOf(1), "stamp") { page.withFetchable(data, controls.held) }
        assertTrue(file.isFile, "saved after the build")
        var builds = 0
        val next = KeptPage(file = file)  // a new process: nothing in memory
        val read = next.kept(listOf("of this process", 2), "stamp") { builds++; other }
        assertEquals(0, builds, "nothing built: the file's data")
        assertEquals(0L, next.builds)
        assertEquals(first.members, read.members)
        assertFalse(read.vouched, "read from a file: no build of this process has vouched for it")
        assertTrue(first.vouched)
        assertEquals(KeptPage.payload(first, page.serverMember(controls)), KeptPage.payload(read, page.serverMember(controls)))
        assertEquals(Inline.jsonText(page.withServer(data, controls)), KeptPage.payload(read, page.serverMember(controls)))
        assertSame(read, next.kept(listOf("of this process", 2), "stamp") { builds++; other }, "then kept as any")
        assertEquals(0, builds)
    }

    @Test fun anotherStampBuildsAndTheFileIsReadOnceAProcess() {
        val file = keptFile()
        KeptPage(file = file).kept(listOf(1), "stamp") { data }
        var builds = 0
        val next = KeptPage(file = file)
        val built = next.kept(listOf(1), "another stamp") { builds++; other }
        assertEquals(1, builds, "the library moved since: built")
        assertTrue(built.vouched)
        assertTrue(built.members.any { "Hysteria" in it.second })
        // Forgotten (Phone.forgetPages), the file isn't read again: the next page is built.
        next.forget()
        next.kept(listOf(1), "another stamp") { builds++; other }
        assertEquals(2, builds)
        // The file holds the newest build, for the next process.
        val third = KeptPage(file = file).kept(listOf(9), "another stamp") { builds++; data }
        assertEquals(2, builds)
        assertTrue(third.members.any { "Hysteria" in it.second })
    }

    @Test fun aBrokenPartialOrOldFormatFileIsBuiltAgainNeverServed() {
        val breakings = mapOf<String, (ByteArray) -> ByteArray>(
            "cut short" to { it.copyOf(it.size - 10) },
            "cut in its head" to { it.copyOf(20) },
            "a byte of its data changed" to { it.copyOf().also { b -> b[b.size - 5] = (b[b.size - 5] + 1).toByte() } },
            "another format" to { String(it, Charsets.UTF_8).replaceFirst("caracole-kept-page 1", "caracole-kept-page 0").toByteArray() },
            "longer" to { it + "x".toByteArray() },
            "empty" to { ByteArray(0) },
            "not one" to { ByteArray(4096) { 7 } },
            "not UTF-8" to { it.copyOf().also { b -> b[b.size - 1] = 0xff.toByte() } },
        )
        for ((what, breaking) in breakings) {
            val file = keptFile()
            file.delete()
            KeptPage(file = file).kept(listOf(1), "stamp") { data }
            file.writeBytes(breaking(file.readBytes()))
            var builds = 0
            val next = KeptPage(file = file)
            val made = next.kept(listOf(1), "stamp") { builds++; other }
            assertEquals(1, builds, "$what: built again")
            assertTrue(made.vouched, what)
            assertTrue(made.members.any { "Hysteria" in it.second }, "$what: never the file's")
            // Written whole again by that build, for the next process.
            assertTrue(KeptPage(file = file).kept(listOf(1), "stamp") { builds++; data }.members.any { "Hysteria" in it.second })
            assertEquals(1, builds, what)
        }
        // No file at all: built.
        keptFile().delete()
        var builds = 0
        KeptPage(file = keptFile()).kept(listOf(1), "stamp") { builds++; data }
        assertEquals(1, builds)
    }

    @Test fun aVouchThatFindsTheSameDataKeepsItsToken() {
        val file = keptFile()
        KeptPage(file = file).kept(listOf(1), "stamp") { data }
        val next = KeptPage(file = file)
        val served = next.kept(listOf("before"), "stamp") { error("read, not built") }
        // A write of nothing the page shows (a fingerprint moved) between the page and its check.
        var builds = 0
        val vouched = next.vouch(listOf("after"), "stamp") { builds++; data }!!
        assertEquals(1, builds)
        assertTrue(vouched.vouched)
        assertEquals(listOf<Any?>("after"), vouched.fingerprint)
        assertEquals(served.basis, vouched.basis, "the same data: the page served is current")
        assertEquals(KeptPage.token(served.basis, 3), KeptPage.token(vouched.basis, 3))
        assertSame(vouched, next.kept(listOf("after"), "stamp") { builds++; data }, "kept as built")
        assertSame(vouched, next.vouch(listOf("after"), "stamp") { builds++; data }, "vouched once")
        assertEquals(1, builds)
    }

    @Test fun aVouchThatFindsOtherDataMovesTheToken() {
        val file = keptFile()
        KeptPage(file = file).kept(listOf(1), "stamp") { data }
        val next = KeptPage(file = file)
        val served = next.kept(listOf("now"), "stamp") { error("read, not built") }
        val vouched = next.vouch(listOf("now"), "stamp") { other }!!
        assertNotEquals(KeptPage.token(served.basis, 0), KeptPage.token(vouched.basis, 0), "the page served is behind")
        assertTrue(vouched.members.any { "Hysteria" in it.second })
        assertSame(vouched, next.kept(listOf("now"), "stamp") { error("kept") })
        // The file now holds what the vouch built.
        assertTrue(KeptPage(file = file).kept(listOf(2), "stamp") { data }.members.any { "Hysteria" in it.second })
    }

    @Test fun nothingKeptIsNothingToVouchFor() {
        val kept = KeptPage(file = keptFile())
        assertNull(kept.vouch(listOf(1), "stamp") { error("nothing to vouch for") })
        val built = kept.kept(listOf(1), "stamp") { data }
        assertSame(built, kept.vouch(listOf(1), "stamp") { error("built here: vouched already") })
    }
}
