package io.github.danielhp95.caracole

import io.github.danielhp95.caracole.core.sync.OtherKeys
import io.github.danielhp95.caracole.core.sync.PeerError
import io.github.danielhp95.caracole.core.sync.SyncEngine
import io.github.danielhp95.caracole.core.sync.Take
import io.github.danielhp95.caracole.core.sync.Units
import io.github.danielhp95.caracole.mirror.Http
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.JobHistory
import io.github.danielhp95.caracole.server.jobs.JobQueue
import io.github.danielhp95.caracole.server.jobs.JobSpec
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.async
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import org.junit.After
import org.junit.Test
import java.net.InetAddress
import java.net.ServerSocket
import java.nio.file.Files
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

/**
 * Sync on Wi-Fi by itself (the sync redesign's Task 38): the phone's own sync, unattended (SyncRoutes.alone: the three
 * parts, every one-sided change taken or given, each conflict left), once a caracole answers at the address; a
 * notification only for the conflicts it left.
 */
class SyncsTest {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    private val notified = mutableListOf<Triple<Int, Boolean, List<String>>>()
    /** How many times a sync that left no conflict took the conflicts' notification back. */
    private var cleared = 0
    private var server: ServerSocket? = null

    @After
    fun stop() {
        server?.close()
        scope.cancel()
        Caracole.status.value = SyncState.Idle
    }

    private fun outcome(text: String): JsonObject = Json.parseToJsonElement(text).jsonObject

    /** An address nothing answers at: a port of loopback just freed. */
    private fun nothingAt(): String = ServerSocket(0, 1, InetAddress.getLoopbackAddress()).use {
        "http://127.0.0.1:${it.localPort}"
    }

    /** Something that isn't a caracole answering on loopback: every request a 200 of [page], an HTML page. */
    private fun answering(page: String): String {
        val socket = ServerSocket(0, 8, InetAddress.getLoopbackAddress()).also { server = it }
        Thread {
            while (!socket.isClosed) {
                val client = try {
                    socket.accept()
                } catch (e: java.io.IOException) {
                    break
                }
                client.use {
                    val input = it.getInputStream().bufferedReader()
                    while (input.readLine()?.isNotEmpty() == true) Unit
                    val body = page.toByteArray()
                    it.getOutputStream().write(("HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n" +
                        "Content-Length: ${body.size}\r\nConnection: close\r\n\r\n").toByteArray() + body)
                }
            }
        }.apply { isDaemon = true }.start()
        return "http://127.0.0.1:${socket.localPort}"
    }

    /** A queue whose sync job ends with [outcome] (null: it fails, as a compare that couldn't ask fails it), its
     * [failed] stage said failed and the job going on past it, as the engine goes on past its mirror stage; its
     * [index] stage ended so (its state and words), done else. */
    private fun phone(outcome: JsonObject?, queued: MutableList<String> = mutableListOf(),
                      failed: Pair<String, String>? = null, index: Pair<String, String>? = null): Syncs.Unattended {
        val queue = JobQueue(scope)
        return Syncs.Unattended(
            alone = { address ->
                queued.add(address)
                queue.submit(JobSpec(title = "Sync with studio", key = "sync:$address", kind = "sync",
                                     stages = SyncEngine.STAGES, display = "Sync with studio", run = { job ->
                    if (outcome == null) {
                        job.stage(SyncEngine.COMPARE, "failed", "No answer from $address (refused).")
                        throw IllegalStateException("No answer from $address (refused).")
                    }
                    for ((stage, _) in SyncEngine.STAGES) {
                        if (stage == SyncEngine.INDEX && index != null) job.stage(stage, index.first, index.second)
                        else job.stage(stage, if (stage == failed?.first) "failed" else "done", failed?.second.orEmpty())
                    }
                    job.outcome(outcome)
                })).first
            },
            await = { id -> queue.await(id) },
            name = { key -> NAMES[key] },
        )
    }

