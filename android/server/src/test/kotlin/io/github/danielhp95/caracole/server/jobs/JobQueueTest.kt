package io.github.danielhp95.caracole.server.jobs

import io.github.danielhp95.caracole.server.http.Refused
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.withTimeout
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import org.junit.Test
import java.time.Instant
import java.util.concurrent.atomic.AtomicInteger
import kotlin.concurrent.thread
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertSame
import kotlin.test.assertTrue

/** web/jobs.py's queue on the phone: one worker, one job at a time, one job per key, cancel, the jobs remembered,
 * and busy and idle told as they come; on a test's clock. */
// The worker runs in the test's backgroundScope, whose tasks runCurrent runs (advanceUntilIdle leaves them be).
@OptIn(ExperimentalCoroutinesApi::class)
class JobQueueTest {
    private var now = Instant.parse("2026-11-03T12:00:00Z")
    private val clock = { now.also { now = now.plusSeconds(1) } }

    private fun spec(key: String, kind: String = "add", join: Boolean = true,
                     stages: List<Pair<String, String>> = listOf("add" to "Adding to the library"),
                     beside: Boolean = false, run: suspend (JobContext) -> Unit = {}) =
        JobSpec(title = "Add $key", key = key, kind = kind, stages = stages, display = key, join = join,
                beside = beside, run = run)

    private fun TestScope.queue(limit: Int = JobQueue.LIMIT, keep: Int = JobQueue.KEEP) =
        JobQueue(backgroundScope, limit, keep, clock)

    @Test fun aJobRunsOnTheWorkerItsStagesAndOutcomeAsItSaysThem() = runTest {
        val queue = queue()
        val (job, new) = queue.submit(spec("radiohead/creep") { context ->
            context.stage("add", "running")
            context.song(7, "Radiohead - Creep")
            context.stage("add", "done", "added")
            context.outcome(JsonObject(mapOf("added" to JsonPrimitive(true))))
        })
        assertTrue(new)
        assertEquals(Job.QUEUED, job.state)
        val over = queue.await(job.id)
        assertEquals(Job.DONE, over.state)
        assertEquals(listOf("done" to "added"), over.stages.map { it.state to it.detail })
        assertEquals(JsonObject(mapOf("added" to JsonPrimitive(true))), over.outcome)
        assertEquals(Job.QUEUED, job.state)  // what the queue gave back is a copy, as caracole serve's
        assertEquals(Json.parseToJsonElement("""{"id":1,"title":"Add radiohead/creep","display":"radiohead/creep",
            "state":"done","active":false,"note":"","queued_at":"2026-11-03T12:00:00Z",
            "started_at":"2026-11-03T12:00:01Z","finished_at":"2026-11-03T12:00:02Z",
            "steps":[{"name":"add","label":"Adding to the library","state":"done","detail":"added"}],"commands":[],
            "song":{"id":7,"display":"Radiohead - Creep"},"files":{},"seconds_to_sheet":null,"units":[]}"""),
            over.asJson())
        // A stage it names that its spec didn't is one more, named by itself.
        val more = queue.submit(spec("muse/hysteria") { it.stage("pages", "done") }).first
        assertEquals(listOf("add" to "skipped", "pages" to "done"), queue.await(more.id).stages.map { it.name to it.state })
    }

    /** `changes` moves at each save (queued, started, ended, cancelled), `ended` only as a job that ran ends: the
     * library page's kept data is built again after a request ends, never as one is queued or starts. */
    @Test fun changesCountEverySaveAndEndedEveryJobThatRanAndEnded() = runTest {
        val queue = queue()
        val gate = CompletableDeferred<Unit>()
        val first = queue.submit(spec("a") { gate.await() }).first
        assertEquals(1L, queue.changes)
        assertEquals(0L, queue.ended)
        runCurrent()
        assertEquals(2L, queue.changes, "started")
        val second = queue.submit(spec("b")).first
        assertEquals(3L, queue.changes)
        queue.cancel(second.id)
        assertEquals(4L, queue.changes, "cancelled")
        assertEquals(0L, queue.ended, "nothing ran and ended yet: a cancelled job ran nothing")
        gate.complete(Unit)
        queue.await(first.id)
        assertEquals(1L, queue.ended)
        assertEquals(5L, queue.changes)
        val failed = queue.submit(spec("c") { error("broke") }).first
        assertEquals(Job.FAILED, queue.await(failed.id).state)
        assertEquals(2L, queue.ended, "a failed job ended too")
    }

    @Test fun theOneWorkerRunsOneJobAtATimeInTheOrderQueued() = runTest {
        val queue = queue()
        val gate = CompletableDeferred<Unit>()
        val log = mutableListOf<String>()
        val first = queue.submit(spec("a") { log += "a starts"; gate.await(); log += "a ends" }).first
        val second = queue.submit(spec("b") { log += "b" }).first
        val third = queue.submit(spec("c") { log += "c" }).first
        runCurrent()
        assertEquals(listOf("a starts"), log)
        assertEquals(listOf(Job.QUEUED, Job.QUEUED, Job.RUNNING), queue.snapshot().map { it.state })  // newest first
        assertEquals(listOf(1, 2), listOf(second, third).map { queue.ahead(it) })
        assertEquals(3, queue.activeCount())
        gate.complete(Unit)
        assertEquals(Job.DONE, queue.await(third.id).state)
        assertEquals(listOf("a starts", "a ends", "b", "c"), log)
        assertEquals(0, queue.activeCount())
        assertEquals(Job.DONE, queue.await(first.id).state)  // over already: at once
    }

    @Test fun aJobOfTheSameKeyThatWaitsOrRunsIsTheAnswerToAnotherThatMayJoinIt() = runTest {
        val queue = queue()
        val gate = CompletableDeferred<Unit>()
        val running = queue.submit(spec("oasis/wonderwall") { gate.await() }).first
        runCurrent()
        val (same, new) = queue.submit(spec("oasis/wonderwall"))  // a second Remove from another device, say
        assertFalse(new)  // as caracole serve's queue answers a request that fetches nothing: the one that runs
        assertEquals(running.id, same.id)
        // One that mustn't join: the song's job is its answer, left as it is (web/jobs.py's join=False).
        val (own, apart) = queue.submit(spec("oasis/wonderwall", join = false))
        assertFalse(apart)
        assertEquals(running.id, own.id)
        val (joined, again) = queue.submit(spec("oasis/wonderwall"))
        assertFalse(again)
        assertEquals(running.id, joined.id)  // the oldest of the key's
        assertTrue(queue.submit(spec("blur/song 2")).second)  // another key: a job of its own
        gate.complete(Unit)
        runCurrent()
        assertEquals(2, queue.snapshot().size)
        assertTrue(queue.submit(spec("oasis/wonderwall")).second)  // over: the next is a job of its own
    }

