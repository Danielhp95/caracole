package io.github.danielhp95.caracole.server.jobs

import io.github.danielhp95.caracole.core.index.Stamps
import io.github.danielhp95.caracole.core.py.PyFormat
import io.github.danielhp95.caracole.core.web.Dates
import io.github.danielhp95.caracole.core.youtube.Choose
import io.github.danielhp95.caracole.core.youtube.YouTubeData
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import java.time.Duration
import java.time.Instant
import java.time.ZoneId
import java.time.ZonedDateTime

/**
 * web/feed.py on the phone: the library page's Requests tab, as data, every request the queue remembers as
 * library_assets/requests.js draws it (`GET /requests.json`, RequestsRoutes). vectors/web/requests.jsonl holds it to
 * Python's answers, byte for byte (RequestsReplay).
 *
 * Under **Needs you**, newest first, the finished requests that failed and still offer a next step, until a later request
 * for the same thing (its key) is done; then, in place of its day's. Under **Now**, the request that runs, with how long ago it started, its line and its steps (the chips the library
 * page draws under a song's line), and those queued under it in order ("Queued · next", "Queued · 2nd"), each with
 * Cancel (`POST /jobs/cancel`); then the finished ones, newest first under **Today** and **Earlier** (by when each
 * ended, in the phone's time zone), each with its outcome (a word in its tone, a reason, its next step and the one
 * beside it), a lookup's or a sheet from a YouTube video's steps as it left them, right after the reason
 * (Outcomes.listsSteps: one that started), and when it ended ("3 Dec, 14:05": core.web.Dates, stamps.said). A next step is a link (`href`) or a form the tab posts
 * with the form token (`post` and its `fields`); the ones that are the request's way on are `primary` ([PRIMARY]).
 *
 * Every request says what it is about (`about`: [about], whose mark the tab draws) and, for a song's, the song as data
 * (`song`: its artist and its title, as its command, its request or the library names them, never split out of its
 * display). It keeps what it ran (`output`): its title and when it was asked for ("3 Dec, 14:05", in the phone's
 * zone), a lookup's stages, each with its state and why, and each command it ran with
 * its state; what each command printed (`lines`) only for the requests the tab has opened. A request that stopped only
 * because its song needs a pick first says so ("Waits for a pick") rather than failed, and a song not found in the
 * offline index gets what `caracole search` finds for it as a next step when its outcome has none that leads there.
 *
 * What feed.py works out of the job and its song (its line, its chips, its outcome) the caller gives, as
 * jobs_routes.requests_json does: [feed]'s `lines` (Status), `steps` (Outcomes.steps of the running request and of
 * each over one Outcomes.listsSteps takes, with its song's facts) and `outcomes` (Outcomes.outcome of each over, with
 * its song's facts and id). Where one isn't given, Feed works it out of the job alone, as feed.py does: a request over
 * with a line and no outcome, Outcomes' outcome of that line; the running one, or one over whose steps are listed,
 * with no steps, Outcomes.steps with no facts; a request over with neither line nor outcome says its state.
 */
object Feed {
    /** The label of the Output's step of what a request of the phone's own said ([said]). */
    const val SAID = "What it said"

    val STATE_TEXT: Map<String, String> = linkedMapOf(
        "queued" to "Queued", "running" to "Running", "done" to "Done", "failed" to "Failed", "waiting" to "Waiting",
        "skipped" to "Skipped", "cancelled" to "Cancelled", "interrupted" to "Cut short",
    )

    /** The next steps that are the request's way on; the others (Try again, Ask by name…) are plain buttons. */
    val PRIMARY: Set<String> = setOf("Open", "Pick", "Fetch from there", "Open songbook", "Search the catalogue")
    const val SEARCH = "Search the catalogue"

    /** feed.py's words of the videos a search answered, none of which fits its song. */
    const val NO_VIDEOS = "YouTube answered with no videos."
    const val ONE_VIDEO = "YouTube answered with one video, and it doesn't fit."
    const val SOME_VIDEOS = "YouTube answered with {n} videos, and none fits."
    const val USE_VIDEO = "Use this one"

