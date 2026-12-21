package io.github.danielhp95.caracole

import android.content.Context
import android.text.format.Formatter
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.sync.OtherKeys
import io.github.danielhp95.caracole.core.sync.PeerClient
import io.github.danielhp95.caracole.core.sync.PeerError
import io.github.danielhp95.caracole.core.sync.SyncEngine
import io.github.danielhp95.caracole.core.sync.Take
import io.github.danielhp95.caracole.mirror.Http
import io.github.danielhp95.caracole.mirror.ServerAddress
import io.github.danielhp95.caracole.mirror.SyncError
import io.github.danielhp95.caracole.server.http.Refused
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.Outcomes
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.util.concurrent.TimeUnit

/**
 * Sync on Wi-Fi by itself, and Settings' Test. The unattended sync ([run]) is the tab row's Sync without its sheet: every
 * 6 hours on an unmetered network ([onWifi]), once a caracole answers at the address Settings keeps (the probe: its
 * state read, nothing changed), the phone's own sync job of the three parts (SyncRoutes.alone: each one-sided change
 * taken or given, each conflict left as it is on both sides), awaited, its message what it did ([said]: never "Up to date"
 * with a unit left, nor where its indexes were of another schema); then a notification only for the conflicts it
 * left ([Notifications.conflictsLeft], "2 songs changed on both sides" and their names, with Choose, which opens the
 * sheet, and Not now), and that notification taken back by a sync that left none. No address, nothing answering there, or something else answering
 * (a Wi-Fi login page): it does nothing and says nothing. A caracole whose songs are keyed by other rules (OtherKeys)
 * is no silence: its refusal is the outcome, said at the foot of the library page ([SyncMessage]).
 */
object Syncs {
    private const val WIFI = "caracole-sync-wifi"
    const val PROBE = "probe"

    /** The phone's caracole as the unattended sync asks it: [alone] queues its sync of an address (null: one with that
     * address waits or runs already), [await] waits for a job's end, [job] reads it as it goes, and [name] names a
     * song of the library by its key (Songs.byKey's display; null for one it hasn't). */
    class Unattended(val alone: (String) -> Job?, val await: suspend (Int) -> Job, val job: (Int) -> Job? = { null },
                     val name: (String) -> String? = { null })