    /** An automatic job (nobody asked for it now) that still waits is asked for now once a request asked for now is
     * answered by it; one that runs stays as it began. */
    @Test fun anAutomaticJobThatWaitsIsAskedForNowOnceARequestAskedForNowIsAnsweredByIt() = runTest {
        val queue = queue()
        val gate = CompletableDeferred<Unit>()
        queue.submit(spec("blur/song 2") { gate.await() })
        runCurrent()
        val seen = mutableListOf<Boolean>()
        val auto = queue.submit(spec("oasis/wonderwall").copy(automatic = true, run = { seen += it.automatic })).first
        assertTrue(queue.job(auto.id)!!.spec.automatic)
        val (same, new) = queue.submit(spec("oasis/wonderwall"))
        assertFalse(new)
        assertEquals(auto.id, same.id)
        assertFalse(queue.job(auto.id)!!.spec.automatic)
        gate.complete(Unit)
        runCurrent()
        assertEquals(listOf(false), seen)
    }

    /** The join path (web/jobs.py's _join): a request asked for now that joins a waiting automatic job's commands
     * makes it asked for now. */
    @Test fun anAskedNowRequestThatJoinsAWaitingAutomaticJobMakesItAskedForNow() = runTest {
        val queue = queue()
        val gate = CompletableDeferred<Unit>()
        queue.submit(spec("blur/song 2") { gate.await() })
        runCurrent()
        val sheet = listOf(Command("Making the sheet", listOf("youtube", "--sheet", "--progress", "--song=Oasis - Wonderwall")))
        val auto = queue.submit(JobSpec("Sheet from YouTube: Oasis - Wonderwall", "oasis/wonderwall", "song", emptyList(),
                                        commands = sheet, automatic = true)).first
        val (joined, new) = queue.submit(JobSpec("Get Oasis - Wonderwall", "oasis/wonderwall", "song", emptyList(),
                                                 commands = JobCommands.lookupSteps("Oasis", "Wonderwall"), fetching = true))
        assertFalse(new)
        assertEquals(auto.id, joined.id)
        assertTrue(queue.job(auto.id)!!.steps.size > 1, "joined: ${queue.job(auto.id)!!.steps.map { it.args }}")
        assertFalse(queue.job(auto.id)!!.spec.automatic)
        gate.complete(Unit)
    }

    /** Try again of an automatic job is the owner's: asked for now. */
    @Test fun tryAgainOfAnAutomaticJobIsAskedForNow() = runTest {
        val queue = queue()
        val sheet = listOf(Command("Making the sheet", listOf("youtube", "--sheet", "--progress", "--song=Oasis - Wonderwall")))
        val auto = queue.submit(JobSpec("Sheet from YouTube: Oasis - Wonderwall", "youtube:oasis/wonderwall", "song",
                                        emptyList(), commands = sheet, automatic = true)).first
        queue.await(auto.id)
        val again = queue.again(auto.id)
        assertFalse(queue.job(again.id)!!.spec.automatic)
    }

    /** Byoutube-2: a sheet from a video the owner gave is made from that video. A job of the song's that makes its
     * sheet from YouTube with no video named (the automatic pass's, YouTubeAuto.spec) and still waits takes the
     * request's command in place of its own, asked for now: one job, the owner's video. */
    @Test fun aVideoGivenWhileTheSongsAutomaticJobWaitsTakesItsPlace() = runTest {
        val queue = queue()
        val gate = CompletableDeferred<Unit>()
        queue.submit(spec("blur/song 2") { gate.await() })
        runCurrent()
        val key = JobCommands.YOUTUBE_SHEET + "oasis/wonderwall"
        val unnamed = listOf(Command("Making the sheet",
                                     listOf("youtube", "--sheet", "--progress", "--song=Oasis - Wonderwall")))
        val auto = queue.submit(JobSpec("Sheet from YouTube: Oasis - Wonderwall", key, "song", emptyList(),
                                        commands = unnamed, automatic = true)).first
        val url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        val pasted = JobCommands.youtubeSheetSteps("Oasis - Wonderwall", url)
        val (same, new) = queue.submit(JobSpec("Sheet from YouTube: Oasis - Wonderwall", key, "song", emptyList(),
                                               commands = pasted))
        assertFalse(new)
        assertEquals(auto.id, same.id)
        val job = queue.job(auto.id)!!
        assertEquals(pasted.map { it.args }, job.steps.map { it.args }, "the owner's video is the job's command")
        assertEquals(pasted.map { it.args }, job.spec.commands.map { it.args })
        assertFalse(job.spec.automatic, "asked for now")
        assertEquals(url, JobCommands.video(job.steps.map { it.args }))
        gate.complete(Unit)
    }

    /** Byoutube-2: while the song's automatic job runs (its command names no video), a video the owner gives is no
     * request it answers: it queues behind it as a job of its own, which a second paste of it is answered by. */
    @Test fun aVideoGivenWhileTheSongsAutomaticJobRunsQueuesBehindIt() = runTest {
        val queue = queue()
        val gate = CompletableDeferred<Unit>()
        val key = JobCommands.YOUTUBE_SHEET + "oasis/wonderwall"
        val unnamed = listOf(Command("Making the sheet",
                                     listOf("youtube", "--sheet", "--progress", "--song=Oasis - Wonderwall")))
        val auto = queue.submit(JobSpec("Sheet from YouTube: Oasis - Wonderwall", key, "song", emptyList(),
                                        commands = unnamed, automatic = true, run = { gate.await() })).first
        runCurrent()
        assertEquals(Job.RUNNING, queue.job(auto.id)!!.state)
        val url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        val pasted = JobCommands.youtubeSheetSteps("Oasis - Wonderwall", url)
        val (mine, new) = queue.submit(JobSpec("Sheet from YouTube: Oasis - Wonderwall", key, "song", emptyList(),
                                               commands = pasted))
        assertTrue(new, "a job of its own, behind the automatic one")
        assertTrue(mine.id != auto.id)
        assertEquals(Job.QUEUED, mine.state)
        assertEquals(pasted.map { it.args }, mine.steps.map { it.args })
        assertFalse(mine.spec.automatic)
        assertTrue(queue.job(auto.id)!!.spec.automatic, "the running job's spec never changes")
        // The same video pasted again (another tab): the owner's job is its answer, never the automatic one.
        val (again, newAgain) = queue.submit(JobSpec("Sheet from YouTube: Oasis - Wonderwall", key, "song",
                                                     emptyList(), commands = pasted))
        assertFalse(newAgain)
        assertEquals(mine.id, again.id)
    }

    @Test fun aFullQueueTakesNoNewJobButAJobThatJoinsNeedsNoRoom() = runTest {
        val queue = queue(limit = 2)
        val gate = CompletableDeferred<Unit>()
        queue.submit(spec("a") { gate.await() })
        val waiting = queue.submit(spec("b")).first
        runCurrent()
        assertFailsWith<QueueFull> { queue.submit(spec("c")) }
        val refused = assertFailsWith<Refused> { queue.submitOrRefuse(spec("c")) }
        assertEquals(503 to "The queue is full. Try again once it empties.", refused.status to refused.message)
        assertEquals(waiting.id, queue.submit(spec("b")).first.id)
        assertEquals(1, queue.submit(spec("a")).first.id)  // so does one that joins the job that runs
        gate.complete(Unit)
        runCurrent()
        assertTrue(queue.submit(spec("c")).second)
    }

