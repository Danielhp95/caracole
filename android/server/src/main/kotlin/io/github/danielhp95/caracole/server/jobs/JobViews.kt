package io.github.danielhp95.caracole.server.jobs

import io.github.danielhp95.caracole.core.py.PyInt
import io.github.danielhp95.caracole.core.py.PyRegex
import io.github.danielhp95.caracole.core.py.PyText
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.time.Instant

/**
 * jobs_routes.view on the phone: a job as `/jobs.json` gives it to the library page's script, which follows it on a
 * song's line, or in the Sync tab (sync.js), exactly as it follows caracole serve's. Every record of
 * vectors/web/job_views*.jsonl, Python's view of the same job, is what this answers (JobViewsReplay).
 *
 * A job of commands (a lookup, a sheet's versions, a site's index read, a songbook's change, a review's answer, a
 * harmonica tab's reading, Make this my version, a removal, a pull…) is read as caracole serve reads it: its line is
 * Status's (status.job_line, with no to-do page), a lookup's steps and count Outcomes.progress', a sync's or a take's
 * stages its steps and what it took, gave and left its outcome (jobs_routes.peer_outcome).
 *
 * A job of the phone's own (a run, no command) is read as Shape says, its view as milestone 3 made it:
 * - `kind` is what it is about, as the page reads it: an add is a song's ("song"), a removal "remove", a sync
 *   "sync", an index import "index" (the phone's alone), PhoneKinds' their own;
 * - a sync, a take, an index import and a merge are staged ([STAGED]): their stages are their steps, each named as
 *   the Requests tab names it ([stepName]), with `count` null and, once over, their `outcome` (§5.3);
 * - its line once done is its JobSpec's [JobSpec.doneLine] when it has one ("Added · fetched
 *   tonight"); an index import says "Merged" or "Nothing newer"; PhoneKinds' say their table's words, the ones
 *   their run filled in as their stage's detail (§5.3's table: "Remaking pages · 3 of 10", "Pages remade · 12
 *   songs", "Not filed: why").
 * - `details` is the request's output in the Requests tab (`#tab=requests&job=N`), but a sync's, which the Sync tab
 *   shows (`#tab=sync`).
 *
 * A request queued behind a long job of the phone's own that runs now ([behind]: the catalogues, a sync, an index
 * import, the render job…, the queue's one worker running it first) says which and how far it has got, the phone's
 * alone (Python never queues one): "Queued · after the site catalogues (Importing · Ultimate Guitar · 600,000 of
 * 1,521,145 tabs)", "Queued · after backing up the library", "Queued · 2 requests ahead, now the sync (Updating the
 * indexes · Downloading the computer's indexes · 120 of 274 MB)" ([queuedBehind]). While that job lets the lookups
 * queued go first, it waits for none. It says so wherever its line is given [behind]: /jobs.json's views and the
 * page's controls ([view] with the queue), the Requests tab's lines and Try again's view (RequestsRoutes), and
 * Settings' line of the catalogues' job; the notification names the job that runs (Working).
 */
object JobViews {
    const val REQUESTS = Status.REQUESTS
    const val SYNC_TAB = "#tab=sync"
    const val REMOVING = JobCommands.REMOVING  // a removal's key: the song's key after it

    /** The page's kind of each JobSpec.kind of the phone's own (none here: the same word). */
    private val KINDS = mapOf("add" to "song")

    /** The phone's own kinds whose view carries its stages, its count and its outcome (§5.3's shape). */
    internal val STAGED = setOf("sync", "peer-push", "index", Status.INDEX_MERGE_KIND)

    /** The kinds whose outcome is what they took, gave and left (jobs_routes.peer_outcome). */
    private val SYNCS = setOf("sync", "peer-push")

    /** The phone's index import's running line (its "merge" stage), apart from another caracole's index pages merged. */
    private const val INDEX_LINE = "Merging the computer's catalogues"

    /** `caracole peer sync`'s, `take`'s and `import`'s agree stage, done: how many units the libraries agree on (an
     * import's with ", N kept here" after it, jobs_routes._AGREED). */
    private val AGREED = PyRegex.compile("""^(\d+) units? the libraries agree on(?:, \d+ kept here)?$""")

