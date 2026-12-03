package io.github.danielhp95.caracole.server.jobs

import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.core.web.Dates
import io.github.danielhp95.caracole.server.testing.replays.RequestsReplay
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Test
import java.time.Instant
import java.time.ZoneId
import kotlin.test.assertEquals
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** The Requests tab's feed is feed.py's, byte for byte (vectors/web/requests.jsonl, RequestsReplay), its times said
 * as stamps.said says them (core.web.Dates). */
class FeedTest {
    @Test
    fun `every record of requests jsonl is answered as caracole serve answered it`() {
        val misses = Misses(RequestsReplay.VECTOR)
        RequestsReplay.replay(misses)
        misses.assertNone()
        val fns = Corpus.records(RequestsReplay.VECTOR).map { it.fn }.toSet()
        assertEquals(setOf("tables", "caracole.web.feed._ordinal", "caracole.web.feed._ago",
                           "caracole.library_page._requests_tab", "caracole.web.feed.feed"), fns)
    }

    @Test
    fun `the feed is recorded under UTC and Madrid, each record's answer Feed's`() {
        val feeds = Corpus.records(RequestsReplay.VECTOR).filter { it.fn == "caracole.web.feed.feed" }
        assertEquals(setOf("UTC", "Europe/Madrid"), feeds.map(RequestsReplay::zone).toSet())
        for (r in feeds) assertEquals(r.out!!.jsonPrimitive.content, RequestsReplay.answer(r), "${r.extra["note"]}")
    }

    @Test
    fun `a request's times are said as stamps says them, in the phone's zone, today's day too`() {
        val madrid = ZoneId.of("Europe/Madrid")
        val r = Corpus.records(RequestsReplay.VECTOR).first {
            it.fn == "caracole.web.feed.feed" && RequestsReplay.zone(it) == "Europe/Madrid"
        }
        val said = Regex("""^\d{1,2} [A-Z][a-z]{2}(?: \d{4})?, \d{2}:\d{2}$""")
        val feed = kotlinx.serialization.json.Json.parseToJsonElement(RequestsReplay.answer(r)).jsonObject
        val requests = feed.getValue("groups").jsonArray.flatMap { it.jsonObject.getValue("requests").jsonArray }
        for (request in requests.map { it.jsonObject }) {
            request["when"]?.let { assertTrue(said.matches(it.jsonObject.getValue("text").jsonPrimitive.content), "$it") }
            val meta = request.getValue("output").jsonObject.getValue("meta").jsonPrimitive.content
            assertTrue(said.containsMatchIn(meta.substringAfter(" · asked ").substringBefore(" · ")), meta)
        }
        assertEquals("4 Nov, 00:27", Dates.said(Instant.parse("2026-11-03T23:27:00Z"), Instant.parse("2026-11-04T12:00:00Z"), madrid))
    }

    @Test
    fun `no request is an empty feed`() {
        assertEquals(JsonObject(linkedMapOf("active" to JsonPrimitive(0), "groups" to JsonArray(emptyList()))),
                     Feed.feed(emptyList(), emptyMap(), now = Instant.parse("2026-11-03T12:00:00Z"), zone = ZoneId.of("UTC")))
    }

    @Test
    fun `a queued request's place and how long ago one started read as Python's`() {
        assertEquals(listOf("next", "next", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "111th", "112th", "122nd"),
                     listOf(0L, 1, 2, 3, 4, 11, 12, 13, 21, 111, 112, 122).map(Feed::ordinal))
        val now = Instant.parse("2026-11-03T12:00:00.250Z")
        assertEquals("0 s ago", Feed.ago(now.plusSeconds(90), now))
        assertEquals("59 s ago", Feed.ago(now.minusMillis(59_999), now))
        assertEquals("1 min ago", Feed.ago(now.minusSeconds(60), now))
        assertEquals("59 min ago", Feed.ago(now.minusSeconds(3599), now))
        assertEquals("1 h ago", Feed.ago(now.minusSeconds(3600), now))
    }

    @Test
    fun `an outcome or chips not given are worked out of the job, as feed py works them out`() {
        val r = Corpus.records(RequestsReplay.VECTOR).first {
            it.fn == "caracole.web.feed.feed" && it.extra.getValue("note").jsonPrimitive.content.startsWith("a queue at work")
        }
        val jobs = r.extra.getValue("jobs").jsonArray.map { JobHistory.jobOf(it.jsonObject) }
        val lines = r.extra.getValue("lines").jsonObject.entries.associate { (id, line) ->
            id.toInt() to RequestsReplay.line(line.jsonObject)
        }
        val now = RequestsReplay.time(r.extra.getValue("now").jsonPrimitive.content)
        val zone = ZoneId.of(RequestsReplay.zone(r))
        assertTrue(jobs.any { it.state == Job.RUNNING } && jobs.any { !it.active && it.id in lines })
        val given = Feed.feed(jobs, lines, jobs.filter { !it.active && it.id in lines }.associate {
            it.id to Outcomes.outcome(it, lines.getValue(it.id))
        }, jobs.filter { it.state == Job.RUNNING || Outcomes.listsSteps(it) }.associate { it.id to Outcomes.steps(it) },
            now = now, zone = zone)
        assertEquals(given, Feed.feed(jobs, lines, now = now, zone = zone))
    }