    @Test fun theLastJobsOverAreRememberedTheOthersForgotten() = runTest {
        val queue = queue(keep = 3)
        repeat(5) { queue.submit(spec("song/$it")) }
        runCurrent()
        assertEquals(listOf(5, 4, 3), queue.snapshot().map { it.id })
        assertNull(queue.job(1))
        assertEquals(3, queue.job(3)!!.id)
        assertFailsWith<NoSuchElementException> { queue.await(1) }
        assertEquals(6, queue.submit(spec("song/again")).first.id)  // ids go on
    }

    @Test fun cancelTakesAQueuedJobOutAndNeverStopsOneThatRunsOrIsOver() = runTest {
        val queue = queue()
        val gate = CompletableDeferred<Unit>()
        val ran = mutableListOf<String>()
        val running = queue.submit(spec("a") { gate.await() }).first
        val queued = queue.submit(spec("b", stages = listOf("one" to "One", "two" to "Two")) { ran += "b" }).first
        runCurrent()
        val cancelled = queue.cancel(queued.id)!!
        assertEquals(Job.CANCELLED, cancelled.state)
        assertEquals(listOf(Job.SKIPPED, Job.SKIPPED), cancelled.stages.map { it.state })
        assertEquals(Instant.parse("2026-11-03T12:00:03Z"), cancelled.finishedAt)
        assertNull(queue.cancel(queued.id))  // cancelled already
        assertNull(queue.cancel(99))  // never queued
        assertEquals(Job.RUNNING, assertFailsWith<JobStarted> { queue.cancel(running.id) }.state)
        gate.complete(Unit)
        runCurrent()
        assertEquals(Job.DONE, assertFailsWith<JobStarted> { queue.cancel(running.id) }.state)
        assertEquals(emptyList(), ran)
        assertEquals(Job.CANCELLED, queue.await(queued.id).state)  // a page that follows it hears that it ended
        // A cancelled job of a key is no answer to the next of that key.
        assertTrue(queue.submit(spec("b")).second)
    }

    /** Stop: only a running job whose runner says it may stop now (JobContext.stoppable) is asked to; the runner
     * stops at its own point (stopAsked), and nothing else (one queued, one over, one not stoppable) is touched. */
    @Test fun stopAsksARunningJobThatMayStopAndNoOther() = runTest {
        val queue = queue()
        val mayStop = CompletableDeferred<Unit>()
        val stopped = CompletableDeferred<Unit>()
        val gate = CompletableDeferred<Unit>()
        val download = queue.submit(spec("download") { context ->
            context.stage("add", "running")
            gate.await()
            context.stoppable(true)
            mayStop.complete(Unit)
            while (!context.stopAsked) kotlinx.coroutines.delay(10)
            context.stoppable(false)
            stopped.complete(Unit)
            context.stage("add", "done", "Stopped")
        }).first
        val queued = queue.submit(spec("later")).first
        runCurrent()
        assertFalse(queue.stop(download.id), "it runs, but hasn't said it may stop")
        assertFalse(queue.job(download.id)!!.stoppable)
        assertFalse(queue.stop(queued.id), "one that waits is cancelled, never stopped")
        gate.complete(Unit)
        mayStop.await()
        assertTrue(queue.job(download.id)!!.stoppable)
        assertTrue(queue.stop(download.id))
        stopped.await()
        val over = queue.await(download.id)
        assertEquals(Job.DONE, over.state)
        assertEquals("Stopped", over.stages.single().detail)
        assertFalse(over.stoppable)
        assertFalse(queue.stop(download.id), "over")
        assertFalse(queue.stop(99), "never queued")
        assertEquals(Job.DONE, queue.await(queued.id).state, "the queue goes on")
    }

    @Test fun aRunThatThrowsFailsItsJobWhatItThrewItsLastLineAndTheQueueGoesOn() = runTest {
        val queue = queue()
        val failing = queue.submit(spec("a", kind = "sync", stages = listOf("compare" to "Compare", "take" to "Take")) {
            it.stage("compare", "running")
            it.say("asking the computer")
            throw IllegalStateException("The computer can't be reached. Is caracole serve running?")
        }).first
        val next = queue.submit(spec("b")).first
        runCurrent()
        val over = queue.job(failing.id)!!
        assertEquals(Job.FAILED, over.state)
        assertEquals(listOf(Job.FAILED, Job.SKIPPED), over.stages.map { it.state })
        assertEquals(listOf("asking the computer", "error: The computer can't be reached. Is caracole serve running?"),
                     over.output)
        assertEquals(Job.DONE, queue.job(next.id)!!.state)
    }

    @Test fun aFailureIsSaidByTheStageThatRanNeverWhatItSaidWhileItRanAndInItsFirstLine() = runTest {
        val queue = queue()
        val failing = queue.submit(spec("a", kind = "sync", stages = listOf("compare" to "Compare", "take" to "Take")) {
            it.stage("compare", "done", "4 differences")
            it.stage("take", "running", "song/radiohead/creep")
            throw IllegalStateException("\nSQLITE_BUSY: the database is locked\n  at Take.applyUnits(Take.kt:88)")
        }).first
        val between = queue.submit(spec("b", kind = "sync", stages = listOf("compare" to "Compare", "take" to "Take")) {
            it.stage("compare", "done")
            throw IllegalStateException("The computer stopped answering.")
        }).first
        runCurrent()
        val over = queue.job(failing.id)!!
        assertEquals(listOf("done" to "4 differences", "failed" to "SQLITE_BUSY: the database is locked"),
                     over.stages.map { it.state to it.detail })
        assertEquals("song/radiohead/creep", over.stages[1].runningDetail)
        assertEquals("error: SQLITE_BUSY: the database is locked", over.output.last())
        assertEquals("SQLITE_BUSY: the database is locked.", JobViews.line(over).text)
        val next = queue.job(between.id)!!  // between two stages: the next one says why
        assertEquals(listOf("done" to "", "failed" to "The computer stopped answering."),
                     next.stages.map { it.state to it.detail })
        assertEquals("The computer stopped answering.", JobViews.line(next).text)
    }

    private fun deep(n: Int): Int = deep(n + 1) + 1  // a StackOverflowError, as a bug's

