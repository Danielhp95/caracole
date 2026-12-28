package io.github.danielhp95.caracole.server.routes

import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.library.Overrides
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.py.PyUnicode
import io.github.danielhp95.caracole.core.py.PyUrl
import io.github.danielhp95.caracole.server.PhoneParts
import io.github.danielhp95.caracole.server.http.GetAnswer
import io.github.danielhp95.caracole.server.http.LibraryName
import io.github.danielhp95.caracole.server.http.MessagePage
import io.github.danielhp95.caracole.server.http.Parts
import io.github.danielhp95.caracole.server.http.PostAnswer
import io.github.danielhp95.caracole.server.http.Refused
import io.github.danielhp95.caracole.server.http.Request
import io.github.danielhp95.caracole.server.http.Response
import io.github.danielhp95.caracole.server.http.Route
import io.github.danielhp95.caracole.server.http.RouteModule
import io.github.danielhp95.caracole.server.jobs.Command
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.JobCommands
import io.github.danielhp95.caracole.server.jobs.JobSpec
import io.github.danielhp95.caracole.server.jobs.Status
import io.github.danielhp95.caracole.server.lookups.Review
import io.github.danielhp95.caracole.server.routes.library.Answers
import io.github.danielhp95.caracole.server.routes.lookup.LookupForms
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import java.time.Instant

/**
 * An uncertain match reviewed on the phone (web/review_routes.py):
 *
 *     GET  /review?song=ID  a song in review's picker, on a page of its own
 *     POST /review          a song in review's answer, as `caracole review --song` writes it
 *
 * A pick from the picker is `caracole review --song "A - T" --pick ARTIST/SONG` (or `--none --seen ARTIST/SONG…`, or
 * `--drop`), queued and answered as a fetch is (to the page's script, its job; to a form, its line in the Requests
 * tab), never into the song's own request nor after its lookup (`join` false), and run by the phone's review runner
 * (ReviewRunner), which writes the answer and decides the song's match again. With Fetch it now, a pick is looked up
 * after it: the lookup Fetch now queues (`caracole get`), which matches the song, fetches it and makes its pages, in
 * place of caracole serve's `caracole fetch --song` and `render --song`, which the phone hasn't. The candidates the
 * page showed must be the song's now. Drop the review settles a song in review whatever its candidates are now, none at
 * all among them (the card of a review with no candidates posts it as a button). The picker is on the cards too (the
 * library page's script); a request that ended in a review leads to its page (the Requests tab's Pick the match), and
 * so does a song not found's line (Look in the index), which offers what `caracole search` finds for it.
 *
 * The page is the message page's frame, style and policy (MessagePage: no script, forms to the server alone), with the
 * phone's form token ([csrf]) and the library named as every page of the phone's names it ([libraryName]).
 * vectors/web/review.jsonl holds both routes to caracole serve's answers (ReviewReplay).
 */
