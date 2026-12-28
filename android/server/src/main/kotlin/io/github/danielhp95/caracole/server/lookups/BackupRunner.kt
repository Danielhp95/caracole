package io.github.danielhp95.caracole.server.lookups

import io.github.danielhp95.caracole.core.backup.Backup
import io.github.danielhp95.caracole.core.backup.Backups
import io.github.danielhp95.caracole.core.backup.OwnRecords
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.web.Dates
import io.github.danielhp95.caracole.server.PhoneParts
import io.github.danielhp95.caracole.server.jobs.CommandExit
import io.github.danielhp95.caracole.server.jobs.CommandRunner
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.JobContext
import io.github.danielhp95.caracole.server.jobs.JobSpec
import io.github.danielhp95.caracole.server.jobs.PhoneKinds
import io.github.danielhp95.caracole.viewer.render.PagesDesign
import io.github.danielhp95.caracole.viewer.render.RenderNames
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.io.File
import java.io.InputStream
import java.time.Instant
import java.time.ZoneId

/**
 * `caracole backup` (the phone's own command, PhoneKinds' backup and restore kinds), run on the queue's one worker,
 * so never beside a lookup's write or any other job's:
 *
 * - `backup --label LABEL`: a backup of the library made now (core.backup's [Backups.make], in one write), its stage
 *   `backup` saying "Backed up (LABEL)", or why not ("Not backed up: …", no room among the whys), and a line for the
 *   kept files it couldn't keep (each no longer the bytes its row names: a restore of it is refused while the library's
 *   files aren't those bytes either);
 * - `backup --restore NAME`: a backup of the library as it is made first, labelled `before-restore`, so the restore
 *   can be undone (with no room for one, the restore goes on with no way back, and its line says so: [NO_WAY_BACK];
 *   none for a restore refused or failed before it changed anything, nor for one run again after its files failed,
 *   whose first run's undoes it: Backups.restore), then the backup of that name in
 *   `stateDir/backups/` restored ([Backups.restore]: the tables
 *   and the kept files put back, this side's own records kept as they are, [OwnRecords]), and in the same savepoint
 *   the phone's pages owed again (every song's `render:<id>:phone` and `phone:render-build` forgotten, so the render
 *   job makes each again: the files on disk are no longer those the restored records name); its stage `restore`
 *   saying "Restored the library of DATE", or why not: a backup that can't put back every kept file's bytes is
 *   refused, nothing changed ("Not restored: the backup doesn't hold …"), and one whose files failed after its tables
 *   came back says so ("Not restored: its tables came back but not all its files …: restore it again"). Its outcome
 *   is what it did to the files.
 *
 * [takeIn] is a third, with no command line: a saved copy read in as a backup (Backups.takeIn), its outcome the
 * backup's name ([takenIn]).
 *
 * [backup] and [restore] are the jobs the app queues (BackupsActivity, BackupWorker): jobs of the phone's own, whose
 * lines are PhoneKinds' words (JobViews), each run by this runner as its command line says; Try again runs one again,
 * after a restart too (Phone.remade).
 */