    @Test fun aRunsOwnTimeoutAndAnErrorItThrowsFailItsJobAloneAndTheWorkerGoesOn() = runTest {
        val queue = queue()
        val told = mutableListOf<Boolean>()
        queue.onBusy = { told += it }
        val timedOut = queue.submit(spec("a", kind = "sync", stages = listOf("give" to "Give")) {
            it.stage("give", "running")
            kotlinx.coroutines.withTimeout(10_000) { CompletableDeferred<Unit>().await() }  // the push never taken
        }).first
        val todo = queue.submit(spec("b") { TODO("not built yet") }).first  // as a skeleton's neutral stub throws
        val overflow = queue.submit(spec("c") { deep(0) }).first
        val next = queue.submit(spec("d")).first
        runCurrent()
        testScheduler.advanceTimeBy(10_001)
        runCurrent()
        assertEquals(Job.FAILED, queue.job(timedOut.id)!!.state)
        assertTrue(queue.job(timedOut.id)!!.output.last().startsWith("error: Timed out "))  // the test clock's words
        assertEquals("error: An operation is not implemented: not built yet", queue.job(todo.id)!!.output.last())
        assertEquals("error: StackOverflowError", queue.job(overflow.id)!!.output.last())
        assertEquals(Job.FAILED, queue.await(overflow.id).state)  // await never hangs on one
        assertEquals(Job.DONE, queue.job(next.id)!!.state)  // the worker went on
        assertEquals(0, queue.activeCount())
        assertEquals(listOf(true, false), told)  // and the queue went idle
        assertTrue(queue.submit(spec("e")).second)
        runCurrent()
        assertEquals(Job.DONE, queue.snapshot().first().state)
    }

    @Test fun aJobTheScopesEndStopsIsInterruptedAndToldSo() = runTest {
        val scope = CoroutineScope(StandardTestDispatcher(testScheduler) + SupervisorJob())
        val queue = JobQueue(scope, clock = clock)
        var told: Boolean? = null
        val job = queue.submit(spec("a", stages = listOf("take" to "Take", "agree" to "Agree")) { context ->
            context.stage("take", "running")
            try {
                CompletableDeferred<Unit>().await()
            } finally {
                told = context.isCancelled
            }
        }).first
        runCurrent()
        assertEquals(Job.RUNNING, queue.job(job.id)!!.state)
        scope.cancel()
        runCurrent()
        val over = queue.job(job.id)!!
        assertEquals(Job.INTERRUPTED, over.state)
        assertEquals(listOf(Job.INTERRUPTED, Job.SKIPPED), over.stages.map { it.state })
        assertEquals(true, told)
    }

    @Test fun busyIsToldAsTheQueueGetsAJobAndIdleOnceNoneWaitsOrRuns() = runTest {
        val queue = queue()
        val told = mutableListOf<Boolean>()
        queue.onBusy = { told += it }
        val gate = CompletableDeferred<Unit>()
        queue.submit(spec("a") { gate.await() })
        queue.submit(spec("b"))
        assertEquals(listOf(true), told)
        gate.complete(Unit)
        runCurrent()
        assertEquals(listOf(true, false), told)
        val held = CompletableDeferred<Unit>()
        queue.submit(spec("c") { held.await() })
        val last = queue.submit(spec("d")).first
        runCurrent()
        queue.cancel(last.id)
        assertEquals(listOf(true, false, true), told)  // c still runs
        held.complete(Unit)
        runCurrent()
        assertEquals(listOf(true, false, true, false), told)
        val only = queue.submit(spec("e")).first
        queue.cancel(only.id)  // never ran: idle at once
        assertEquals(listOf(true, false, true, false, true, false), told)
    }

    @Test fun aJobIsWhatItsSpecSays() = runTest {
        val queue = queue()
        val spec = JobSpec(title = "Remove Radiohead - Creep", key = "remove:radiohead/creep", kind = "remove",
                           stages = emptyList(), display = "Radiohead - Creep", songId = 4) {}
        val job = queue.submit(spec).first
        assertSame(spec, job.spec)
        assertEquals(4L, job.songId)
        assertEquals("Radiohead - Creep", job.display)
        assertEquals(Json.parseToJsonElement("""{"id":4,"display":"Radiohead - Creep"}"""), job.asJson()["song"])
        assertEquals("Add x", queue.submit(spec("x").copy(display = "")).first.display)
    }

    @Test fun onRealThreadsTheJobsSubmittedFromManyRunOneAtATimeEachOnce() = runBlocking {
        val scope = CoroutineScope(Dispatchers.Default + SupervisorJob())
        val queue = JobQueue(scope, limit = 200)
        val running = AtomicInteger()
        val most = AtomicInteger()
        val ran = AtomicInteger()
        val ids = java.util.Collections.synchronizedList(mutableListOf<Int>())
        val threads = (0 until 8).map { t ->
            thread {
                repeat(10) { i ->
                    ids += queue.submit(spec("song/$t/$i") {
                        most.accumulateAndGet(running.incrementAndGet(), ::maxOf)
                        delay(1)
                        running.decrementAndGet()
                        ran.incrementAndGet()
                    }).first.id
                }
            }
        }
        threads.forEach { it.join() }
        for (id in ids) queue.await(id)
        assertEquals(80, ran.get())
        assertEquals(1, most.get())
        assertEquals((1..80).toList(), ids.sorted())
        assertEquals(0, queue.activeCount())
        scope.cancel()
    }

    // --- jobs of commands -------------------------------------------------------------------------------------

    private fun lookup(artist: String, title: String, songbooks: Boolean = true) = JobSpec(
        title = "Get $artist - $title", key = "${artist.lowercase()}/${title.lowercase()}", kind = "song",
        stages = emptyList(), commands = JobCommands.lookupSteps(artist, title, songbooks = songbooks), fetching = true)

    private fun search(query: String) = JobSpec(
        title = "LaCuerda's search for $query", key = JobCommands.LACUERDA_SEARCH + query, kind = "lacuerda-search",
        stages = emptyList(), commands = JobCommands.lacuerdaSearchSteps(query))

    /** One as 1.8.0 and before queued it by itself, as the phone's own jobs may still keep one. */
    private fun older(search: JobSpec) = search.copy(commands = search.commands.map { it.copy(args = it.args + "--auto") })

    private fun TestScope.queue(commands: Map<String, CommandRunner>, history: JobHistory? = null) =
        JobQueue(backgroundScope, clock = clock, commands = Commands(commands), history = history)

