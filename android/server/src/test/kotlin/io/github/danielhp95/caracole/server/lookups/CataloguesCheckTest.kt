package io.github.danielhp95.caracole.server.lookups

import io.github.danielhp95.caracole.core.catalogues.CatalogueSource
import io.github.danielhp95.caracole.core.catalogues.Catalogues
import io.github.danielhp95.caracole.core.catalogues.FakeGitHub
import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.index.Stamps
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.server.PhoneParts
import io.github.danielhp95.caracole.server.jobs.CommandRunner
import io.github.danielhp95.caracole.server.jobs.Commands
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.JobQueue
import io.github.danielhp95.caracole.server.jobs.JobSpec
import io.github.danielhp95.caracole.server.testing.TestParts
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.After
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.time.Duration
import java.time.Instant
import java.util.concurrent.ConcurrentHashMap
import kotlin.test.assertEquals
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** The weekly look for newer site catalogues (the spec of 2026-12-04): GitHub's release listing asked by itself, one
 * request, at most once in 7 days, on an unmetered network, never the file; a newer file of this schema noted. GitHub
 * is a server on loopback (FakeGitHub, the download's). */
class CataloguesCheckTest {
    @get:Rule val tmp = TemporaryFolder()

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val opened = mutableListOf<Database>()
    private val github = FakeGitHub()
    private var now: Instant = Instant.parse("2026-12-04T12:00:00Z")
    private var metered = false
    private var fresh: Instant? = null  // how fresh the phone's site indexes are (SiteCatalogues.fresh's, the app's)

    @After fun close() {
        scope.cancel()
        opened.forEach { it.close() }
        github.close()
    }

    private val schema = Database.SCHEMA_VERSION
    private val imported = "indexes-s$schema-20261124T0312Z.sqlite.gz"
    private val newest = "indexes-s$schema-20261201T0312Z.sqlite.gz"
    private val newerSchema = "indexes-s${schema + 1}-20261203T0400Z.sqlite.gz"
    private val release = "/repos/${Catalogues.REPO}/releases/tags/${Catalogues.TAG}"
    private val ids = ConcurrentHashMap<String, Int>()
    private fun asset(name: String) = "/repos/${Catalogues.REPO}/releases/assets/${ids.getOrPut(name) { ids.size + 1 }}"

    private fun asked(): List<String> = github.asked.map { it.removePrefix("GET ").substringBefore(" ·") }

    /** The release's files, each name with the size its listing says; each asset answers too, so that a request for one
     * would show. */
    private fun publish(vararg files: Pair<String, Long>) {
        val assets = files.joinToString(", ") { (name, size) ->
            """{"name": "$name", "url": "${github.base}${asset(name)}", "size": $size, """ +
                """"digest": "sha256:${"ab".repeat(32)}", "state": "uploaded"}"""
        }
        github.route(release, FakeGitHub.Reply(200, """{"tag_name": "indexes", "assets": [$assets]}""".toByteArray()))
        for ((name, _) in files) github.route(asset(name), FakeGitHub.Reply(200, ByteArray(10)))
    }

    private class Phone(val parts: PhoneParts, val queue: JobQueue, val check: CataloguesCheck) {
        fun kv(key: String): String? = parts.database.read { it.kvGet(key) }
        fun set(key: String, value: String) = parts.database.writeBlocking { it.kvSet(key, value) }
        fun look(): CataloguesCheck.Looked = runBlocking { check.look() }
    }

    /** A phone whose catalogues were downloaded by a tap once ([tapped]: kv `catalogues:imported`). */
    private fun phone(tapped: Boolean = true): Phone {
        val dir = tmp.newFolder()
        val database = TestDb.fresh(dir).also { opened += it }
        val queue = JobQueue(scope, commands = Commands(HashMap<String, CommandRunner>()))
        val parts = TestParts.of(database, dir, scope, queue)
        val check = CataloguesCheck(parts, source = { http -> CatalogueSource.Api(http, base = github.base) },
                                    fresh = { fresh }, clock = { now }, metered = { metered })
        val phone = Phone(parts, queue, check)
        if (tapped) {
            phone.set(Catalogues.IMPORTED, imported)
            fresh = Instant.parse("2026-11-24T03:12:00Z")
        }
        return phone
    }

    @Test fun aLookAsksTheListingOnceAndNotesANewerFileOfItsSchema() {
        val phone = phone()
        publish(imported to 50_000_000L, newest to 52_000_000L, newerSchema to 60_000_000L)
        assertEquals(CataloguesCheck.Looked.NOTED, phone.look())
        assertEquals(listOf(release), asked(), "one request, the listing, never an asset")
        assertEquals(listOf(PhoneConfig.DEFAULTS.userAgent), github.agents.toList(), "caracole's own user agent")
        val noted = phone.parts.database.read { CataloguesCheck.newer(it) }
        assertEquals(CataloguesCheck.Newer(newest, 52_000_000L, Instant.parse("2026-12-01T03:12:00Z")), noted)
        assertEquals(Stamps.of(now), phone.kv(CataloguesCheck.LOOKED))
        assertEquals(emptyList(), phone.queue.snapshot(), "no job queued, so nothing downloads and nothing alerts")
    }

    /** A note says what the phone lacked as the look was made. Since then a sync may have merged a computer's indexes
     * newer than the file, or an update of the app moved the schema (a tap downloads none of another's): it is offered no
     * more then, neither on the library page's card nor in Settings. */
    @Test fun aNotedFileIsOfferedOnlyWhileItIsNewerThanWhatThePhoneHolds() {
        val phone = phone()
        publish(newest to 52_000_000L)
        assertEquals(CataloguesCheck.Looked.NOTED, phone.look())
        fun offered() = phone.parts.database.read { CataloguesCheck.toSay(it)?.name to CataloguesCheck.newer(it)?.name }
        phone.set("sync:index:a-computer", """{"lacuerda": "2026-11-30T05:00:00Z", "ultimate-guitar": "2026-11-20T05:00:00Z"}""")
        assertEquals(newest to newest, offered(), "a computer's indexes older than it")
        phone.set("sync:index:another", """{"lacuerda": "2026-12-02T05:00:00Z", "ultimate-guitar": "2026-11-20T05:00:00Z"}""")
        assertEquals(null to null, offered(), "a computer's newer than it, merged by a sync since")
        phone.set("sync:index:another", "{}")
        phone.set(CataloguesCheck.NEWER, """{"name": "indexes-s${schema - 1}-20261201T0312Z.sqlite.gz", "bytes": 52000000}""")
        assertEquals(null to null, offered(), "a file for the version before the update")
    }

    @Test fun noneWithinSevenDaysOfTheLast() {
        val phone = phone()
        publish(newest to 52_000_000L)
        assertEquals(CataloguesCheck.Looked.NOTED, phone.look())
        now = now.plus(Duration.ofDays(7)).minusSeconds(1)
        assertEquals(CataloguesCheck.Looked.TOO_SOON, phone.look())
        assertEquals(1, asked().size)
        now = now.plusSeconds(1)
        assertEquals(CataloguesCheck.Looked.NOTED, phone.look())
        assertEquals(2, asked().size)
    }

    @Test fun aLastLookAheadOfTheClockIsNoReasonToWait() {
        val phone = phone()
        publish(newest to 52_000_000L)
        phone.set(CataloguesCheck.LOOKED, Stamps.of(now.plus(Duration.ofDays(30))))
        assertEquals(CataloguesCheck.Looked.NOTED, phone.look())
        assertEquals(1, asked().size)
    }

    @Test fun noneOnAMeteredNetwork() {
        val phone = phone()
        publish(newest to 52_000_000L)
        metered = true
        assertEquals(CataloguesCheck.Looked.METERED, phone.look())
        assertEquals(emptyList(), asked())
        assertNull(phone.kv(CataloguesCheck.LOOKED), "no look made, none recorded")
    }

    @Test fun noneWithTheSwitchOffAndTheNoteForgotten() {
        val phone = phone()
        publish(newest to 52_000_000L)
        assertEquals(CataloguesCheck.Looked.NOTED, phone.look())
        runBlocking { phone.parts.database.write { CataloguesCheck.set(it, false) } }
        assertEquals("false", phone.kv(CataloguesCheck.SWITCH))
        assertNull(phone.kv(CataloguesCheck.NEWER), "off forgets the note")
        now = now.plus(Duration.ofDays(8))
        assertEquals(CataloguesCheck.Looked.OFF, phone.look())
        assertEquals(1, asked().size)
        runBlocking { phone.parts.database.write { CataloguesCheck.set(it, true) } }
        assertTrue(phone.parts.database.read { CataloguesCheck.on(it) })
        assertEquals(CataloguesCheck.Looked.NOTED, phone.look())
    }

    @Test fun theSwitchIsOnByDefault() {
        val phone = phone()
        assertTrue(phone.parts.database.read { CataloguesCheck.on(it) })
    }

    @Test fun noneBeforeGitHubsTimeKept() {
        val phone = phone()
        publish(newest to 52_000_000L)
        phone.set(Catalogues.NOT_BEFORE, Stamps.of(now.plusSeconds(1800)))
        assertEquals(CataloguesCheck.Looked.LIMITED, phone.look())
        assertEquals(emptyList(), asked())
        now = now.plusSeconds(1801)
        assertEquals(CataloguesCheck.Looked.NOTED, phone.look())
    }

    @Test fun noneOnAPhoneThatNeverDownloadedTheCatalogues() {
        val phone = phone(tapped = false)
        publish(newest to 52_000_000L)
        assertEquals(CataloguesCheck.Looked.NEVER_TAPPED, phone.look())
        assertEquals(emptyList(), asked())
    }

    @Test fun noneWhileACataloguesJobWaitsOrRuns() {
        val phone = phone()
        publish(newest to 52_000_000L)
        val gate = CompletableDeferred<Unit>()
        val started = CompletableDeferred<Unit>()
        val running = phone.queue.submit(JobSpec("Download the site catalogues", "catalogues:", "catalogues",
                                                 emptyList()) { started.complete(Unit); gate.await() }).first
        runBlocking { withTimeout(10_000) { started.await() } }
        assertEquals(CataloguesCheck.Looked.BUSY, phone.look(), "one runs")
        val waiting = phone.queue.submit(JobSpec("Download the site catalogues", "catalogues:go", "catalogues",
                                                 emptyList()) {}).first
        assertEquals(Job.QUEUED, phone.queue.job(waiting.id)!!.state)
        gate.complete(Unit)
        runBlocking { withTimeout(10_000) { phone.queue.await(running.id); phone.queue.await(waiting.id) } }
        assertEquals(emptyList(), asked())
        assertEquals(CataloguesCheck.Looked.NOTED, phone.look(), "once neither waits nor runs")
    }

    @Test fun aLimitIsKeptAsTheDownloadKeepsIt() {
        val phone = phone()
        val until = now.plusSeconds(3600)
        github.route(release, FakeGitHub.Reply(
            403, """{"message": "API rate limit exceeded"}""".toByteArray(),
            mapOf("x-ratelimit-remaining" to "0", "x-ratelimit-reset" to until.epochSecond.toString()),
        ))
        assertEquals(CataloguesCheck.Looked.FAILED, phone.look())
        assertEquals(Stamps.of(until), phone.kv(Catalogues.NOT_BEFORE))
        assertNull(phone.kv(CataloguesCheck.NEWER))
        assertEquals(emptyList(), phone.queue.snapshot())
    }

    @Test fun anErrorNotesNothingAndAlertsNothing() {
        val phone = phone()
        publish(newest to 52_000_000L)
        assertEquals(CataloguesCheck.Looked.NOTED, phone.look())
        for (reply in listOf(FakeGitHub.Reply(500, "oops".toByteArray()), FakeGitHub.Reply(200, "not json".toByteArray()),
                             FakeGitHub.Reply(403, """{"message": "no"}""".toByteArray()))) {
            now = now.plus(Duration.ofDays(8))
            github.route(release, reply)
            assertEquals(CataloguesCheck.Looked.FAILED, phone.look())
            assertEquals(Stamps.of(now), phone.kv(CataloguesCheck.LOOKED), "the next look a week on")
            assertNotNull(phone.kv(CataloguesCheck.NEWER), "the note it had kept: an error says nothing")
        }
        // No release at all (404) is an error too, nothing noted.
        val fresh2 = phone()
        github.routes.clear()
        assertEquals(CataloguesCheck.Looked.FAILED, fresh2.look())
        assertNull(fresh2.kv(CataloguesCheck.NEWER))
        assertEquals(emptyList(), phone.queue.snapshot())
        assertEquals(emptyList(), fresh2.queue.snapshot())
        // An unreachable GitHub (nothing listening) is silent too.
        val gone = FakeGitHub().also { it.close() }
        val dir = tmp.newFolder()
        val database = TestDb.fresh(dir).also { opened += it }
        val parts = TestParts.of(database, dir, scope)
        parts.database.writeBlocking { it.kvSet(Catalogues.IMPORTED, imported) }
        val check = CataloguesCheck(parts, source = { http -> CatalogueSource.Api(http, base = gone.base) },
                                    fresh = { fresh }, clock = { now }, metered = { false })
        assertEquals(CataloguesCheck.Looked.FAILED, runBlocking { check.look() })
    }

    @Test fun indexesNewerThanTheFileMeanNothingIsNotedAndANoteForgotten() {
        val phone = phone()
        publish(newest to 52_000_000L)
        assertEquals(CataloguesCheck.Looked.NOTED, phone.look())
        fresh = Instant.parse("2026-12-02T08:00:00Z")  // a computer's indexes a sync merged since, newer than the file
        now = now.plus(Duration.ofDays(8))
        assertEquals(CataloguesCheck.Looked.NOTHING_NEWER, phone.look())
        assertNull(phone.kv(CataloguesCheck.NEWER))
        fresh = Instant.parse("2026-12-01T03:12:00Z")  // as fresh as the file: not newer
        now = now.plus(Duration.ofDays(8))
        assertEquals(CataloguesCheck.Looked.NOTHING_NEWER, phone.look())
    }

    @Test fun theOneImportedLastOrOnlyANewerSchemasSaysNothing() {
        val phone = phone()
        publish(imported to 50_000_000L)
        assertEquals(CataloguesCheck.Looked.NOTHING_NEWER, phone.look())
        now = now.plus(Duration.ofDays(8))
        publish(newerSchema to 60_000_000L)
        assertEquals(CataloguesCheck.Looked.NOTHING_NEWER, phone.look())
        assertNull(phone.kv(CataloguesCheck.NEWER))
        assertEquals(listOf(release, release), asked())
    }

    /** Settings' line and the library page's card say a newer file by its day and its size, in the phone's zone. */
    @Test fun aNewerFileIsSaidByItsDayAndItsSize() {
        val newer = CataloguesCheck.Newer(newest, 52_000_000L, Instant.parse("2026-12-01T03:12:00Z"))
        val now = Instant.parse("2026-12-04T09:00:00Z")
        assertEquals("1 Dec · 52 MB", newer.words(now, java.time.ZoneOffset.UTC))
        assertEquals("30 Nov · 52 MB", newer.words(now, java.time.ZoneId.of("America/New_York")))
        assertEquals("1 Dec 2026 · 52 MB", newer.words(now.plus(Duration.ofDays(60)), java.time.ZoneOffset.UTC))
    }

    @Test fun thePageOffersEachNewerFileUntilItIsPutAway() {
        val phone = phone()
        publish(newest to 52_000_000L)
        phone.look()
        fun toSay() = phone.parts.database.read { CataloguesCheck.toSay(it) }
        fun said(name: String) = phone.parts.database.writeBlocking { CataloguesCheck.said(it, name) }
        assertEquals(newest, toSay()?.name)
        assertEquals(newest, toSay()?.name, "until it is answered")
        said(newest)
        assertNull(toSay(), "put away")
        val later = "indexes-s$schema-20261208T0312Z.sqlite.gz"
        now = now.plus(Duration.ofDays(8))
        publish(later to 53_000_000L)
        phone.look()
        assertEquals(later, toSay()?.name, "a newer file offered too")
        said(later)
        assertNull(toSay())
    }

    @Test fun itsRecordsAreThePhonesOwnARestoreKeeps() {
        for (key in listOf(CataloguesCheck.SWITCH, CataloguesCheck.LOOKED, CataloguesCheck.NEWER, CataloguesCheck.SAID)) {
            assertTrue(io.github.danielhp95.caracole.core.backup.OwnRecords.isOwn(key), key)
        }
    }
}