    @Test
    fun `a finished lookup lists its steps after its reason, given or worked out of the job, and nothing else does`() {
        val r = Corpus.records(RequestsReplay.VECTOR).first {
            it.fn == "caracole.web.feed.feed" && it.extra.getValue("note").jsonPrimitive.content.startsWith("a queue at work")
        }
        val jobs = r.extra.getValue("jobs").jsonArray.map { JobHistory.jobOf(it.jsonObject) }
        val lines = r.extra.getValue("lines").jsonObject.entries.associate { (id, line) ->
            id.toInt() to RequestsReplay.line(line.jsonObject)
        }
        val outcomes = r.extra.getValue("outcomes").jsonObject.entries.filter { it.value !is JsonNull }
            .associate { (id, said) -> id.toInt() to RequestsReplay.outcome(said.jsonObject) }
        val now = RequestsReplay.time(r.extra.getValue("now").jsonPrimitive.content)
        val zone = ZoneId.of(RequestsReplay.zone(r))
        // The lookups that started and are over; never the running one, those queued, a cancelled add, the fetches of
        // other commands nor a LaCuerda search.
        assertEquals(listOf(19, 18, 17, 13, 11, 10, 9), jobs.filter(Outcomes::listsSteps).map { it.id })
        fun requests(fed: JsonObject): Map<Int, JsonObject> = fed.getValue("groups").jsonArray
            .flatMap { it.jsonObject.getValue("requests").jsonArray }.map { it.jsonObject }
            .associateBy { it.getValue("id").jsonPrimitive.int }
        val worked = requests(Feed.feed(jobs, lines, outcomes, now = now, zone = zone))
        val crimen = worked.getValue(17)
        assertEquals(listOf("id", "display", "state", "says", "reason", "steps"), crimen.keys.take(6))
        assertEquals(JsonArray(Outcomes.steps(jobs.single { it.id == 17 }).map(Chip::asJson)), crimen["steps"])
        assertEquals(listOf("id", "display", "state", "says", "steps", "actions"), worked.getValue(19).keys.take(6))
        for (id in listOf(23, 22, 21, 16, 15, 14, 12, 8)) assertNull(worked.getValue(id)["steps"], "$id")
        // Given, they are the caller's (its song's facts name the sheet's site); a request it doesn't list draws none.
        val mine = listOf(Chip("Song", Job.DONE, found = "given"))
        val given = requests(Feed.feed(jobs, lines, outcomes, mapOf(17 to mine, 14 to mine), now = now, zone = zone))
        assertEquals(JsonArray(mine.map(Chip::asJson)), given.getValue(17)["steps"])
        assertNull(given.getValue(14)["steps"])
        // Cancelled before it ran, a lookup never started: none; a sheet from a YouTube video over: its own.
        val cancelled = Job(30, JobSpec("Fetch A - B", "a/b", "song", emptyList(), display = "A - B", fetching = true,
                                        commands = JobCommands.lookupSteps("A", "B"))).apply {
            state = Job.CANCELLED
            finishedAt = now
        }
        val made = Job(31, JobSpec("YouTube sheet", JobCommands.YOUTUBE_SHEET + "a/b", "song", emptyList(),
                                   commands = listOf(Command("Making the sheet", listOf(
                                       "youtube", "--sheet", "--progress", "--", "https://www.youtube.com/watch?v=x"))))
        ).apply {
            state = Job.DONE
            startedAt = now.minusSeconds(30)
            finishedAt = now
        }
        assertEquals(listOf(false, true), listOf(cancelled, made).map(Outcomes::listsSteps))
        assertEquals(listOf("Song", "Audio", "Lyrics", "Words", "Chords", "PDF"),
                     requests(Feed.feed(listOf(made, cancelled), emptyMap(), now = now, zone = zone)).let { fed ->
                         assertNull(fed.getValue(30)["steps"])
                         fed.getValue(31).getValue("steps").jsonArray.map {
                             it.jsonObject.getValue("name").jsonPrimitive.content
                         }
                     })
    }

    @Test
    fun `the tables are feed py's`() {
        val tables = Corpus.records(RequestsReplay.VECTOR).single { it.fn == "tables" }.out!!.jsonObject
        assertEquals(tables.getValue("SEARCH").jsonPrimitive.content, Feed.SEARCH)
        assertTrue(Feed.SEARCH in Feed.PRIMARY)
    }
}