    @Test fun aJobsCommandsRunOneAfterAnotherEachByItsRunnerTheirStatesAsCaracoleServes() = runTest {
        val ran = mutableListOf<List<String>>()
        val queue = queue(mapOf(
            "get" to CommandRunner { args, context ->
                ran += args
                context.stage("song", "running")
                context.say("get: Radiohead - Creep is in the library")
                context.stage("song", "done", "in the library")
                context.readable(mapOf("sheet" to "Radiohead/Creep/sheet.txt"), 2.5)
            },
            "versions" to CommandRunner { args, _ -> ran += args; throw CommandExit(2, "No such version.") },
        ))
        val job = queue.submit(lookup("Radiohead", "Creep")).first
        assertEquals(JobCommands.GET_STAGES.map { it.first }, job.stages.map { it.name })  // its commands' stages
        val over = queue.await(job.id)
        assertEquals(Job.DONE, over.state)
        assertEquals(listOf(Job.DONE to 0), over.steps.map { it.state to it.code })
        assertEquals(listOf("get: Radiohead - Creep is in the library"), over.steps[0].output)
        assertEquals(listOf("done", "skipped"), over.stages.take(2).map { it.state })
        assertEquals(mapOf("sheet" to "Radiohead/Creep/sheet.txt") to 2.5, over.files to over.secondsToSheet)
        // A command that fails: its error line said, its exit status kept, the rest skipped.
        val two = JobSpec("Keep it, then look it up", "a/t", "versions", emptyList(), fetching = true,
                          commands = JobCommands.versionSteps("A", "T", keep = "3") + JobCommands.lookupSteps("A", "T"))
        val failed = queue.await(queue.submit(two).first.id)
        assertEquals(Job.FAILED, failed.state)
        assertEquals(listOf(Job.FAILED to 2, Job.SKIPPED to null), failed.steps.map { it.state to it.code })
        assertEquals(listOf("error: No such version."), failed.steps[0].output)
        assertEquals(listOf("error: No such version."), failed.output)
        // A command the phone has no runner for fails its step, as one that couldn't start.
        val none = queue.await(queue.submit(JobSpec("Match", "m", "song", emptyList(),
                                                    commands = listOf(Command("Matching", listOf("match"))))).first.id)
        assertEquals(listOf(Job.FAILED to null), none.steps.map { it.state to it.code })
        assertEquals(listOf("error: caracole match isn't on the phone"), none.output)
        assertEquals(2, ran.size)
    }

    /** web/jobs.py's `Job.asks`: what each command and each run of the phone's own asked the sites, heard on its
     * thread ([io.github.danielhp95.caracole.core.http.Asks]) across its suspensions, kept in order for its debugging
     * file; none said for a job that never ran, and nobody's after it. */
    @Test fun whatAJobAskedTheSitesIsKeptInOrderAndNoOtherJobsIs() = runTest {
        fun heard(url: String) = io.github.danielhp95.caracole.core.http.Asks.heard(
            io.github.danielhp95.caracole.core.http.Ask("lrclib", "GET", url, 200, null, cached = false, ms = 5))
        val queue = queue(mapOf("get" to CommandRunner { _, _ ->
            heard("https://lrclib.net/api/get?a=1")
            delay(10)  // a suspension: the job's hearer goes with it, whatever thread it resumes on
            heard("https://lrclib.net/api/get?a=2")
        }))
        val own = queue.submit(spec("muse/hysteria") { heard("https://lrclib.net/api/get?own") }).first
        val job = queue.submit(lookup("Radiohead", "Creep")).first
        assertNull(job.asks)
        assertEquals(listOf("https://lrclib.net/api/get?a=1", "https://lrclib.net/api/get?a=2"),
                     queue.await(job.id).asks!!.map { it.url })
        assertEquals(listOf("https://lrclib.net/api/get?own"), queue.await(own.id).asks!!.map { it.url })
        heard("https://lrclib.net/api/get?nobody")  // no job's
        assertEquals(2, queue.job(job.id)!!.asks!!.size)
    }

    @Test fun aLookupTakesThePlaceOfThePhonesOwnAddThatWaitsAndAKeepItComesAfterIt() = runTest {
        val log = mutableListOf<String>()
        val queue = queue(mapOf("get" to CommandRunner { _, _ -> log += "get" },
                                "versions" to CommandRunner { _, _ -> log += "versions" }))
        val gate = CompletableDeferred<Unit>()
        queue.submit(spec("hold") { gate.await() })
        val add = queue.submit(spec("radiohead/creep") { log += "add Creep" }).first
        val (joined, new) = queue.submit(lookup("Radiohead", "Creep"))
        assertFalse(new)
        assertEquals(add.id, joined.id)
        assertEquals(null, joined.spec.run)  // `caracole get` adds the song itself
        assertEquals("song" to "Get Radiohead - Creep", joined.spec.kind to joined.title)
        assertTrue(joined.fetching)
        assertEquals(listOf("get"), joined.steps.map { it.args[0] })
        assertEquals(JobCommands.GET_STAGES.map { it.first }, joined.stages.map { it.name })
        val other = queue.submit(spec("muse/hysteria") { log += "add Hysteria" }).first
        val keep = JobSpec("Keep it", "muse/hysteria", "versions", emptyList(), fetching = true,
                           commands = JobCommands.versionSteps("Muse", "Hysteria", keep = "9"))
        assertEquals(other.id to false, queue.submit(keep).let { it.first.id to it.second })
        assertEquals(listOf("add", "song", "version", "pdf", "pages"), queue.job(other.id)!!.stages.map { it.name })
        gate.complete(Unit)
        runCurrent()
        assertEquals(listOf("get", "add Hysteria", "versions"), log)  // the add's run, then the command joined
        assertEquals(Job.DONE, queue.job(other.id)!!.state)
    }

    @Test fun tryAgainQueuesAJobOverWithItsCommandsAsTheyWereByHandAndWithItsSongbooks() = runTest {
        var fails = true
        val ran = mutableListOf<List<String>>()
        val queue = queue(mapOf(
            "get" to CommandRunner { args, _ -> ran += args; if (fails) throw CommandExit(1, "UG answered 500.") },
            "lacuerda" to CommandRunner { args, _ -> ran += args },
        ))
        val first = queue.submit(lookup("Radiohead", "Creep", songbooks = false).copy(note = "from Campfire", songId = 7))
            .first
        val searched = queue.submit(older(search("tu calorro"))).first
        assertFailsWith<JobNotOver> { queue.again(first.id) }  // still waiting
        assertFailsWith<NoSuchElementException> { queue.again(99) }
        runCurrent()
        assertEquals(Job.FAILED, queue.job(first.id)!!.state)
        fails = false
        val again = queue.again(first.id)
        assertTrue(again.id > searched.id)
        assertEquals(listOf("get", "--progress", "--", "Radiohead", "Creep"), again.steps.single().args)
        assertEquals(listOf("Get Radiohead - Creep", "from Campfire"), listOf(again.title, again.note))
        assertEquals(7L, again.songId)
        assertEquals(again.id, queue.again(first.id).id)  // the song's lookup that waits is its answer
        assertEquals(listOf("lacuerda", "--search=tu calorro", "--progress"), queue.again(searched.id).steps.single().args)
        runCurrent()
        assertEquals(listOf(listOf("get", "--progress", "--no-songbooks", "--", "Radiohead", "Creep"),
                            listOf("lacuerda", "--search=tu calorro", "--progress", "--auto"),
                            listOf("get", "--progress", "--", "Radiohead", "Creep"),
                            listOf("lacuerda", "--search=tu calorro", "--progress")), ran)
        // A job of the phone's own runs its run again.
        var runs = 0
        val own = queue.submit(spec("blur/song 2") { runs++ }).first
        runCurrent()
        queue.await(queue.again(own.id).id)
        assertEquals(2, runs)
    }