    /** The songs' names by their keys, as the library's database gives them (Songs.byKey). */
    private val NAMES = mapOf("eagles/hotel california" to "Eagles - Hotel California",
                              "estopa/tu calorro" to "Estopa - Tu calorro")

    @Test
    fun `the conflicts' notification names the songs, five at most, and says the rest`() {
        assertEquals("Eagles - Hotel California", Syncs.conflictNames(listOf("Eagles - Hotel California"), 1))
        assertEquals("A, B, C, D, E and 2 more", Syncs.conflictNames(listOf("A", "B", "C", "D", "E", "F", "G"), 7))
        assertEquals("A and 1 more", Syncs.conflictNames(listOf("A"), 2), "a songbook beside it")
        assertEquals("Songbooks and removals", Syncs.conflictNames(emptyList(), 3), "none of them a song")
    }

    private fun settings(server: String): Settings = Settings(MemoryPreferences()).also { it.server = server }

    @Test
    fun `the conflicts left are counted from the outcome, and only conflicts count`() {
        val mixed = outcome("""{"taken": ["song/estopa/tu calorro"], "given": [], "left": [
            ["song/eagles/hotel california", "${SyncEngine.UNSETTLED}"],
            ["songbook/campfire", "${SyncEngine.UNSETTLED}"],
            ["song/estopa/como camaron", "changed here since compared"]], "agreed": 3, "indexed": []}""")
        assertEquals(2 to false, Syncs.conflictsLeft(mixed), "a songbook among them: not all songs")
        val songs = outcome("""{"taken": [], "given": [], "left": [
            ["song/a/b", "${SyncEngine.UNSETTLED}"], ["song/c/d", "${SyncEngine.UNSETTLED}"]], "agreed": 0}""")
        assertEquals(2 to true, Syncs.conflictsLeft(songs))
        assertEquals(0 to true, Syncs.conflictsLeft(outcome("""{"taken": [], "given": [], "left": []}""")))
        assertEquals(0 to true, Syncs.conflictsLeft(outcome("""{"taken": []}""")), "no left at all")
        assertEquals(1 to true, Syncs.conflictsLeft(outcome("""{"left": ["song/x", 3, ["song/y"],
            ["song/z", "${SyncEngine.UNSETTLED}"]]}""")), "what can't be read counts for nothing")
    }

    @Test
    fun `the probe of a Wi-Fi sync with nothing answering does nothing and says nothing`() = runBlocking {
        val asked = { error("the phone's caracole was asked") }
        // What an earlier sync left: kept as it was, in the settings and on the screen, by each probe that finds none.
        val earlier = Outcome(1_000L, true, "Up to date · 1 taken")
        val shown = SyncState.Ended(earlier)
        for (server in listOf(nothingAt(), "", answering("<html><body>Sign in to the café's Wi-Fi</body></html>"))) {
            // Nothing answering there; no address; something else answering there, a Wi-Fi login page.
            val settings = settings(server).also { it.lastOutcome = earlier }
            Caracole.status.value = shown
            assertNull(Syncs.run(settings, probe = true, http = Http(), phone = asked, cleared = { cleared++ }) { n, songs, names ->
                notified.add(Triple(n, songs, names))
            }, server)
            assertEquals(shown, Caracole.status.value, "the screen's line as it was: $server")
            assertEquals(earlier, settings.lastOutcome, "the last outcome as it was: $server")
            // Settings alone says it, never a notification: the address tried, when, and why.
            val unreached = settings.unreached
            if (server.isEmpty()) assertNull(unreached, "no address: Settings asks for one already")
            else {
                assertEquals(server, unreached!!.address)
                assertTrue(unreached.at > 0 && unreached.words.isNotBlank(), "$unreached")
            }
        }
        assertEquals(emptyList(), notified, "nothing said")
        assertEquals(0, cleared, "no notification taken back either")
    }