    /** The job's output in the library page's Requests tab, open (status.py's details_href). */
    fun detailsHref(id: Int): String = Status.detailsHref(id)

    /** The page's kind of a job (jobs_routes.view's `kind`). */
    fun kindOf(job: Job): String = kindOf(Shape(job))

    private fun kindOf(shape: Shape): String {
        val job = shape.job
        if (shape.own) return KINDS[job.spec.kind] ?: job.spec.kind
        val key = job.key
        return shape.peer ?: when {
            key.startsWith(JobCommands.REMOVING) -> "remove"
            key.startsWith(JobCommands.EXPORTING) || key.startsWith(JobCommands.READING) -> "export"
            Status.songbookOf(key) != null -> "songbook"
            else -> "song"
        }
    }

    /** [view] with the jobs before a queued one counted in [queue], the job of the phone's own it waits [behind]
     * there, and its song the one the job knows. */
    fun view(job: Job, queue: JobQueue, card: JsonObject? = null, songbooks: JsonObject? = null,
             facts: SongFacts? = null, songbookPage: String? = null, now: Instant = Instant.now()): JsonObject =
        view(job, queue.ahead(job),
             (card?.get("id") as? JsonPrimitive)?.content?.toLongOrNull() ?: job.songId, card, songbooks, facts,
             songbookPage, now, behind = behind(job, queue.snapshot()))

    /**
     * A job as `/jobs.json` gives it; [ahead], the jobs waiting or running before a queued one; [songId], the song it
     * is about as the library has it now (jobs_routes.song_of, SongFacts.songOf), or null; [card], its song's card
     * as the page draws it now, for a job over ([SongCards]); [songbooks], the Songbooks tab's data as it is now;
     * [facts], what the library knows of its song (SongFacts.songOf); [songbookPage], a songbook's change's page;
     * [now], the time it is asked at, for a lookup's steps (Outcomes.progress: none for its first second).
     */
    fun view(job: Job, ahead: Int, songId: Long?, card: JsonObject? = null, songbooks: JsonObject? = null,
             facts: SongFacts? = null, songbookPage: String? = null, now: Instant = Instant.now(),
             behind: Job? = null): JsonObject {
        val shape = Shape(job)
        val kind = kindOf(shape)
        val line = line(shape, ahead, facts, songbookPage, behind)
        val shown = if (kind == "song") Status.songLine(line) else line
        val seen = linkedMapOf<String, JsonElement>(
            "id" to JsonPrimitive(job.id),
            "display" to JsonPrimitive(job.display),
            "songId" to (songId?.let(::JsonPrimitive) ?: JsonNull),
            "kind" to JsonPrimitive(kind),
            "state" to JsonPrimitive(job.state),
            "fetching" to JsonPrimitive(job.fetching),
            "line" to shown.asJson(),
            "details" to JsonPrimitive(if (kind == "sync") SYNC_TAB else detailsHref(job.id)),
        )
        // One sayer a sync: the unattended one's end is the app's to say (sync.js says nothing of it at the foot).
        if (job.spec.appSays) seen["appSays"] = JsonPrimitive(true)
        val staged = if (shape.own) kind in STAGED else shape.peer in listOf("sync", "peer-push", Status.INDEX_MERGE_KIND)
        if (staged) {
            seen["steps"] = JsonArray(job.stages.map { stage ->
                JsonObject(linkedMapOf("name" to JsonPrimitive(stage.name),
                                       "label" to JsonPrimitive(stepName(kind, stage)),
                                       "state" to JsonPrimitive(stage.state), "detail" to JsonPrimitive(stage.detail)))
            })
            seen["count"] = JsonNull
            seen["outcome"] = if (shape.own) ownOutcome(job, kind) else if (kind in SYNCS) peerOutcome(shape) else JsonNull
        }
        if (kind == PhoneKinds.REDRAW.kind || kind == PhoneKinds.CATALOGUES.kind) seen.putAll(howFar(job))
        if (shown != line && line.link != null) seen["sheet"] = JsonPrimitive(line.link.second)
        if (kind == "song") seen.putAll(Outcomes.progress(shape, line, facts, now))
        val songbook = if (shape.own) null else Status.songbookOf(job.key)
        val identified = if (shape.own) kind == "song" || kind == "remove" else songbook == null
        if (songId != null && identified) seen["identity"] = JsonPrimitive(Status.songKeyOf(job.key))
        if (songbook != null) seen["songbook"] = songbook.asJson()
        if (songbooks != null) seen["songbooks"] = songbooks
        if (card != null) seen["card"] = card
        return JsonObject(seen)
    }