class BackupRunner(val parts: PhoneParts, private val clock: () -> Instant = { Instant.now() },
                   private val zone: ZoneId = ZoneId.systemDefault()) : CommandRunner {
    override suspend fun run(args: List<String>, context: JobContext) {
        when {
            args.size == 3 && args[1] == LABEL -> make(args[2], context)
            args.size == 3 && args[1] == RESTORE -> restore(args[2], context)
            else -> throw CommandExit(2, "caracole backup takes $LABEL LABEL or $RESTORE NAME")
        }
    }

    /** The job of a backup made now, labelled [label] (Backups.LABELS): a job of the phone's own, PhoneKinds' backup
     * kind, its run this runner's `backup --label LABEL`. */
    fun backup(label: String): JobSpec {
        val kind = PhoneKinds.BACKUP
        return JobSpec(title = kind.title, key = kind.key + label, kind = kind.kind, stages = listOf(kind.stage),
                       display = PhoneKinds.fill(kind.display, "label" to label),
                       run = { context -> run(listOf(COMMAND, LABEL, label), context) })
    }

    /**
     * The job of a saved copy read in as a backup (Backups.takeIn), PhoneKinds' take-in kind, [name] its file's name
     * (and [key], what tells it from another of that name: its document's address) and [open] its bytes and size
     * (null where its provider says none), opened as the job runs: on the queue's one
     * worker, so never beside a backup made, a restore or a sync's backup, and outliving the screen that queued it,
     * which learns the backup from the job ([takenIn]). A job of the phone's own with no command line: one read back
     * from the history has nothing to run.
     */
    fun takeIn(name: String, key: String = name, open: () -> Pair<InputStream, Long?>): JobSpec {
        val kind = PhoneKinds.TAKE_IN
        return JobSpec(title = kind.title, key = kind.key + key, kind = kind.kind, stages = listOf(kind.stage),
                       display = PhoneKinds.fill(kind.display, "name" to name), join = false,
                       run = { context -> takeIn(name, open, context) })
    }

    /** The job of [backup] restored: PhoneKinds' restore kind, its run `backup --restore NAME`. */
    fun restore(backup: Backup): JobSpec = restore(backup.file.name, date(backup.at, clock(), zone))

    /** The job of the backup named [name] restored, said as made at [date]. */
    fun restore(name: String, date: String): JobSpec {
        val kind = PhoneKinds.RESTORE
        return JobSpec(title = PhoneKinds.fill(kind.title, "date" to date), key = kind.key + name, kind = kind.kind,
                       stages = listOf(kind.stage), display = PhoneKinds.fill(kind.display, "date" to date),
                       run = { context -> run(listOf(COMMAND, RESTORE, name), context) })
    }

    private fun make(label: String, context: JobContext) {
        val kind = PhoneKinds.BACKUP
        val stage = kind.stage.first
        context.stage(stage, "running")
        val made = try {
            parts.database.writeBlocking { db -> Backups.make(db, parts.store, parts.stateDir, clock(), label) }
        } catch (e: Exception) {
            fail(context, kind, said(e))
        } ?: fail(context, kind, NO_ROOM)
        context.say(made.name)
        val missing = Backups.of(made)?.missing ?: 0
        if (missing > 0) context.say(PhoneKinds.fill(NOT_KEPT, "n" to missing))
        context.stage(stage, "done", PhoneKinds.fill(kind.done, "label" to label))
    }

    private fun restore(name: String, context: JobContext) {
        val kind = PhoneKinds.RESTORE
        val stage = kind.stage.first
        context.stage(stage, "running")
        val backup = name.takeIf { '/' !in it && '\\' !in it && !it.startsWith(".") }
            ?.let { Backups.of(File(File(parts.stateDir, Backups.FOLDER), it)) }
            ?: fail(context, kind, "there is no backup $name")
        val restored = try {
            Backups.restore(parts.database, parts.store, backup.file, keep = OwnRecords::document,
                            putBack = { db, own ->
                                OwnRecords.putBack(db, own)
                                owePages(db)
                            }, backupFirst = clock())
        } catch (e: Exception) {
            fail(context, kind, said(e))
        }
        context.outcome(JsonObject(linkedMapOf(
            "written" to JsonPrimitive(restored.written), "removed" to JsonPrimitive(restored.removed),
            "undoable" to JsonPrimitive(restored.undoable),
        )))
        val done = PhoneKinds.fill(kind.done, "date" to date(backup.at, clock(), zone))
        if (!restored.undoable) context.say(NO_WAY_BACK)
        context.stage(stage, "done", if (restored.undoable) done else "$done: $NO_WAY_BACK")
    }

    private fun takeIn(name: String, open: () -> Pair<InputStream, Long?>, context: JobContext) {
        val kind = PhoneKinds.TAKE_IN
        val stage = kind.stage.first
        context.stage(stage, "running", PhoneKinds.fill(kind.running, "name" to name))
        val file = try {
            val (input, size) = open()
            input.use { Backups.takeIn(it, parts.stateDir, size) }
        } catch (e: Exception) {
            fail(context, kind, said(e))
        }
        context.say(file.name)
        context.outcome(JsonObject(mapOf(TAKEN to JsonPrimitive(file.name))))
        context.stage(stage, "done", PhoneKinds.fill(kind.done, "name" to name))
    }

    /** The job's stage failed with [kind]'s words for [why], and the command with them. */
    private fun fail(context: JobContext, kind: PhoneKinds.Kind, why: String): Nothing {
        val line = PhoneKinds.fill(kind.failed, "why" to why)
        context.stage(kind.stage.first, "failed", line)
        throw IllegalStateException(line)
    }

    private fun said(e: Exception): String = e.message?.lineSequence()?.map(Py::strip)?.firstOrNull { it.isNotEmpty() }
        ?: e::class.simpleName ?: "it stopped"

    companion object {
        const val COMMAND = "backup"
        const val LABEL = "--label"
        const val RESTORE = "--restore"

        /** A take-in's outcome: the backup's file name in the backups folder. */
        private const val TAKEN = "backup"

        /** The backup's file name a take-in [job] made, once it is done; null for any other job, or one not done. */
        fun takenIn(job: Job): String? {
            if (job.state != Job.DONE || job.spec.kind != PhoneKinds.TAKE_IN.kind) return null
            return (job.outcome?.get(TAKEN) as? JsonPrimitive)?.takeIf { it.isString }?.content
        }

        /** A restore's words when no backup could be made first (no room): it can't be undone. */
        const val NO_WAY_BACK = "no backup could be made first (no room), so it can't be undone"

        /** Why a backup wasn't made when there is no room. */
        const val NO_ROOM = "there isn't room for it on the phone"

        /** A backup's line for the kept files it couldn't keep, {n} of them. */
        const val NOT_KEPT = "not kept: {n} of the library's files, which no longer hold the bytes their rows name"

        /** When a backup was made, as its restore's words say it: "3 Dec, 14:05", the phone's time (core.web.Dates). */
        fun date(at: Instant, now: Instant = Instant.now(), zone: ZoneId = ZoneId.systemDefault()): String =
            Dates.said(at, now, zone)

        /** The phone's pages owed again, every song's: its record of each forgotten, and the build's; and the design the
         * backup's were drawn in, with its Not now, as the render job draws them all in this one (PagesDesign.settle):
         * nothing is left for the library page to ask. */
        fun owePages(db: Db) {
            db.execute("DELETE FROM kv WHERE key IN (?, ?, ?) OR key GLOB ?", RenderNames.BUILD_KEY, PagesDesign.DESIGN_KEY,
                       PagesDesign.DECLINED_KEY, "render:[0-9]*${RenderNames.PHONE_KV}")
        }
    }
}
