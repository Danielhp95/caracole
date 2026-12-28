package io.github.danielhp95.caracole

import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.JobCommands
import io.github.danielhp95.caracole.server.jobs.JobViews
import io.github.danielhp95.caracole.server.jobs.PhoneKinds
import io.github.danielhp95.caracole.server.jobs.SongFacts
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.launch

/**
 * What keeps the phone's caracole working while its job queue has a job to do (a sync, an add, a removal, a lookup,
 * the site catalogues, the phone's pages, a backup): the line its foreground service ([SyncService]) says ([line]),
 * with how far it is where its job counts ([Shown.progress], the notification's bar), and that service started
 * ([start]) as the line comes.
 *
 * [busy] is the queue's `onBusy`, told under the queue's lock: it only sets a flag. While the queue is busy, the jobs
 * ([jobs], the queue's snapshot) are read again every [tickMs], so a job asked for while another runs (a sync while
 * the index merges, which tells no busy edge) has its line too. An index import (Phone.importIndex) has none: the
 * app queues none itself, the device tests and the e2e queue one to give the phone an index, and the service is
 * never started for one alone. The service stops itself once the line is gone. A lookup's line is the library page's: [facts] is what the
 * library knows of its song now (SongFacts.songOf, the app's database), so a song it has already is never said to be
 * added.
 */
