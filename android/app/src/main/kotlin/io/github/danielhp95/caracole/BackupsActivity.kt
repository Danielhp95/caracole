package io.github.danielhp95.caracole

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.content.Intent
import android.content.res.Configuration
import android.net.Uri
import android.provider.DocumentsContract
import android.provider.OpenableColumns
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.ImageButton
import android.widget.LinearLayout
import android.widget.PopupMenu
import android.widget.TextView
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import io.github.danielhp95.caracole.core.backup.Backup
import io.github.danielhp95.caracole.core.backup.Backups
import io.github.danielhp95.caracole.core.backup.Deleted
import io.github.danielhp95.caracole.server.Phone
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.JobSpec
import io.github.danielhp95.caracole.server.jobs.JobViews
import io.github.danielhp95.caracole.server.jobs.QueueFull
import io.github.danielhp95.caracole.server.lookups.BackupRunner
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.MainScope
import kotlinx.coroutines.async
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.io.IOException
import java.io.InputStream

/**
 * The phone's backups, from Settings' Backups row, under the pages' head (its arrow back to Settings): one line, "Three
 * of each kind are kept. How backups work ›" (a dialog), beside Back up now, then a box for each kind ([BackupCards]):
 * By hand, Daily, "While the phone is idle", and Before a sync. Each backup is a row, newest first (when, its size, and
 * how many of its kept files it doesn't hold: a copy of the tables alone, say), its Restore (asked first; refused, nothing changed, when it can't put every kept file's bytes back) and, under its ⋯, Save a copy (the
 * document picker's ACTION_CREATE_DOCUMENT, a zip of the copy and the files it keeps: Backups.exportTo, which refuses
 * one that doesn't hold them all) and Delete (asked first: Backups.delete, the backup and the kept files no other backup
 * holds; one being saved or restored is left). Delete all backups, under the boxes while there are any but Before a
 * restore's, deletes every one but those (the way back from a restore, kept: BackupCards.deleteAll) the same way, asked
 * first with what they hold in all; either says what it deleted and freed, and what it kept. Restore from a file (ACTION_OPEN_DOCUMENT) takes such a zip in, from this phone or
 * another, as a backup of its own box, From a file (Backups.takeIn: checked whole, or refused in words with nothing
 * changed), as a queued job of the phone's own (BackupRunner's take-in, so never beside a backup made or a restore,
 * and on through a rotation, whose screen learns how it ended), and asks its Restore at once; beside it, a line says how to move to a new phone (that, or Settings' Export
 * and Import a file). A backup and a restore are the phone's queued jobs
 * (BackupRunner's), never run beside a lookup's write, each said on the Requests tab too; once a restore is done, the
 * copy of the computer's library is read again, the search's answers forgotten and the phone's pages made again by
 * the render job ([afterRestore]).
 */
class BackupsActivity : Activity() {
    private lateinit var cards: LinearLayout
    private lateinit var status: TextView

    /** Back up now, off while a backup by hand is queued and not over. */
    private lateinit var backupNow: Button

    /** Restore from a file, off while a file is being read. */
    private lateinit var restoreFile: Button

    /** Delete all backups, shown while there are any it would delete (BackupCards.deleteAll). */
    private lateinit var deleteAll: Button

    /** The backups listed last (Delete all deletes those BackupCards.deleteAll names). */
    private var listed: List<Backup> = emptyList()

    private var scope: CoroutineScope = MainScope()

    /** The backup an export is under way for, while the picker is open (its file's name). */
    private var exporting: String? = null