    /**
     * How far a Redraw or the site catalogues' job has got, as the library page shows it in its row (after.js): its
     * one step, `steps`, with `done` of `total` as numbers (its stage's [Stage.done] and [Stage.total]: the sheets, as
     * jobs_routes.redraw_progress gives caracole serve's Redraw; the download's bytes, then the import's Ultimate
     * Guitar tabs; null while it counts nothing), the step in hand (`at`), and a Redraw's count in words, `count`,
     * "120 of 312" (null before it counts any, and for the catalogues, whose line says theirs).
     */
    private fun howFar(job: Job): Map<String, JsonElement> {
        val redraw = job.spec.kind == PhoneKinds.REDRAW.kind
        val (name, label) = PhoneKinds.ALL.getValue(job.spec.kind).stage
        val stage = job.stages.firstOrNull { it.name == name }
        val done = stage?.done
        val total = stage?.total
        val count = if (redraw && done != null && total != null) "${grouped(done)} of ${grouped(total)}" else null
        return linkedMapOf(
            "steps" to JsonArray(listOf(JsonObject(linkedMapOf(
                "name" to JsonPrimitive(if (redraw) "Sheets" else label),
                "state" to JsonPrimitive(stage?.state ?: Job.WAITING),
                "done" to (done?.let(::JsonPrimitive) ?: JsonNull), "total" to (total?.let(::JsonPrimitive) ?: JsonNull),
            )))),
            "at" to JsonPrimitive(0),
            "count" to (count?.let(::JsonPrimitive) ?: JsonNull),
        )
    }

    /** Python's `f"{n:,}"` of a count: its digits in threes, by commas. */
    private fun grouped(n: Long): String {
        val digits = n.toString()
        return digits.mapIndexed { i, c -> if (i > 0 && (digits.length - i) % 3 == 0 && c != '-') ",$c" else "$c" }
            .joinToString("")
    }

    /** What a staged job of the phone's own did, once over: its outcome as its run set it (a sync's or a take's, if
     * it set none before it ended, nothing taken, given or left); null while it waits or runs. */
    private fun ownOutcome(job: Job, kind: String): JsonElement {
        if (job.active) return JsonNull
        job.outcome?.let { return it }
        if (kind !in SYNCS) return JsonNull
        return JsonObject(linkedMapOf("taken" to JsonArray(emptyList()), "given" to JsonArray(emptyList()),
                                      "left" to JsonArray(emptyList()), "agreed" to JsonNull,
                                      "indexed" to JsonArray(emptyList())))
    }

    /** jobs_routes.peer_outcome: what a sync or a take of commands did, once over, from the units it said. */
    private fun peerOutcome(job: Shape): JsonElement {
        if (job.job.active) return JsonNull
        val agree = job.stages.firstOrNull { it.name == "agree" && it.state == Job.DONE }
        val count = agree?.let { AGREED.find(PyText.strip(it.detail)) }
        fun ids(said: String) = JsonArray(job.units.filter { it.outcome == said }.map { JsonPrimitive(it.id) })
        return JsonObject(linkedMapOf(
            "taken" to ids("taken"), "given" to ids("given"),
            "left" to JsonArray(Status.changesLeft(job.units).map {
                JsonArray(listOf(JsonPrimitive(it.id), JsonPrimitive(it.why)))
            }),
            "agreed" to (count?.let { PyInt.parse(it.groupValues[1]) }?.let(::JsonPrimitive) ?: JsonNull),
            "indexed" to JsonArray(emptyList()),
        ))
    }