    /** What `caracole fetch --song` says of a song that needs review first (commands/fetch.py). */
    private const val NEEDS_REVIEW = "needs review first"
    const val PICK_STAGE = "Not fetched: its UG sheet waits for the match. Pick it, with Fetch ticked, and we fetch it " +
        "then."
    const val PICK_STEP = "Not fetched: caracole fetch waits for the match. Pick it, with Fetch ticked, and we fetch " +
        "it then."

    private val GROUPS = listOf("Needs you", "Now", "Today", "Earlier")

    /** What a request of commands is about, by how its key begins (feed.ABOUT); a sync's is told by its command, any
     * other is a song's. */
    private val ABOUT: List<Pair<String, String>> = listOf(
        JobCommands.REMOVING to "remove", JobCommands.SONGBOOK to "songbook", JobCommands.LYRICS_SEARCH to "lyrics",
        JobCommands.LYRICS_PICK to "lyrics", JobCommands.LYRICS_CLEAR to "lyrics", JobCommands.TRANSCRIBE to "lyrics",
        JobCommands.YOUTUBE_SHEET to "sheet", JobCommands.AUDIO_SHEET to "sheet", JobCommands.AUDIO_KEEP to "sheet",
        JobCommands.AUDIO_REMOVE to "sheet", JobCommands.EXPORTING to "sheet", JobCommands.READING to "sheet",
        "pages:" to "pages",
    ) + JobCommands.INDEX_READS.map { it to "search" }

    /** What the phone's own requests (of no command) are about, by their kind. */
    private val OWN_ABOUT: Map<String, String> = mapOf(
        "sync" to "sync", "peer-push" to "sync", Status.INDEX_MERGE_KIND to "sync", "index" to "sync",
        "remove" to "remove", PhoneKinds.RENDER.kind to "pages", PhoneKinds.REDRAW.kind to "pages",
        PhoneKinds.CATALOGUES.kind to "download", PhoneKinds.MODELS.kind to "download",
        PhoneKinds.INBOX.kind to "file", PhoneKinds.BACKUP.kind to "file", PhoneKinds.RESTORE.kind to "file",
        PhoneKinds.TAKE_IN.kind to "file",
    )

    /** The commands whose words are a song's artist and title. */
    private val NAMES_ITS_SONG = setOf("add", "get", "versions")

    /** pages.Pick, as feed.py reads it: the song a finished request waits for a pick of, and whether its pick is what
     * `caracole search` finds (a song not found) rather than a review's candidates. */
    data class Pick(val songId: Long, val search: Boolean = false)

