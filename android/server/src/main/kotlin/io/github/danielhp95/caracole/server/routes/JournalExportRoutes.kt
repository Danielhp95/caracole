package io.github.danielhp95.caracole.server.routes

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.debug.DebugRecords
import io.github.danielhp95.caracole.core.library.Overrides
import io.github.danielhp95.caracole.core.library.OverridesStore
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.py.PyUnicode
import io.github.danielhp95.caracole.core.py.PyUrl
import io.github.danielhp95.caracole.core.sync.SyncEngine
import io.github.danielhp95.caracole.core.web.DownloadNames
import io.github.danielhp95.caracole.server.http.Body
import io.github.danielhp95.caracole.server.http.DocumentAnswer
import io.github.danielhp95.caracole.server.http.GetAnswer
import io.github.danielhp95.caracole.server.http.Refused
import io.github.danielhp95.caracole.server.http.Response
import io.github.danielhp95.caracole.server.http.Route
import io.github.danielhp95.caracole.server.http.RouteModule
import io.github.danielhp95.caracole.server.jobs.DebugExport
import io.github.danielhp95.caracole.server.jobs.JobQueue
import io.github.danielhp95.caracole.mirror.ServerAddress
import io.github.danielhp95.caracole.server.routes.library.Answers
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.security.MessageDigest
import java.security.SecureRandom
import java.time.Instant

/**
 * web/journal_export_routes.py on the phone: the Journal's debugging files (DebugExport), the whole Journal's ("Export
 * for debugging", at the Journal tab's head) and one request's ("Export this request", in its Output):
 *
 *     POST /journal/export      a file made now (JSON `{"job": N}`, or `{}` for the whole Journal's), kept in memory
 *                               for its one GET: `{"export", "name", "size"}`; 404 a request the Journal doesn't hold,
 *                               400 a `job` that isn't one
 *     GET  /api/journal/export?export=   that file, an attachment by its name, sent once (404 after, and an hour on;
 *                               a HEAD, which would spend its one GET, 405);
 *                               the app hands it to Android's share sheet as the sync's export (Exports)
 *
 * Making one is a read (one read of the database, no request to any site, nothing written); the file holds no secret:
 * [secrets] (the form token, the launch's secret, the computer's address as the phone keeps it, in each of its
 * [addressForms]) are put out of every string of it. One file waits at a time. [journal] is the Journal as it draws
 * it (RequestsRoutes.journal); [caracole] caracole's version and [app] the app's whole versionName; [now] the clock.
 */