    @Test fun onEndIsToldOnceAJobIsOverCancelledOnesTooEachOfThoseQueuedTogether() = runTest {
        val queue = queue(mapOf("get" to CommandRunner { _, _ -> }))
        val told = mutableListOf<Pair<Int, String>>()
        queue.onEnd = { told += it.id to it.state }
        val gate = CompletableDeferred<Unit>()
        val held = queue.submit(spec("hold") { gate.await() }).first
        val together = queue.submitAll(listOf(lookup("A", "1"), lookup("B", "1"), lookup("C", "1")))
        assertEquals(listOf(true, true, true), together.map { it.second })
        assertEquals(together.map { it.first.id }, queue.job(together[1].first.id)!!.together)
        val failing = queue.submit(spec("failing") { throw IllegalStateException("no") }).first
        runCurrent()
        queue.cancel(together[1].first.id)
        assertEquals(together.map { it.first.id to Job.CANCELLED }, told)
        gate.complete(Unit)
        runCurrent()
        assertEquals(together.map { it.first.id to Job.CANCELLED } + listOf(held.id to Job.DONE, failing.id to Job.FAILED),
                     told)
    }

    @Test fun submitAllQueuesAllOrNoneAndAJobItJoinedIsAsItWas() = runTest {
        val queue = JobQueue(backgroundScope, limit = 3, clock = clock)
        val gate = CompletableDeferred<Unit>()
        queue.submit(spec("hold") { gate.await() })
        val add = queue.submit(spec("a/1") {}).first
        assertFailsWith<QueueFull> { queue.submitAll(listOf(lookup("A", "1"), lookup("B", "1"), lookup("C", "1"))) }
        assertEquals(listOf(1, 2), queue.snapshot().map { it.id }.reversed())
        val restored = queue.job(add.id)!!
        assertEquals("add" to 0, restored.spec.kind to restored.steps.size)  // as it was
        assertTrue(restored.spec.run != null)
        assertEquals(3, queue.submit(lookup("B", "1")).first.id)  // ids as they were
    }

    // --- a long job yields --------------------------------------------------------------------------------------

    @Test fun aLongJobLetsTheLookupsQueuedMeanwhileGoFirstThenGoesOn() = runTest {
        val log = mutableListOf<String>()
        lateinit var queue: JobQueue
        var render = 0
        val waiting = mutableListOf<Int>()
        queue = queue(mapOf(
            "get" to CommandRunner { args, context ->
                waiting += queue.job(render)!!.waitingFor
                log += "get ${args.last()}"
                if (args.last() == "1") queue.submit(lookup("D", "4"))  // queued meanwhile: it runs too
                context.yieldToQueued()  // a lookup's own: nothing
            },
            "lacuerda" to CommandRunner { _, _ -> log += "search" },
        ))
        val songs = CompletableDeferred<Unit>()
        render = queue.submit(JobSpec("Remake the pages", "render:b1", "render", listOf("render" to "Making the pages")) {
            context ->
            context.stage("render", "running", "1 of 2")
            log += "song 1"
            songs.await()
            twoSongs(between = { context.yieldToQueued() }) { log += "song 2" }  // a plain callback, as PhoneRender's
            context.stage("render", "done")
        }).first.id
        runCurrent()
        val add = queue.submit(spec("muse/hysteria") { log += "add" }).first  // no lookup: it waits its turn
        queue.submit(lookup("A", "1"))
        queue.submit(search("q"))
        assertEquals(0, queue.job(render)!!.waitingFor)
        songs.complete(Unit)
        runCurrent()
        assertEquals(listOf("song 1", "get 1", "search", "get 4", "song 2", "add"), log)
        assertEquals(listOf(2, 1), waiting)  // the render waited for 2 requests, then 1
        assertEquals(Job.DONE, queue.job(render)!!.state)
        assertEquals(0, queue.job(render)!!.waitingFor)
        assertEquals(Job.DONE, queue.job(add.id)!!.state)
        assertEquals(listOf(true), queue.snapshot().map { it.state == Job.DONE }.distinct())
    }

    /** jobs.py `_take`'s rule, a song never has two jobs running: a yield passes over a lookup of the running job's own
     * song (a sheet from an audio file's, `audio:<key>`), which stays queued until that job ends, then runs; a lookup
     * of another song queued behind it goes first as ever. */
    @Test fun aYieldNeverRunsALookupOfTheRunningJobsOwnSong() = runTest {
        val log = mutableListOf<String>()
        val queue = queue(mapOf("get" to CommandRunner { args, _ -> log += "get ${args.last()}" }))
        val hearing = CompletableDeferred<Unit>()
        val sheet = queue.submit(JobSpec("Sheet from an audio file: A - 1", JobCommands.AUDIO_SHEET + "a/1", "song",
                                         listOf("chords" to "Chords from the audio")) { context ->
            hearing.await()
            context.yieldToQueued()  // B's lookup goes first, A's own waits
            log += "chords"
            assertEquals(Job.QUEUED, queue.snapshot().single { it.spec.key == "a/1" }.state)
            assertEquals(0, queue.job(1)!!.waitingFor)
        }).first
        runCurrent()
        val own = queue.submit(lookup("A", "1")).first
        val other = queue.submit(lookup("B", "2")).first
        hearing.complete(Unit)
        runCurrent()
        assertEquals(listOf("get 2", "chords", "get 1"), log)
        assertEquals(listOf(Job.DONE, Job.DONE, Job.DONE), listOf(sheet, own, other).map { queue.job(it.id)!!.state })
    }

    // --- a job that begins beside the worker (JobSpec.beside: the site catalogues' download) ---

    /** A redraw asked for while the catalogues download runs at once; the import (`alone`) waits for the worker's
     * turn, which comes before the jobs still queued, and those wait until it is over. */
    @Test fun aJobBesideRunsWithTheWorkersAndWhatItDoesAloneHasTheQueueToItself() = runTest {
        val busy = mutableListOf<Boolean>()
        val queue = queue().also { it.onBusy = busy::add }
        val (downloaded, imported, drawn) = List(3) { CompletableDeferred<Unit>() }
        val log = mutableListOf<String>()
        val download = queue.submit(spec("catalogues:", beside = true) { context ->
            log += "downloading"
            downloaded.await()
            context.alone(waits = { log += "waits" }) {
                log += "importing"
                imported.await()
            }
            log += "imported"
        }).first
        val redraw = queue.submit(spec("redraw:") { log += "drawing"; drawn.await(); log += "drawn" }).first
        val add = queue.submit(spec("a") { log += "add" }).first
        val said = { listOf(download, redraw, add).map { queue.job(it.id)!!.state } }
        runCurrent()
        assertEquals(setOf("downloading", "drawing"), log.toSet(), "both at once")
        assertEquals(listOf(Job.RUNNING, Job.RUNNING, Job.QUEUED), said())
        assertTrue(queue.job(download.id)!!.beside)
        assertEquals(1, queue.ahead(queue.job(add.id)!!), "the redraw alone: the download is in nobody's way")
        downloaded.complete(Unit)
        runCurrent()
        assertEquals("waits", log.last(), "the redraw has the turn still")
        assertEquals(true to 1, queue.job(download.id)!!.let { it.beside to it.waitingFor })
        drawn.complete(Unit)
        runCurrent()
        assertEquals(listOf("waits", "drawn", "importing"), log.takeLast(3))
        assertEquals(listOf(Job.RUNNING, Job.DONE, Job.QUEUED), said(), "nothing else runs meanwhile")
        assertEquals(false to 0, queue.job(download.id)!!.let { it.beside to it.waitingFor })
        assertEquals(1, queue.ahead(queue.job(add.id)!!), "the import is in its way")
        imported.complete(Unit)
        runCurrent()
        assertEquals(setOf("imported", "add"), log.takeLast(2).toSet())
        assertEquals(listOf(Job.DONE, Job.DONE, Job.DONE), said())
        assertFalse(queue.job(download.id)!!.beside)
        assertEquals(listOf(true, false), busy, "busy until both are over")
    }