    /**
     * Every request remembered ([jobs], newest first), as the tab draws it: `active`, how many wait or run (the tab's
     * count), and `groups`, Needs you, Now, Today and Earlier, each that has a request, with its `requests`.
     *
     * [lines] are Status's, by job id; [outcomes] each finished one's (Outcomes.outcome; else read from its line);
     * [steps] the chips of the running one and of each over one Outcomes.listsSteps takes (Outcomes.steps; else the
     * job's alone), any other's never drawn; [picks] the songs of finished requests that wait for a pick now, by song
     * key; [songs], the artist and title of each one's song in the library, by job id, for one whose command doesn't
     * name them apart; [opened], the requests whose output comes with what each command printed; [now], the answer's time; [zone],
     * the phone's, whose days Today and Earlier are and whose clock the times are shown on; [printed], a line a command
     * printed as the phone says it (PhoneWords.printed), else as it is.
     */
    fun feed(jobs: List<Job>, lines: Map<Int, Line>, outcomes: Map<Int, Outcome> = emptyMap(),
             steps: Map<Int, List<Chip>> = emptyMap(), picks: Map<String, Pick> = emptyMap(),
             songs: Map<Int, Pair<String, String>> = emptyMap(), opened: Set<Int> = emptySet(), now: Instant = Instant.now(),
             zone: ZoneId = ZoneId.systemDefault(), printed: (Job, String) -> String = { _, line -> line }): JsonObject {
        val pending = waitingPicks(jobs, picks)
        val active = jobs.filter { it.active }.sortedWith(compareBy({ it.state != Job.RUNNING }, { it.id }))
        val queued = active.filter { it.state == Job.QUEUED }
        val groups = GROUPS.associateWith { ArrayList<JsonObject>() }
        for (job in active) {
            val shown = if (job.state == Job.RUNNING) running(job, lines[job.id], steps[job.id] ?: Outcomes.steps(job), now)
                        else queued(job, queued.indexOf(job) + 1)
            groups.getValue("Now") += plus(plus(shown, about(job, songs[job.id])), "output" to output(job, opened = job.id in opened, now, zone, printed))
        }
        val today = now.atZone(zone).toLocalDate()
        val over = jobs.filter { !it.active }.sortedWith(
            compareByDescending<Job> { it.finishedAt ?: it.queuedAt }.thenByDescending { it.id })
        val ends = over.associate { job -> job.id to (outcomes[job.id] ?: lines[job.id]?.let { Outcomes.outcome(job, it) }) }
        val done = HashMap<String, Int>()  // the newest request of each thing that is done
        for (job in over) {
            if (job.state == Job.DONE && ends[job.id]?.tone != Job.FAILED) done[job.key] = maxOf(job.id, done[job.key] ?: 0)
        }
        for (job in over) {
            val ended = (job.finishedAt ?: job.queuedAt).atZone(zone)
            val pick = pending[job.id]
            val picking = pick != null && waitsForPick(job, pick)
            val said = ends[job.id]
            val chips = if (Outcomes.listsSteps(job)) steps[job.id] ?: Outcomes.steps(job) else null
            val shown = finished(job, said, ended, pick, chips, now, zone)
            val needs = (said?.tone ?: job.state) == Job.FAILED && "actions" in shown && (done[job.key] ?: 0) < job.id
            val group = if (needs) "Needs you" else if (ended.toLocalDate() == today) "Today" else "Earlier"
            groups.getValue(group) += plus(plus(shown, about(job, songs[job.id])),
                                           "output" to output(job, opened = job.id in opened, now, zone, printed, picking = picking))
        }
        return JsonObject(linkedMapOf(
            "active" to JsonPrimitive(jobs.count { it.active }),
            "groups" to JsonArray(groups.filterValues { it.isNotEmpty() }.map { (name, requests) ->
                JsonObject(linkedMapOf("name" to JsonPrimitive(name), "requests" to JsonArray(requests)))
            }),
        ))
    }

    /** The request that runs: its song, how long ago it started, its line, and its steps. */
    private fun running(job: Job, line: Line?, chips: List<Chip>, now: Instant): JsonObject {
        val shown = head(job, Job.RUNNING, line?.text ?: STATE_TEXT.getValue(Job.RUNNING))
        job.startedAt?.let { shown["ago"] = JsonPrimitive("started ${ago(it, now)}") }
        shown["steps"] = JsonArray(chips.map(Chip::asJson))
        return JsonObject(shown)
    }

    /** A request that waits: its place ("Queued · next", "Queued · 3rd") and Cancel, which takes it out of the queue. */
    private fun queued(job: Job, place: Int): JsonObject {
        val shown = head(job, Job.QUEUED, "Queued · ${ordinal(place)}")
        shown["actions"] = JsonArray(listOf(JsonObject(linkedMapOf(
            "label" to JsonPrimitive("Cancel"), "post" to JsonPrimitive("/jobs/cancel"),
            "fields" to JsonObject(mapOf("job" to JsonPrimitive(job.id.toString()))),
            "aria" to JsonPrimitive("Cancel ${job.display}"), "primary" to JsonPrimitive(false),
        ))))
        return JsonObject(shown)
    }