class ReviewRoutes(val parts: PhoneParts, private val csrf: String,
                   private val libraryName: () -> String = { parts.config().libraryName.orEmpty() },
                   private val clock: () -> Instant = Instant::now) : RouteModule {
    override val routes: List<Route> = listOf(
        Route("GET", "/review", "a song in review's picker, on a page of its own (song)",
              get = GetAnswer { picker(it) }),
        Route("POST", "/review", "a song in review's answer, as caracole review --song writes it (song, pick, shown, " +
                                 "fetch)",
              post = PostAnswer { _, form -> review(form) }),
    )

    /** pages.Pick: a song in review and its candidates (library_page.review_choices), for the picker; with [search],
     * a song not found and what `caracole search` finds for it. [title] as the card shows it (clean_title); [identity],
     * the song's key, sent beside its id, which another song may have once this one is removed. */
    internal data class Pick(val songId: Long, val identity: String, val display: String, val title: String,
                             val artist: String, val choices: List<JsonObject>, val search: Boolean = false) {
        val refs: List<String> get() = choices.map { (it["ref"] as JsonPrimitive).content }
    }

    /** review_routes.picker: a song in review's picker, on a page of its own. */
    private fun picker(request: Request): Response {
        val asked = LookupForms.songId(PyUrl.query(request.target)["song"].orEmpty(), where = "address")
        val (song, overrides, pick) = parts.database.read { db ->
            val overrides = LookupForms.overrides(db)
            val song = LookupForms.song(db, asked)
            Triple(song, overrides, offer(db, song, overrides, search = true))
        }
        if (pick == null) LookupForms.notIgnored(song, overrides)
        if (pick == null && song.review) {
            throw Refused(409, NOTHING, "${song.display} has no candidates to pick. Drop the review on its card to " +
                                        "stop asking.", link = card(song))
        }
        if (pick == null) {
            throw Refused(409, NOTHING, "${song.display} needs no review. Nothing to pick.", link = card(song))
        }
        if (pick.choices.isEmpty()) {
            throw Refused(409, NOTHING, "Nothing close to ${song.display} in UG's catalogue.", link = card(song))
        }
        return MessagePage.answer(200, page(pick, csrf, LibraryName.phone(libraryName())))
    }

    /**
     * review_routes.review: a song in review's answer, from the picker, queued: `pick` a candidate's ARTIST/SONG,
     * looked up at once with `fetch`, or "none", which rejects the candidates `shown`. They must be the song's
     * candidates now; a song not found takes one of its search hits, the same way. Or "drop" ([DROP]), which drops the
     * review of a song in review whatever its candidates are now, `shown` unread, and fetches nothing. The song's own
     * request, if one waits or runs, goes first; one that gives this very answer is the answer's: tapped twice, the
     * library slow to come up.
     */
    private fun review(form: Map<String, String>): Response {
        val asked = LookupForms.songId(form["song"].orEmpty())
        val pick = Py.strip(form["pick"].orEmpty())
        val (song, overrides, offered) = parts.database.read { db ->
            val overrides = LookupForms.overrides(db)
            val song = LookupForms.song(db, asked).also { LookupForms.sameSong(it, form) }
            // A drop reads no offer: a song not found would run a search for nothing.
            Triple(song, overrides, if (pick == DROP) null else offer(db, song, overrides, search = true))
        }
        LookupForms.notIgnored(song, overrides)
        val given = JobCommands.reviewSteps(song.display, pick = pick.takeIf { it != NONE },
                                            seen = Py.split(form["shown"].orEmpty()), drop = pick == DROP).single().args
        fun gives(job: Job): Boolean = job.steps.any { it.args == given }
        parts.queue.snapshot().firstOrNull { it.active && it.key == song.key && gives(it) }
            ?.let { return queued(it) }  // its review may be settled by now, with nothing left to pick
        val (title, commands, fetch) = if (pick == DROP) {  // a song not found, or one matched since, has none to drop
            if (!song.review) throw noReviewNow(song)
            Triple("Drop the review of ${song.display}", JobCommands.reviewSteps(song.display, drop = true), false)
        } else {
            answer(song, offered, pick, form)
        }
        val spec = JobSpec(title = title, key = song.key,
                           kind = JobCommands.kindOf(song.key, commands.map { it.args }, emptyList()),
                           stages = emptyList(), display = song.display, join = false, commands = commands,
                           fetching = fetch)
        // Never into the song's own request, nor after its lookup: checked under the queue's lock.
        val (job, new) = parts.queue.submitOrRefuse(spec)
        if (!new && !gives(job)) {
            throw Refused(409, "Wait for its request",
                          "A request for ${song.display} is queued or running. Pick once it ends.",
                          link = "/${Status.detailsHref(job.id)}" to "See its request")
        }
        return queued(job)
    }

    private fun queued(job: Job): Response =
        Answers.queued(LookupForms.view(parts.database, parts.queue, parts.cards, job, clock()))

    /** review_routes._answer: a pick or None of these, checked against what the song offers now: the job's title, its
     * commands and whether it fetches. Refused when the song needs no review now, or the answer isn't one of what it
     * offers. */
    private fun answer(song: SongRow, offered: Pick?, pick: String,
                       form: Map<String, String>): Triple<String, List<Command>, Boolean> {
        if (offered == null) throw noReviewNow(song)
        val refs = offered.refs
        if (pick.isEmpty()) throw Refused(400, "No answer", "Pick a candidate, or None of these.")
        if (Py.split(form["shown"].orEmpty()) != refs || refs.isEmpty()) {
            throw Refused(409, "The candidates changed",
                          "${song.display} was matched again since this page loaded; its candidates changed. " +
                              "Reload and pick again.", link = "/review?song=${song.id}" to "Pick again")
        }
        if (pick == NONE && offered.search) {
            throw Refused(400, "Not an answer", "A song not found takes one of its search hits, or nothing.")
        }
        if (pick != NONE && pick !in refs) throw Refused(400, "Not a candidate", "$pick isn't one of its candidates.")
        if (pick == NONE) {
            return Triple("None of these for ${song.display}", JobCommands.reviewSteps(song.display, seen = refs),
                          false)
        }
        val fetch = form["fetch"] in FETCH
        var title = "Pick $pick for ${song.display}"
        var commands = JobCommands.reviewSteps(song.display, pick = pick)
        if (fetch) {  // the review matched it again already; the phone's lookup is its fetch
            title += ", and fetch"
            commands = commands + JobCommands.lookupSteps(song.artist, song.title)
        }
        return Triple(title, commands, fetch)
    }

    private fun noReviewNow(song: SongRow): Refused =
        Refused(409, NOTHING, "${song.display} needs no review now. Reload to see where it stands.", link = card(song))

    /** _card: where a page with nothing to pick leads: the song's card on the library page, which most come from. */
    private fun card(song: SongRow): Pair<String, String> = "/#song=${song.id}" to "Back to the song"

    /** review_routes._offer: what a song's picker offers: a review's candidates; for a song not found, with [search],
     * what `caracole search` finds for it, or without, no choices yet. Null for a song with nothing to pick: ignored,
     * settled, or a review without candidates. */
    private fun offer(db: Db, song: SongRow, overrides: Overrides, search: Boolean = false): Pick? {
        if (song.status == "ignored" || song.key in overrides.ignore) return null
        val title = Normalize.cleanTitle(song.title)
        if (song.review) {
            val choices = Review.choices(db, song)
            return if (choices.isNotEmpty()) Pick(song.id, song.key, song.display, title, song.artist, choices) else null
        }
        if (song.matchDecision != "not_found") return null
        val hits = if (search) Review.searchCandidates(db, song, overrides.reject[song.key].orEmpty()) else emptyList()
        return Pick(song.id, song.key, song.display, title, song.artist, Review.choices(db, song, hits), search = true)
    }

    internal companion object {
        private const val NOTHING = "Nothing to pick"
        private const val NONE = "none"
        private const val DROP = "drop"

        /** What None of these comes to: the computer's nightly run, which the phone says otherwise (PhoneWords). */
        const val KEEPS_LOOKING = "Keep looking for it each night"
        private val FETCH = setOf("1", "on", "yes")

        /** pages.review_page: which of Ultimate Guitar's songs a song in review is, on a page of its own: a tile a
         * candidate, whose press picks it and fetches its sheet, then "None of these" and "Stop asking", each posted to
         * `/review`. Or a song not found's, with what `caracole search` finds for it: nothing proposed those, so there is
         * nothing to turn down. Its × leads to the song's card. */
        fun page(pick: Pick, csrf: String, name: LibraryName): String {
            val tiles = pick.choices.map { c ->
                val ref = text(c, "ref")
                val said = listOf(text(c, "artist"), counted(text(c, "tabs"))).filter { it.isNotEmpty() }.joinToString(" · ")
                val get = "<button class=\"tile-get\" type=\"submit\" name=\"pick\" value=\"${Parts.esc(ref)}\" " +
                    "tabindex=\"-1\" aria-hidden=\"true\">${Parts.glyph("download")}</button>"
                Parts.tile("sheet", text(c, "title"), said, Parts.mark("UG", text(c, "href"),
                    "${text(c, "artist")} – ${text(c, "title")} on Ultimate Guitar, new tab") + get, submit = "pick" to ref)
            }
            val held = "${tiles.size} on Ultimate Guitar"
            val body = if (pick.search) {
                arrayOf(Parts.section("What comes closest", Parts.tiles(tiles), held = held),
                        Parts.lead("None matched closely. Tap one only if it's the song, and its sheet is fetched."))
            } else {
                arrayOf(Parts.section("Which one is it?", Parts.tiles(tiles), held = held),
                        Parts.lead("Tap the right one and its sheet is fetched."),
                        Parts.rows(Parts.row("search", "None of these", KEEPS_LOOKING, submit = "pick" to NONE),
                                   Parts.row("stop", "Stop asking", "No sheet for this song", submit = "pick" to DROP)))
            }
            val fields = listOf("csrf" to csrf, "song" to pick.songId.toString(), "identity" to pick.identity,
                                "shown" to pick.refs.joinToString(" "), "fetch" to "1")
            return MessagePage.html("Pick the match", Parts.who(pick.artist, pick.title) + "\n" +
                                                      Parts.form("/review", fields, *body), name,
                                    close = "/#song=${pick.songId}")
        }

        /** pages._COUNTED: how a type's tabs are said, one and more. */
        private val COUNTED = mapOf("Chords" to ("chords" to "{} chords"), "Tabs" to ("1 tab" to "{} tabs"),
                                    "Ukulele Chords" to ("ukulele" to "{} ukulele"))

        /** pages._counted: a candidate's tabs per type ("Chords ×2 · Tabs ×1", Review.choices'), as its tile says them:
         * "2 chords, 1 tab". */
        fun counted(tabs: String): String = tabs.split(" · ").filter { it.isNotEmpty() }.joinToString(", ") { part ->
            val kind = part.substringBeforeLast(" ×", "")
            val n = part.substringAfterLast(" ×")
            val lower = PyUnicode.lower(kind)
            val (one, more) = COUNTED[kind] ?: ("1 $lower" to "{} $lower")
            if (n == "1") one else more.replace("{}", n)
        }

        /** A choice's member as str() gives it ("" for none). */
        private fun text(c: JsonObject, name: String): String = (c[name] as? JsonPrimitive)?.contentOrNull.orEmpty()
    }
}
