package io.github.danielhp95.caracole.server.routes

import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.server.http.Body
import io.github.danielhp95.caracole.server.http.PostAnswer
import io.github.danielhp95.caracole.server.http.Refused
import io.github.danielhp95.caracole.server.http.Response
import io.github.danielhp95.caracole.server.http.Route
import io.github.danielhp95.caracole.server.http.RouteModule
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.JobQueue
import io.github.danielhp95.caracole.server.jobs.QueueFull
import io.github.danielhp95.caracole.server.page.SongCards
import io.github.danielhp95.caracole.server.routes.library.Answers
import io.github.danielhp95.caracole.server.routes.lookup.LookupForms
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.time.Instant

/**
 * The library page's answers to the sheets' design question (pages_routes.py on the phone; PagesDesign): the page asks
 * at its foot while its data's `server.redraw` says so (library.js), and
 *
 *     POST /pages/redraw    Redraw: the design taken, every song's pages owed and the render job queued ([redraw]:
 *                           Phone.redrawPages), the job's view the answer, its progress in the Journal
 *     POST /pages/not-now   Not now: the design declined noted ([notNow]: Phone.keepPages), the pages left as they are
 *
 * Not now writes its one record at once: the phone has no lock to wait for (the computer queues `caracole render
 * --not-now`, as caracole serve writes no record itself). Settings' Redraw sheets is [redraw] too.
 */
class PagesRoutes(val database: Database, val queue: JobQueue, val cards: SongCards, private val redraw: () -> Job,
                  private val notNow: () -> Unit) : RouteModule {
    override val routes: List<Route> = listOf(
        Route("POST", "/pages/redraw", "the sheets redrawn", post = PostAnswer { _, _ -> redrawn() }),
        Route("POST", "/pages/not-now", "the sheets kept as they are", post = PostAnswer { _, _ -> kept() }),
    )

    /** A full queue is refused, 503: the design is taken all the same and the pages owed, for the next start's job. */
    private fun redrawn(): Response {
        val job = try {
            redraw()
        } catch (_: QueueFull) {
            throw Refused(503, "The queue is full", "The sheets are redrawn at the app's next start, or ask again once " +
                "the queue empties.")
        }
        return Answers.queued(LookupForms.view(database, queue, cards, job, Instant.now()))
    }

    private fun kept(): Response {
        notNow()
        return Response(303, Body.Empty, mutableListOf("Location" to "/"), JsonObject(mapOf("kept" to JsonPrimitive(true))))
    }
}