    /** A finished request: its outcome in a word, the reason, its steps as it left them ([chips]: null for a request
     * whose steps aren't listed), its next steps and when it ended ("3 Dec, 14:05", today's too: Dates.said). */
    private fun finished(job: Job, said: Outcome?, ended: ZonedDateTime, pick: Pick?, chips: List<Chip>?,
                         now: Instant, zone: ZoneId): JsonObject {
        val shown: LinkedHashMap<String, JsonElement>
        val actions = ArrayList<JsonObject>()
        if (said == null) {
            shown = head(job, job.state, STATE_TEXT[job.state] ?: job.state)
        } else {
            shown = head(job, said.tone, said.word)
            if (said.reason.isNotEmpty()) shown["reason"] = JsonPrimitive(said.reason)
            action(said.action)?.let(actions::add)
            action(said.also, primary = false)?.let(actions::add)
        }
        if (chips != null) shown["steps"] = JsonArray(chips.map(Chip::asJson))
        job.videos?.let { shown["videos"] = videos(job, it) }
        if (pick != null && pick.search) {  // a song the index didn't match: what caracole search finds, if not there
            val href = "/review?song=${pick.songId}"
            if (actions.none { (it["href"] as? JsonPrimitive)?.contentOrNull == href }) {
                actions += JsonObject(linkedMapOf("label" to JsonPrimitive(SEARCH), "href" to JsonPrimitive(href),
                                                  "primary" to JsonPrimitive(false)))
            }
        }
        if (actions.isNotEmpty()) shown["actions"] = JsonArray(actions)
        shown["when"] = JsonObject(linkedMapOf(
            "stamp" to JsonPrimitive(Stamps.of(ended.toInstant())),
            "text" to JsonPrimitive(Dates.said(ended.toInstant(), now, zone)),
        ))
        return JsonObject(shown)
    }

    /** The videos YouTube answered a sheet's search with, none of which fits (feed._videos): what is said of them, and
     * each with its address, made of its id, why it was refused and its Use this one. */
    private fun videos(job: Job, videos: List<Choose.Refused>): JsonObject {
        val said = when (videos.size) {
            0 -> NO_VIDEOS
            1 -> ONE_VIDEO
            else -> SOME_VIDEOS.replace("{n}", videos.size.toString())
        }
        val song = job.songId?.takeIf { job.key.startsWith(JobCommands.YOUTUBE_SHEET) }
        return JsonObject(linkedMapOf("said" to JsonPrimitive(said), "found" to JsonArray(videos.map { video ->
            val href = YouTubeData.read().watchUrl(video.id)
            val title = video.title.ifEmpty { href }
            val entry = linkedMapOf<String, JsonElement>(
                "title" to JsonPrimitive(title), "channel" to JsonPrimitive(video.channel),
                "length" to JsonPrimitive(video.length), "why" to JsonPrimitive(video.why), "href" to JsonPrimitive(href))
            if (song != null) entry["action"] = JsonObject(linkedMapOf(
                "label" to JsonPrimitive(USE_VIDEO), "post" to JsonPrimitive("/youtube"),
                "fields" to JsonObject(linkedMapOf(
                    "song" to JsonPrimitive(song.toString()), "youtube" to JsonPrimitive(href),
                    "identity" to JsonPrimitive(job.key.removePrefix(JobCommands.YOUTUBE_SHEET)))),
                "aria" to JsonPrimitive("$USE_VIDEO: $title"), "primary" to JsonPrimitive(false)))
            JsonObject(entry)
        })))
    }

    private fun head(job: Job, tone: String, text: String): LinkedHashMap<String, JsonElement> = linkedMapOf(
        "id" to JsonPrimitive(job.id), "display" to JsonPrimitive(job.display), "state" to JsonPrimitive(job.state),
        "says" to JsonObject(linkedMapOf("tone" to JsonPrimitive(tone), "text" to JsonPrimitive(text))),
    )