class JournalExportRoutes(
    val queue: JobQueue, val database: Database, val config: () -> PhoneConfig,
    val journal: (List<io.github.danielhp95.caracole.server.jobs.Job>, Set<Int>) -> JsonObject,
    val caracole: String, val app: String, val secrets: () -> List<String>,
    val now: () -> Instant = { Instant.now() }, val monotonic: () -> Long = { System.nanoTime() },
) : RouteModule {
    override val routes: List<Route> = listOf(
        Route("POST", "/journal/export", "a debugging file of the Journal or of a request, for its one download",
              body = Route.JSON, document = DocumentAnswer { _, doc -> make(doc) }),
        Route("GET", "/api/journal/export", "a debugging file, sent once", get = GetAnswer { request ->
            if (request.method == "HEAD") Response(405, Body.Empty, mutableListOf("Allow" to "GET"))
            else download(params(request.target)["export"].orEmpty())
        }),
    )

    private class Made(val id: String, val name: String, val data: ByteArray, val at: Long)

    private var made: Made? = null
    private val lock = Any()
    private val random = SecureRandom()

    /** `POST /journal/export`: the whole Journal's file, or the request's `job` names, made now and kept for its one
     * GET. */
    private fun make(doc: Any): Response {
        val asked = doc as? JsonObject ?: throw Refused(400, NOT_EXPORTED, NOT_A_JOB)
        val given = asked["job"]
        val jobId = when {
            given == null || given is kotlinx.serialization.json.JsonNull -> null
            given is JsonPrimitive && !given.isString && given.content != "true" && given.content != "false" ->
                given.content.toIntOrNull() ?: throw Refused(400, NOT_EXPORTED, NOT_A_JOB)
            else -> throw Refused(400, NOT_EXPORTED, NOT_A_JOB)
        }
        val jobs = queue.snapshot()
        val job = jobId?.let { id -> jobs.firstOrNull { it.id == id } ?: throw Refused(404, NOT_EXPORTED, NO_SUCH) }
        val at = now()
        val drawn = DebugExport.entries(journal(jobs, jobs.map { it.id }.toSet()))
        val file = database.read { db ->
            val top = DebugExport.head(db, at, "phone", caracole, app)
            val cfg = config()
            val sites = DebugRecords.sites(db, { cfg.provider(it).enabled }, at)
            val books = DebugRecords.library(db)
            if (job == null) {
                DebugExport.journalFile(top, sites, books, jobs.map { Triple(it, DebugExport.kindOf(it), drawn[it.id]) })
            } else {
                val row = DebugExport.songRow(db, job)
                val entries = row?.let { OverridesStore.songEntries(db, it.key) } ?: JsonObject(emptyMap())
                val urls = Overrides.read(db).artistUrl
                DebugExport.requestFile(top, sites, books, job, DebugExport.kindOf(job), drawn[job.id],
                                        DebugRecords.song(db, row, entries), DebugRecords.known(db, row, urls))
            }
        }
        val data = DebugExport.dumps(file, secrets())
        val id = ByteArray(8).also(random::nextBytes).joinToString("") { "%02x".format(it) }
        val name = DebugExport.fileName(at, jobId)
        synchronized(lock) { made = Made(id, name, data, monotonic()) }
        return Answers.json(JsonObject(linkedMapOf("export" to JsonPrimitive(id), "name" to JsonPrimitive(name),
                                                   "size" to JsonPrimitive(data.size))))
    }

    /** `GET /api/journal/export`: the file [id] names, once; 404 for one sent, an hour old or never made. */
    private fun download(id: String): Response {
        val found = synchronized(lock) {
            val m = made
            if (m == null || !ID.matches(id) || !MessageDigest.isEqual(m.id.toByteArray(), id.toByteArray())) null
            else m.also { made = null }
        }
        if (found == null || monotonic() - found.at > KEEP_NANOS) {
            return Answers.json(JsonObject(mapOf("error" to JsonPrimitive(GONE))), 404)
        }
        return Response(200, Body.Bytes(found.data), mutableListOf(
            "Content-Type" to "application/json; charset=utf-8",
            "Content-Disposition" to DownloadNames.contentDisposition(found.name)))
    }

    private fun params(target: String): Map<String, String> = try {
        PyUrl.parseQs(PyUrl.urlsplit(target).query, keepBlank = true, maxFields = 10).mapValues { it.value.first() }
    } catch (e: PyUrl.Invalid) {
        emptyMap()
    }

    companion object {
        const val NOT_EXPORTED = "Not exported"
        const val GONE = "No such file here: it was sent once already, or made more than an hour ago, or caracole " +
            "serve restarted. Export again."
        const val NO_SUCH = "The Journal no longer holds that request."
        const val NOT_A_JOB = "Which request? {\"job\": <its number>}, or {} for the whole Journal."
        private const val KEEP_NANOS = 3_600_000_000_000L
        private val ID = Regex("[0-9a-f]{16}")

        /**
         * The computer's address [typed] as Settings keeps it, in every form a message may say it in, the longest
         * first: as typed, as caracole asks it (SyncEngine.peerAddress: `http://` added, no trailing `/`), as the
         * mirror does (ServerAddress: its scheme lower-cased, any path dropped), and its host and port alone (a
         * host with no port is left as a part of the others, never cut out of every word); none for none.
         */
        fun addressForms(typed: String?): List<String> {
            val text = Py.strip(typed.orEmpty())
            if (text.isEmpty()) return emptyList()
            val forms = linkedSetOf(text, text.trimEnd('/'))
            runCatching { SyncEngine.peerAddress(text) }.getOrNull()?.let(forms::add)
            runCatching { ServerAddress.parse(text).toString() }.getOrNull()?.let { asked ->
                forms.add(asked)
                val hostPort = asked.substringAfter("://")
                if (':' in hostPort) forms.add(hostPort)
            }
            for (form in forms.toList()) forms.add(PyUnicode.lower(form))
            return forms.filter { it.isNotEmpty() }.sortedByDescending { it.length }
        }
    }
}
