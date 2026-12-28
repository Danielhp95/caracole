package io.github.danielhp95.caracole.core.lookup.sites

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.health.Health
import io.github.danielhp95.caracole.core.index.Stamps
import io.github.danielhp95.caracole.core.lacuerda.LaCuerdaSearch
import io.github.danielhp95.caracole.core.lacuerda.LaCuerdaSearchAnswer
import io.github.danielhp95.caracole.core.lacuerda.LaCuerdaSheets
import io.github.danielhp95.caracole.core.lookup.Asked
import io.github.danielhp95.caracole.core.lookup.CommandContext
import io.github.danielhp95.caracole.core.lookup.LookupWords
import io.github.danielhp95.caracole.core.lookup.Pace
import io.github.danielhp95.caracole.core.py.PyInt
import io.github.danielhp95.caracole.core.web.Dates
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.math.BigInteger
import java.time.Instant

/**
 * `caracole lacuerda --artist` and `--search` on the phone (commands/lyrics.py's `_lacuerda_artist` and
 * `_lacuerda_search`), each through the command's asking (the lookup pace and budget; a block cooling LaCuerda down
 * and an error counted, by the asking, never here), each returning its last line, which its runner (lane lookup's
 * LaCuerdaRunner) says, its name or query with its whitespace folded as lacuerda_cmd folds it:
 *
 * - [artist]: one artist's page into LaCuerda's index now ([LaCuerdaSheets.readArtistPage]): "Read: " (the page, in the
 *   index now), "Not found: " (no artist page by that name or slug) or "Not read: " (a cooldown, a block, a spent
 *   budget or an error: nothing changed).
 * - [search]: LaCuerda asked for what a query wants ([LaCuerdaSearch.wanted]): the page of an artist it lists, its
 *   search of the songs for what that leaves, and the page of the name the query still holds, all within one lookup's
 *   requests; its one stage's `--progress` events said as the lines `caracole lacuerda --search --progress` prints
 *   (get.py's `caracole-progress: ` JSON, stage "search", running "asking LaCuerda", then its end with the last line
 *   as its detail). The last thing done says the line: "Read: " (an artist's page), "Searched: " (its search's songs,
 *   in the index now, or asked within 30 days), "Found already: " (the index answers it well: no request), "Nothing
 *   found: " (no song), "Not read: " or "Not searched: " (no word LaCuerda reads, a cooldown, a block, a spent budget
 *   or an error).
 *
 * A good run is recorded where Python records it (Health.recordOk after Health.answeredAny of the command's run,
 * Pace.lookupRunId's, `lookup:<now>`). So the runner's asking logs its events under that run at the same
 * [CommandContext.now], as LaCuerdaRunner's InteractiveAsk does.
 * The computer's search first stores the artist pages its HTTP cache holds that its index lacks (backfill_cached);
 * the phone stores each page it reads as it reads it, so it has none to store. vectors/lookup/commands_lacuerda.jsonl
 * holds both to Python's (tests/test_conformance_lacuerda_lookups.py, LaCuerdaReplay).
 */
object LaCuerdaCommands {
    const val PROVIDER = LaCuerdaSheets.PROVIDER
    const val NOT_READ = "Not read: "
    const val NOT_SEARCHED = "Not searched: "
    private const val NAME = "LaCuerda"
    private const val STAGE = "search"

    /** `caracole lacuerda --artist NAME`: [artist]'s page read now, under [first] first (none: their name when it is
     * written as a slug); its last line. */
    fun artist(c: CommandContext, artist: String, first: String?): String {
        val db = c.db
        val now = c.now
        if (Health.isCooling(db, PROVIDER, now)) return NOT_READ + cooling(Health.state(db, PROVIDER).cooldownUntil)
        val asked = c.asking.ask(PROVIDER) { client -> LaCuerdaSheets.readArtistPage(db, client, artist, now, first) }
        noAnswer(db, asked)?.let { return NOT_READ + it }
        recordOk(c)
        val found = (asked as Asked.Done).value ?: return "Not found: $NAME has no page for $artist."
        return pageRead(db, found)
    }

    /** `caracole lacuerda --search QUERY`; its last line, and with [progress] (`--progress`, as caracole serve and
     * LaCuerdaRunner always run it) its stage's events said before it. */
    fun search(c: CommandContext, query: String, progress: Boolean = true): String {
        val db = c.db
        val shownQuery = "“$query”"
        fun say(state: String, detail: String) {
            if (progress) c.say(progressLine(state, detail))
        }
        fun end(line: String, state: String = "skipped"): String {
            say(state, line)
            return line
        }
        val key = LaCuerdaSearch.queryKey(query)
        if (key.isEmpty()) {
            return end("${NOT_SEARCHED}LaCuerda needs a word of 4 letters or more; $shownQuery has none.")
        }
        say("running", "asking LaCuerda")
        val now = c.now
        val (answered, page) = LaCuerdaSearch.wanted(db, query)  // what the page's gate saw may be older than the index now
        val was = LaCuerdaSearch.asked(db, key, now)
        var line = ""
        if (was != null) {
            val at = Stamps.parse(was["at"])?.let { Dates.said(Stamps.instant(it), now) } ?: "?"
            line = "Searched: $NAME, asked for $shownQuery on $at: ${plural(count(was["songs"]), "song")}."
            if (page == null || LaCuerdaSearch.pageAsked(was)) return end(line, "done")
        }
        if (answered) return end("Found already: $shownQuery is in LaCuerda's catalogue. No ask sent.", "done")
        val config = PhoneConfig.read(db)
        if (Health.isCooling(db, PROVIDER, now)) {
            return end(NOT_SEARCHED + cooling(Health.state(db, PROVIDER).cooldownUntil))
        }
        if (Pace.lookupPolicy(config, db, PROVIDER, now).budget < 1) return end(NOT_SEARCHED + spent(config, hour = true))
        var asking = NOT_SEARCHED
        val asked = c.asking.ask(PROVIDER) { client ->
            var read = false  // an artist's page asked for, and answered: its songs, or none by that name
            fun readPage(artist: String) {
                asking = NOT_READ
                val found = LaCuerdaSheets.readArtistPage(db, client, artist, now)
                read = true
                if (found != null) line = pageRead(db, found)
            }
            if (page != null && (page.listed || was != null)) readPage(page.artist)  // all their songs, in the search's place
            if (was == null && !(read && LaCuerdaSearch.wanted(db, query).first)) {
                asking = NOT_SEARCHED
                line = searched(LaCuerdaSearch.search(db, client, query, now), shownQuery)
                if (!read) LaCuerdaSearch.wanted(db, query).second?.let { readPage(it.artist) }
            }
            if (read) LaCuerdaSearch.recordPage(db, key)
        }
        noAnswer(db, asked)?.let { return end(asking + it) }
        recordOk(c)
        return end(line, "done")
    }

