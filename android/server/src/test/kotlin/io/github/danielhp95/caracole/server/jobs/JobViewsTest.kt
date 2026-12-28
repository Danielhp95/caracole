package io.github.danielhp95.caracole.server.jobs

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import io.github.danielhp95.caracole.core.sync.SyncEngine
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.server.testing.replays.JobViewsReplay
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/** jobs_routes.view on the phone: a job's view as the library page's script reads it, its line as status.py words
 * it, a sync's with its stages and outcome (§5.3); every record of vectors/web/job_views.jsonl, Python's view of the
 * same job, answered alike. */
// The worker runs in the test's backgroundScope, whose tasks runCurrent runs (advanceUntilIdle leaves them be).
@OptIn(ExperimentalCoroutinesApi::class)
class JobViewsTest {
    private val sync = listOf("compare" to "Comparing", "take" to "Taking what changed there",
                              "give" to "Giving what changed here", "mirror" to "Copying the computer's pages",
                              "agree" to "Noting where the libraries agree", "index" to "Updating the site catalogues")

    private fun TestScope.queue() = JobQueue(backgroundScope)

    @Test fun everyRecordOfTheVectorsIsThisViewLineAndOutcomeOfTheSameJob() {
        val misses = Misses("job views")
        JobViewsReplay.replay(misses)
        misses.assertNone()
        val kinds = (Corpus.records("web/job_views.jsonl") + Corpus.records("web/job_views_kinds.jsonl"))
            .map { it.extra.getValue("job").jsonObject.getValue("kind").jsonPrimitive.content }.toSet()
        assertTrue(kinds.containsAll(setOf("sync", "peer-push", "index-merge", "add", "remove", "song", "versions",
                                           "lacuerda-artist", "lacuerda-search", "harptabs-artist", "songbook",
                                           "review", "harmonica", "export", "lyrics-search")), "$kinds")
        assertTrue(misses.checked >= 300, "${misses.checked} records")
    }

    private fun line(view: JsonObject) = view["line"]!!.jsonObject.let {
        listOf(it["tone"], it["text"], it["details"]).map { e -> if (e is JsonNull) null else (e as JsonPrimitive).content }
    }

    @Test fun aQueuedJobSaysHowManyAreBeforeIt() = runTest {
        val queue = queue()
        val gate = CompletableDeferred<Unit>()
        val first = queue.submit(JobSpec("Add a", "a", "add", emptyList()) { gate.await() }).first
        assertEquals(listOf("queued", "Queued", null), line(JobViews.view(first, queue)))
        val second = queue.submit(JobSpec("Add b", "b", "add", emptyList()) {}).first
        val third = queue.submit(JobSpec("Add c", "c", "add", emptyList()) {}).first
        runCurrent()
        assertEquals(listOf("queued", "Queued · 1 request ahead", null),
                     line(JobViews.view(queue.job(second.id)!!, queue)))
        assertEquals("Queued · 2 requests ahead", JobViews.line(queue.job(third.id)!!, 2).text)
        gate.complete(Unit)
    }

    /** A request queued behind a long job of the phone's own, which the queue's one worker runs first, says which
     * and how far it has got, its words as that job's line says them (the phone's own: Python never queues one). */
    @Test fun aRequestQueuedBehindAPhonesOwnJobSaysWhatItWaitsFor() = runTest {
        val queue = queue()
        val kind = PhoneKinds.CATALOGUES
        val gate = CompletableDeferred<Unit>()
        val importing = "Importing · Ultimate Guitar · 600,000 of 1,521,145 tabs"
        val catalogues = phoneJob(queue, kind, "") { context ->
            context.stage("catalogues", "running", PhoneKinds.fill(kind.running, "doing" to importing))
            context.progress("catalogues", 600_000, 1_521_145)
            gate.await()
        }
        runCurrent()
        val lookup = queue.submit(JobSpec("Get Muse - Hysteria", "muse/hysteria", "song", emptyList(),
                                          commands = JobCommands.lookupSteps("Muse", "Hysteria"), fetching = true)).first
        val add = queue.submit(JobSpec("Add b", "b", "add", emptyList()) {}).first
        val importWait = "Queued · waits for the site catalogues to finish importing (39 %)"
        assertEquals(listOf("queued", importWait, null),
                     line(JobViews.view(queue.job(lookup.id)!!, queue)))
        assertEquals(listOf("queued", "Queued · 2 requests ahead, now the site catalogues importing (39 %)", null),
                     line(JobViews.view(queue.job(add.id)!!, queue)))
        // Its line alone, given the jobs (the Requests tab's and /jobs.json's).
        val jobs = queue.snapshot()
        assertEquals(importWait,
                     JobViews.line(queue.job(lookup.id)!!, 1, behind = JobViews.behind(queue.job(lookup.id)!!, jobs)).text)
        // A sync's: its running stage and its words; a job of commands ahead (Python's too) is counted as ever.
        assertEquals(null, JobViews.behind(queue.job(catalogues.id)!!, jobs), "a running job waits for none")
        gate.complete(Unit)
        runCurrent()
        val taking = CompletableDeferred<Unit>()
        val syncing = CompletableDeferred<Unit>()
        val sync = queue.submit(JobSpec("Syncing with studio", "sync:http://pc:8737", "sync", sync,
                                        display = "Syncing with studio") { context ->
            context.stage("take", "running", "2 of 5 changes")
            taking.await()
            context.stage("take", "done", "took 5")
            context.stage("index", "running", "Downloading the computer's catalogues · 120 of 274 MB")
            syncing.await()
        }).first
        runCurrent()
        val after = queue.submit(JobSpec("Get Muse - Uprising", "muse/uprising", "song", emptyList(),
                                         commands = JobCommands.lookupSteps("Muse", "Uprising"), fetching = true)).first
        val waits = { JobViews.line(queue.job(after.id)!!, 1, behind = JobViews.behind(queue.job(after.id)!!,
                                                                                    queue.snapshot())).text }
        assertEquals("Queued · after the sync (Taking their entries · 2 of 5 changes)", waits())
        taking.complete(Unit)
        runCurrent()
        // A long stage's line says its words already (Status.LONG_STAGES): said once.
        assertEquals("Queued · after the sync (Updating the site catalogues · Downloading the computer's catalogues · 120 of 274 MB)",
                     waits())
        syncing.complete(Unit)
        runCurrent()
        assertEquals(Job.DONE, queue.job(sync.id)!!.state)
    }