    @Test
    fun `the probe finding a caracole whose songs are keyed by other rules says so as a failed sync, asking no more`() =
        runBlocking {
            // A caracole answers, but one side's key bump makes the two name songs by different rules: never "no
            // caracole here" (the last outcome, "Up to date", kept up for good), but the refusal, in its words.
            val earlier = Outcome(1_000L, true, "Up to date")
            val settings = settings("192.168.1.20:8737").also { it.lastOutcome = earlier }
            Caracole.status.value = SyncState.Ended(earlier)
            val outcome = Syncs.run(settings, probe = true, http = Http(), ask = { throw OtherKeys(Units.OTHER_KEYS) },
                                    phone = { error("the phone's caracole was asked") }, cleared = { cleared++ }) { n, songs, names ->
                notified.add(Triple(n, songs, names))
            }!!
            assertFalse(outcome.ok)
            assertEquals(Units.OTHER_KEYS, outcome.text)
            assertEquals(outcome, settings.lastOutcome)
            assertEquals(SyncState.Ended(outcome), Caracole.status.value)
            assertEquals(emptyList(), notified)
            assertEquals(0, cleared)
            // Any other PeerError, as SyncError, is still no caracole answering: nothing done, nothing said.
            assertNull(Syncs.run(settings, probe = true, http = Http(), ask = { throw PeerError("not a caracole") },
                                 phone = { error("asked") }) { _, _, _ -> error("notified") })
            assertEquals(outcome, settings.lastOutcome)
        }

    @Test
    fun `asked by hand, nothing answering is said`() = runBlocking {
        val by = settings(nothingAt())
        val outcome = Syncs.run(by, probe = false, http = Http(), phone = { error("asked") }) { _, _, _ -> error("notified") }!!
        assertFalse(outcome.ok)
        assertTrue(outcome.text.startsWith("No answer from "), outcome.text)
        assertNull(outcome.next, "no job ran: the Journal has nothing to say of it")
        assertEquals(outcome, by.lastOutcome)
        assertEquals(SyncState.Ended(outcome), Caracole.status.value)
        // No address at all: its action opens Settings' computer card, where it is typed.
        val blank = Syncs.run(settings(""), probe = false, http = Http(), phone = { error("asked") }) { _, _, _ -> error("notified") }!!
        assertFalse(blank.ok)
        assertEquals(Syncs.noAddress(), blank.text)
        assertEquals("settings", blank.next)
    }

    @Test
    fun `a sync with no conflict left posts no notification`() = runBlocking {
        val queued = mutableListOf<String>()
        val clean = settings("192.168.1.20:8737")
        val done = Syncs.run(clean, probe = true, http = Http(), ask = {}, cleared = { cleared++ },
                             phone = { phone(outcome("""{"taken": ["song/a/b"], "given": ["song/c/d", "song/e/f"],
                                 "left": [], "agreed": 9, "indexed": []}"""), queued) }) { n, songs, names -> notified.add(Triple(n, songs, names)) }!!
        assertEquals(listOf("http://192.168.1.20:8737"), queued, "the address as the sync reads it")
        assertTrue(done.ok)
        assertEquals("Up to date · 1 taken, 2 given", done.text)
        assertNull(done.next, "nothing to do")
        assertEquals(emptyList(), notified)
        assertEquals(1, cleared, "an earlier sync's notification of its conflicts taken back")
        assertEquals(done, clean.lastOutcome)
        assertEquals(SyncState.Ended(done), Caracole.status.value)

        val same = Syncs.run(clean, probe = true, http = Http(), ask = {},
                             phone = { phone(outcome("""{"taken": [], "given": [], "left": [], "agreed": 9}""")) }) { n, songs, names ->
            notified.add(Triple(n, songs, names))
        }!!
        assertEquals("Up to date", same.text)
        assertEquals(emptyList(), notified)
    }

