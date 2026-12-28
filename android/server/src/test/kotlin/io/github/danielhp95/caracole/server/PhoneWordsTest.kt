package io.github.danielhp95.caracole.server

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.config.ProviderPolicy
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.http.PoliteClient
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.library.Overrides
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.lookup.LookupWords
import io.github.danielhp95.caracole.core.lookup.SiteStage
import io.github.danielhp95.caracole.core.lookup.StageContext
import io.github.danielhp95.caracole.core.lookup.StageEnd
import io.github.danielhp95.caracole.core.lookup.sites.GameTabsStage
import io.github.danielhp95.caracole.core.lookup.sites.GtpTabsStage
import io.github.danielhp95.caracole.core.lookup.sites.HarpTabsCommands
import io.github.danielhp95.caracole.core.lookup.sites.HarpTabsStage
import io.github.danielhp95.caracole.core.lookup.sites.LyricsPickCommands
import io.github.danielhp95.caracole.core.lookup.sites.MatchStage
import io.github.danielhp95.caracole.core.py.PyText
import io.github.danielhp95.caracole.core.testing.FakeAsking
import io.github.danielhp95.caracole.core.testing.FakeTransport
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.server.http.Body
import io.github.danielhp95.caracole.server.jobs.CommandRunner
import io.github.danielhp95.caracole.server.jobs.Commands
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.JobCommands
import io.github.danielhp95.caracole.server.jobs.JobQueue
import io.github.danielhp95.caracole.server.jobs.JobSpec
import io.github.danielhp95.caracole.server.lookups.ReviewRunner
import io.github.danielhp95.caracole.server.routes.RequestsRoutes
import io.github.danielhp95.caracole.server.routes.ReviewRoutes
import io.github.danielhp95.caracole.server.testing.TestApp
import io.github.danielhp95.caracole.server.testing.TestParts
import io.github.danielhp95.caracole.server.testing.json
import io.github.danielhp95.caracole.server.testing.text
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.After
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.time.Instant
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNotNull
import kotlin.test.assertTrue

/**
 * The phone's own words (PhoneWords): each where the ports' words are false or a dead end on a phone, chosen by what
 * is true of this phone (a site's catalogue held or not, paired with a computer or alone), said as the phone serves
 * an answer, never in the ports, whose replays keep Python's. A lookup on a phone with no catalogues asks nothing;
 * the words are safe in a page and never in its inline scripts; what a site or the owner wrote comes through as it is.
 */