    /** The question a Restore asks first, while it is open (a device test answers it). */
    internal var asked: AlertDialog? = null
        private set

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        WindowCompat.setDecorFitsSystemWindows(window, false)
        WindowCompat.getInsetsController(window, window.decorView).isAppearanceLightStatusBars =
            resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK != Configuration.UI_MODE_NIGHT_YES
        setContentView(R.layout.activity_backups)
        fitInsets()
        findViewById<TextView>(R.id.head_title).setText(R.string.backups_label)
        findViewById<View>(R.id.back).apply {
            contentDescription = getString(R.string.settings)
            setOnClickListener { finish() }
        }
        findViewById<View>(R.id.backups_how).setOnClickListener {
            AlertDialog.Builder(this)
                .setMessage(R.string.backups_about)
                .setPositiveButton(R.string.backups_about_done, null)
                .show()
        }
        cards = findViewById(R.id.backups_cards)
        status = findViewById(R.id.backups_status)
        backupNow = findViewById(R.id.backup_now)
        backupNow.setOnClickListener { backUp() }
        restoreFile = findViewById(R.id.restore_file)
        restoreFile.setOnClickListener { openFile() }
        deleteAll = findViewById(R.id.backups_delete_all)
        deleteAll.setOnClickListener { askToDeleteAll() }
        exporting = savedInstanceState?.getString(EXPORTING)
        refresh()
        taking?.let(::awaitTakeIn)
        deleting?.let(::awaitDelete)
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        exporting?.let { outState.putString(EXPORTING, it) }
    }

    override fun onDestroy() {
        scope.cancel()
        // Left, not turned: the take-in goes on, and the list shows what it made next time, no Restore asked then.
        if (isFinishing) {
            taking = null
            deleting = null
        }
        super.onDestroy()
    }

    /** The backups listed again. */
    private fun refresh() {
        scope.launch {
            withContext(Dispatchers.IO) { guarded("the backups couldn't be listed") { Backups.list(phone().parts.stateDir) } }
                .onSuccess(::show)
                .onFailure { failed(R.string.backups_list_failed, it) }
        }
    }

    /** What failed in its own words ("Couldn't list the backups · database or disk is full"), never a crash. */
    private fun failed(words: Int, e: Throwable) {
        status.say(getString(words, why(e)))
    }

    private fun show(backups: List<Backup>) {
        listed = backups
        cards.removeAllViews()
        BackupCards.of(backups).forEach(::add)
        deleteAll.visibility = if (BackupCards.deleteAll(backups).isEmpty()) View.GONE else View.VISIBLE
    }

    /** A kind's heading (Daily's with when it is made), then its box: a row a backup, or "None yet". */
    private fun add(card: BackupCards.Card) {
        val head = LinearLayout(this).apply { gravity = Gravity.BOTTOM }
        head.addView(TextView(this, null, 0, R.style.BoxHead).apply { text = labelOf(this@BackupsActivity, card.label) })
        if (card.label == Backups.DAILY) head.addView(TextView(this, null, 0, R.style.Hint).apply {
            text = getString(R.string.backups_daily_hint)
            setPadding(dp(6), 0, 0, dp(8))
        })
        cards.addView(head)
        val box = Box(this)
        if (card.backups.isEmpty()) box.addView(TextView(this, null, 0, R.style.Hint).apply {
            text = getString(R.string.backups_none)
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = dp(44)
            setPadding(dp(14), 0, dp(14), 0)
        })
        for (backup in card.backups) box.addView(row(backup))
        cards.addView(box)
    }

    /** A backup's row: when it was made, its size (and the files it doesn't hold, its schema where it isn't the
     * phone's), Restore where a restore would take it, and its ⋯. */
    private fun row(backup: Backup): View {
        val file = backup.file.name
        val date = BackupRunner.date(backup.at)
        val row = BoxRow(this).apply {
            tag = file
            glyph(R.drawable.glyph_clock, R.color.muted)
            val (day, at) = BackupCards.made(backup.at)
            name = when (day) {
                BackupCards.Day.TODAY -> getString(R.string.backup_today, at)
                BackupCards.Day.YESTERDAY -> getString(R.string.backup_yesterday, at)
                BackupCards.Day.OTHER -> at
            }
            val size = Syncs.size(this@BackupsActivity, backup.size)
            val files = if (backup.missing == 0) size else getString(R.string.backup_row_missing, size, backup.missing)
            line = BackupCards.schemaSaid(backup)?.let {
                val words = when (it.kind) {
                    BackupCards.Schema.Kind.OLDER -> R.string.backup_row_older
                    BackupCards.Schema.Kind.NEWER -> R.string.backup_row_newer
                    BackupCards.Schema.Kind.NONE -> R.string.backup_row_none
                }
                getString(words, files, it.version)
            } ?: files
        }
        row.addView(Button(this, null, 0, R.style.RowButton).apply {
            text = getString(R.string.backup_restore)
            contentDescription = getString(R.string.backup_restore_of, date)
            isEnabled = BackupCards.canRestore(backup)
            tag = RESTORE_TAG + file
            setOnClickListener { askToRestore(backup) }
        })
        row.addView(ImageButton(this).apply {
            setImageResource(R.drawable.ic_more_line)
            imageTintList = getColorStateList(R.color.muted)
            background = getDrawable(selectable())
            contentDescription = getString(R.string.backup_more, date)
            tag = MENU_TAG + file
            setOnClickListener { more(it, backup) }
        }, LinearLayout.LayoutParams(dp(44), dp(44)).apply { marginEnd = -dp(6) })
        return row
    }

    /** The theme's borderless ripple, for a line's ⋯. */
    private fun selectable(): Int {
        val value = android.util.TypedValue()
        theme.resolveAttribute(android.R.attr.selectableItemBackgroundBorderless, value, true)
        return value.resourceId
    }

    /** A row's ⋯: Save a copy, where the backup holds every file, and Delete. */
    private fun more(anchor: View, backup: Backup) {
        val popup = PopupMenu(this, anchor)
        popup.menu.add(0, SAVE_ITEM, 0, R.string.backup_save_copy).isEnabled = BackupCards.canSaveCopy(backup)
        popup.menu.add(0, DELETE_ITEM, 1, R.string.backup_delete)
        popup.setOnMenuItemClickListener { item ->
            when (item.itemId) {
                SAVE_ITEM -> saveCopy(backup)
                DELETE_ITEM -> askToDelete(backup)
            }
            true
        }
        popup.show()
    }

    /** Delete, asked first: the backup goes, with the kept files no other backup holds. */
    private fun askToDelete(backup: Backup) {
        asked = AlertDialog.Builder(this)
            .setTitle(getString(R.string.backup_delete_title, BackupRunner.date(backup.at)))
            .setMessage(R.string.backup_delete_message)
            .setPositiveButton(R.string.backup_delete_yes) { _, _ -> delete(listOf(backup)) }
            .setNegativeButton(android.R.string.cancel, null)
            .setOnDismissListener { asked = null }
            .show()
    }

    /** Delete all backups, asked first with what they hold in all: every one but Before a restore's, kept. */
    private fun askToDeleteAll() {
        val all = BackupCards.deleteAll(listed)
        if (all.isEmpty()) return
        val bytes = Syncs.size(this, all.sumOf { it.size })
        asked = AlertDialog.Builder(this)
            .setTitle(resources.getQuantityString(R.plurals.backups_delete_all_title, all.size, all.size))
            .setMessage(getString(R.string.backups_delete_all_message, bytes) +
                        if (listed.size > all.size) " " + getString(R.string.backups_delete_all_keeps) else "")
            .setPositiveButton(R.string.backup_delete_yes) { _, _ -> delete(all, kept = listed.size - all.size) }
            .setNegativeButton(android.R.string.cancel, null)
            .setOnDismissListener { asked = null }
            .show()
    }

    /** [backups] deleted (Backups.delete, off the main thread), awaited in the process's own scope ([deleting], set at
     * once, so a screen that comes back after a rotation finds it), then [awaitDelete]. */
    private fun delete(backups: List<Backup>, kept: Int = 0) {
        val context = applicationContext
        val names = backups.map { it.file.name }
        val asked = Caracole.background.async(Dispatchers.IO) {
            guarded("the backups couldn't be deleted") { Backups.delete(Caracole.phone(context).parts.stateDir, names) } to kept
        }
        deleting = asked
        awaitDelete(asked)
    }

    /** The delete [asked] awaited (by this screen, or by the one before a rotation): what it deleted and freed said (and
     * the kept Before a restore ones, for Delete all), and the list again. Kept until the screen is left, so a screen
     * turned after it was said says it again. */
    private fun awaitDelete(asked: Deferred<Pair<Result<Deleted>, Int>>) {
        status.say(getString(R.string.backup_deleting))
        deleteAll.isEnabled = false
        scope.launch {
            val (done, kept) = asked.await()
            deleteAll.isEnabled = true
            done.onSuccess { status.say(deletedSaid(it, kept)) }.onFailure { failed(R.string.backups_delete_failed, it) }
            refresh()
        }
    }

    /** "Deleted 3 backups · 1.2 GB freed", the ones an export or a restore held, left, and, for Delete all, the
     * Before a restore ones [kept]. */
    private fun deletedSaid(deleted: Deleted, kept: Int): String {
        val n = deleted.deleted.size
        var said = resources.getQuantityString(R.plurals.backups_deleted, n, n, Syncs.size(this, deleted.bytes))
        val held = deleted.held.size
        if (held > 0) said = resources.getQuantityString(R.plurals.backups_deleted_held, held, said, held)
        if (kept > 0) said = resources.getQuantityString(R.plurals.backups_deleted_kept, kept, said, kept)
        return said
    }

    /** A backup made by hand, as a queued job; the list again once it is over. */
    private fun backUp() {
        status.say(getString(R.string.backup_working))
        backupNow.isEnabled = false
        scope.launch {
            val over = guarded("a backup by hand couldn't be queued") {
                queued { phone -> BackupRunner(phone.parts).backup(Backups.BY_HAND) }
            }
            backupNow.isEnabled = true
            over.onFailure { failed(R.string.backup_failed, it); return@launch }
            status.say(over.getOrNull()?.let { JobViews.line(it).text } ?: getString(R.string.backup_queue_full))
            refresh()
        }
    }

    /** Save a copy: the document picker asked for where [backup]'s copy goes. */
    private fun saveCopy(backup: Backup) {
        exporting = backup.file.name
        val intent = Intent(Intent.ACTION_CREATE_DOCUMENT)
            .addCategory(Intent.CATEGORY_OPENABLE)
            .setType(ZIP)
            .putExtra(Intent.EXTRA_TITLE, Backups.exportName(backup))
        try {
            startActivityForResult(intent, EXPORT)
        } catch (e: android.content.ActivityNotFoundException) {
            exporting = null
            status.say(getString(R.string.backup_no_picker))
        }
    }

    /** Restore from a file: the document picker asked for a saved copy. */
    private fun openFile() {
        val intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
            .addCategory(Intent.CATEGORY_OPENABLE)
            .setType("*/*")
            .putExtra(Intent.EXTRA_MIME_TYPES, ZIPS)
        try {
            startActivityForResult(intent, TAKE_IN)
        } catch (e: android.content.ActivityNotFoundException) {
            status.say(getString(R.string.backup_no_picker))
        }
    }

    /** The saved copy at [uri] taken in as a queued job (BackupRunner's take-in: never beside a backup made, a restore
     * or a sync's backup, and outliving this screen), awaited in the process's own scope ([taking], set at once, so a
     * screen that comes back after a rotation finds it), then [awaitTakeIn]. */
    private fun takeIn(uri: Uri) {
        val context = applicationContext
        val taken = Caracole.background.async(Dispatchers.IO) {
            guarded("a saved copy couldn't be taken in") {
                val phone = Caracole.phone(context)
                val spec = BackupRunner(phone.parts).takeIn(nameOf(context, uri), uri.toString()) { open(context, uri) }
                val job = try {
                    phone.queue.submit(spec).first
                } catch (_: QueueFull) {
                    return@guarded null
                }
                val over = phone.queue.await(job.id)
                over to BackupRunner.takenIn(over)?.let { Backups.of(File(File(phone.parts.stateDir, Backups.FOLDER), it)) }
            }
        }
        taking = taken
        awaitTakeIn(taken)
    }

    /** The take-in [taken] awaited (queued by this screen, or by the one before a rotation): the list again, and the
     * backup's Restore asked at once, or why it wasn't taken in. */
    private fun awaitTakeIn(taken: Deferred<Result<Pair<Job, Backup?>?>>) {
        status.say(getString(R.string.backup_taking_in))
        restoreFile.isEnabled = false
        scope.launch {
            val over = taken.await()
            if (taking === taken) taking = null
            restoreFile.isEnabled = true
            refresh()
            val got = over.getOrElse {
                status.say(getString(R.string.backup_take_failed, why(it)))
                return@launch
            }
            if (got == null) {
                status.say(getString(R.string.backup_queue_full))
                return@launch
            }
            val (job, backup) = got
            if (backup == null) {
                status.say(JobViews.line(job).text)
                return@launch
            }
            status.say(getString(R.string.backup_taken_in))
            askToRestore(backup)
        }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == TAKE_IN) {
            val uri = data?.data
            if (resultCode == RESULT_OK && uri != null) takeIn(uri)
            return
        }
        if (requestCode != EXPORT) return
        val name = exporting
        exporting = null
        val uri = data?.data
        if (resultCode != RESULT_OK || uri == null || name == null) return
        status.say(getString(R.string.backup_exporting))
        scope.launch {
            val said = withContext(Dispatchers.IO) {
                guarded("a backup couldn't be exported") { exportTo(this@BackupsActivity, phone(), name, uri) }
            }.fold({ getString(R.string.backup_exported) }, { getString(R.string.backup_export_failed, why(it)) })
            status.say(said)
        }
    }

    private fun askToRestore(backup: Backup) {
        val date = BackupRunner.date(backup.at)
        asked = AlertDialog.Builder(this)
            .setTitle(getString(R.string.backup_restore_title, date))
            .setMessage(R.string.backup_restore_message)
            .setPositiveButton(R.string.backup_restore_yes) { _, _ -> restore(backup) }
            .setNegativeButton(android.R.string.cancel, null)
            .setOnDismissListener { asked = null }
            .show()
    }

    /** [backup] restored as a queued job, then [afterRestore]. */
    private fun restore(backup: Backup) {
        status.say(getString(R.string.backup_restoring))
        scope.launch {
            val over = guarded("a restore couldn't be queued") { queued { phone -> BackupRunner(phone.parts).restore(backup) } }
            over.onFailure { failed(R.string.restore_failed, it); return@launch }
            status.say(over.getOrNull()?.let { JobViews.line(it).text } ?: getString(R.string.backup_queue_full))
            refresh()
        }
    }

    /** [spec] of the phone queued and awaited in the process's own scope, with what follows a restore over there
     * (done, or failed once its tables came back), so both outlive this screen; null when the queue is full. */
    private suspend fun queued(spec: (Phone) -> JobSpec): Job? {
        val context = applicationContext
        return Caracole.background.async(Dispatchers.IO) {
            val phone = Caracole.phone(context)
            val job = try {
                phone.queue.submit(spec(phone)).first
            } catch (_: QueueFull) {
                return@async null
            }
            val over = phone.queue.await(job.id)
            // A failed restore may have put the tables back before a file failed (PartlyRestored): what follows
            // one is made for it too, and changes nothing for one refused whole.
            if (over.spec.kind == RESTORE_KIND && (over.state == Job.DONE || over.state == Job.FAILED)) {
                afterRestore(context, phone)
            }
            over
        }.await()
    }

    private fun phone(): Phone = Caracole.phone(this)

    private fun fitInsets() {
        // No bar: the page's background under the status bar, the head below it.
        ViewCompat.setOnApplyWindowInsetsListener(findViewById(R.id.root)) { root, insets ->
            val sys = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
            root.setPadding(sys.left, sys.top, sys.right, sys.bottom)
            WindowInsetsCompat.CONSUMED
        }
    }

    private fun dp(value: Int) = (value * resources.displayMetrics.density).toInt()

    companion object {
        const val EXPORT = 1
        const val TAKE_IN = 2
        const val ZIP = "application/zip"
        /** The types a saved copy may come as from a picker's providers (a cloud app's zip is often of the others). */
        val ZIPS = arrayOf(ZIP, "application/x-zip-compressed", "application/octet-stream")
        /** A backup row's Restore is tagged this and the backup's file name. */
        const val RESTORE_TAG = "restore:"
        /** A backup row's ⋯ is tagged this and the backup's file name. */
        const val MENU_TAG = "more:"
        private const val EXPORTING = "exporting"
        private const val SAVE_ITEM = 1
        private const val DELETE_ITEM = 2

        /** The take-in under way, awaited in the process's scope: what a screen that comes back after a rotation
         * awaits. */
        @Volatile private var taking: Deferred<Result<Pair<Job, Backup?>?>>? = null
        /** The delete under way or last done, with the Before a restore ones Delete all kept, awaited in the process's
         * scope: what a screen that comes back after a rotation awaits and says. */
        @Volatile private var deleting: Deferred<Pair<Result<Deleted>, Int>>? = null
        private const val RESTORE_KIND = "restore"

        /** A backup's label as the list says it. */
        fun labelOf(context: Context, label: String?): String = context.getString(when (label) {
            Backups.BY_HAND -> R.string.backup_by_hand
            Backups.DAILY -> R.string.backup_daily
            Backups.BEFORE_SYNC -> R.string.backup_before_sync
            Backups.FROM_FILE -> R.string.backup_from_file
            Backups.BEFORE_RESTORE -> R.string.backup_before_restore
            else -> R.string.backup_other
        })

        /** The backup named [name] exported, as one zip, to [uri] (the document the picker made). */
        fun exportTo(context: Context, phone: Phone, name: String, uri: Uri) {
            val file = File(File(phone.parts.stateDir, Backups.FOLDER), name)
            try {
                val out = context.contentResolver.openOutputStream(uri, "wt") ?: error("the document can't be written")
                out.use { Backups.exportTo(file, it) }
            } catch (e: Exception) {
                // The document the picker made holds no whole export (a backup that lacks a file writes nothing):
                // deleted, so no empty or broken zip is left where the owner put it.
                runCatching { DocumentsContract.deleteDocument(context.contentResolver, uri) }
                throw e
            }
        }

        /** The saved copy at [uri] (the document the picker chose) opened, with its size from its provider where it
         * says one: what the take-in job reads (Backups.takeIn), its caller closing it. */
        fun open(context: Context, uri: Uri): Pair<InputStream, Long?> {
            val size = runCatching {
                context.contentResolver.query(uri, arrayOf(OpenableColumns.SIZE), null, null, null)?.use { c ->
                    if (c.moveToFirst() && !c.isNull(0)) c.getLong(0) else null
                }
            }.getOrNull()
            val input = context.contentResolver.openInputStream(uri) ?: throw IOException("the file can't be opened")
            return input to size
        }

        /** The name of the document at [uri], as its provider says it, else the last part of its address. */
        fun nameOf(context: Context, uri: Uri): String = runCatching {
            context.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
                if (c.moveToFirst() && !c.isNull(0)) c.getString(0) else null
            }
        }.getOrNull()?.takeIf { it.isNotBlank() } ?: uri.lastPathSegment ?: uri.toString()

        /**
         * What follows a restore: the copy of the computer's library read again, the search's answers forgotten, and
         * the phone's pages made again by the render job (the restore owed them all), queued after it; a full queue
         * leaves them owed, for the next start's render job.
         */
        fun afterRestore(context: Context, phone: Phone) {
            Caracole.mirror(context).reload()
            phone.search.invalidate()
            if (phone.render.stale()) {
                try {
                    phone.renderAgain()
                } catch (_: QueueFull) {
                }
            }
        }
    }
}
