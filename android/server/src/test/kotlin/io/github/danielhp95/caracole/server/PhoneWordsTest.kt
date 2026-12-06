package io.github.danielhp95.caracole.server

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.config.ProviderPolicy
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.http.PoliteClient
import io.github.danielhp95.caracole.core.lacuerda.LaCuerda
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.library.Overrides
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.lookup.LookupWords
import io.github.danielhp95.caracole.core.lookup.SiteStage
import io.github.danielhp95.caracole.core.lookup.StageContext
import io.github.danielhp95.caracole.core.lookup.StageEnd
import io.github.danielhp95.caracole.core.lookup.sites.GameTabsStage
import io.github.danielhp95.caracole.core.lookup.sites.GtpTabsStage
import io.github.danielhp95.caracole.core.lookup.sites.HarpTabsStage
import io.github.danielhp95.caracole.core.lookup.sites.MatchStage
import io.github.danielhp95.caracole.core.lookup.sites.UgSheetStage
import io.github.danielhp95.caracole.core.py.PyText
import io.github.danielhp95.caracole.core.testing.FakeAsking
import io.github.danielhp95.caracole.core.testing.FakeTransport
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.server.http.Body
import io.github.danielhp95.caracole.server.http.GetAnswer
import io.github.danielhp95.caracole.server.http.Response
import io.github.danielhp95.caracole.server.http.Route
import io.github.danielhp95.caracole.server.http.RouteModule
import io.github.danielhp95.caracole.server.jobs.CommandRunner
import io.github.danielhp95.caracole.server.jobs.Commands
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.JobCommands
import io.github.danielhp95.caracole.server.jobs.JobHistory
import io.github.danielhp95.caracole.server.jobs.JobQueue
import io.github.danielhp95.caracole.server.jobs.JobSpec
import io.github.danielhp95.caracole.server.jobs.JobViews
import io.github.danielhp95.caracole.server.jobs.Outcomes
import io.github.danielhp95.caracole.server.jobs.SongFacts
import io.github.danielhp95.caracole.server.jobs.Status
import io.github.danielhp95.caracole.server.routes.RequestsRoutes
import io.github.danielhp95.caracole.server.routes.search.Looked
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
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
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
import kotlin.test.assertTrue