    @Test
    fun `a sync that left conflicts says so once, in a notification`() = runBlocking {
        val left = JsonArray(listOf("song/eagles/hotel california", "song/estopa/tu calorro").map {
            JsonArray(listOf(JsonPrimitive(it), JsonPrimitive(SyncEngine.UNSETTLED)))
        })
        val done = Syncs.run(settings("http://192.168.1.20:8737"), probe = true, http = Http(), ask = {},
                             phone = { phone(JsonObject(mapOf("taken" to JsonArray(emptyList()), "given" to JsonArray(emptyList()),
                                                              "left" to left))) }) { n, songs, names -> notified.add(Triple(n, songs, names)) }!!
        assertTrue(done.ok)
        assertEquals("2 changed on both sides", done.text, "never \"Up to date\" then")
        assertEquals("choose", done.next, "its action chooses")
        assertEquals(listOf(Triple(2, true, listOf("Eagles - Hotel California", "Estopa - Tu calorro"))), notified,
                     "the songs left named, as the library names them")
    }

    @Test
    fun `a sync that left a unit for another reason than a conflict is no sync up to date`() = runBlocking {
        // A song it couldn't take (its file changed since compared, one the computer's take left, a [version] the
        // phone's checks refuse): counted, and the sheet's "left" section says why.
        val why = "http://192.168.1.20:8737 sent score-1.pdf changed since compared. The song stays as it was here."
        val alone = outcome("""{"taken": [], "given": [], "left": [["song/bach/mass in b minor", "$why"]],
            "agreed": 9, "indexed": []}""")
        assertEquals("1 not synced", Syncs.said(alone))
        val done = Syncs.run(settings("http://192.168.1.20:8737"), probe = true, http = Http(), ask = {},
                             cleared = { cleared++ },
                             phone = { phone(outcome("""{"taken": ["song/a/b"], "given": [],
                                 "left": [["song/bach/mass in b minor", "$why"]], "agreed": 9}""")) }) { n, songs, names ->
            notified.add(Triple(n, songs, names))
        }!!
        assertEquals("1 taken · 1 not synced", done.text)
        assertEquals("journal", done.next, "its action shows why")
        assertEquals(emptyList(), notified, "no conflict to choose: no notification")
        val both = outcome("""{"taken": [], "given": [], "left": [["song/a/b", "${SyncEngine.UNSETTLED}"],
            ["song/c/d", "${SyncEngine.UNSETTLED}"], ["song/e/f", "$why"]]}""")
        assertEquals("2 changed on both sides · 1 not synced", Syncs.said(both))
    }

    @Test
    fun `a sync that found one side behind says it after its outcome, its action Details where it has none`() = runBlocking {
        val behind = "Desk's caracole is older (0.9.0). Update it."
        assertEquals("Up to date. $behind", Syncs.said(outcome("""{"taken": [], "given": [], "left": [],
            "behind": "$behind"}""")))
        val done = Syncs.run(settings("http://192.168.1.20:8737"), probe = true, http = Http(), ask = {},
                             phone = { phone(outcome("""{"taken": ["song/a/b"], "given": [], "left": [],
                                 "behind": "$behind"}""")) }) { _, _, _ -> }!!
        assertEquals("Up to date · 1 taken. $behind", done.text)
        assertEquals("details", done.next, "Details opens Settings at the computer's card")
        // Changes left on both sides keep their Choose; the sentence still follows.
        val both = Syncs.run(settings("http://192.168.1.20:8737"), probe = true, http = Http(), ask = {},
                             phone = { phone(outcome("""{"taken": [], "given": [],
                                 "left": [["song/a/b", "${SyncEngine.UNSETTLED}"]], "behind": "$behind"}""")) }) { _, _, _ -> }!!
        assertEquals("1 changed on both sides. $behind", both.text)
        assertEquals("choose", both.next)
    }

    @Test
    fun `a removal left because its song is here is the sync up to date, never a unit not synced`() {
        // The computer removed a song the phone keeps (core.sync.Take.SONG_HERE): the answer, left on purpose.
        val kept = outcome("""{"taken": [], "given": [], "left": [["removed/a/b", "${Take.SONG_HERE}"]],
            "agreed": 9, "indexed": []}""")
        assertEquals("Up to date", Syncs.said(kept))
        val more = outcome("""{"taken": ["song/c/d"], "given": [], "left": [["removed/a/b", "${Take.SONG_HERE}"],
            ["song/e/f", "changed since compared"]]}""")
        assertEquals("1 taken · 1 not synced", Syncs.said(more))
    }