    @Test fun aloneWithNothingElseRunningWaitsForNobodyAndAJobOfTheWorkersHasItsTurnAlready() = runTest {
        val queue = queue()
        val log = mutableListOf<String>()
        for ((key, beside) in listOf("catalogues:" to true, "render:" to false)) {
            val job = queue.submit(spec(key, beside = beside) { context ->
                assertEquals("answer", context.alone(waits = { log += "waits" }) { log += key; "answer" })
            }).first
            assertEquals(Job.DONE, queue.await(job.id).state)
        }
        assertEquals(listOf("catalogues:", "render:"), log)
    }

    /** While it runs beside, the worker runs the lookups queued itself; once it has the turn, it lets them go first as
     * any long job does. */
    @Test fun aJobBesideLetsTheLookupsGoFirstOnlyOnceItHasTheTurn() = runTest {
        val log = mutableListOf<String>()
        val queue = queue(mapOf("get" to CommandRunner { args, _ -> log += "get ${args.last()}" }))
        val (downloaded, drawn) = List(2) { CompletableDeferred<Unit>() }
        queue.submit(spec("catalogues:", beside = true) { context ->
            context.yieldToQueued()  // beside: nothing to let go
            log += "downloading"
            downloaded.await()
            context.alone {
                context.yieldToQueued()
                log += "importing"
            }
        })
        runCurrent()
        queue.submit(lookup("A", "1"))
        runCurrent()
        assertEquals(listOf("downloading", "get 1"), log, "a lookup asked for as it downloads runs at once")
        queue.submit(spec("redraw:") { log += "drawing"; drawn.await() })
        runCurrent()
        queue.submit(lookup("B", "2"))
        downloaded.complete(Unit)
        drawn.complete(Unit)
        runCurrent()
        assertEquals(listOf("drawing", "get 2", "importing"), log.drop(2))
    }

    @Test fun aStopEndsItsWaitForTheTurnAndTheWorkersJobsGoOn() = runTest {
        val queue = queue()
        val drawn = CompletableDeferred<Unit>()
        var got: String? = "none yet"
        val download = queue.submit(spec("catalogues:", beside = true) { context ->
            context.stoppable(true)
            delay(1)  // the redraw has the turn by then
            got = context.alone { "imported" }
        }).first
        val redraw = queue.submit(spec("redraw:") { drawn.await() }).first
        val add = queue.submit(spec("a")).first
        testScheduler.advanceTimeBy(5_000)
        assertEquals("none yet", got, "it waits as long as the redraw takes")
        assertTrue(queue.stop(download.id))
        testScheduler.advanceTimeBy(500)
        assertNull(got, "no turn: the Stop came first")
        assertEquals(Job.DONE, queue.job(download.id)!!.state)
        assertEquals(Job.RUNNING, queue.job(redraw.id)!!.state)
        drawn.complete(Unit)
        assertEquals(Job.DONE, queue.await(add.id).state, "the turn was left to the worker")
    }

    /** One beside at a time too (the catalogues' job and the go-ahead's share a folder), in the order queued. */
    @Test fun theJobsBesideGoOneAtATime() = runTest {
        val queue = queue()
        val gate = CompletableDeferred<Unit>()
        val first = queue.submit(spec("catalogues:", beside = true) { gate.await() }).first
        val second = queue.submit(spec("catalogues:go", beside = true)).first
        val add = queue.submit(spec("a")).first
        runCurrent()
        assertEquals(listOf(Job.RUNNING, Job.QUEUED, Job.DONE), listOf(first, second, add).map { queue.job(it.id)!!.state })
        assertEquals(1, queue.ahead(queue.job(second.id)!!))
        gate.complete(Unit)
        runCurrent()
        assertEquals(Job.DONE, queue.job(second.id)!!.state)
    }

    /** A sync takes the computer's indexes the phone lacks, so it stays behind the catalogues asked for before it, as
     * they bring them; what was queued after it goes meanwhile, and a sync queued first waits for no catalogues. */
    @Test fun aSyncStaysBehindTheCataloguesAskedForBeforeIt() = runTest {
        val queue = queue()
        val (early, downloaded) = List(2) { CompletableDeferred<Unit>() }
        val log = mutableListOf<String>()
        queue.submit(spec("sync:a", kind = "sync") { log += "sync a"; early.await() })
        queue.submit(spec("catalogues:", beside = true) { log += "downloading"; downloaded.await(); log += "imported" })
        val sync = queue.submit(spec("sync:b", kind = "sync") { log += "sync b" }).first
        queue.submit(spec("a") { log += "add" })
        runCurrent()
        assertEquals(setOf("sync a", "downloading"), log.toSet())
        early.complete(Unit)
        runCurrent()
        assertEquals("add", log.last())
        assertEquals(Job.QUEUED, queue.job(sync.id)!!.state)
        assertEquals(1, queue.ahead(queue.job(sync.id)!!))
        downloaded.complete(Unit)
        runCurrent()
        assertEquals(listOf("imported", "sync b"), log.takeLast(2))
    }

    @Test fun theQueuesEndInterruptsAJobBesideAsItRunsAndAsItWaitsForItsTurn() = runBlocking {
        for (waiting in listOf(false, true)) {
            val scope = CoroutineScope(Dispatchers.Default + SupervisorJob())
            val queue = JobQueue(scope, clock = clock)
            val (there, drawing) = List(2) { CompletableDeferred<Unit>() }
            val redraw = queue.submit(spec("redraw:") { drawing.complete(Unit); awaitCancellation() }).first
            val download = queue.submit(spec("catalogues:", beside = true) { context ->
                drawing.await()
                if (waiting) context.alone(waits = { there.complete(Unit) }) {}
                there.complete(Unit)
                awaitCancellation()
            }).first
            withTimeout(10_000) { there.await() }
            scope.cancel()
            val over = listOf(redraw, download).map { withTimeout(10_000) { queue.await(it.id) }.state }
            assertEquals(listOf(Job.INTERRUPTED, Job.INTERRUPTED), over)
        }
    }

    /** A song's pages made, [between] two of them called first, as PhoneRender.renderStale calls its callback. */
    private fun twoSongs(between: () -> Unit, song: () -> Unit) {
        between()
        song()
    }