    /** What a request is about (`about`: "song", "sync", or [ABOUT]'s and [OWN_ABOUT]'s) and the song it names
     * (`song`: its artist and title apart, its command's words or its request's, else [song], the library's), none for
     * one of no song's (feed._about). */
    private fun about(job: Job, song: Pair<String, String>?): JsonObject {
        val own = if (job.steps.isEmpty()) OWN_ABOUT[job.spec.kind] else null
        val about = own ?: if (Status.peerKind(job.steps) != null) "sync"
                           else ABOUT.firstOrNull { job.key.startsWith(it.first) }?.second ?: "song"
        val words = job.steps.firstNotNullOfOrNull { step ->
            if (step.args.firstOrNull() !in NAMES_ITS_SONG || "--" !in step.args) null
            else step.args.drop(step.args.indexOf("--") + 1).takeIf { it.size == 2 }?.let { it[0] to it[1] }
        }
        val named = words ?: job.spec.song?.let { it.artist to it.title } ?: song
        val shown = linkedMapOf<String, JsonElement>("about" to JsonPrimitive(about))
        if (named != null) {
            shown["song"] = JsonObject(linkedMapOf("artist" to JsonPrimitive(named.first),
                                                   "title" to JsonPrimitive(named.second)))
        }
        return JsonObject(shown)
    }

    /** A next step as the tab draws it: a link, or a form it posts with the form token; null for none. [primary]:
     * drawn as the request's way on when it is one ([PRIMARY]). Its fields are a dict: a name given twice keeps its
     * first place and its last value. */
    private fun action(a: Action?, primary: Boolean = true): JsonObject? {
        if (a == null) return null
        val post = a.post
        val href = a.href
        if (post == null && href == null) return null
        val shown = linkedMapOf<String, JsonElement>("label" to JsonPrimitive(a.label),
                                                     "primary" to JsonPrimitive(primary && a.label in PRIMARY))
        if (post != null) {
            val fields = LinkedHashMap<String, JsonElement>()
            for ((name, field) in a.fields) fields[name] = JsonPrimitive(field)
            shown["post"] = JsonPrimitive(post)
            shown["fields"] = JsonObject(fields)
        } else {
            shown["href"] = JsonPrimitive(href)
        }
        return JsonObject(shown)
    }

    /** What the request ran: its title and when it was asked for, a lookup's stages, and each command with how it
     * went; [opened], what each printed. [picking]: it stopped only because the song needs a pick first. */
    private fun output(job: Job, opened: Boolean, now: Instant, zone: ZoneId, printed: (Job, String) -> String,
                       picking: Boolean = false): JsonObject {
        val meta = StringBuilder("${job.title} · asked ${Dates.said(job.queuedAt, now, zone)}")
        if (job.note.isNotEmpty()) meta.append(" · ${job.note}")
        job.secondsToSheet?.let { meta.append(" · sheet readable after ${PyFormat.fixed(it, 1)} s") }
        return JsonObject(linkedMapOf(
            "meta" to JsonPrimitive(meta.toString()),
            "opened" to JsonPrimitive(opened),
            "stages" to JsonArray(job.stages.map {
                stage(it, picking = picking && it.name == "sheet" && it.state == Job.SKIPPED)
            }),
            "steps" to JsonArray(job.steps.map { step(it, opened, picking = picking && it.state == Job.FAILED) { printed(job, it) } } +
                                 listOfNotNull(said(job, opened))),
        ))
    }

    /** What a request of the phone's own said as it ran (JobContext.say with no step: what a sync or an import took
     * and gave, and its units left as they were, each with its why, SyncRoutes.said), as one more step of its Output, [SAID] its label: where the
     * Journal holds what the Wi-Fi line's "the Journal says why" names. None for a request that said nothing, or of
     * commands (caracole serve's alike: feed.py has no such step). */
    private fun said(job: Job, opened: Boolean): JsonObject? {
        if (job.steps.isNotEmpty() || job.said.isEmpty()) return null
        val shown = linkedMapOf<String, JsonElement>("label" to JsonPrimitive(SAID), "badge" to badge(job.state, false))
        if (opened) shown["lines"] = JsonArray(job.said.map(::JsonPrimitive))
        return JsonObject(shown)
    }