internal class Working(
    private val jobs: () -> List<Job>,
    scope: CoroutineScope,
    private val start: () -> Unit,
    private val tickMs: Long = TICK_MS,
    private val facts: (Job) -> SongFacts? = { null },
) {
    private val busy = MutableStateFlow(false)
    private val said = MutableStateFlow<Shown?>(null)

    /** What the service's notification says now; null when nothing it keeps waits or runs. */
    val line: StateFlow<Shown?> = said

    /** What the notification says: what is happening ([title]: "Looking up Greensleeves", "Syncing with Daniel's
     * library"), where it is at ([text], the line), and how far its job is ([progress]: done and in all, as its stage
     * counts them), none where it doesn't count. */
    data class Shown(val title: String, val text: String, val progress: Pair<Double, Double>? = null)

    /** How many times the jobs were read: a test's clock. */
    @Volatile var ticks = 0
        private set

    /** The queue's `onBusy`: never blocks. */
    fun busy(now: Boolean) {
        busy.value = now
    }

    init {
        scope.launch {
            busy.collectLatest { now ->
                if (!now) {
                    said.value = null
                    return@collectLatest
                }
                while (true) {
                    val was = said.value
                    val line = shownOf(jobs(), facts)
                    said.value = line
                    ticks++
                    if (line != null && was == null) start()
                    delay(tickMs)
                }
            }
        }
    }

    companion object {
        const val TICK_MS = 1_000L

        /** How a sync with a computer is named (SyncRoutes'): "Sync with <its name>". */
        private const val SYNC_WITH = "Sync with "

        /** The kind of an index import, which the service isn't kept going for (Phone.importIndex). */
        private const val INDEX = "index"

        /** Whether [job] is a lookup (JobCommands.isLookup's commands: a song's, Fetch and Fetch again; its versions
         * kept; a site's index read, an artist's page or LaCuerda's own search). */
        fun isLookup(job: Job): Boolean = job.spec.commands.any { JobCommands.isLookup(it.args) }

        /** [shownOf]'s text alone. */
        fun lineOf(jobs: List<Job>, facts: (Job) -> SongFacts? = { null }): String? = shownOf(jobs, facts)?.text

        /**
         * What the notification says of [jobs] (a queue's snapshot): of the job that runs, else the first to run, of
         * those the service keeps going (every kind but an index import), and how many more wait after it; null when
         * none waits or runs. Of two that run, the one that isn't waiting for the other (its `waitingFor`: a long job
         * of the phone's own letting a lookup queued behind it go first, or the catalogues' import waiting for the job
         * that runs), so the shade moves with it rather than standing at the other's last words; of two that wait for
         * neither (the catalogues' download beside a redraw), the first asked for. Its title says what is happening,
         * its text where it is at, so that the shade moves as it goes:
         * - a lookup: "Looking up {its song or the page it reads}", the line the library page shows for it
         *   (JobViews.line with [facts], what the library knows of its song) and, of several stages, "step 2 of 9";
         * - one of the phone's own kinds (PhoneKinds: the site catalogues, the phone's pages, a backup…): its
         *   [PhoneKinds.Kind.doing], and the line the Journal and Settings say for it ("Downloading · 31 of 52 MB"),
         *   none before its stage says any;
         * - a sync: "Syncing with {its computer}" (a file's import "Syncing with a file from …"), its running stage
         *   and what that stage says ([doing]: "Copying the computer's pages · 120 of 640 pages");
         * - an add, a removal: "Adding {song}", "Removing {song}"; one waiting: "Waiting", its request.
         * A running job that has said nothing yet shows its title alone (no text); " · N waiting" ends the text, the
         * count alone ("2 waiting") where there is none. [Shown.progress] is the count the job's own stage says ([counted]), never one
         * read from a song's name.
         */
        fun shownOf(jobs: List<Job>, facts: (Job) -> SongFacts? = { null }): Shown? {
            val kept = jobs.filter { it.active && it.spec.kind != INDEX }.sortedBy { it.id }
            val running = kept.filter { it.state == Job.RUNNING }
            val job = running.firstOrNull { it.waitingFor == 0 } ?: running.firstOrNull() ?: kept.firstOrNull()
                ?: return null
            val more = kept.count { it.id != job.id && (it.state != Job.RUNNING || it.waitingFor > 0) }
            val waiting = if (more > 0) "$more waiting" else ""
            if (job.state != Job.RUNNING) return Shown("Waiting", listOf(what(job), waiting).filter { it.isNotEmpty() }.joinToString(" · "))
            val own = PhoneKinds.ALL[job.spec.kind]
            val (title, text, counts) = when {
                isLookup(job) -> Triple("Looking up ${job.display}",
                                        JobViews.line(job, facts = facts(job)).text + step(job), null)
                own != null -> {
                    val said = JobViews.line(job).text
                    val doing = PhoneKinds.fill(own.doing, "name" to job.display,
                                                "date" to (blank(job.display, own.display) ?: job.display))
                    // Before its stage says anything, JobViews says its stage's label ("Catalogues"): starting.
                    if (said == "${own.stage.second}") Triple(doing, "", null) else Triple(doing, said, said)
                }
                job.spec.kind == "sync" -> {
                    // "Sync with <its name>" or "Sync with a file from <its name>": "Syncing with …" either way
                    val title = if (job.display.startsWith(SYNC_WITH)) {
                        "Syncing with ${job.display.removePrefix(SYNC_WITH)}"
                    } else {
                        job.display
                    }
                    val stage = job.stages.firstOrNull { it.state == Job.RUNNING }
                    Triple(title, doing(job).orEmpty(), stage?.detail)
                }
                job.spec.kind == "add" -> Triple("Adding ${job.display}", doing(job).orEmpty(), null)
                job.spec.kind == "remove" -> Triple("Removing ${job.display}", doing(job).orEmpty(), null)
                else -> Triple(job.display, doing(job).orEmpty(), null)
            }
            return Shown(title, listOf(text, waiting).filter { it.isNotEmpty() }.joinToString(" · "), counts?.let(::counted))
        }

        /** " · step 2 of 9": the running stage's place among a lookup's stages, where it has more than one. */
        private fun step(job: Job): String {
            val at = job.stages.indexOfFirst { it.state == Job.RUNNING }
            return if (at < 0 || job.stages.size < 2) "" else " · step ${at + 1} of ${job.stages.size}"
        }

        /** The text [template]'s one `{…}` blank stands for in [line] ("3 Dec 2026" of "The library of {date}"), or null
         * where [line] isn't [template] filled. */
        private fun blank(line: String, template: String): String? {
            val open = template.indexOf('{')
            val close = template.indexOf('}', open + 1)
            if (open < 0 || close < 0) return null
            val before = template.substring(0, open)
            val after = template.substring(close + 1)
            if (line.length < before.length + after.length || !line.startsWith(before) || !line.endsWith(after)) return null
            return line.substring(before.length, line.length - after.length)
        }

        /** What a sync's running stage is doing: its label, and what it says ("Copying the computer's pages · 120 of
         * 640 pages"), or its label alone while it says nothing; none while no stage runs. The notification
         * and the library screen's line of an unattended sync say it alike. */
        fun doing(job: Job): String? {
            val stage = job.stages.firstOrNull { it.state == Job.RUNNING } ?: return null
            return if (stage.detail.isBlank()) "${stage.label}" else "${stage.label} · ${stage.detail}"
        }

        /**
         * The count a stage's words say, its last "N of M" ("Downloading · 31 of 52 MB", "1,204 of 10,428", "1.2 of
         * 2.5 GB") where [COUNT] finds one, as done and in all; none for none, for nothing in all, or for more done
         * than there is.
         */
        fun counted(said: String): Pair<Double, Double>? {
            val last = COUNT.findAll(said).lastOrNull() ?: return null
            val done = last.groupValues[1].replace(",", "").toDoubleOrNull() ?: return null
            val all = last.groupValues[2].replace(",", "").toDoubleOrNull() ?: return null
            return if (all > 0 && done <= all) done to all else null
        }

        /** "N of M", each a number as the phone's lines write one (digits grouped by commas, tenths after a point), at
         * the start of what a stage says or right after its " · ", and words of their own after it (a space, a stop,
         * "…", "·", or the line's end): never the digits of a name it says ("Filing Top 10 of 2020 (2).gp5",
         * "Filing Live 1 of 2 - Song.gp5"). */
        private val COUNT = Regex("(?:^|· )([0-9][0-9,]*(?:[.][0-9]+)?) of ([0-9][0-9,]*(?:[.][0-9]+)?)" +
                                  "(?=$|[\\s…·),;:]|[.](?:$|\\s))")

        /** A job named as a request: "Sync with Daniel's library", "Add Estopa - Tu calorro", a lookup by its title
         * ("Fetch Estopa - Tu calorro", "Search LaCuerda for “corazón”"). */
        private fun what(job: Job): String = when {
            isLookup(job) -> job.spec.title
            job.spec.kind == "add" -> "Add ${job.display}"
            job.spec.kind == "remove" -> "Remove ${job.display}"
            else -> job.display
        }
    }
}