    /** One sayer a sync: a job whose end the app says (the unattended sync's, [JobSpec.appSays]) is marked so in its
     * view, `appSays` true, for the page to say nothing of its end; every other job's view has no such key. */
    @Test fun aJobWhoseEndTheAppSaysIsMarkedSoInItsViewAndNoOtherIs() = runTest {
        val queue = queue()
        val gate = CompletableDeferred<Unit>()
        val unattended = queue.submit(JobSpec("Sync with studio", "sync:http://pc:8737", "sync", sync,
                                              display = "Sync with studio", appSays = true) { gate.await() }).first
        val sheets = queue.submit(JobSpec("Sync with desk", "sync:http://desk:8737", "sync", sync,
                                          display = "Sync with desk") { gate.await() }).first
        runCurrent()
        assertEquals(JsonPrimitive(true), JobViews.view(queue.job(unattended.id)!!, queue)["appSays"])
        assertEquals(null, JobViews.view(queue.job(sheets.id)!!, queue)["appSays"])
        gate.complete(Unit)
        runCurrent()
    }

    /** The catalogues download beside the queue's worker (JobSpec.beside): a request queued behind a redraw waits for
     * the redraw, never for the download; a sync, which stays behind the catalogues, says so; and once the import has
     * the queue to itself, every request waits for it. The page's row (after.js) has the download's count as numbers. */
    @Test fun whileTheCataloguesDownloadOnlyASyncWaitsForThem() = runTest {
        val queue = queue()
        val kind = PhoneKinds.CATALOGUES
        val (downloaded, end, drawn) = List(3) { CompletableDeferred<Unit>() }
        val catalogues = queue.submit(JobSpec(kind.title, kind.key, kind.kind, listOf(kind.stage),
                                              display = kind.display, beside = true) { context ->
            context.stage(kind.stage.first, "running", "Downloading · 31 of 52 MB")
            context.progress(kind.stage.first, 31_000_000, 52_000_000)
            downloaded.await()
            context.alone {
                context.stage(kind.stage.first, "running", "Importing · Ultimate Guitar")
                context.progress(kind.stage.first, null, null)
                end.await()
            }
        }).first
        val sync = queue.submit(JobSpec("Sync with Desk", "sync:http://192.168.1.20:8737", "sync", SyncEngine.STAGES,
                                        display = "Sync with Desk") {}).first
        val redraw = PhoneKinds.REDRAW
        queue.submit(JobSpec(redraw.title, redraw.key, redraw.kind, listOf(redraw.stage), display = redraw.display) {
            it.stage(redraw.stage.first, "running", "Redrawing sheets · 84 of 150")
            drawn.await()
        })
        val add = queue.submit(JobSpec("Add b", "b", "add", emptyList()) {}).first
        val text = { id: Int -> JobViews.view(queue.job(id)!!, queue)["line"]!!.jsonObject["text"]!!.jsonPrimitive.content }
        runCurrent()
        assertEquals("Queued · waits for the site catalogues to finish downloading (60 %)", text(sync.id))
        assertEquals("Queued · 2 requests ahead, now the sheets (Redrawing sheets · 84 of 150)", text(add.id))
        val step = JobViews.view(queue.job(catalogues.id)!!, queue).getValue("steps").jsonArray.single().jsonObject
        assertEquals(listOf("running", "31000000", "52000000"),
                     listOf("state", "done", "total").map { step.getValue(it).jsonPrimitive.content })
        assertEquals(JsonNull, JobViews.view(queue.job(catalogues.id)!!, queue)["count"], "its line says it")
        downloaded.complete(Unit)
        runCurrent()
        assertEquals("Queued · 1 request ahead", text(sync.id), "the catalogues wait for the redraw themselves")
        drawn.complete(Unit)
        runCurrent()
        assertEquals("Queued · waits for the site catalogues to finish importing", text(sync.id))
        assertEquals("Queued · 2 requests ahead, now the site catalogues importing", text(add.id))
        end.complete(Unit)
        runCurrent()
        assertEquals(listOf(false, false), listOf(sync, add).map { queue.job(it.id)!!.active })
    }

