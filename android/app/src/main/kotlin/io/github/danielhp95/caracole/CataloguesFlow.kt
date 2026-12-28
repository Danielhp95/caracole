package io.github.danielhp95.caracole

import android.app.Activity
import android.app.AlertDialog
import io.github.danielhp95.caracole.server.Phone
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.JobQueue
import io.github.danielhp95.caracole.server.jobs.JobViews
import io.github.danielhp95.caracole.server.lookups.CataloguesRunner
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.JsonObject

/**
 * The site catalogues' download as a screen asks it (Settings' row, the library page's Download), one way for
 * both: the job queued ([download]: the go-ahead on a metered network with `meteredOk`), its line said as it goes
 * ([say]: "Downloading · 31 of 52 MB"), its end handed over ([ended]), and the question a metered network's stop asks
 * ("52 MB on a metered network?", SiteCatalogues.question), whoever queued the job, until it is answered
 * ([Settings.cataloguesAnswered]). [follow] picks up the newest catalogues job (the Journal's Try again, a tap before
 * the screen was left); [close] takes the question's window away unanswered, so the next screen asks it again.
 * [queued] is given the job as the pages follow one (JobViews.view), the go-ahead's too: the library page's row.
 * [full] says a queue with no room for it, [say]'s by default. [canStop] is told whether the job followed may be
 * stopped now (its download: Job.stoppable), and [stop] asks it to (JobQueue.stop): it ends "Stopped: nothing was
 * installed", its file deleted, and the next tap downloads again.
 * [scope] is the screen's scope as it is now (Settings makes a new one at each start).
 */
class CataloguesFlow(
    private val activity: Activity,
    private val scope: () -> CoroutineScope,
    private val settings: Settings,
    private val phone: suspend () -> Phone?,
    private val say: (String) -> Unit = {},
    private val canStop: (Boolean) -> Unit = {},
    private val queued: (JsonObject) -> Unit = {},
    private val full: (String) -> Unit = say,
    private val ended: (Job) -> Unit = {},
) {
    /** The catalogues' job followed now, if any. */
    private var following: kotlinx.coroutines.Job? = null

    /** The question a metered network's stop asks, while it is open (a device test answers it). */
    var asked: AlertDialog? = null
        private set

    /** The job [asked] is about (SiteCatalogues.keyOf). */
    private var askedFor: String? = null

    /** The catalogues' job queued (the go-ahead with [meteredOk]) and followed; a full queue said. */
    fun download(meteredOk: Boolean) {
        scope().launch {
            val phone = phone() ?: return@launch
            val job = withContext(Dispatchers.IO) { SiteCatalogues.queue(phone, meteredOk) }
            if (job == null) {
                full(activity.getString(R.string.catalogues_queue_full))
            } else {
                queued(JobViews.view(job, phone.queue))
                follow(job.id)
            }
        }
    }

    /** The newest catalogues job's line (the card's Download, the Journal's Try again, a tap before the screen was
     * left), followed while it waits or runs, then its end. */
    fun follow() {
        scope().launch {
            val phone = phone() ?: return@launch
            val job = SiteCatalogues.newestOf(phone.queue.snapshot()) ?: return@launch
            say(lineOf(phone, job))
            if (!SiteCatalogues.over(job.state)) {
                follow(job.id)
            } else {
                canStop(false)  // over while the screen was away: its Stop, if it was up, goes
                question(phone, job)
            }
        }
    }

    /** A Stop of the newest catalogues job, while it downloads (JobQueue.stop); its line says the rest. */
    fun stop() {
        scope().launch {
            val phone = phone() ?: return@launch
            val job = SiteCatalogues.newestOf(phone.queue.snapshot()) ?: return@launch
            if (phone.queue.stop(job.id)) canStop(false)
        }
    }

    /** The question's window taken away unanswered (Settings.cataloguesAnswered not written): a rotation, say. */
    fun close() {
        following?.cancel()
        asked?.let { it.setOnDismissListener(null); it.dismiss() }
        asked = null
        askedFor = null
    }

    /** The question's window taken away once it was answered on another screen (Settings, opened over the library while
     * the job was on its way there: both follow it, so both ask). */
    fun closeAnswered() {
        if (askedFor != null && askedFor == settings.cataloguesAnswered) close()
    }

    /** Job [id] followed: its line as it goes, then its end and the question. */
    private fun follow(id: Int) {
        following?.cancel()
        following = scope().launch {
            val phone = phone() ?: return@launch
            while (true) {
                val job = phone.queue.job(id) ?: return@launch
                say(lineOf(phone, job))
                canStop(job.state == Job.RUNNING && job.stoppable && !job.stopAsked)
                if (SiteCatalogues.over(job.state)) {
                    ended(job)
                    question(phone, job)
                    return@launch
                }
                delay(FOLLOW_MS)
            }
        }
    }

    /**
     * [job] over: when it is the newest catalogues job and stopped at the metered step, its file named in kv
     * `catalogues:asking`, the question, whoever queued it (SiteCatalogues.question), until it is answered, and only
     * while the network is metered now (Caracole.metered: back on Wi-Fi, the next tap downloads).
     */
    private suspend fun question(phone: Phone, job: Job) {
        if (SiteCatalogues.newestOf(phone.queue.snapshot())?.id != job.id) return
        val app = activity.applicationContext
        val (asking, metered) = withContext(Dispatchers.IO) {
            guarded("the catalogues' question couldn't be read") {
                phone.parts.database.read { db -> SiteCatalogues.asking(db.kvGet(CataloguesRunner.ASKING)) }
            }
                .getOrNull() to Caracole.metered(app)
        }
        val key = SiteCatalogues.keyOf(job.id, job.queuedAt)
        SiteCatalogues.question(job.state, JobViews.line(job).tone, asking, key, settings.cataloguesAnswered, metered,
                                line = job.stages.firstOrNull()?.detail)
            ?.let { askMetered(key, it) }
    }

    /** "52 MB on a metered network?": Download, the go-ahead; Not now (or Back) leaves the job's line, waiting for it.
     * Either answer is kept ([Settings.cataloguesAnswered]) for job [key]; the window going without one (a rotation)
     * leaves it to ask again. */
    private fun askMetered(key: String, asking: SiteCatalogues.Asking) {
        if (activity.isFinishing || activity.isDestroyed) return
        if (askedFor == key && asked?.isShowing == true) return
        asked?.let { it.setOnDismissListener(null); it.dismiss() }
        askedFor = key
        asked = AlertDialog.Builder(activity)
            .setTitle(activity.getString(R.string.catalogues_asking_title, SiteCatalogues.size(asking.bytes)))
            .setMessage(R.string.catalogues_asking_message)
            .setPositiveButton(R.string.catalogues_asking_yes) { _, _ ->
                settings.cataloguesAnswered = key
                download(meteredOk = true)
            }
            .setNegativeButton(R.string.catalogues_asking_no) { _, _ -> settings.cataloguesAnswered = key }
            .setOnCancelListener { settings.cataloguesAnswered = key }
            .setOnDismissListener {
                asked = null
                askedFor = null
            }
            .show()
    }

    /** [job]'s line as the Journal says it: queued, the jobs before it and the long job of the phone's own it waits
     * behind ("Queued · after the sync (Updating the catalogues · …)", JobViews.behind). */
    private fun lineOf(phone: Phone, job: Job): String {
        val jobs = phone.queue.snapshot()
        return JobViews.line(job, JobQueue.ahead(job, jobs), behind = JobViews.behind(job, jobs)).text
    }

    private companion object {
        const val FOLLOW_MS = 400L
    }
}
