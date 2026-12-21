package io.github.danielhp95.caracole

import io.github.danielhp95.caracole.SiteCatalogues.Asking
import io.github.danielhp95.caracole.SiteCatalogues.Fresh
import io.github.danielhp95.caracole.SiteCatalogues.Source
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant

class SiteCataloguesTest {
    private val now = Instant.parse("2026-11-24T12:00:00Z")

    @Test
    fun theDateShownIsTheImportedCataloguesNeverThePhonesOwnReads() {
        // The file imported last names its minute: the catalogues' date, whatever the phone read since (a lookup's
        // UG artist page moves IndexTransfer.newest, never this).
        assertEquals(Fresh(Source.CATALOGUES, Instant.parse("2026-11-24T03:12:00Z")),
                     SiteCatalogues.fresh("indexes-s17-20261124T0312Z.sqlite.gz", emptyList()))
        // None imported, none synced: none yet.
        assertNull(SiteCatalogues.fresh(null, emptyList()))
        // A record that is no file's name is none.
        assertNull(SiteCatalogues.fresh("indexes.json", emptyList()))
    }

    @Test
    fun aPhoneSyncedWithAComputerSaysTheComputersIndexesAsItMergedThem() {
        // kv sync:index:<id>: the computer's indexes' stamps, as the phone merged them last, for each computer.
        val studio = """{"gtptabs": "2026-10-30T00:00:00Z", "ug": "2026-11-03T03:12:00Z"}"""
        val desk = """{"lacuerda": "2026-11-01T10:00:00Z"}"""
        assertEquals(Fresh(Source.COMPUTER, Instant.parse("2026-11-03T03:12:00Z")),
                     SiteCatalogues.fresh(null, listOf(studio, desk)))
        // Both: the newer of the two, and the catalogues on a tie.
        assertEquals(Fresh(Source.CATALOGUES, Instant.parse("2026-11-24T03:12:00Z")),
                     SiteCatalogues.fresh("indexes-s17-20261124T0312Z.sqlite.gz", listOf(studio)))
        assertEquals(Fresh(Source.COMPUTER, Instant.parse("2026-11-03T03:12:00Z")),
                     SiteCatalogues.fresh("indexes-s17-20261001T0000Z.sqlite.gz", listOf(studio)))
        assertEquals(Fresh(Source.CATALOGUES, Instant.parse("2026-11-03T03:12:00Z")),
                     SiteCatalogues.fresh("indexes-s17-20261103T0312Z.sqlite.gz", listOf(studio)))
        // What can't be read counts for nothing: not JSON, not an object, a stamp that isn't a time.
        assertEquals(Fresh(Source.COMPUTER, Instant.parse("2026-10-30T00:00:00Z")),
                     SiteCatalogues.fresh(null, listOf("not json", "[1]", null,
                                                       """{"ug": "soon", "gtptabs": "2026-10-30T00:00:00Z", "x": 3}""")))
        assertNull(SiteCatalogues.fresh(null, listOf("{}")))
    }

    @Test
    fun aPhoneWithIndexesFromAFileSaysTheirNewestSitemapOrListingRead() {
        // No catalogue imported, no computer synced, yet tabs there (a .caracole file's indexes, an index import): the
        // newest sitemap or listing record (never a page the phone read itself), dated as the indexes'.
        val listed = { listOf("2026-10-01T00:00:00Z", "2026-10-05T00:00:00Z", "soon") }
        assertEquals(Fresh(Source.INDEXES, Instant.parse("2026-10-05T00:00:00Z")),
                     SiteCatalogues.fresh(null, emptyList(), listed) { true })
        assertNull("no tabs: none yet", SiteCatalogues.fresh(null, emptyList(), listed) { false })
        assertNull("no record: none yet, no tab counted",
                   SiteCatalogues.fresh(null, emptyList(), { emptyList() }) { error("the tabs were counted") })
        // Imported or synced: those, and the records aren't read.
        assertEquals(Source.CATALOGUES, SiteCatalogues.fresh("indexes-s17-20261124T0312Z.sqlite.gz", emptyList(),
                                                             { error("read") }) { error("counted") }?.source)
        assertEquals(Source.COMPUTER, SiteCatalogues.fresh(null, listOf("""{"ug": "2026-11-03T03:12:00Z"}"""),
                                                           { error("read") }) { error("counted") }?.source)
    }

    @Test
    fun theFileAMeteredNetworkLeftIsReadFromItsRecord() {
        val asking = Asking("indexes-s17-20261124T0312Z.sqlite.gz", 52_000_000)
        assertEquals(asking, SiteCatalogues.asking("""{"name": "indexes-s17-20261124T0312Z.sqlite.gz", "bytes": 52000000}"""))
        assertNull(SiteCatalogues.asking(null))
        assertNull(SiteCatalogues.asking("not json"))
        assertNull(SiteCatalogues.asking("""{"name": "x"}"""))
        assertNull(SiteCatalogues.asking("""{"name": 3, "bytes": 52}"""))
        assertNull(SiteCatalogues.asking("""[1, 2]"""))
    }