    /** The job's line (status.py's job_line, the phone's own kinds as the class says); [ahead], the jobs before a
     * queued one, and [behind], the job of the phone's own it waits behind ([behind]'s); [facts], what the library
     * knows of its song; [songbookPage], a songbook's change's page. */
    fun line(job: Job, ahead: Int = 0, facts: SongFacts? = null, songbookPage: String? = null, behind: Job? = null): Line =
        line(Shape(job), ahead, facts, songbookPage, behind)

    private fun line(shape: Shape, ahead: Int, facts: SongFacts?, songbookPage: String?, behind: Job? = null): Line {
        if (shape.job.state == Job.QUEUED && behind != null) return Line("queued", queuedBehind(ahead, behind))
        if (shape.own) ownLine(shape)?.let { return it }
        return Status.line(shape, facts, ahead, songbookPage, todo = null)
    }

    /**
     * The job of the phone's own a queued [job] waits behind among [jobs] (the queue's snapshot): one it waits for
     * (JobQueue.waitsFor) that runs now, staged (a PhoneKinds' kind's, a sync's, an index import's: one that says how
     * far it has got), and not letting the lookups queued go first meanwhile (JobQueue's yield: `waitingFor`), the
     * first queued of two (a sync's: the catalogues that download, a redraw); null for none, and for a job that isn't
     * queued.
     */
    fun behind(job: Job, jobs: List<Job>): Job? {
        if (job.state != Job.QUEUED) return null
        return jobs.filter { JobQueue.waitsFor(job, it) && it.state == Job.RUNNING && it.waitingFor == 0 && Shape(it).staged }
            .minByOrNull { it.id }
    }

    /** "Queued · after …", or with others ahead "Queued · 3 requests ahead, now …": what [behind] is doing as
     * [doing] words it. */
    internal fun queuedBehind(ahead: Int, behind: Job): String {
        if (behind.spec.kind == PhoneKinds.CATALOGUES.kind) return behindCatalogues(ahead, behind)
        val doing = doing(behind)
        return if (ahead <= 1) "Queued · after $doing" else "Queued · $ahead requests ahead, now $doing"
    }

    /**
     * A request queued behind the site catalogues' import: what it waits for, never the import's own count of tabs
     * (every row of GitHub's file, which the request has no part in), but its share, from the stage's done and total
     * ([Stage.done]), left out while there is none: "Queued · waits for the site catalogues to finish importing
     * (79 %)"; with others ahead, "Queued · 2 requests ahead, now the site catalogues importing (79 %)"; the job
     * having said nothing yet, its name alone as ever. A sync, which waits from its download on (JobQueue.waitsFor),
     * says "downloading" while it runs beside the queue's worker.
     */
    private fun behindCatalogues(ahead: Int, behind: Job): String {
        val stage = behind.stages.firstOrNull { it.state == Job.RUNNING }
        val said = !stage?.detail.isNullOrEmpty()
        val done = stage?.done
        val total = stage?.total
        val share = if (done != null && total != null && total > 0) " (${(done * 100 + total / 2) / total} %)" else ""
        val name = named(behind)
        val doing = if (behind.beside) "downloading" else "importing"
        return when {
            !said -> if (ahead <= 1) "Queued · after $name" else "Queued · $ahead requests ahead, now $name"
            ahead <= 1 -> "Queued · waits for $name to finish $doing$share"
            else -> "Queued · $ahead requests ahead, now $name $doing$share"
        }
    }

    /** The phone's kinds that count as they go ("{doing}", "{done} of {total}"): named, their count after. */
    private val COUNTING = setOf(PhoneKinds.RENDER.kind, PhoneKinds.REDRAW.kind)

