package io.github.danielhp95.caracole.server.routes

import io.github.danielhp95.caracole.mirror.Mirror
import io.github.danielhp95.caracole.server.PhoneParts
import io.github.danielhp95.caracole.server.http.GetAnswer
import io.github.danielhp95.caracole.server.http.LibraryName
import io.github.danielhp95.caracole.server.http.PostAnswer
import io.github.danielhp95.caracole.server.http.Refused
import io.github.danielhp95.caracole.server.http.Response
import io.github.danielhp95.caracole.server.http.Route
import io.github.danielhp95.caracole.server.http.RouteModule
import io.github.danielhp95.caracole.server.jobs.Command
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.JobCommands
import io.github.danielhp95.caracole.server.jobs.JobSpec
import io.github.danielhp95.caracole.server.pages.Choices
import io.github.danielhp95.caracole.server.pages.HarmonicaAsked
import io.github.danielhp95.caracole.server.pages.HarmonicaPage
import io.github.danielhp95.caracole.server.routes.library.Answers
import io.github.danielhp95.caracole.server.routes.lookup.LookupForms
import io.github.danielhp95.caracole.core.py.PyUrl
import java.time.Instant

/**
 * A harmonica tab's readings chosen on the phone (web/harmonica_routes.py):
 *
 *     GET  /harmonica?page=&job=   the readings of the tab whose page `page` is (its library path, a
 *                           `harmonica-N.html` caracole wrote, the phone or the computer), each with a form that pins
 *                           it; then, with `&job=`, how it goes (HarmonicaPage)
 *     POST /harmonica/pin    Read it so: `caracole harmonica --tab=… --as=… [--symbol=…]` queued (`as`: a notation's
 *                           name, "legend", or a table as JSON), and back to the page
 *     POST /harmonica/clear  Back to caracole's guess: `caracole harmonica --tab=… --clear` queued
 *
 * A harmonica tab's page runs in a sandbox, so its Read as line links `GET /harmonica?page=…` (harptab.js, served), a
 * top-level navigation that carries the launch's cookie: a page of the server's own with no script, whose forms post
 * with the form token ([csrf]). Each post is one command, the phone's `harmonica` runner (HarmonicaRunner), queued
 * under a key of its own (jobs.READING, the song's key, the tab and the reading, then jobs.MINE), so it joins no
 * request of the song's, and the same reading asked twice is one job. Every refusal is harmonica_routes.py's, in its
 * words: a page that is no harmonica tab's page caracole wrote for a song of the library (404), a reading that is
 * none (400), the tab read so already or no pin to take out (409), and an ignored song.
 * vectors/web/harmonica_routes.jsonl holds each page and post to caracole serve's (ChoicesReplay). [jobOf] is the
 * queue's job by its id (a test's stand-in), [clock] the time a job's view is read at, [mirror] the copy of the
 * computer's pages, whose tabs are asked from as the phone's own are.
 */
class HarmonicaRoutes(val parts: PhoneParts, private val csrf: String,
                      private val jobOf: (Int) -> Job? = parts.queue::job,
                      private val clock: () -> Instant = Instant::now,
                      private val mirror: () -> Mirror? = { ExportRoutes.mirrorOf(parts.cards) }) : RouteModule {
    override val routes: List<Route> = listOf(
        Route("GET", "/harmonica", "$WHAT: the tab's readings (page), and how its request goes (job)",
              get = GetAnswer { page(it.target) }),
        Route("POST", "/harmonica/pin", "$WHAT: a reading pinned (page, as)", page = PAGE,
              post = PostAnswer { _, form -> post("pin", form) }),
        Route("POST", "/harmonica/clear", "$WHAT: back to caracole's guess (page)", page = PAGE,
              post = PostAnswer { _, form -> post("clear", form) }),
    )

    private fun name(): LibraryName = LibraryName.phone(parts.config().libraryName)

    /** harmonica_page: the page of `GET /harmonica?…`. */
    private fun page(target: String): Response {
        val params = Choices.query(target)
        val followed = Choices.job(params["job"], jobOf)  // before how the tab is read: VersionsRoutes.page says why
        val what = asked(params["page"].orEmpty())
        val job = followed?.takeIf { HarmonicaPage.ofPage(it, what) }  // another request's
        return HarmonicaPage.page(what, job, csrf, name())
    }

    private fun asked(page: String): HarmonicaAsked {
        val mirror = mirror()
        return parts.database.read { db ->
            HarmonicaPage.asked(db, { LookupForms.overrides(db) }, parts.store.libraryDir, page, mirror)
        }
    }

    /** harmonica_post: the command queued, and back to the page, which says how it goes. */
    private fun post(doing: String, form: Map<String, String>): Response {
        val asked = asked(form["page"].orEmpty())
        val spec = if (doing == "pin") HarmonicaPage.reading(form["as"].orEmpty()) else null
        val tabPage = asked.href to "Open the tab"
        if (doing == "pin" && spec == asked.pin) {
            throw Refused(409, "Nothing to do", "The tab is read that way already.", link = tabPage)
        }
        if (doing == "clear" && asked.pin == null) {
            throw Refused(409, "Nothing to do", "caracole chooses how to read it already.", link = tabPage)
        }
        asked.ignored?.let { throw Refused(409, "Ignored", it, link = tabPage) }
        val song = asked.song
        val (title, label, options) = HarmonicaPage.command(asked, spec)
        val commands = listOf(Command(label, listOf(HarmonicaPage.COMMAND, "--tab=${asked.tab.name}") + options +
                                             listOf("--", song.artist, song.title)))
        val key = HarmonicaPage.key(asked, spec)
        val job = parts.queue.submitOrRefuse(JobSpec(
            title = title, key = key, kind = JobCommands.kindOf(key, commands.map { it.args }, emptyList()),
            stages = emptyList(), display = song.display, songId = song.id, commands = commands,
        )).first
        val view = LookupForms.view(parts.database, parts.queue, parts.cards, job, clock())
        return Answers.queued(view, "/harmonica?" + PyUrl.urlencode(listOf("page" to asked.page, "job" to job.id.toString())))
    }

    private companion object {
        const val WHAT = "How a harmonica tab is read"
        const val PAGE = "the tab's page of readings"
    }
}