    @Test
    fun `a sync whose indexes were of another schema says so in place of up to date`() = runBlocking {
        val skipped = Syncs.run(settings("http://192.168.1.20:8737"), probe = true, http = Http(), ask = {},
                                phone = { phone(outcome("""{"taken": ["song/a/b"], "given": [], "left": []}"""),
                                                index = "skipped" to SyncEngine.INDEXES_NEWER) }) { _, _, _ -> }!!
        assertTrue(skipped.ok, "the units synced as ever")
        assertEquals("1 taken · ${SyncEngine.INDEXES_NEWER}", skipped.text)
        val nothing = Syncs.run(settings("http://192.168.1.20:8737"), probe = true, http = Http(), ask = {},
                                phone = { phone(outcome("""{"taken": [], "given": [], "left": []}"""),
                                                index = "skipped" to SyncEngine.INDEXES_OLDER) }) { _, _, _ -> }!!
        assertEquals(SyncEngine.INDEXES_OLDER, nothing.text)
        // Skipped for nothing newer: up to date, as ever.
        val ordinary = Syncs.run(settings("http://192.168.1.20:8737"), probe = true, http = Http(), ask = {},
                                 phone = { phone(outcome("""{"taken": ["song/a/b"], "given": [], "left": []}"""),
                                                 index = "skipped" to SyncEngine.NOTHING_TO_INDEX) }) { _, _, _ -> }!!
        assertEquals("Up to date · 1 taken", ordinary.text)
        // With something left to choose or to see, the action says what to do: the words end with what it did.
        val conflicts = outcome("""{"taken": [], "given": [], "left": [["song/a/b", "${SyncEngine.UNSETTLED}"],
            ["song/c/d", "${SyncEngine.UNSETTLED}"]]}""")
        assertEquals("2 changed on both sides · ${SyncEngine.INDEXES_NEWER}",
                     Syncs.said(conflicts, SyncEngine.INDEXES_NEWER))
        val other = outcome("""{"taken": ["song/a/b"], "given": [], "left": [["song/c/d", "changed since compared"]]}""")
        assertEquals("1 taken · 1 not synced · ${SyncEngine.INDEXES_OLDER}",
                     Syncs.said(other, SyncEngine.INDEXES_OLDER))
    }

    @Test
    fun `a sync that went on past a stage that failed is no sync up to date`() = runBlocking {
        val mirror = SyncEngine.STAGES.single { it.first == SyncEngine.MIRROR }
        val done = Syncs.run(settings("http://192.168.1.20:8737"), probe = true, http = Http(), ask = {},
                             phone = { phone(outcome("""{"taken": ["song/a/b"], "given": [], "left": []}"""),
                                             failed = SyncEngine.MIRROR to "No answer from http://192.168.1.20:8737.") }) { n, songs, names ->
            notified.add(Triple(n, songs, names))
        }!!
        assertFalse(done.ok, "the copy of the computer's pages failed")
        assertEquals("${mirror.second} failed: No answer from http://192.168.1.20:8737. (1 taken)", done.text)
        assertEquals("journal", done.next)
    }

    @Test
    fun `a sync that failed is kept as it failed, and posts no notification`() = runBlocking {
        val failed = Syncs.run(settings("http://192.168.1.20:8737"), probe = true, http = Http(), ask = {},
                               phone = { phone(null) }) { n, songs, names -> notified.add(Triple(n, songs, names)) }!!
        assertFalse(failed.ok)
        assertEquals("No answer from http://192.168.1.20:8737 (refused).", failed.text)
        assertEquals("journal", failed.next, "the sync's entry in the Journal says why")
        assertEquals(emptyList(), notified)
    }

