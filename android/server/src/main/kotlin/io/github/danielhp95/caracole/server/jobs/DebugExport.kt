package io.github.danielhp95.caracole.server.jobs

import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.debug.DebugRecords
import io.github.danielhp95.caracole.core.index.Stamps
import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.viewer.render.PagesDesign
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.time.Instant

/**
 * web/debug_export.py on the phone, to the byte (tests/conformance/vectors/web/debug_export.jsonl): the Journal's two
 * debugging files, the whole Journal's ([journalFile]) and one request's ([requestFile]), JSON with one space a level
 * of indent, keys in the order written, the head first ([head]: `format`, `made`, `side` "phone", `caracole`, `app`
 * the app's whole versionName, `schema`, `keys`, `design`), then `sites` and `library` (core.debug's DebugRecords),
 * then each request's `request` (what it is, what was asked, its state and times, and the Journal's own drawing of it,
 * Feed's) and `asks` (what it asked the sites: Job.asks), and a request's own file its `song` and `known`.
 *
 * [dumps] puts each secret (the form token, the launch's secret, the computer's address as the phone keeps it) out of
 * every string of a file. Nothing here reads more than it is given: the route (JournalExportRoutes) reads.
 */
object DebugExport {
    const val FORMAT = 1
    const val SECRET_SAID = "[left out]"
    const val JOURNAL_ACTION = "Export for debugging"
    const val REQUEST_ACTION = "Export this request"

    /** `caracole-journal-<day>.json`, or `caracole-request-<id>-<day>.json`: the day in UTC. */
    fun fileName(made: Instant, jobId: Int?): String {
        val day = Stamps.of(made).substring(0, 10)
        return if (jobId == null) "caracole-journal-$day.json" else "caracole-request-$jobId-$day.json"
    }

    /** debug_export.head: the file's format, when and where it was made, and with what. */
    fun head(db: Db, made: Instant, side: String, caracole: String, app: String?): JsonObject = obj(
        "format" to JsonPrimitive(FORMAT), "made" to JsonPrimitive(Stamps.of(made)), "side" to JsonPrimitive(side),
        "caracole" to JsonPrimitive(caracole), "app" to (app?.let(::JsonPrimitive) ?: JsonNull),
        "schema" to JsonPrimitive(Database.SCHEMA_VERSION), "keys" to JsonPrimitive(Normalize.KEY_VERSION),
        "design" to obj("code" to JsonPrimitive(PagesDesign.VERSION), "accepted" to JsonPrimitive(PagesDesign.design(db))),
    )

    /** debug_export.kind_of: its first command's name, else (a run of the phone's own) its kind. */
    fun kindOf(job: Job): String = job.steps.firstOrNull()?.args?.firstOrNull() ?: job.spec.kind

    /** debug_export.asked: a command's name, its options (`--name=value` a value, `--flag` true) and its words. */
    fun asked(args: List<String>): JsonObject {
        val options = LinkedHashMap<String, JsonElement>()
        val words = ArrayList<JsonElement>()
        var optionsEnd = false
        for (arg in args.drop(1)) {
            when {
                !optionsEnd && arg == "--" -> optionsEnd = true
                !optionsEnd && arg.startsWith("--") -> {
                    val rest = arg.substring(2)
                    val eq = rest.indexOf('=')
                    if (eq >= 0) options[rest.substring(0, eq)] = JsonPrimitive(rest.substring(eq + 1))
                    else options[rest] = JsonPrimitive(true)
                }
                else -> words += JsonPrimitive(arg)
            }
        }
        return obj("command" to JsonPrimitive(args.firstOrNull().orEmpty()), "options" to JsonObject(options),
                   "words" to JsonArray(words))
    }

    /** debug_export.request: what it is, what was asked, its state and times, and how the Journal draws it ([entry];
     * null for one it no longer holds). */
    fun request(job: Job, kind: String, entry: JsonElement?): JsonObject = obj(
        "id" to JsonPrimitive(job.id), "kind" to JsonPrimitive(kind), "title" to JsonPrimitive(job.title),
        "display" to JsonPrimitive(job.display), "asked" to JsonArray(job.steps.map { asked(it.args) }),
        "state" to JsonPrimitive(job.state), "queued_at" to Job.stamp(job.queuedAt),
        "started_at" to Job.stamp(job.startedAt), "finished_at" to Job.stamp(job.finishedAt),
        "journal" to (entry ?: JsonNull),
    )