    private fun stage(stage: Stage, picking: Boolean): JsonObject {
        val shown = linkedMapOf<String, JsonElement>("label" to JsonPrimitive(stage.label),
                                                     "badge" to badge(stage.state, picking))
        if (picking) shown["note"] = JsonPrimitive(PICK_STAGE)
        if (stage.detail.isNotEmpty()) shown["detail"] = JsonPrimitive(stage.detail)
        return JsonObject(shown)
    }

    private fun step(step: Step, opened: Boolean, picking: Boolean, printed: (String) -> String): JsonObject {
        val shown = linkedMapOf<String, JsonElement>("label" to JsonPrimitive(step.label),
                                                     "badge" to badge(step.state, picking))
        if (picking) shown["note"] = JsonPrimitive(PICK_STEP)
        if (opened) {
            val earlier = if (step.dropped != 0) listOf("… ${step.dropped} earlier lines") else emptyList()
            shown["lines"] = JsonArray((earlier + step.output.map(printed)).map(::JsonPrimitive))
        }
        return JsonObject(shown)
    }

    private fun badge(state: String, picking: Boolean): JsonObject =
        if (picking) JsonObject(linkedMapOf("tone" to JsonPrimitive("review"), "text" to JsonPrimitive("Waits for a pick")))
        else JsonObject(linkedMapOf("tone" to JsonPrimitive(state), "text" to JsonPrimitive(STATE_TEXT[state] ?: state)))

    /** feed._ago: how long ago, in whole seconds (cut toward zero, never below 0), minutes or hours. */
    fun ago(then: Instant, now: Instant): String {
        val micros = Duration.between(then, now).let { it.seconds * 1_000_000 + it.nano / 1_000 }
        val seconds = maxOf(0L, micros / 1_000_000)
        return when {
            seconds < 60 -> "$seconds s ago"
            seconds < 3600 -> "${seconds / 60} min ago"
            else -> "${seconds / 3600} h ago"
        }
    }

    /** feed._ordinal: a queued request's place: "next", then "2nd", "3rd", "4th"… */
    fun ordinal(n: Long): String {
        if (n <= 1) return "next"
        val suffix = if (Math.floorMod(n, 100L) in 10..20) "th"
                     else when (Math.floorMod(n, 10L)) { 1L -> "st"; 2L -> "nd"; 3L -> "rd"; else -> "th" }
        return "$n$suffix"
    }

    private fun ordinal(n: Int): String = ordinal(n.toLong())

    /** The newest finished request of each song that waits for a pick now, and its song's pick. */
    private fun waitingPicks(jobs: List<Job>, picks: Map<String, Pick>): Map<Int, Pick> {
        val pending = HashMap<Int, Pick>()
        val seen = HashSet<String>()
        for (job in jobs) {  // newest first
            if (!seen.add(job.key)) continue
            val pick = picks[job.key]
            if (!job.active && pick != null) pending[job.id] = pick
        }
        return pending
    }

    /** Whether a finished request stopped only because its song needs a pick first: the one step that failed is its
     * `caracole fetch --song`, which refused the song as needing review, or, for a lookup, its sheet stage was
     * skipped; and the song has a picker ([pick], not a search's). */
    private fun waitsForPick(job: Job, pick: Pick?): Boolean {
        if (pick == null || pick.search) return false
        if (job.stages.isNotEmpty()) {
            return job.state == Job.DONE && job.stages.any { it.name == "sheet" && it.state == Job.SKIPPED }
        }
        if (job.state != Job.FAILED) return false
        val failed = job.steps.filter { it.state == Job.FAILED }
        return failed.size == 1 && failed[0].args.firstOrNull() == "fetch" && failed[0].output.any { NEEDS_REVIEW in it }
    }

    private fun plus(shown: JsonObject, more: JsonObject): JsonObject = JsonObject(LinkedHashMap(shown).apply { putAll(more) })

    private fun plus(shown: JsonObject, member: Pair<String, JsonElement>): JsonObject =
        JsonObject(LinkedHashMap(shown).apply { put(member.first, member.second) })

}