/**
 * The phone's own words (PhoneWords): each where the ports' words are false or a dead end on a phone, chosen by what
 * is true of this phone (a site's catalogue held or not, paired with a computer or alone), said as the phone serves
 * an answer, never in the ports, whose replays keep Python's. And the file kept true: each swap is what its port
 * says, and no port says it from a copy of its words.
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

    // --- the words chosen by what is true of the phone ---

    @Test fun whatTheNightlyRunWasToDoIsTheComputersOnAPairedPhoneAndFetchAlone() {
        val failed = LookupWords.failedEarlier("lrclib")
        assertEquals("LRCLIB failed earlier in this fetch; Fetch again later", PhoneWords.say(failed, alone))
        assertEquals("LRCLIB failed earlier in this fetch; your computer tries again after a sync",
                     PhoneWords.say(failed, paired))
        val spent = LookupWords.spent("ug", PhoneConfig.DEFAULTS.provider("ug"), hour = false, keptForSheets = false)
        assertTrue(PhoneWords.say(spent, alone).endsWith("; Fetch again later"))
        assertTrue(PhoneWords.say(spent, paired).endsWith("; your computer does the rest after a sync"))
        assertEquals("Ultimate Guitar turned us back; we wait it out: Fetch again once it ends",
                     PhoneWords.say(LookupWords.blockedEarlier("ug"), alone))
        // the Requests line of a song added and not fetched, and its outcome's reason, capital and all
        val added = Status.jobLine(lookup(Job.DONE, emptyList(), fetching = false), null).text
        assertEquals("Added · Fetch to get it", PhoneWords.say(added, alone))
        assertEquals("Added · fetched after a sync", PhoneWords.say(added, paired))
        assertEquals("Fetch to get it.", PhoneWords.say("Fetched tonight.", alone))
        val pick = Status.jobLine(lookup(Job.DONE, emptyList(), fetching = false), SongFacts(lacuerda = true)).text
        assertEquals("Added · Fetch to get your LaCuerda pick", PhoneWords.say(pick, alone))
        assertEquals("Added · your LaCuerda pick comes after a sync", PhoneWords.say(pick, paired))
    }

    @Test fun aReviewsWaysAreTheCardsOwn() {
        assertEquals("Now matched to elton-john/crocodile-rock: Fetch now on its card fetches it.",
                     PhoneWords.say("Now matched to elton-john/crocodile-rock: caracole fetch --song " +
                                    "\"Elton John - Crocodile Rock\" fetches it now, or the nightly run does.", alone))
        assertEquals("Still in review, with other candidates: its card's Pick lists them.",
                     PhoneWords.say("Still in review, with other candidates: caracole review --song " +
                                    "\"Elton John - Crocodile Rock\" lists them.", paired))
        val (end, _) = onAnEmptyPhone("ug", UgSheetStage) { db, id ->
            db.execute("UPDATE songs SET match_decision = 'review' WHERE id = ?", id)
        }
        assertEquals("not sure which UG song this is: pick it on its card (Pick)", PhoneWords.say(end.detail, alone))
    }

    @Test fun aSiteOffIsTheComputersSwitchTakenAtTheLastSync() {
        assertEquals("gtptabs.com is off (the computer's settings, taken at the last sync)",
                     PhoneWords.say(LookupWords.off("gtptabs"), alone))
    }

    @Test fun wordsHeardFromAudioAreTheComputersWhenPairedAndNoOnesAlone() {
        assertEquals("No lyrics site has its words, and the phone can't hear them.",
                     PhoneWords.say(io.github.danielhp95.caracole.server.page.LibraryPage.TRANSCRIBE_PROBLEM, alone))
        assertEquals("No lyrics site has its words. Your computer hears them, from its own audio of the song.",
                     PhoneWords.say(io.github.danielhp95.caracole.server.page.LibraryPage.TRANSCRIBE_PROBLEM, paired))
    }

    @Test fun theFactsAreReadFromThePhone() {
        TestDb.fresh(tmp.newFolder()).use { database ->
            database.writeBlocking { db ->
                assertEquals(emptySet(), PhoneWords.Facts.of(db, now).held)
                assertFalse(PhoneWords.Facts.of(db, now).paired)
                db.execute("INSERT INTO gtptabs_index (path, artist_path, artist_key, title_key, base_key, sitemap) " +
                           "VALUES ('/tabs/1.html', '/a', 'a', 't', 't', 's')")
                assertEquals(setOf("gtptabs"), PhoneWords.Facts.of(db, now).held)
            }
        }
    }

    // --- the file kept true ---

    /** Each swap's words as its port says them now: a sentence of the port's that holds them. */
    private fun portSays(): Map<String, String> {
        val said = LinkedHashMap<String, String>()
        said["match-empty"] = onAnEmptyPhone("ug", MatchStage).first.detail
        said["gtptabs-unlisted"] = onAnEmptyPhone("gtptabs", GtpTabsStage).first.detail
        said["harptabs-unlisted"] = onAnEmptyPhone("harptabs", HarpTabsStage).first.detail
        said["gametabs-unlisted"] = onAnEmptyPhone("gametabs", GameTabsStage).first.detail
        said["ug-review"] = onAnEmptyPhone("ug", UgSheetStage) { db, id ->
            db.execute("UPDATE songs SET match_decision = 'review' WHERE id = ?", id)
        }.first.detail
        val matched = lookup(Job.DONE, listOf(Triple("match", Job.DONE, MatchStage.MATCH_NOT_FOUND)))
        said["match-chip"] = Outcomes.steps(matched).first().name
        said["tried-again"] = LookupWords.failedEarlier("lrclib")
        said["run-does-rest"] = LookupWords.spent("ug", PhoneConfig.DEFAULTS.provider("ug"), false, false)
        said["blocked-waits"] = LookupWords.blockedEarlier("ug")
        said["lookup-off"] = LookupWords.off("gtptabs")
        val failed = lookup(Job.DONE, listOf(Triple("lyrics", Job.FAILED, LookupWords.failed(
            io.github.danielhp95.caracole.core.http.ProviderError("lrclib", status = 503)))))
        said["until-tonight"] = Outcomes.outcome(failed, JobViews.line(failed, facts = SongFacts()), SongFacts()).reason
        said["fetched-tonight"] = Status.jobLine(lookup(Job.DONE, emptyList(), fetching = false), null).text
        said["lacuerda-pick-tonight"] =
            Status.jobLine(lookup(Job.DONE, emptyList(), fetching = false), SongFacts(lacuerda = true)).text
        TestDb.fresh(tmp.newFolder()).use { database ->
            database.writeBlocking { db ->
                val on = setOf("gtptabs", "musescore", "harptabs", "gametabs", "ireal")
                val (left, _) = Looked(db, on).skipped()
                val why = left.associate { it.source to it.why }
                said["search-sitemaps-empty"] = why.getValue("gtptabs")
                said["search-sitemap-empty"] = why.getValue("harptabs")
                said["search-listings-empty"] = why.getValue("lacuerda")
                said["search-ug-empty"] = Looked(db, on).looked(emptyList(), emptyList()).first()["detail"]!!
                    .jsonPrimitive.content
                said["search-off"] = Looked(db, emptySet()).skipped().first.first().why
                db.execute("INSERT INTO harptabs_index (path, kind, page_id, key, sitemap) " +
                           "VALUES ('/a/1', 'artist', 1, 'a', 's')")
                db.execute("INSERT INTO gametabs_index (path, kind, game, slug, page, key, slug_key, sitemap) " +
                           "VALUES ('/g/1', 'game', 'g', 'g', 1, 'g', 'g', 's')")
                db.execute("INSERT INTO lacuerda_index (path, artist_slug, artist, artist_key, page) " +
                           "VALUES ('/a', 'a', 'A', 'a', 'tabs/a/index0.html')")
                val (_, partial) = Looked(db, on).skipped()
                said["search-harptabs-rest"] = partial.first { it.source == "harptabs" }.why
                said["search-lacuerda-rest"] = partial.first { it.source == "lacuerda" }.why
                said["search-gametabs-rest"] = Looked(db, on).looked(emptyList(), emptyList())
                    .first { it["source"]!!.jsonPrimitive.content == "gametabs" }["detail"]!!.jsonPrimitive.content
                assertEquals(LaCuerda.READS_THE_REST, said.getValue("search-lacuerda-rest").substringAfterLast("; "))
            }
        }
        return said
    }

    /** The swaps no test here makes its port say (a review's command, the versions page's, a lookup command's, the
     * phone's own transcribe words, iReal Pro's partial index), each held only by [noPortSaysASwapsWordsFromACopy]
     * and by its own route's tests. */
    private val bySourceAlone = setOf("versions-pin-later", "lyrics-asked-again", "review-fetch-now", "review-command",
                                      "fetch-review-first", "transcribe-elsewhere", "harptabs-artist-empty",
                                      "search-ireal-rest")

    @Test fun eachSwapIsWhatItsPortSays() {
        val said = portSays()
        assertEquals(PhoneWords.SWAPS.map { it.name }.toSet(), said.keys + bySourceAlone,
                     "a swap with no port to say it, or a port's words with no swap")
        for ((name, sentence) in said) {
            val swap = PhoneWords.BY_NAME.getValue(name)
            assertTrue(swap.computer in sentence || swap.computer.replaceFirstChar { it.uppercaseChar() } in sentence,
                       "$name: the port says \"$sentence\", without \"${swap.computer}\"")
            assertTrue(PhoneWords.say(sentence, alone) != sentence || PhoneWords.say(sentence, holdingAll) != sentence,
                       "$name: \"$sentence\" said the same on the phone")
        }
    }

    @Test fun noPortSaysASwapsWordsFromACopy() {
        val sources = listOf(File("src/main/kotlin"), File("../core/src/main/kotlin")).flatMap { root ->
            root.walkTopDown().filter { it.isFile && it.name.endsWith(".kt") && it.name != "PhoneWords.kt" }.toList()
        }.map { file ->  // its code, not its comments
            file.path to file.readLines().filterNot { it.trim().startsWith("*") || it.trim().startsWith("//") }
                .joinToString("\n")
        }
        assertTrue(sources.size > 100, "the sources weren't found from ${File(".").absolutePath}")
        for (swap in PhoneWords.SWAPS) {
            // a command named before a song's name is said elsewhere of itself ("as caracole review --song writes
            // it"): what follows the name is the copy to look for
            val held = if (swap.after == null) listOf(swap.computer) else listOf(swap.after).filter { it.isNotEmpty() }
            for (words in held) {
                val where = sources.filter { (_, text) -> words in text }.map { it.first }
                val copies = sources.sumOf { (_, text) -> count(text, words) }
                assertTrue(copies <= 1, "${swap.name}: \"$words\" written $copies times, in $where: name the constant")
            }
        }
    }

    /** How many times [text] writes [words] whole: not as the start of longer words ("sitemap" in "sitemaps"). */
    private fun count(text: String, words: String): Int {
        var n = 0
        var at = text.indexOf(words)
        while (at >= 0) {
            val next = text.getOrNull(at + words.length)
            if (next == null || !next.isLetterOrDigit()) n++
            at = text.indexOf(words, at + 1)
        }
        return n
    }

    @Test fun theWordsAreSafeInAPageAndItsData() {
        for (swap in PhoneWords.SWAPS) {
            for (words in listOfNotNull(swap.computer, swap.words(alone), swap.words(paired), swap.words(holdingAll))) {
                assertTrue(words.none { it in "<>&\"\\" }, "${swap.name}: \"$words\" would need escaping")
            }
        }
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

    /** A route of a test's that answers [body] as [type]. */
    private fun answering(type: String, body: String) = object : RouteModule {
        override val routes = listOf(Route("GET", "/said", "a test's", get = GetAnswer {
            Response(200, Body.Bytes(body.toByteArray()), mutableListOf("Content-Type" to type))
        }))
    }

    @Test fun theAppSaysCaracolesOwnMembersInThePhonesWordsAndNothingElse() {
        val json = """{"says":{"tone":"added","text":"Added · fetched tonight"},"n":1.0,"other":"élan \"quoted\" \u2028",""" +
            """"title":"Tried again tonight","reason":"LRCLIB failed (x); tried again tonight","lines":["fetched tonight"],""" +
            """"detail":"no chart titled “Fetched tonight” there; tried again tonight","steps":[{"name":"Match · not on UG"}]}"""
        TestApp(tmp.newFolder(), { listOf(answering("application/json; charset=utf-8", json)) },
                words = { PhoneWords.Speaker(it) { now } }).use { test ->
            assertEquals("""{"says":{"tone":"added","text":"Added · Fetch to get it"},"n":1.0,"other":"élan \"quoted\" \u2028",""" +
                             """"title":"Tried again tonight","reason":"LRCLIB failed (x); Fetch again later","lines":["fetched tonight"],""" +
                             """"detail":"no chart titled “Fetched tonight” there; Fetch again later","steps":[{"name":"Match · no UG catalogue"}]}""",
                         test.get("/said").text)
        }
        val html = "<p>${PyText.escape("Done: tonight's run or a later fetch makes it the one")}</p>" +
            "<h2>Tried again tonight</h2>" +
            "<script type=\"application/json\">{\"title\":\"tonight's run does the rest\"," +
            "\"why\":\"tonight's run does the rest \\u003cb\"}</script>"
        TestApp(tmp.newFolder(), { listOf(answering("text/html; charset=utf-8", html)) },
                words = { PhoneWords.Speaker(it) { now } }).use { test ->
            assertEquals("<p>${PyText.escape("Done: a later fetch makes it the one")}</p>" +
                             "<h2>Tried again tonight</h2>" +
                             "<script type=\"application/json\">{\"title\":\"tonight's run does the rest\"," +
                             "\"why\":\"Fetch again later \\u003cb\"}</script>",
                         test.get("/said").text)
        }
        TestApp(tmp.newFolder(), { listOf(answering("application/json; charset=utf-8", json)) }).use { test ->
            assertEquals(json, test.get("/said").text, "with no words, the ports' as they are")
        }
    }

    /** A lookup request over (its kind a lookup's, its one command `get`), its [stages] (name, state, detail). */
    private fun lookup(state: String, stages: List<Triple<String, String, String>>, fetching: Boolean = true): Job {
        val commands = JobCommands.lookupSteps("Elton John", "Crocodile Rock")
        val record = JsonObject(linkedMapOf(
            "id" to JsonPrimitive(7), "state" to JsonPrimitive(state),
            "title" to JsonPrimitive("Fetch Elton John - Crocodile Rock"),
            "song_key" to JsonPrimitive("elton john|crocodile rock"),
            "steps" to JsonArray(commands.map { c ->
                JsonObject(linkedMapOf("label" to JsonPrimitive(c.label),
                                       "args" to JsonArray(c.args.map(::JsonPrimitive)),
                                       "state" to JsonPrimitive(if (state == Job.DONE) Job.DONE else state)))
            }),
            "fetching" to JsonPrimitive(fetching), "display" to JsonPrimitive("Elton John - Crocodile Rock"),
            "queued_at" to JsonPrimitive("2026-12-06T10:00:00+00:00"),
            "stages" to JsonArray(stages.map { (name, s, detail) ->
                JsonObject(linkedMapOf("name" to JsonPrimitive(name), "label" to JsonPrimitive(name),
                                       "state" to JsonPrimitive(s), "detail" to JsonPrimitive(detail)))
            }),
        ))
        return JobHistory.jobOf(record)
    }

    @Test fun theJournalSaysALookupThatMetNoCatalogueWaitsForTheCataloguesNeverAMiss() {
        val empty = "${MatchStage.MATCH_NOT_FOUND} (${MatchStage.EMPTY})"
        val commands = Commands(mapOf("get" to CommandRunner { _, context ->
            context.stage("song", "done", "found in the library")
            context.stage("match", "done", empty)
            context.stage("sheet", "skipped", LookupWords.NOT_IN_INDEX)
            context.stage("gtptabs", "skipped", GtpTabsStage.NOT_WANTED)
        }))
        val queue = JobQueue(scope, clock = { now }, commands = commands)
        TestApp(tmp.newFolder(), { database ->
            listOf(RequestsRoutes(TestParts.of(database, tmp.root, scope, queue), clock = { now },
                                  outcomeWords = PhoneWords.Speaker(database) { now }::outcome))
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
            assertTrue("no Ultimate Guitar catalogue on the phone yet" in text, text)
        }
    }

    private object NoAddress : io.github.danielhp95.caracole.server.routes.SyncSettings {
        override val address: String? = null
        override fun remember(address: String) = Unit
    }

    /** /api/search as the phone, Assembly wired, answers [q] to its page. */
    private fun searched(q: String, before: (Db) -> Unit = {}): String {
        val secret = "s".repeat(64)
        val dir = tmp.newFolder()
        return TestDb.fresh(File(dir, "db").apply { mkdirs() }).use { database ->
            database.writeBlocking(before)
            val deps = PhoneDeps(database, File(dir, "library").apply { mkdirs() }, File(dir, "state").apply { mkdirs() },
                                 null, scope, NoAddress, secret = secret, csrf = "tok",
                                 transport = { io.github.danielhp95.caracole.core.testing.RefusingTransport })
            val answer = Phone(deps).app.handle(io.github.danielhp95.caracole.server.http.Request(
                "GET", "/api/search?q=" + java.net.URLEncoder.encode(q, "UTF-8") + "&box=q",
                mapOf("cookie" to "${io.github.danielhp95.caracole.server.http.Security.SECRET_COOKIE}=$secret",
                      "host" to "127.0.0.1:8738", "sec-fetch-site" to "same-origin", "accept" to "application/json"),
                ByteArray(0)))
            assertEquals(200, answer.status)
            String((answer.body as Body.Bytes).bytes, Charsets.UTF_8)
        }
    }

    @Test fun aLookupWithNoSheetSaysIRealProsForumWasntAskedWhereThePhoneHoldsNoneOfItsIndex() {
        val sheetless = lookup(Job.DONE, listOf(Triple("sheet", Job.SKIPPED, LookupWords.NOT_IN_INDEX)))
        val waits = io.github.danielhp95.caracole.server.jobs.Outcome("waiting", "Not fetched yet", "LRCLIB answered 503.")
        assertEquals("LRCLIB answered 503. ${PhoneWords.IREAL_UNASKED}", PhoneWords.outcome(sheetless, waits, alone).reason)
        val missing = io.github.danielhp95.caracole.server.jobs.Outcome("missing", "Not on the sites", "")
        assertEquals(PhoneWords.IREAL_UNASKED, PhoneWords.outcome(sheetless, missing, paired).reason)
        val holding = PhoneWords.Facts(paired = false, held = setOf("ireal"))
        assertEquals(waits, PhoneWords.outcome(sheetless, waits, holding))
        val sheeted = lookup(Job.DONE, listOf(Triple("sheet", Job.DONE, LookupWords.IREAL_KEPT)))
        val ready = io.github.danielhp95.caracole.server.jobs.Outcome("ready", "Ready", "")
        assertEquals(ready, PhoneWords.outcome(sheeted, ready, alone))
    }

    @Test fun thePhonesSearchSaysItsOwnWaysToItsCatalogues() {
        val text = searched("crocodile rock")
        val looked = io.github.danielhp95.caracole.core.json.PyJson.loads(text).jsonObject.getValue("looked").jsonArray
            .map { it.jsonObject }
        val ireal = looked.single { it.getValue("source").jsonPrimitive.content == "ireal" }
        assertEquals("empty", ireal.getValue("state").jsonPrimitive.content)
        assertEquals("iReal Pro's forum: no catalogue of it on the phone yet: $way.",
                     ireal.getValue("detail").jsonPrimitive.content)
        assertTrue(PhoneWords.NO_INDEX in text, text)
        assertTrue("catalogue isn't on the phone yet: $way" in text, text)
        for (computers in listOf("caracole index build", "tonight", "caracole.toml")) {
            assertFalse(computers in text, "\"$computers\" in $text")
        }
        val unseen = searched("宋冬野") { db ->
            db.execute("INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen, path) " +
                       "VALUES (1, 'radiohead', 'creep', 'Chords', 's', '2026-12-01', 'tab/radiohead/creep-chords-1')")
        }
        val said = io.github.danielhp95.caracole.core.json.PyJson.loads(unseen).jsonObject
        assertEquals(PhoneWords.unseenSaid("宋冬野"), said["unseen"]!!.jsonObject["said"]!!.jsonPrimitive.content, unseen)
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

    @Test fun aPhoneWithNoCatalogueSaysSoInItsSearchAndAnArtistUnseenIsAPastedLinksToRead() {
        val q = "宋冬野"
        val answer = JsonObject(linkedMapOf("query" to JsonPrimitive(q), "hint" to JsonPrimitive("paste into overrides.toml"),
                                            "unseen" to JsonObject(linkedMapOf("strong" to JsonPrimitive(true)))))
        val said = PhoneWords.search(answer, q)
        assertEquals(PhoneWords.unseenSaid(q), said["unseen"]!!.jsonObject["said"]!!.jsonPrimitive.content)
        assertEquals(PhoneWords.unseenSaid(q), said["hint"]!!.jsonPrimitive.content)
        assertTrue("paste a link to their page on Ultimate Guitar, or to one of their tabs, into the search box" in
                       PhoneWords.unseenSaid(q))
        val none = JsonObject(linkedMapOf("query" to JsonPrimitive(q), "unseen" to kotlinx.serialization.json.JsonNull))
        assertEquals(none, PhoneWords.search(none, q))
    }
}