    @Test
    fun `the screen's line names the stage the sync is at, and what it says`() = runBlocking {
        // The stage the sync is at and what it says (SyncState.Running's doing: "Copying the computer's pages · 120 of
        // 640 pages"), then what it came to. The library screen shows only the latter (SyncLine, since 2026-12-01).
        val queue = JobQueue(scope)
        val gate = kotlinx.coroutines.CompletableDeferred<Unit>()
        val side = Syncs.Unattended(
            alone = { address ->
                queue.submit(JobSpec(title = "Sync with studio", key = "sync:$address", kind = "sync",
                                     stages = SyncEngine.STAGES, display = "Sync with studio", run = { job ->
                    job.stage(SyncEngine.COMPARE, "done", "")
                    job.stage(SyncEngine.MIRROR, "running", "120 of 640 pages")
                    gate.await()
                    job.stage(SyncEngine.MIRROR, "done", "640 pages")
                    job.outcome(outcome("""{"taken": [], "given": [], "left": []}"""))
                })).first
            },
            await = { id -> queue.await(id) },
            job = { id -> queue.job(id) },
        )
        val seen = java.util.concurrent.CopyOnWriteArrayList<SyncState>()
        val watching = scope.launch { Caracole.status.collect { seen += it } }
        val run = scope.async {
            Syncs.run(settings("http://192.168.1.20:8737"), probe = true, http = Http(), ask = {}, phone = { side },
                      followMs = 5) { n, songs, names -> notified.add(Triple(n, songs, names)) }
        }
        val end = System.nanoTime() + 10_000_000_000L
        while (SyncState.Running("Copying the computer's pages · 120 of 640 pages") !in seen) {
            if (System.nanoTime() > end) throw AssertionError("the stage never said: $seen")
            Thread.sleep(5)
        }
        gate.complete(Unit)
        val done = run.await()!!
        assertTrue(done.ok)
        assertEquals(SyncState.Ended(done), Caracole.status.value)
        watching.cancel()
    }

    @Test
    fun `a sync on its way already is followed by it, and this one says nothing`() = runBlocking {
        val busy = Syncs.Unattended(alone = { null }, await = { error("awaited") })
        assertNull(Syncs.run(settings("http://192.168.1.20:8737"), probe = true, http = Http(), ask = {},
                             phone = { busy }) { n, songs, names -> notified.add(Triple(n, songs, names)) })
        assertEquals(SyncState.Idle, Caracole.status.value)
        assertEquals(emptyList(), notified)
    }

    @Test
    fun `a pull while a sync runs leaves its running status, never Idle under the spinner`() = runBlocking {
        val running = SyncState.Running("Copying the computer's pages · 120 of 640 pages")
        Caracole.status.value = running
        val busy = Syncs.Unattended(alone = { null }, await = { error("awaited") })
        assertNull(Syncs.run(settings("http://192.168.1.20:8737"), probe = false, http = Http(), ask = {},
                             phone = { busy }) { n, songs, names -> notified.add(Triple(n, songs, names)) })
        assertEquals(running, Caracole.status.value)
    }

    @Test
    fun `Sync with no address typed says so in the sheet's words, as Test once did`() {
        assertEquals("No computer's address yet. Type it in Settings.", Syncs.noAddress())
    }

    @Test
    fun `a sync that reaches the computer forgets that Wi-Fi once found none`() = runBlocking {
        val settings = settings("192.168.1.20:8737").also {
            it.unreached = Unreached(1L, "192.168.1.20:8737", "No answer from 192.168.1.20:8737 (refused).")
        }
        Syncs.run(settings, probe = true, http = Http(), ask = {},
                  phone = { phone(outcome("""{"taken": [], "given": [], "left": [], "agreed": 9}""")) }) { _, _, _ -> }
        assertNull(settings.unreached)
    }