    /** Syncs every 6 hours on an unmetered network, when caracole answers ([on]), or never by itself. */
    fun onWifi(context: Context, on: Boolean) {
        val work = WorkManager.getInstance(context)
        if (!on) {
            work.cancelUniqueWork(WIFI)
            return
        }
        val request = PeriodicWorkRequestBuilder<SyncWorker>(6, TimeUnit.HOURS)
            .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.UNMETERED).build())
            .setInputData(workDataOf(PROBE to true))
            .build()
        work.enqueueUniquePeriodicWork(WIFI, ExistingPeriodicWorkPolicy.UPDATE, request)
    }

    /**
     * The unattended sync with the address in the settings ([probe]: Sync on Wi-Fi's, silent when no caracole answers;
     * without, as a test asks it, that said as a failed outcome), its outcome kept ([Settings.lastOutcome]) and told to
     * [Caracole.status]; the conflicts it left notified ([Notifications.conflictsLeft]), or the last such notification
     * taken back when it left none ([Notifications.noConflictsLeft]). Null when it did nothing.
     */
    suspend fun run(context: Context, probe: Boolean): Outcome? {
        val app = context.applicationContext
        return run(Settings(app), probe, Caracole.http(), phone = {
            val phone = Caracole.phone(app)
            Unattended(alone = phone.sync::alone, await = phone.queue::await, job = phone.queue::job,
                       name = { key -> phone.parts.database.read { db -> Songs.byKey(db, key)?.display } })
        }, cleared = { Notifications.noConflictsLeft(app) }) { count, songs, names ->
            Notifications.conflictsLeft(app, count, songs, names)
        }
    }

    /**
     * [run]'s own, over [settings]: the probe ([ask], the computer's state read through [http]; a [SyncError] or a
     * [PeerError] when no caracole answers, silent; [OtherKeys] when one answers whose songs are keyed by other rules,
     * a failed outcome in Units.OTHER_KEYS' words, never silent), then the phone's sync ([phone], asked only once one
     * does) queued and awaited, and [notify] told how many conflicts it left, whether all are songs, and the names of
     * those that are (Unattended.name), when it left any, else [cleared]. A sync whose job ended done with a stage failed (the copy of the computer's pages, say: the
     * engine goes on past it) is a failed outcome, in that stage's words. While it runs, [Caracole.status] says the
     * stage it is at and what that says (Working.doing), read every [followMs].
     */
    internal suspend fun run(settings: Settings, probe: Boolean, http: Http,
                             ask: (ServerAddress) -> Unit = { PeerClient(it, http).state(null) },
                             phone: () -> Unattended, cleared: () -> Unit = {}, followMs: Long = FOLLOW_MS,
                             notify: (Int, Boolean, List<String>) -> Unit): Outcome? {
        val status = Caracole.status
        val address = try {
            val server = ServerAddress.parse(settings.server)
            withContext(Dispatchers.IO) { ask(server) }
            SyncEngine.peerAddress(settings.server)
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            // No caracole answering says nothing on the page nor in a notification (a café's Wi-Fi is no news): kept
            // for Settings alone ([Settings.unreached]), with what to check. One whose songs are keyed by other rules
            // answered: its refusal said.
            if (probe && (e is SyncError || (e is PeerError && e !is OtherKeys))) {
                if (e !is SyncError.NoAddress && settings.server.isNotBlank()) {
                    settings.unreached = Unreached(System.currentTimeMillis(), settings.server, words(e))
                }
                return null
            }
            if (e is OtherKeys) settings.unreached = null  // a caracole answers there now, though keyed otherwise
            // No address: typed in Settings' computer card. Nothing else here ran a job the Journal could tell of.
            return ended(settings, Outcome(System.currentTimeMillis(), false, words(e),
                                           next = if (e is SyncError.NoAddress) SETTINGS else null))
        }
        settings.unreached = null  // a caracole answers there now
        val before = status.value
        status.value = SyncState.Running(null)
        val outcome = try {
            val side = withContext(Dispatchers.IO) { phone() }
            val job = side.alone(address)
            if (job == null) {
                // A sync with that computer waits or runs already (one from the sheet, say): it is that one's, and
                // the status as it was (that sync's Running, never Idle under a pull's spinner).
                status.value = before
                return null
            }
            val done = coroutineScope {
                val following = launch {
                    while (true) {
                        side.job(job.id)?.takeIf { it.active }?.let { status.value = SyncState.Running(Working.doing(it)) }
                        delay(followMs)
                    }
                }
                try {
                    side.await(job.id)
                } finally {
                    following.cancel()
                }
            }
            if (done.state == Job.DONE) {
                val (left, songs) = conflictsLeft(done.outcome)
                if (left > 0) {
                    val ids = conflicts(done.outcome).filter { it.startsWith(SONG) }.map { it.removePrefix(SONG) }
                    val names = withContext(Dispatchers.IO) { ids.map { side.name(it) ?: it } }
                    notify(left, songs, names)
                } else {
                    cleared()
                }
            }
            outcomeOf(done, System.currentTimeMillis())
        } catch (e: CancellationException) {
            status.value = SyncState.Idle
            throw e
        } catch (e: Exception) {
            // Anything, the unexpected too: a failed outcome, never "Syncing" left up.
            Outcome(System.currentTimeMillis(), false, words(e))
        }
        return ended(settings, outcome)
    }

    /** What sync job [done] came to, [at] a time: its outcome in the message's words, or its failed stage's, or why
     * it failed (the unattended sync's, and each sheet's sync that Settings' last sync reads: [last]). */
    internal fun outcomeOf(done: Job, at: Long): Outcome {
        if (done.state != Job.DONE) return Outcome(at, false, failure(done), JOURNAL)
        val failed = done.stages.firstOrNull { it.state == Job.FAILED }
        return if (failed == null) Outcome(at, true, said(done.outcome, Outcomes.indexesSkipped(done.stages)), next(done.outcome))
        else Outcome(at, false, failedStage(failed.label, failed.detail, done.outcome), JOURNAL)
    }

    /**
     * The last sync, as Settings says it: the newer of the unattended one's [kept] outcome (Settings.lastOutcome, a
     * refusal before any job among them) and the newest sync job over of [jobs] (the queue's, its history kept: a
     * sync from the sheet, or the unattended one's own job), dated by its end; none for neither. A job cancelled
     * before it ran is no sync, nor one done whose outcome is lost (a line of a history from before it kept one).
     */
    fun last(kept: Outcome?, jobs: List<Job>): Outcome? {
        val job = jobs.filter { it.key.startsWith(SYNCING) && it.state in OVER && it.finishedAt != null }
            .filter { it.state != Job.DONE || it.outcome != null }
            .maxByOrNull { it.finishedAt!! }
        val fromJob = job?.let { outcomeOf(it, it.finishedAt!!.toEpochMilli()) }
        return listOfNotNull(kept, fromJob).maxByOrNull { it.at }
    }

    /**
     * [unreached] (Settings.unreached) while Settings says it: at the address [typed], and no sync with that computer
     * over since ([jobs], the queue's; a sync with another computer's address hides nothing). Null else.
     */
    fun unreachedSaid(unreached: Unreached?, typed: String, jobs: List<Job>): Unreached? {
        if (unreached == null || unreached.address != typed.trim()) return null
        val key = runCatching { SYNCING + SyncEngine.peerAddress(unreached.address) }.getOrNull() ?: return unreached
        val since = jobs.any { it.key == key && it.state in OVER && (it.finishedAt?.toEpochMilli() ?: 0) > unreached.at }
        return unreached.takeIf { !since }
    }

    private fun ended(settings: Settings, outcome: Outcome): Outcome {
        settings.lastOutcome = outcome
        Caracole.status.value = SyncState.Ended(outcome)
        return outcome
    }

    /**
     * The conflicts [outcome] (a sync job's: SyncJson.outcome) left: its `left` entries whose why is a conflict
     * unsettled ([SyncEngine.UNSETTLED]; never a unit left for another reason, such as one changed since the
     * comparison), and whether every one is a song's.
     */
    fun conflictsLeft(outcome: JsonObject?): Pair<Int, Boolean> {
        val left = conflicts(outcome)
        return left.size to left.all { it.startsWith(SONG) }
    }

    /** The units of the conflicts [outcome] left ([conflictsLeft]'s), by their ids ("song/<key>", "songbook/…"). */
    private fun conflicts(outcome: JsonObject?): List<String> =
        (outcome?.get("left") as? JsonArray).orEmpty().mapNotNull { entry ->
            val pair = entry as? JsonArray ?: return@mapNotNull null
            val id = (pair.getOrNull(0) as? JsonPrimitive)?.takeIf { it.isString }?.content ?: return@mapNotNull null
            val why = (pair.getOrNull(1) as? JsonPrimitive)?.takeIf { it.isString }?.content
            id.takeIf { why == SyncEngine.UNSETTLED }
        }

    /** The conflicts' notification's text: the songs' [names], the first [NAMED] of them, then "and N more" of the
     * [count] left in all; "Songbooks and removals" where none of them is a song. */
    fun conflictNames(names: List<String>, count: Int): String {
        val shown = names.take(NAMED)
        if (shown.isEmpty()) return "Songbooks and removals"
        val more = count - shown.size
        return shown.joinToString(", ") + if (more > 0) " and $more more" else ""
    }

    /** How many songs the conflicts' notification names. */
    private const val NAMED = 5

    /**
     * What a sync did, in the page's message's words: "Up to date" when nothing changed, "Up to date · 1 taken, 2
     * given"; with conflicts left, "1 taken, 2 changed on both sides" (its action, Choose, opens the sheet, which
     * compares afresh and shows a card for each conflict still there: [next]); with units left for another reason (a
     * file that won't come, a unit changed since compared, one the computer's take left), "1 taken · 1 not synced"
     * (its action, Journal: that sync's entry lists each unit left and its why in its Output, SyncRoutes.said; the
     * sheet, comparing afresh, wouldn't): never "Up to date" with anything left but a removal whose song is here
     * (Take.SONG_HERE, the sync's answer). [indexes], why the index stage took and gave none (the computer's database
     * of another schema, Outcomes.indexesSkipped), said after the rest in place of "Up to date".
     */
    internal fun said(outcome: JsonObject?, indexes: String? = null): String {
        val what = done(outcome)
        val said = listOf(what, indexes.orEmpty()).filter { it.isNotEmpty() }.joinToString(" · ")
        val ended = when {
            next(outcome).let { it != null && it != DETAILS } || indexes != null -> said
            what.isEmpty() -> UP_TO_DATE
            else -> "$UP_TO_DATE · $what"
        }
        return behind(outcome)?.let { "$ended. $it" } ?: ended
    }

    /** The sentence the sync that found one side behind adds after its outcome (SyncRoutes, Behind.once: its
     * outcome's `behind`), once for each pair of versions. */
    private fun behind(outcome: JsonObject?): String? =
        (outcome?.get("behind") as? JsonPrimitive)?.takeIf { it.isString }?.content?.ifBlank { null }

    /** What a sync that went through leaves to do ([Outcome.next]): choose where it left changes on both sides, else
     * see in the Journal why a unit wasn't synced, else nothing. */
    private fun next(outcome: JsonObject?): String? = when {
        conflictsLeft(outcome).first > 0 -> CHOOSE
        notSynced(outcome) > 0 -> JOURNAL
        behind(outcome) != null -> DETAILS
        else -> null
    }

    /** The units [outcome] left for another reason than a conflict unsettled: every `left` entry but those
     * [conflictsLeft] counts, and but a removal left because its song is here ([Take.isChangeLeft]): that is the
     * sync's answer, the song kept, so a sync that left only those is up to date. A new sync's outcome lists none
     * (SyncJson.outcome, SyncOutcome.changesLeft); a `lastOutcome` an older build saved still may. */
    private fun notSynced(outcome: JsonObject?): Int {
        val kept = (outcome?.get("left") as? JsonArray).orEmpty().count { entry ->
            val why = ((entry as? JsonArray)?.getOrNull(1) as? JsonPrimitive)?.takeIf { it.isString }?.content
            why != null && !Take.isChangeLeft(why)
        }
        return ((outcome?.get("left") as? JsonArray)?.size ?: 0) - conflictsLeft(outcome).first - kept
    }

    /** "1 taken, 2 given, 2 changed on both sides · 1 not synced", or "" when it did nothing. */
    private fun done(outcome: JsonObject?): String {
        val other = notSynced(outcome)
        return listOf(what(outcome), if (other > 0) "$other not synced" else "").filter { it.isNotEmpty() }
            .joinToString(" · ")
    }

    /** "1 taken, 2 given, 2 changed on both sides", or "" when it did nothing. */
    private fun what(outcome: JsonObject?): String {
        fun count(name: String) = (outcome?.get(name) as? JsonArray)?.size ?: 0
        val left = conflictsLeft(outcome).first
        return listOfNotNull(
            count("taken").takeIf { it > 0 }?.let { "$it taken" },
            count("given").takeIf { it > 0 }?.let { "$it given" },
            left.takeIf { it > 0 }?.let { "$it changed on both sides" },
        ).joinToString(", ")
    }

    /** A sync that went on past a stage that failed: "Copying the computer's pages failed: No answer from … (1 taken)". */
    internal fun failedStage(label: String, detail: String, outcome: JsonObject?): String {
        val what = done(outcome)
        return "$label failed" + (if (detail.isEmpty()) "" else ": $detail") + (if (what.isEmpty()) "" else " ($what)")
    }

    /** Why [job] failed, as the queue kept it: its last `error: …` line, else its failed stage's words. */
    private fun failure(job: Job): String =
        job.output.lastOrNull { it.startsWith(ERROR_LINE) }?.removePrefix(ERROR_LINE)?.trim()?.ifEmpty { null }
            ?: job.stages.firstOrNull { it.state == Job.FAILED }?.detail?.ifEmpty { null }
            ?: job.state

    private fun words(e: Exception): String = when (e) {
        is PeerError, is Refused -> e.message.orEmpty()
        else -> SyncError.of(e).let { it.message ?: it.javaClass.simpleName }
    }

    fun size(context: Context, bytes: Long): String = Formatter.formatShortFileSize(context, bytes)

    /** Settings' Sync with no address typed: why nothing opens, in the sheet's words (SyncError.NoAddress), said in
     * place, as Test once said it (one way to each thing: Sync's sheet says the rest of an address). */
    fun noAddress(): String = words(SyncError.NoAddress())

    /** How often the screen's line reads the unattended sync's stage. */
    private const val FOLLOW_MS = 500L

    private const val SONG = "song/"
    /** A sync job's key, its address after it (SyncRoutes.SYNCING). */
    private const val SYNCING = "sync:"
    private val OVER = setOf(Job.DONE, Job.FAILED, Job.INTERRUPTED)
    private const val UP_TO_DATE = "Up to date"
    private const val CHOOSE = "choose"
    private const val JOURNAL = "journal"
    private const val SETTINGS = "settings"
    private const val DETAILS = "details"
    /** How the phone's queue says what a failed job threw: its last line of output (JobQueue). */
    private const val ERROR_LINE = "error: "
}

/** Sync on Wi-Fi by itself, every 6 hours (input [Syncs.PROBE]): [Syncs.run]. */
class SyncWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val probe = inputData.getBoolean(Syncs.PROBE, true)
        Syncs.run(applicationContext, probe)
        // The outcome is kept and shown; a failed sync waits for the next one, in 6 hours or by hand.
        return Result.success()
    }
}