class PhoneWordsTest {
    @get:Rule val tmp = TemporaryFolder()

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)

    @After fun stop() = scope.cancel()

    private val now = Instant.parse("2026-12-06T10:00:00Z")

    private val alone = PhoneWords.Facts(paired = false, held = emptySet())
    private val paired = PhoneWords.Facts(paired = true, held = emptySet())
    private val holdingAll = PhoneWords.Facts(paired = false, held = PhoneWords.Facts.SITES.keys)

    private val way = "Settings › Download the site catalogues, or a sync"

    // --- a lookup on a phone with no catalogues (the investigation's NoCataloguesWordsGapTest, turned around) ---

    /** [stage] run for a song by an artist on a phone whose site catalogues are empty, its one site's client
     * answering nothing (every request would fail the test's transport): its end, and the requests it sent. [before],
     * what the song is before the stage runs. */
    private fun onAnEmptyPhone(provider: String, stage: SiteStage, before: (Db, Long) -> Unit = { _, _ -> }):
        Pair<StageEnd, List<String>> {
        val dir = tmp.newFolder()
        return TestDb.fresh(dir).use { database ->
            database.writeBlocking { db ->
                val lib = LibraryStore(File(dir, "library"))
                val added = lib.add(db, "Elton John", "Crocodile Rock", now = "2026-12-01T00:00:00Z")
                before(db, added.id)
                val song = Songs.byId(db, added.id)!!
                val transport = FakeTransport(emptyMap())
                PoliteClient(provider, ProviderPolicy(budget = 6, delay = 0.0 to 0.0), File(dir, "cache"),
                             PhoneConfig.DEFAULTS.userAgent, transport, sleep = {}, draws = { low, _ -> low },
                             monotonic = { 0.0 }, wallClock = { now }).use { client ->
                    val ctx = StageContext(db, song, Overrides(), PhoneConfig.DEFAULTS, lib,
                                           FakeAsking(mapOf(provider to client)), now)
                    stage.run(ctx) to transport.said
                }
            }
        }
    }

    @Test fun theMatchStageOnAnEmptyCatalogueSaysHowThePhoneGetsOne() {
        val (end, said) = onAnEmptyPhone("ug", MatchStage)
        assertEquals("not in UG's catalogue (no Ultimate Guitar catalogue on the phone yet: $way)",
                     PhoneWords.say(end.detail, alone))
        assertEquals("done", end.state)
        assertEquals(emptyList(), said)
    }

    @Test fun gtptabsWithNoCatalogueSaysThePhoneHasNoneHavingAskedNothing() {
        val (end, said) = onAnEmptyPhone("gtptabs", GtpTabsStage)
        assertEquals("no gtptabs.com catalogue on the phone yet: $way", PhoneWords.say(end.detail, alone))
        assertEquals("no file wanted, or gtptabs doesn't list the artist", PhoneWords.say(end.detail, holdingAll))
        assertEquals(emptyList(), said)
    }

    @Test fun harptabsWithNoCatalogueSaysThePhoneHasNoneHavingAskedNothing() {
        val (end, said) = onAnEmptyPhone("harptabs", HarpTabsStage)
        assertEquals("no harptabs.com catalogue on the phone yet: $way", PhoneWords.say(end.detail, alone))
        assertEquals(HarpTabsStage.NOT_TRIED, PhoneWords.say(end.detail, holdingAll))
        assertEquals(emptyList(), said)
    }

    @Test fun gametabsWithNoCatalogueSaysThePhoneHasNoneHavingAskedNothing() {
        val (end, said) = onAnEmptyPhone("gametabs", GameTabsStage)
        assertEquals("no gametabs.net catalogue on the phone yet: $way", PhoneWords.say(end.detail, alone))
        assertEquals(GameTabsStage.NOT_ASKED, PhoneWords.say(end.detail, holdingAll))
        assertEquals(emptyList(), said)
    }

    // --- the file kept true ---

    @Test fun theWordsAreSafeInAPageAndItsData() {
        for (swap in PhoneWords.SWAPS) {
            for (words in listOfNotNull(swap.computer, swap.words(alone), swap.words(paired), swap.words(holdingAll))) {
                assertTrue(words.none { it in "<>&\"\\" }, "${swap.name}: \"$words\" would need escaping")
            }
        }
    }

    /** tests/fixtures/phone/swaps.json, which tests/test_phone_swaps.py scans the pages' scripts and stylesheets for
     * in the ui gate, lists the words of every swap of a JSON answer's alone: these. */
    @Test fun thePythonSuiteScansForEachSwapsWords() {
        val file = File(System.getProperty("caracole.fixtures"), "phone/swaps.json")
        val listed = kotlinx.serialization.json.Json.parseToJsonElement(file.readText()).jsonObject.getValue("words")
            .jsonArray.map { it.jsonPrimitive.content }
        assertEquals(PhoneWords.SWAPS.filter { it.after == null }.map { it.computer }.sorted(), listed.sorted())
    }

    private val withComputer = PhoneWords.Facts(paired = true, held = PhoneWords.Facts.SITES.keys)

    /** No swap's own words promise a nightly run, on a phone alone or paired (tests/test_phone_swaps.py holds that every
     * such words of the ports' have a swap). */
    @Test fun noWordsOfThePhonesPromiseANightlyRun() {
        for (swap in PhoneWords.SWAPS.filter { NIGHTLY.containsMatchIn(it.computer + it.after.orEmpty()) }) {
            for (facts in listOf(holdingAll, withComputer)) {
                val said = assertNotNull(swap.words(facts), "${swap.name} leaves the computer's words")
                assertFalse(NIGHTLY.containsMatchIn(said), "${swap.name}: $said")
                if (!facts.paired) assertFalse("your computer" in said, "${swap.name}, on a phone alone: $said")
            }
        }
    }

    private fun printed(line: String, facts: PhoneWords.Facts, vararg details: String): String {
        val job = Job(1, JobSpec("Fetch A - B", "a/b", "song", details.indices.map { "harptabs$it" to "Harmonica tab" },
                                 display = "A - B"), now)
        job.stages.forEachIndexed { i, stage -> stage.state = "failed"; stage.detail = details[i] }
        return PhoneWords.printed(job, line) { facts }
    }

    /** The Journal's Output: a stage's line as the command printed it, beside the stage itself. */
    @Test fun aStagesPrintedLineIsSaidAsTheStageIs() {
        val detail = "harptabs.com failed (ReadTimeout: timeout); ${LookupWords.TRIED_AGAIN}"
        val line = "harptabs.com: failed: $detail."
        assertEquals("harptabs.com: failed: harptabs.com failed (ReadTimeout: timeout); Fetch again later.",
                     printed(line, holdingAll, detail))
        assertEquals("harptabs.com: failed: harptabs.com failed (ReadTimeout: timeout); your computer tries again after a sync.",
                     printed(line, withComputer, detail))
        // a stage said anew since (Try again's, the stage's own text gone): its line ends as caracole's does
        assertEquals(printed(line, holdingAll, detail), printed(line, holdingAll, "kept"))
        assertEquals("Nothing promised", printed("Nothing promised", holdingAll, detail))
    }

    @Test fun theOtherLinesACommandPrintsAreSaidInThePhonesWordsToo() {
        val lines = listOf(
            "${HarpTabsCommands.NOT_READ}harptabs' catalogue is empty; ${HarpTabsCommands.EMPTY_WAY}.",
            "${ReviewRunner.MATCHED}a/b: ${ReviewRunner.FETCH_SONG}\"A - B\"${ReviewRunner.FETCH_OR_NIGHTLY}",
            "${LyricsPickCommands.CLEARED} for A - B (lrclib 5); every lyrics site is asked again under its own name, " +
                "${LyricsPickCommands.AGAIN_WHEN}.",
            "${LyricsPickCommands.NOTHING_KEPT_LINE}: LRCLIB failed (x); ${LookupWords.TRIED_AGAIN}.",
        )
        for (line in lines) for (facts in listOf(holdingAll, withComputer)) {
            val said = printed(line, facts)
            assertTrue(said != line && !NIGHTLY.containsMatchIn(said), said)
        }
    }

    /** A name a line holds is never reworded, whatever it says. */
    @Test fun aPrintedLinesNamesAreLeftAsTheyAre() {
        for (line in listOf("  1. fetched tonight - tonight's run does the rest · timed", "Added Tried again tonight",
                            "Sheet: kept, Tried again tonight/sheet.txt.", "tried again tonight")) {
            assertEquals(line, printed(line, holdingAll, "kept"))
        }
        assertEquals("${ReviewRunner.MATCHED}tried again tonight/fetched tonight: Fetch now on its card fetches it.",
                     printed("${ReviewRunner.MATCHED}tried again tonight/fetched tonight: ${ReviewRunner.FETCH_SONG}\"A - B\"" +
                                 ReviewRunner.FETCH_OR_NIGHTLY, holdingAll))
    }

    @Test fun noScriptOrStylesheetThePagesInlineHoldsASwapsWords() {
        val assets = listOf(File("../../src/caracole/library_assets"), File("../../src/caracole/viewer"))
            .flatMap { root -> root.walkTopDown().filter { it.isFile && it.extension in setOf("js", "css") }.toList() }
        assertTrue(assets.size > 10, "the pages' assets weren't found")
        for (file in assets) {
            val text = file.readText()
            for (swap in PhoneWords.SWAPS.filter { it.after == null }) {  // a JSON answer's alone, never a page's
                for (words in listOf(swap.computer, PyText.escape(swap.computer))) {
                    assertFalse(words in text, "${file.name} holds \"$words\": the App would change an inline script")
                }
            }
        }
    }

    // --- said as the phone serves its answers ---

    /** The page a match is picked on, whose words are no data's: None of these promised a look each night, which a phone
     * alone never takes, and a paired one's computer takes after a sync. */
    @Test fun thePageAMatchIsPickedOnPromisesNoNightlyLook() {
        TestApp(tmp.newFolder(), { database ->
            listOf(ReviewRoutes(TestParts.of(database, tmp.root, scope), TestApp.CSRF))
        }, words = { PhoneWords.Speaker(it) { now } }).use { test ->
            val creep = test.database.writeBlocking { db ->
                val song = LibraryStore(test.libraryDir).add(db, "Radiohead", "Creep", now = "2026-12-01T00:00:00Z")
                db.execute("UPDATE songs SET match_decision = 'review', review = 1, match_candidates = ? WHERE id = ?",
                           """[{"artist_key": "radiohead", "song_key": "creep", "score": 88.0, "step": "fuzzy_title"}]""", song.id)
                song
            }
            fun page(): String = test.get("/review?song=${creep.id}").text
            assertTrue("Fetch on its card looks again" in page(), page())
            assertFalse(NIGHTLY.containsMatchIn(page().substringAfter("</style>")), page())
            test.database.writeBlocking { db ->
                db.kvSet("sync:base:0f1e2d3c4b5a6978", """{"format": 3, "units": {"song/x": [null, "2026-12-05T10:00:00Z"]}}""")
            }
            assertTrue("Your computer keeps looking, after a sync" in page(), page())
        }
    }

    @Test fun theJournalSaysALookupThatMetNoCatalogueWaitsForTheCataloguesNeverAMiss() {
        val empty = "${MatchStage.MATCH_NOT_FOUND} (${MatchStage.EMPTY})"
        val commands = Commands(mapOf("get" to CommandRunner { _, context ->
            context.stage("song", "done", "found in the library")
            context.stage("match", "done", empty)
            context.stage("sheet", "skipped", LookupWords.NOT_IN_INDEX)
            context.stage("gtptabs", "skipped", GtpTabsStage.NOT_WANTED)
            context.stage("harptabs", "failed", "harptabs.com failed (timeout); ${LookupWords.TRIED_AGAIN}")
            context.say("harptabs.com: failed: harptabs.com failed (timeout); ${LookupWords.TRIED_AGAIN}.")
        }))
        val queue = JobQueue(scope, clock = { now }, commands = commands)
        TestApp(tmp.newFolder(), { database ->
            listOf(RequestsRoutes(TestParts.of(database, tmp.root, scope, queue), clock = { now },
                                  outcomeWords = PhoneWords.Speaker(database) { now }::outcome,
                                  printed = PhoneWords.Speaker(database) { now }::printed))
        }, words = { PhoneWords.Speaker(it) { now } }).use { test ->
            val song = test.database.writeBlocking { db ->
                LibraryStore(test.libraryDir).add(db, "Elton John", "Crocodile Rock", now = "2026-12-01T00:00:00Z")
            }
            val job = queue.submit(JobSpec("Fetch Elton John - Crocodile Rock", song.key, "song",
                                           emptyList(), display = "Elton John - Crocodile Rock",
                                           commands = JobCommands.lookupSteps("Elton John", "Crocodile Rock"),
                                           fetching = true)).first
            runBlocking { withTimeout(10_000) { queue.await(job.id) } }
            val feed = test.script("/requests.json?open=${job.id}")
            val entry = feed.json.jsonObject.getValue("groups").jsonArray
                .flatMap { it.jsonObject.getValue("requests").jsonArray }.single().jsonObject
            assertEquals("waiting", entry.getValue("says").jsonObject.getValue("tone").jsonPrimitive.content)
            val reason = entry["reason"]?.jsonPrimitive?.content.orEmpty()
            assertTrue(reason.startsWith(PhoneWords.NO_INDEX), entry.toString())
            // iReal Pro's forum, which Python's lookup says nothing of when it has no candidate: never asked here
            assertTrue(reason.endsWith(PhoneWords.IREAL_UNASKED), reason)
            val text = feed.text
            assertFalse("caracole index build" in text, text)
            assertFalse("doesn't list the artist" in text, text)
            assertFalse("Not on the sites" in text, text)
            assertFalse("tonight" in text, text)
            assertTrue("harptabs.com: failed: harptabs.com failed (timeout); Fetch again later." in text, text)
            assertTrue("no Ultimate Guitar catalogue on the phone yet" in text, text)
        }
    }

    private object NoAddress : io.github.danielhp95.caracole.server.routes.SyncSettings {
        override val address: String? = null
        override fun remember(address: String) = Unit
    }

    /**
     * What a site or the owner wrote is never reworded, only caracole's own sentences: a song titled "Tried again
     * tonight" by "Fetched tonight", a lyrics search whose rows hold "tonight's run does the rest" and "fetched
     * tonight", a songbook named "Added · fetched tonight", through the library page's data, /api/search, the lyrics
     * search's answer and its request's Output, the Journal and the songbooks' data, on a phone alone (whose words
     * would swap all of them).
     */
    @Test fun whatASiteOrTheOwnerWroteComesThroughByteForByte() {
        val secret = "s".repeat(64)
        val dir = tmp.newFolder()
        TestDb.fresh(File(dir, "db").apply { mkdirs() }).use { database ->
            val library = File(dir, "library").apply { mkdirs() }
            val song = database.writeBlocking { db ->
                val song = LibraryStore(library).add(db, "Fetched tonight", "Tried again tonight", now = "2026-12-01T00:00:00Z")
                val rows = listOf(io.github.danielhp95.caracole.core.lookup.sites.LyricsSearchCommands.Row(
                    "lrclib:1", "lrclib", "fetched tonight", "tonight's run does the rest", "", null, false))
                db.kvSetJson(io.github.danielhp95.caracole.core.lookup.sites.LyricsSearchCommands.KV + song.id,
                             io.github.danielhp95.caracole.core.lookup.sites.LyricsSearchCommands.Search(
                                 io.github.danielhp95.caracole.core.index.Stamps.of(Instant.now()),
                                 "fetched tonight" to "tonight's run does the rest", null, emptyList(), rows,
                                 emptyMap(), emptyMap()).json())
                song
            }
            val deps = PhoneDeps(database, library, File(dir, "state").apply { mkdirs() }, null, scope, NoAddress,
                                 secret = secret, csrf = "tok",
                                 transport = { io.github.danielhp95.caracole.core.testing.RefusingTransport })
            val phone = Phone(deps)
            fun ask(method: String, target: String, form: String = ""): String {
                val headers = linkedMapOf("cookie" to "${io.github.danielhp95.caracole.server.http.Security.SECRET_COOKIE}=$secret",
                                          "host" to "127.0.0.1:8738", "sec-fetch-site" to "same-origin",
                                          "accept" to "application/json", "x-caracole-form-token" to "tok")
                if (method == "POST") {
                    headers["origin"] = "http://127.0.0.1:8738"
                    headers["content-type"] = "application/x-www-form-urlencoded"
                }
                val answer = phone.app.handle(io.github.danielhp95.caracole.server.http.Request(
                    method, target, headers, "csrf=tok&$form".toByteArray()))
                assertTrue(answer.status < 400, "$target: ${answer.status} " +
                    ((answer.body as? Body.Bytes)?.bytes?.let { String(it, Charsets.UTF_8) } ?: ""))
                return String((answer.body as Body.Bytes).bytes, Charsets.UTF_8)
            }
            fun enc(s: String) = java.net.URLEncoder.encode(s, "UTF-8")
            val book = "Added · fetched tonight"
            ask("POST", "/songbook/make", "name=${enc(book)}&songs=${song.id}")
            ask("POST", "/lyrics/search", "song=${song.id}&identity=${enc(song.key)}&artist=${enc("fetched tonight")}" +
                    "&title=${enc("tonight's run does the rest")}")
            runBlocking { withTimeout(30_000) { for (job in phone.queue.snapshot()) phone.queue.await(job.id) } }
            val ids = phone.queue.snapshot().joinToString(",") { it.id.toString() }
            val said = mapOf(
                "the library page" to ask("GET", "/"),
                "/api/search" to ask("GET", "/api/search?q=${enc("tried again tonight")}&box=q"),
                "the lyrics search" to ask("GET", "/api/lyrics/search?song=${song.id}&identity=${enc(song.key)}&card=1"),
                "the Journal" to ask("GET", "/requests.json?open=$ids"),
            )
            for ((where, text) in said) {
                for (words in listOf("Tried again tonight", "Fetched tonight")) {
                    if (where != "the lyrics search") assertTrue(words in text, "$where lost \"$words\": $text")
                }
            }
            assertTrue("\"title\":\"tonight's run does the rest\"" in said.getValue("the lyrics search"), said["the lyrics search"])
            assertTrue("\"artist\":\"fetched tonight\"" in said.getValue("the lyrics search"), said["the lyrics search"])
            assertTrue(book in said.getValue("the library page"), "the songbook's name")
            assertTrue(book in said.getValue("the Journal"), "the songbook's request")
            assertTrue("fetched tonight - tonight's run does the rest" in said.getValue("the Journal"),
                       "the lyrics search's request and its Output")
        }
    }

    private companion object {
        /** What promises a run by itself at night, as tests/test_phone_swaps.py looks for it. */
        val NIGHTLY = Regex("tonight|nightly|next run|(every|each) night", RegexOption.IGNORE_CASE)
    }
}