    /**
     * What a running job of the phone's own is doing, as a queued line says it, each thing once: a kind that counts its
     * name and what its line says, "the site catalogues (Importing · …)", "the phone's pages (Remaking pages · 3 of
     * 10)", its name alone before it has said anything; any other of PhoneKinds' its line alone, its first letter
     * small, "backing up the library", "filing song.gp5"; a sync "the sync" and its running stage's line and words, "(Updating
     * the indexes · Downloading …)", a long stage's words once (its line says them: Status.LONG_STAGES); an index
     * import its name, and its words when it says any.
     */
    private fun doing(job: Job): String {
        val stage = job.stages.firstOrNull { it.state == Job.RUNNING }
        val words = stage?.detail.orEmpty()
        val line = line(Shape(job), 0, null, null).text
        return when (job.spec.kind) {
            in COUNTING -> named(job) + if (words.isEmpty()) "" else " ($line)"
            in PhoneKinds.ALL -> small(line)
            // a long stage's line says its words already (Status.LONG_STAGES): once
            "sync" -> "the sync ($line" +
                (if (stage == null || words.isEmpty() || Status.doing(stage)) "" else " · $words") + ")"
            else -> named(job) + if (words.isEmpty()) "" else " ($words)"
        }
    }

    /** A job of the phone's own by its display, its first word a small letter where it is "The" or "A" ("the site
     * catalogues", "the computer's index"). */
    private fun named(job: Job): String {
        val display = job.display
        return when {
            display.startsWith("The ") || display.startsWith("A ") -> small(display)
            else -> display
        }
    }

    /** [text] with its first letter, an ASCII capital, a small one (no case mapping of the JDK's: ForbiddenApis). */
    private fun small(text: String): String =
        if (text.isNotEmpty() && text[0] in 'A'..'Z') (text[0] + 32) + text.substring(1) else text

    /** The words of the phone's own kinds where they are not caracole serve's; null where they are. */
    private fun ownLine(shape: Shape): Line? {
        val job = shape.job
        val details = detailsHref(job.id)
        PhoneKinds.ALL[job.spec.kind]?.let { return phoneLine(job, it, details) }
        if (job.state == Job.RUNNING && job.spec.kind == "index") {
            return Line("running", Status.stageLine(job.stages, lines = Status.STAGE_LINES + ("merge" to INDEX_LINE)))
        }
        if (job.state != Job.DONE) return null
        job.spec.doneLine?.let { return Line(if (job.spec.kind == "remove") "removed" else "added", it) }
        if (job.spec.kind == "index") {
            return Line("added", if ((job.outcome?.get("changed") as? JsonPrimitive)?.content == "true") "Merged"
                                 else "Nothing newer")
        }
        return null
    }

    /** A job of PhoneKinds' (§5.3's table): while it runs, its stage's words, else its kind's running line (its
     * stage's label while that has blanks to fill); once done, its stage's words, else its kind's; failed, its failed
     * stage's words, else its error line's; a done line in the kind's second way to end ([PhoneKinds.Kind.otherwise],
     * one of its [PhoneKinds.Kind.formerly] words, or one of its other waits, [PhoneKinds.Kind.pauses], its blanks
     * filled: [PhoneKinds.fits]) is a wait. */
    private fun phoneLine(job: Job, kind: PhoneKinds.Kind, details: String): Line? {
        val stage = job.stages.firstOrNull { it.name == kind.stage.first }
        return when (job.state) {
            Job.RUNNING -> {
                val said = stage?.detail?.takeIf { stage.state == Job.RUNNING && it.isNotEmpty() }
                Line("running", said ?: if ('{' in kind.running) "${kind.stage.second}" else kind.running)
            }
            Job.DONE -> {
                val said = stage?.detail?.takeIf { it.isNotEmpty() } ?: kind.done.takeIf { '{' !in it } ?: "Done"
                val waits = kind.waits(said)
                if (waits) Line("waiting", said, details = details) else Line("ready", said)
            }
            Job.FAILED -> Line("failed", Status.stageFailure(job.stages) ?: Status.failure(Shape(job).steps),
                               details = details)
            else -> null
        }
    }

    /** A staged job's step's name, as outcome.py's PEER_STEPS names it: the phone's index import keeps its stage's
     * label ("Merging the index"), and PhoneKinds' too. */
    internal fun stepName(kind: String, stage: Stage): String = when {
        kind in PhoneKinds.ALL -> stage.label
        kind == "index" && stage.name == "merge" -> stage.label
        else -> Outcomes.PEER_STEPS[stage.name] ?: stage.label
    }
}