    /** commands/lyrics.py's _page_read: the line of an artist's page read into the index, [found] its slug and its
     * songs. */
    private fun pageRead(db: Db, found: Pair<String, Int>): String {
        val (slug, songs) = found
        val name = db.one("SELECT artist FROM lacuerda_index WHERE artist_slug = ? LIMIT 1", slug) { it.text(0) } ?: slug
        return "Read: $NAME's page of $name lists ${plural(songs, "song")}."
    }

    /** commands/lyrics.py's _searched: the line of what LaCuerda's search answered. */
    private fun searched(answer: LaCuerdaSearchAnswer, shownQuery: String): String = when {
        answer.songs.isNotEmpty() -> {
            val some = if (answer.stated > BigInteger.valueOf(answer.songs.size.toLong())) {
                "${plural(answer.stated, "song")} for $shownQuery; the first ${answer.songs.size} are"
            } else {
                "${plural(answer.songs.size.toLong(), "song")} for $shownQuery,"
            }
            "Searched: $NAME has $some in the catalogue."
        }
        answer.artists.isNotEmpty() ->
            "Searched: $NAME names ${plural(answer.artists.size.toLong(), "artist")} for $shownQuery."
        else -> "Nothing found: $NAME has no song for $shownQuery."
    }

    /** commands/lyrics.py's _no_answer: why LaCuerda answered nothing, as a line ends; null when it answered. */
    private fun noAnswer(db: Db, asked: Asked<*>): String? = when (asked) {
        is Asked.Done -> null
        is Asked.Cooling -> cooling(asked.until)
        is Asked.Off -> "${asked.why}; nothing changed."
        is Asked.Blocked -> blocked(asked)
        is Asked.Spent -> spent(PhoneConfig.read(db), asked.hour)
        is Asked.Failed -> "$NAME failed (${asked.error.message}). Try again later."
    }

    private fun spent(config: PhoneConfig, hour: Boolean): String {
        val p = config.provider(PROVIDER)
        val what = if (hour) "no more asks of $NAME this hour (${p.lookupPerHour} spent)"
                   else "this fetch's ${p.lookupRequests} asks of $NAME are spent"
        return "$what. Ask again later."
    }

    /** record_ok once the command's run got an answer (health.answered_any of the requests it sent). */
    private fun recordOk(c: CommandContext) {
        val sent = c.asking.requests[PROVIDER] ?: 0
        if (Health.answeredAny(c.db, Pace.lookupRunId(c.now), PROVIDER, sent)) Health.recordOk(c.db, PROVIDER, c.now)
    }

    private fun cooling(until: Instant?): String =
        "waiting out $NAME until ${shown(until)}."

    private fun blocked(asked: Asked.Blocked): String =
        "$NAME turned us back (${asked.error.message}); no asks until ${shown(asked.state.cooldownUntil)}."

    /** get.progress_line of the search's stage. */
    private fun progressLine(state: String, detail: String): String = LookupWords.progressLine(
        JsonObject(linkedMapOf("stage" to JsonPrimitive(STAGE), "state" to JsonPrimitive(state),
                               "detail" to JsonPrimitive(detail))))

    /** stamps.shown: a time in UTC, "2026-11-03 12:30 UTC"; "?" for none. */
    private fun shown(at: Instant?): String = at?.let { Dates.saidSoon(it) } ?: "?"

    /** logs.plural: "1 song", "2 songs", a count of any size (LaCuerda's search may state one past a Long). */
    private fun plural(n: BigInteger, noun: String): String = "$n ${if (n == BigInteger.ONE) noun else noun + "s"}"

    private fun plural(n: Long, noun: String): String = plural(BigInteger.valueOf(n), noun)

    private fun plural(n: Int, noun: String): String = plural(n.toLong(), noun)

    /** `int(was.get('songs') or 0)`: a number's whole part, a text's integer, 0 for none. */
    private fun count(value: JsonElement?): Long {
        if (value == null || value is JsonNull || value !is JsonPrimitive) return 0
        if (value.isString) return PyInt.parse(value.content)?.toLong() ?: 0
        return when (value.content) {
            "true" -> 1
            "false" -> 0
            else -> PyInt.parse(value.content)?.toLong() ?: value.content.toDoubleOrNull()?.toLong() ?: 0
        }
    }
}