    @Test
    fun `the last sync Settings says is the newest of the unattended one and the sheet's jobs`() = runBlocking {
        val queue = JobQueue(scope)
        val sheet = queue.submit(JobSpec(title = "Sync with studio", key = "sync:http://192.168.1.20:8737", kind = "sync",
                                         stages = SyncEngine.STAGES, display = "Sync with studio", run = { job ->
            for ((stage, _) in SyncEngine.STAGES) job.stage(stage, "done")
            job.outcome(outcome("""{"taken": ["song/a/b"], "given": [], "left": [], "agreed": 9}"""))
        })).first
        val over = queue.await(sheet.id)
        val at = over.finishedAt!!.toEpochMilli()
        val other = queue.submit(JobSpec(title = "Add", key = "add:x", kind = "add", stages = emptyList(), run = {})).first
        queue.await(other.id)
        val jobs = queue.snapshot()
        assertEquals(Outcome(at, true, "Up to date · 1 taken"), Syncs.last(null, jobs))
        val older = Outcome(at - 1, false, "No answer")
        assertEquals(Outcome(at, true, "Up to date · 1 taken"), Syncs.last(older, jobs))
        val newer = Outcome(at + 1, false, "No answer")
        assertEquals(newer, Syncs.last(newer, jobs))
        assertNull(Syncs.last(null, emptyList()))
    }

    private fun sheetSync(address: String, outcome: String) = JobSpec(
        title = "Sync with studio", key = "sync:$address", kind = "sync", stages = SyncEngine.STAGES,
        display = "Sync with studio", run = { job ->
            for ((stage, _) in SyncEngine.STAGES) job.stage(stage, "done")
            job.outcome(outcome(outcome))
        })

    @Test
    fun `the last sync Settings says after the app started again is what the sheet's sync did`() = runBlocking {
        val state = Files.createTempDirectory("history").toFile()
        try {
            val first = JobQueue(scope, history = JobHistory.at(state))
            val sheet = first.submit(sheetSync("http://192.168.1.20:8737",
                """{"taken": ["song/a/b"], "given": [], "left": [["song/c/d", "${SyncEngine.UNSETTLED}"]], "agreed": 9}""")).first
            first.await(sheet.id)
            val before = Syncs.last(null, first.snapshot())!!
            assertTrue(before.next != null, "conflicts left: Choose")
            // The process ends; the next one reads the queue's history.
            val next = JobQueue(scope, history = JobHistory.at(state))
            assertEquals(before, Syncs.last(null, next.snapshot()))
            // A sync over whose outcome is lost (a line of an older history) says nothing of what it did.
            val lost = JobQueue(scope)
            lost.await(lost.submit(JobSpec(title = "Sync with studio", key = "sync:http://192.168.1.20:8737",
                                           kind = "sync", stages = SyncEngine.STAGES, run = { job ->
                for ((stage, _) in SyncEngine.STAGES) job.stage(stage, "done")
            })).first.id)
            assertNull(Syncs.last(null, lost.snapshot()))
        } finally {
            state.deleteRecursively()
        }
    }

    @Test
    fun `Wi-Fi finding no computer is said until a sync with that computer, never another's`() = runBlocking {
        val here = "192.168.1.20:8737"
        val queue = JobQueue(scope)
        val other = queue.await(queue.submit(sheetSync(SyncEngine.peerAddress("192.168.1.99:8737"),
            """{"taken": [], "given": [], "left": [], "agreed": 9}""")).first.id)
        val before = Unreached(other.finishedAt!!.toEpochMilli() - 1, here, "No answer from $here (refused).")
        assertEquals(before, Syncs.unreachedSaid(before, here, queue.snapshot()), "another computer's sync hides nothing")
        assertNull(Syncs.unreachedSaid(before, "192.168.1.21:8737", queue.snapshot()), "another address typed")
        val mine = queue.await(queue.submit(sheetSync(SyncEngine.peerAddress(here),
            """{"taken": [], "given": [], "left": [], "agreed": 9}""")).first.id)
        assertEquals(Job.DONE, mine.state)
        assertNull(Syncs.unreachedSaid(before, here, queue.snapshot()), "a sync with it since")
        val after = before.copy(at = mine.finishedAt!!.toEpochMilli() + 1)
        assertEquals(after, Syncs.unreachedSaid(after, here, queue.snapshot()))
        assertNull(Syncs.unreachedSaid(null, here, queue.snapshot()))
    }
}