    /** debug_export.asks: `said`, each site's count of requests `sent` and answers read from the `cached` copy in the
     * order first asked, each ask, and how many were counted alone. */
    fun asks(job: Job): JsonObject {
        val each = job.asks.orEmpty()
        val count = LinkedHashMap<String, IntArray>()
        for (ask in each) count.getOrPut(ask.site) { IntArray(2) }[if (ask.cached) 1 else 0]++
        return obj("said" to JsonPrimitive(job.asks != null),
                   "count" to JsonObject(count.mapValuesTo(LinkedHashMap()) { (_, n) ->
                       obj("sent" to JsonPrimitive(n[0]), "cached" to JsonPrimitive(n[1]))
                   }),
                   "each" to JsonArray(each.map(JobHistory::askJson)), "dropped" to JsonPrimitive(job.asksDropped))
    }

    /** debug_export.entries: Feed's answer, each request by its id. */
    fun entries(feed: JsonObject): Map<Int, JsonObject> {
        val found = LinkedHashMap<Int, JsonObject>()
        for (group in (feed["groups"] as? JsonArray).orEmpty()) {
            for (r in ((group as? JsonObject)?.get("requests") as? JsonArray).orEmpty()) {
                val request = r as? JsonObject ?: continue
                val id = (request["id"] as? JsonPrimitive)?.content?.toIntOrNull() ?: continue
                found[id] = request
            }
        }
        return found
    }

    /** debug_export.journal_file: the head ([top]), the sites, the library, and each of [requests] (newest first: the
     * job, its kind, its drawing), its `request` and `asks`. */
    fun journalFile(top: JsonObject, sites: JsonArray, library: JsonObject,
                    requests: List<Triple<Job, String, JsonElement?>>): JsonObject = JsonObject(LinkedHashMap(top).apply {
        put("sites", sites)
        put("library", library)
        put("requests", JsonArray(requests.map { (job, kind, entry) ->
            obj("request" to request(job, kind, entry), "asks" to asks(job))
        }))
    })

    /** debug_export.request_file: the head, the sites and the library, then its `request`, `asks`, `song` and
     * `known`. */
    fun requestFile(top: JsonObject, sites: JsonArray, library: JsonObject, job: Job, kind: String, entry: JsonElement?,
                    song: JsonElement, known: JsonElement): JsonObject = JsonObject(LinkedHashMap(top).apply {
        put("sites", sites)
        put("library", library)
        put("request", request(job, kind, entry))
        put("asks", asks(job))
        put("song", song)
        put("known", known)
    })

    /** debug_export.song_row: the song [job] names, by the id it said, else by the song's identity key in its key
     * (JobCommands.songKeyOf: a sheet's from YouTube or an audio file, a transcription's, a lyrics pick's or clear's
     * have theirs after a prefix), as one that ended before it said its song's id. */
    fun songRow(db: Db, job: Job): DebugRecords.SongRecord? =
        DebugRecords.songRow(db, job.songId, JobCommands.songKeyOf(job.key))

    /** debug_export.dumps: [doc] with each of [secrets] put out of every string, as JSON (UTF-8). */
    fun dumps(doc: JsonObject, secrets: List<String>): ByteArray {
        val kept = secrets.filter { it.isNotEmpty() }
        return (PyJson.dumps(without(doc, kept), indent = 1, ensureAscii = false) + "\n").toByteArray(Charsets.UTF_8)
    }

    private fun without(value: JsonElement, secrets: List<String>): JsonElement = when (value) {
        is JsonObject -> JsonObject(value.entries.associateTo(LinkedHashMap()) { (k, v) -> cut(k, secrets) to without(v, secrets) })
        is JsonArray -> JsonArray(value.map { without(it, secrets) })
        is JsonPrimitive -> if (value.isString) JsonPrimitive(cut(value.content, secrets)) else value
        else -> value
    }

    private fun cut(text: String, secrets: List<String>): String =
        secrets.fold(text) { said, secret -> said.replace(secret, SECRET_SAID) }

    private fun obj(vararg members: Pair<String, JsonElement>): JsonObject = JsonObject(linkedMapOf(*members))
}