    @Test
    fun aJobIsFollowedUntilItIsOver() {
        for (state in listOf("done", "failed", "cancelled", "interrupted")) assertTrue(state, SiteCatalogues.over(state))
        for (state in listOf("queued", "running")) assertFalse(state, SiteCatalogues.over(state))
    }

    @Test
    fun theNewestJobAMeteredNetworkStoppedIsAskedAboutWhoeverQueuedIt() {
        // Settings' Download, the first start's, or the Journal's Try again: the newest catalogues job that stopped at
        // the metered step, with kv catalogues:asking naming its file, is asked about once, until it is answered.
        val asking = Asking("indexes-s17-20261124T0312Z.sqlite.gz", 52_000_000)
        val job = SiteCatalogues.keyOf(41, Instant.parse("2026-11-24T12:00:00.250Z"))
        assertEquals(asking, SiteCatalogues.question("done", "waiting", asking, job, answered = null, metered = true))
        assertEquals("an older job's answer is no answer of this one's",
                     asking, SiteCatalogues.question("done", "waiting", asking, job,
                                                     SiteCatalogues.keyOf(40, Instant.parse("2026-11-24T11:00:00Z")),
                                                     metered = true))
        assertNull("answered: never asked again", SiteCatalogues.question("done", "waiting", asking, job, answered = job, metered = true))
        assertNull(SiteCatalogues.question("done", "waiting", null, job, answered = null, metered = true))
        assertNull(SiteCatalogues.question("done", "ok", asking, job, answered = null, metered = true))
        assertNull(SiteCatalogues.question("failed", "error", asking, job, answered = null, metered = true))
        // Stopped earlier, on Wi-Fi now: nothing asked; the next tap downloads.
        assertNull("not metered now", SiteCatalogues.question("done", "waiting", asking, job, answered = null,
                                                              metered = false))
        // A job's key is its id and the second it was queued, as the Journal's history keeps them across a restart.
        assertEquals(job, SiteCatalogues.keyOf(41, Instant.parse("2026-11-24T12:00:00Z")))
    }

    /** The size said before a tap, with no request: the weekly look's newer file, else the file a metered stop or the
     * last run chose (not the one imported already, which a tap finds up to date); none before any of those. */
    @Test
    fun theSizeBeforeATapIsWhatThePhoneKnowsAlready() {
        val imported = "indexes-s17-20261117T0312Z.sqlite.gz"
        val chosen = Asking("indexes-s17-20261124T0312Z.sqlite.gz", 52_000_000)
        assertNull(SiteCatalogues.sizeBefore(null, null, null, null, schema = 17))
        assertEquals(52_000_000L, SiteCatalogues.sizeBefore(imported, null, null, chosen, schema = 17))
        assertEquals(52_000_000L, SiteCatalogues.sizeBefore(imported, null, chosen, null, schema = 17))
        assertNull(SiteCatalogues.sizeBefore(chosen.name, null, null, chosen, schema = 17))
        val newer = io.github.danielhp95.caracole.server.lookups.CataloguesCheck.Newer(
            "indexes-s17-20261201T0312Z.sqlite.gz", 53_000_000, Instant.parse("2026-12-01T03:12:00Z"))
        assertEquals(53_000_000L, SiteCatalogues.sizeBefore(chosen.name, newer, null, chosen, schema = 17))
    }

    /** The size said before a tap is of a file the tap would download: one of the app's schema (an update since may
     * have moved it), and of the two records the newer file, never a metered stop's older one. */
    @Test
    fun theSizeBeforeATapIsOfTheFileTheTapWouldDownload() {
        val older = Asking("indexes-s17-20261124T0312Z.sqlite.gz", 52_000_000)
        val listed = Asking("indexes-s17-20261201T0312Z.sqlite.gz", 53_000_000)
        assertEquals(53_000_000L, SiteCatalogues.sizeBefore(null, null, older, listed, schema = 17))
        assertEquals(53_000_000L, SiteCatalogues.sizeBefore(null, null, listed, older, schema = 17))
        assertNull("another schema's files", SiteCatalogues.sizeBefore(null, null, older, listed, schema = 18))
        val other = Asking("indexes-s18-20261201T0312Z.sqlite.gz", 54_000_000)
        assertEquals(52_000_000L, SiteCatalogues.sizeBefore(null, null, older, other, schema = 17))
    }

    /** A stopped download is no metered stop: no question after it, whatever the record of an earlier one says. */
    @Test
    fun aStoppedDownloadAsksNoQuestion() {
        val asking = Asking("indexes-s17-20261124T0312Z.sqlite.gz", 52_000_000)
        assertEquals(asking, SiteCatalogues.question("done", "waiting", asking, "1@1", null, true))
        assertNull(SiteCatalogues.question("done", "waiting", asking, "1@1", null, true,
                                           line = io.github.danielhp95.caracole.server.jobs.PhoneKinds.STOPPED))
    }
}