    // On real threads: the yield blocks its caller's thread while the lookups run.
    @Test fun aYieldWithNoLookupQueuedReturnsAtOnceAndAStoppedYieldInterruptsBoth() = runBlocking {
        val scope = CoroutineScope(Dispatchers.Default + SupervisorJob())
        val looking = CompletableDeferred<Unit>()
        val queue = JobQueue(scope, clock = clock, commands = Commands(mapOf("get" to CommandRunner { _, _ ->
            looking.complete(Unit)
            awaitCancellation()
        })))
        val yielded = AtomicInteger()
        val first = CompletableDeferred<Unit>()
        val songs = CompletableDeferred<Unit>()
        val render = queue.submit(JobSpec("Remake the pages", "render:b1", "render", listOf("render" to "Pages")) {
            it.yieldToQueued()  // none queued
            yielded.incrementAndGet()
            first.complete(Unit)
            songs.await()
            it.yieldToQueued()
            yielded.incrementAndGet()
        }).first
        withTimeout(10_000) { first.await() }
        assertEquals(1, yielded.get())
        val lookup = queue.submit(lookup("A", "1")).first
        songs.complete(Unit)
        withTimeout(10_000) { looking.await() }
        assertEquals(Job.RUNNING to Job.RUNNING, queue.job(render.id)!!.state to queue.job(lookup.id)!!.state)
        assertEquals(1, queue.job(render.id)!!.waitingFor)
        scope.cancel()
        withTimeout(10_000) {
            queue.await(lookup.id)
            queue.await(render.id)
        }
        assertEquals(Job.INTERRUPTED to Job.INTERRUPTED, queue.job(render.id)!!.state to queue.job(lookup.id)!!.state)
        assertEquals(listOf(Job.INTERRUPTED), queue.job(lookup.id)!!.steps.map { it.state })
        assertEquals(0, queue.job(render.id)!!.waitingFor)
        assertEquals(1, yielded.get())
    }

    @Test fun aLookupThatFailsWhileALongJobYieldsFailsAloneAndTheLongJobGoesOn() = runTest {
        val queue = queue(mapOf("get" to CommandRunner { _, _ -> throw IllegalStateException("UG answered 500.") }))
        val songs = CompletableDeferred<Unit>()
        var after = false
        val render = queue.submit(JobSpec("Remake the pages", "render:b1", "render", listOf("render" to "Pages")) {
            songs.await()
            it.yieldToQueued()
            after = true
        }).first
        runCurrent()
        val lookup = queue.submit(lookup("A", "1")).first
        songs.complete(Unit)
        runCurrent()
        assertEquals(Job.FAILED to listOf("error: UG answered 500."), queue.job(lookup.id)!!.let { it.state to it.output })
        assertEquals(Job.DONE, queue.job(render.id)!!.state)
        assertTrue(after)
        // The worker goes on.
        assertEquals(Job.FAILED, queue.await(queue.submit(lookup("B", "2")).first.id).state)
    }

    // --- what caracole serve's queue does that milestone 3's didn't -------------------------------------------

    @Test fun aProgressEventOfACommandThatWritesNoneIsALineOfItsOutput() = runTest {
        val queue = queue(mapOf("lacuerda" to CommandRunner { _, context ->
            context.stage("artist", "running", "reading")
            context.song(7, "Café Tacvba - Eres")
            context.readable(mapOf("sheet" to "a/b/sheet.txt"), 1.23456)
            context.say("Read 12 songs.")
        }))
        val artist = JobSpec("Read LaCuerda's page for Café Tacvba", JobCommands.LACUERDA_ARTIST + "cafe_tacvba",
                             "lacuerda-artist", emptyList(),
                             commands = JobCommands.lacuerdaArtistSteps("cafe_tacvba", "Café Tacvba"))
        val over = queue.await(queue.submit(artist).first.id)
        assertEquals(Job.DONE, over.state)
        assertEquals(emptyList(), over.stages)  // `lacuerda --artist` writes no progress lines: no stage of its own
        assertEquals(null to emptyMap<String, String>(), over.songId to over.files)
        assertEquals(listOf("caracole-progress: {\"stage\":\"artist\",\"state\":\"running\",\"detail\":\"reading\"}",
                            "caracole-progress: {\"song\":{\"id\":7,\"display\":\"Café Tacvba - Eres\"}}",
                            "caracole-progress: {\"files\":{\"sheet\":\"a/b/sheet.txt\"},\"seconds\":1.235}",
                            "Read 12 songs."), over.steps.single().output)
        // The same events of a command that writes them are the job's.
        val search = queue.submit(JobSpec("Search", JobCommands.LACUERDA_SEARCH + "eres", "lacuerda-search", emptyList(),
                                          commands = JobCommands.lacuerdaSearchSteps("eres"))).first
        val searched = queue.await(search.id)
        assertEquals(Job.DONE to "reading", searched.stages.first { it.name == "artist" }.let { it.state to it.detail })
        assertEquals(7L to mapOf("sheet" to "a/b/sheet.txt"), searched.songId to searched.files)
        assertEquals(listOf("Read 12 songs."), searched.steps.single().output)
    }

    @Test fun aStopAsACommandEndsSkipsTheRestAndInterruptsTheJobWhatItThrewNoFailure() = runTest {
        val scope = CoroutineScope(StandardTestDispatcher(testScheduler) + SupervisorJob())
        val ran = mutableListOf<String>()
        val queue = JobQueue(scope, clock = clock, commands = Commands(mapOf(
            "lacuerda" to CommandRunner { args, _ -> ran += args[1]; scope.cancel() },  // blocking: it ends all the same
            "harptabs" to CommandRunner { args, _ -> ran += args[1] },
        )))
        val two = JobSpec("Read two pages", JobCommands.LACUERDA_ARTIST + "x", "lacuerda-artist", emptyList(),
                          commands = JobCommands.lacuerdaArtistSteps("x", "X") + JobCommands.harptabsArtistSteps("/y", "Y"))
        val job = queue.submit(two).first
        runCurrent()
        val over = queue.job(job.id)!!
        assertEquals(listOf("--artist=x"), ran)
        assertEquals(Job.INTERRUPTED, over.state)
        assertEquals(listOf(Job.DONE to 0, Job.SKIPPED to null), over.steps.map { it.state to it.code })
        // One the stop made throw is interrupted too, never failed.
        val other = CoroutineScope(StandardTestDispatcher(testScheduler) + SupervisorJob())
        val queue2 = JobQueue(other, clock = clock, commands = Commands(mapOf("lacuerda" to CommandRunner { _, _ ->
            other.cancel()
            throw IllegalStateException("killed")
        })))
        val killed = queue2.submit(two).first
        runCurrent()
        val ended = queue2.job(killed.id)!!
        assertEquals(Job.INTERRUPTED, ended.state)
        assertEquals(listOf(Job.INTERRUPTED, Job.SKIPPED), ended.steps.map { it.state })
        assertEquals(emptyList(), ended.output)
    }
}

