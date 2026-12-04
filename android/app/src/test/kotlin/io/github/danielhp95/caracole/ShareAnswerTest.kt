package io.github.danielhp95.caracole

import io.github.danielhp95.caracole.server.jobs.CommandExit
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.JobContext
import io.github.danielhp95.caracole.server.jobs.JobQueue
import io.github.danielhp95.caracole.server.jobs.JobSpec
import io.github.danielhp95.caracole.server.jobs.PhoneKinds
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.After
import org.junit.Test
import kotlin.test.assertEquals

/**
 * A file shared to the app answered ([ShareAnswers]): what its job came to, in the words the page's message or the
 * notification says it, against the phone's real job queue running jobs of the inbox's kind.
 */
class ShareAnswerTest {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    private val queue = JobQueue(scope)

    @After fun stop() = scope.cancel()

    /** An inbox job of the file [name], run by [run] as InboxRunner runs one, awaited (or, with [gate], left
     * running). */
    private fun filing(name: String, gate: CompletableDeferred<Unit>? = null, run: (JobContext) -> Unit): Job {
        val kind = PhoneKinds.INBOX
        val job = queue.submit(JobSpec(title = PhoneKinds.fill(kind.title, "name" to name), key = kind.key + name,
                                       kind = kind.kind, stages = listOf(kind.stage),
                                       display = PhoneKinds.fill(kind.display, "name" to name),
                                       run = { context ->
                                           context.stage(kind.stage.first, "running",
                                                         PhoneKinds.fill(kind.running, "name" to name))
                                           gate?.await()
                                           run(context)
                                       })).first
        if (gate != null) {
            val end = System.nanoTime() + 10_000_000_000L
            while (queue.job(job.id)?.state != Job.RUNNING) {
                if (System.nanoTime() > end) throw AssertionError("waited 10 s for the job to run")
                Thread.sleep(5)
            }
            return queue.job(job.id)!!
        }
        return runBlocking { withTimeout(10_000) { queue.await(job.id) } }
    }

    @Test
    fun `a file filed is said in its song's name`() {
        val job = filing("greensleeves.gp") { context ->
            context.song(7, "Greensleeves")
            context.stage("file", "done", PhoneKinds.fill(PhoneKinds.INBOX.done, "name" to "guitar-1.gp",
                                                          "song" to "Greensleeves"))
        }
        val answer = ShareAnswers.of(job, null)
        assertEquals(ShareAnswer("Filed in Greensleeves", "greensleeves.gp", 7), answer)
        assertEquals(PageMessage("Filed in Greensleeves", "Open", "#song=7"), answer.message())
    }

    @Test
    fun `a file waiting for its song says so`() {
        val job = filing("mystery.gp5") { context ->
            context.stage("file", "done", PhoneKinds.fill(PhoneKinds.INBOX.otherwise!!, "name" to "mystery.gp5"))
        }
        val answer = ShareAnswers.of(job, null)
        assertEquals(ShareAnswer("Waiting for its song", "mystery.gp5", null), answer)
        assertEquals(PageMessage("Waiting for its song"), answer.message())
    }

    @Test
    fun `a file not filed says why`() {
        val job = filing("broken.gp5") { context ->
            val line = PhoneKinds.fill(PhoneKinds.INBOX.failed, "why" to "broken.gp5 isn't a file caracole keeps")
            context.stage("file", "failed", line)
            throw CommandExit(1, line)
        }
        assertEquals(Job.FAILED, job.state)
        assertEquals(ShareAnswer("Not filed", "broken.gp5 isn't a file caracole keeps", null), ShareAnswers.of(job, null))
    }

    @Test
    fun `a file still filing as the wait ends says the Journal tells when it's done`() {
        val gate = CompletableDeferred<Unit>()
        val job = filing("slow.gp5", gate) {}
        assertEquals(ShareAnswer("Filing slow.gp5", "The Journal says when it's done", null), ShareAnswers.of(job, null))
        gate.complete(Unit)
    }

    @Test
    fun `a refusal before any job is not filed`() {
        assertEquals(ShareAnswer("Not filed", "Share one audio file at a time.", null),
                     ShareAnswers.of(null, "Share one audio file at a time."))
        assertEquals(ShareAnswer("Not filed", "the app shared no file", null), ShareAnswers.NOTHING)
    }

    @Test
    fun `several files shared at once are said once, how many came to each end, with the Journal`() {
        val filed = ShareAnswer("Filed in Greensleeves", "greensleeves.gp5", 7)
        val other = ShareAnswer("Filed in Wonderwall", "wonderwall.pdf", 8)
        val waits = ShareAnswer("Waiting for its song", "mystery.mscz", null)
        val together = ShareAnswers.together(listOf(filed, other, waits))
        assertEquals(ShareAnswer("2 filed · 1 waiting for its song", "greensleeves.gp5, wonderwall.pdf, mystery.mscz",
                                 null, journal = true), together)
        assertEquals(PageMessage("2 filed · 1 waiting for its song", "Journal", "#tab=requests"), together.message())
        assertEquals("1 filed · 2 waiting for their songs · 1 not filed · 1 filing",
                     ShareAnswers.together(listOf(filed, waits, waits, ShareAnswers.NOTHING,
                                                  ShareAnswer("Filing slow.gp5", "The Journal says when it's done",
                                                              null))).title)
        // One file: its own answer, Open to its song.
        assertEquals(filed, ShareAnswers.together(listOf(filed)))
    }
}