    /** The first start's Download queues the catalogues; the sync pressed while its import of 1.5 million rows runs
     * waits behind it, and its line, which the Sync sheet's going view draws, says no count of tabs of the import's. */
    @Test fun aSyncQueuedBehindTheCataloguesImportSaysItsShareNeverItsTabs() = runTest {
        val queue = queue()
        val kind = PhoneKinds.CATALOGUES
        val gate = CompletableDeferred<Unit>()
        val end = CompletableDeferred<Unit>()
        val importing = "Importing · Ultimate Guitar · 1,200,000 of 1,521,145 tabs"
        queue.submit(JobSpec(kind.title, kind.key + "first-start", kind.kind, listOf(kind.stage),
                             display = kind.display) { context ->
            context.stage(kind.stage.first, "running", PhoneKinds.fill(kind.running, "doing" to "Downloading · 52 of 52 MB"))
            gate.await()
            context.stage(kind.stage.first, "running", PhoneKinds.fill(kind.running, "doing" to importing))
            context.progress(kind.stage.first, 1_200_000, 1_521_145)
            end.await()
        })
        runCurrent()
        val sync = queue.submit(JobSpec("Sync with Desk", "sync:http://192.168.1.20:8737", "sync", SyncEngine.STAGES,
                                        display = "Sync with Desk") {}).first
        val text = { JobViews.view(queue.job(sync.id)!!, queue)["line"]!!.jsonObject["text"]!!.jsonPrimitive.content }
        assertEquals("Queued · waits for the site catalogues to finish importing", text(), "no total yet: no share")
        gate.complete(Unit)
        runCurrent()
        assertEquals("Queued · waits for the site catalogues to finish importing (79 %)", text())
        end.complete(Unit)
        runCurrent()
        assertTrue("tabs" !in text() && "1,200,000" !in text())
    }

    /** A job of PhoneKinds' [kind], run by [block]. */
    private fun TestScope.phoneJob(queue: JobQueue, kind: PhoneKinds.Kind, key: String,
                                   block: suspend (JobContext) -> Unit): Job =
        queue.submit(JobSpec(kind.title, kind.key + key, kind.kind, listOf(kind.stage), display = kind.display,
                             run = block)).first

    @Test fun aLookupWaitingForTheBookSaysSoOfItsStepInHand() = runTest {
        val held = CompletableDeferred<Unit>()
        val gate = CompletableDeferred<Unit>()
        val commands = Commands(mapOf("get" to CommandRunner { _, context ->
            context.stage("song", "running", "waiting for the library (pid 42: run); a fetch goes first at its next pause")
            held.await()
            context.stage("song", "done")
            context.stage("match", "running")
            gate.await()
        }))
        val queue = JobQueue(backgroundScope, commands = commands)
        val job = queue.submit(JobSpec("Fetch Soda Stereo - De música ligera", "soda stereo/de musica ligera", "song",
                                       emptyList(), display = "Soda Stereo - De música ligera", fetching = true,
                                       commands = JobCommands.lookupSteps("Soda Stereo", "De música ligera"))).first
        runCurrent()
        val now = queue.job(job.id)!!.startedAt!!.plusSeconds(5)
        val view = JobViews.view(queue.job(job.id)!!, queue, facts = SongFacts(), now = now)
        assertEquals("Waiting for the library", view["line"]!!.jsonObject["text"]!!.jsonPrimitive.content)
        assertEquals(listOf("at", "count", "waits"), view.keys.filter { it in setOf("at", "count", "waits") })
        assertEquals(JsonPrimitive("1 of 7"), view["count"])
        assertEquals(JsonPrimitive(true), view["waits"])
        held.complete(Unit)
        runCurrent()
        val going = JobViews.view(queue.job(job.id)!!, queue, facts = SongFacts(), now = now)
        assertEquals(JsonPrimitive("2 of 7"), going["count"])
        assertEquals(null, going["waits"])
        gate.complete(Unit)
    }
}
