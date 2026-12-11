package io.github.danielhp95.caracole

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.content.Intent
import android.content.res.Configuration
import android.net.Uri
import android.provider.DocumentsContract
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
import io.github.danielhp95.caracole.server.Phone
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.JobSpec
import io.github.danielhp95.caracole.server.jobs.JobViews
import io.github.danielhp95.caracole.server.jobs.QueueFull
import io.github.danielhp95.caracole.server.lookups.BackupRunner
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.MainScope
import kotlinx.coroutines.async
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File

/**
 * The phone's backups, from Settings' Backups row, under the pages' head (its arrow back to Settings): one line, "Three
 * of each kind are kept. How backups work ›" (a dialog), then a card for each kind ([BackupCards]): By hand, with Back
 * up now in its head, Daily, "While the phone is idle", and Before a sync. Each backup is a line, newest first (when,
 * its size, and how many of its kept files it doesn't hold: a copy of the tables alone, say), and its ⋯: Restore
 * (asked first; refused, nothing changed, when it can't put every kept file's bytes back) and Save a copy (the
 * document picker's ACTION_CREATE_DOCUMENT, a zip of the copy and the files it keeps: Backups.exportTo, which refuses
 * one that doesn't hold them all). A backup and a restore are the phone's queued jobs
 * (BackupRunner's), never run beside a lookup's write, each said on the Requests tab too; once a restore is done, the
 * copy of the computer's library is read again, the search's answers forgotten and the phone's pages made again by
 * the render job ([afterRestore]).
 */
class BackupsActivity : Activity() {
    private lateinit var cards: LinearLayout
    private lateinit var status: TextView

    /** Back up now, in the By hand card's head, once the backups are listed. */
    private var backupNow: Button? = null

    /** A backup by hand queued and not over: Back up now off. */
    private var working = false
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
        exporting = savedInstanceState?.getString(EXPORTING)
        refresh()
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        exporting?.let { outState.putString(EXPORTING, it) }
    }

    override fun onDestroy() {
        scope.cancel()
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
        status.text = getString(words, why(e))
    }

    private fun show(backups: List<Backup>) {
        cards.removeAllViews()
        for (card in BackupCards.of(backups)) cards.addView(card(card))
    }

    /** A kind's card: its head, then a line a backup, or "None yet". */
    private fun card(card: BackupCards.Card): View {
        val view = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundResource(R.drawable.card)
            setPadding(dp(16), dp(12), dp(16), dp(12))
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT,
                                                     LinearLayout.LayoutParams.WRAP_CONTENT).apply { bottomMargin = dp(12) }
        }
        val head = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = dp(44)
        }
        head.addView(TextView(this, null, 0, R.style.CardHead).apply { text = labelOf(this@BackupsActivity, card.label) })
        when (card.label) {
            Backups.BY_HAND -> {
                head.addView(View(this), LinearLayout.LayoutParams(0, 0, 1f))
                head.addView(Button(this, null, 0, R.style.PillFilled).apply {
                    id = R.id.backup_now
                    text = getString(R.string.backup_now)
                    isEnabled = !working
                    setOnClickListener { backUp() }
                }.also { backupNow = it })
            }
            Backups.DAILY -> head.addView(TextView(this, null, 0, R.style.Hint).apply {
                text = getString(R.string.backups_daily_hint)
                setPadding(dp(8), 0, 0, 0)
            })
        }
        view.addView(head)
        if (card.backups.isEmpty()) {
            view.addView(TextView(this, null, 0, R.style.Hint).apply {
                text = getString(R.string.backups_none)
                setPadding(0, dp(4), 0, dp(4))
            })
        }
        for (backup in card.backups) view.addView(line(backup))
        return view
    }

    /** A backup's line: its date, its size (and the files it doesn't hold, its schema where it isn't the phone's),
     * then its ⋯. */
    private fun line(backup: Backup): View {
        val name = backup.file.name
        val date = BackupRunner.date(backup.at)
        val line = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            minimumHeight = dp(48)
            tag = name
        }
        line.addView(TextView(this).apply {
            val said = getString(R.string.backup_line, date, Syncs.size(this@BackupsActivity, backup.size))
            val files = if (backup.missing == 0) said else getString(R.string.backup_row_missing, said, backup.missing)
            text = BackupCards.schemaSaid(backup)?.let {
                val words = when (it.kind) {
                    BackupCards.Schema.Kind.OLDER -> R.string.backup_row_older
                    BackupCards.Schema.Kind.NEWER -> R.string.backup_row_newer
                    BackupCards.Schema.Kind.NONE -> R.string.backup_row_none
                }
                getString(words, files, it.version)
            } ?: files
            setTextColor(getColor(R.color.text))
            textSize = 15f
        }, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        line.addView(ImageButton(this).apply {
            setImageResource(R.drawable.ic_more_line)
            imageTintList = getColorStateList(R.color.text)
            background = getDrawable(selectable())
            contentDescription = getString(R.string.backup_more, date)
            tag = MENU_TAG + name
            setOnClickListener { more(it, backup) }
        }, LinearLayout.LayoutParams(dp(48), dp(48)))
        return line
    }

    /** The theme's borderless ripple, for a line's ⋯. */
    private fun selectable(): Int {
        val value = android.util.TypedValue()
        theme.resolveAttribute(android.R.attr.selectableItemBackgroundBorderless, value, true)
        return value.resourceId
    }

    /** A line's ⋯: Restore where a restore would take it, and Save a copy where the backup holds every file. */
    private fun more(anchor: View, backup: Backup) {
        val popup = PopupMenu(this, anchor)
        popup.menu.add(0, RESTORE, 0, R.string.backup_restore).isEnabled = BackupCards.canRestore(backup)
        popup.menu.add(0, SAVE_COPY, 1, R.string.backup_save_copy).isEnabled = BackupCards.canSaveCopy(backup)
        popup.setOnMenuItemClickListener { item ->
            when (item.itemId) {
                RESTORE -> askToRestore(backup)
                SAVE_COPY -> saveCopy(backup)
            }
            true
        }
        popup.show()
    }

    /** A backup made by hand, as a queued job; the list again once it is over. */
    private fun backUp() {
        status.text = getString(R.string.backup_working)
        working = true
        backupNow?.isEnabled = false
        scope.launch {
            val over = guarded("a backup by hand couldn't be queued") {
                queued { phone -> BackupRunner(phone.parts).backup(Backups.BY_HAND) }
            }
            working = false
            backupNow?.isEnabled = true
            over.onFailure { failed(R.string.backup_failed, it); return@launch }
            status.text = over.getOrNull()?.let { JobViews.line(it).text } ?: getString(R.string.backup_queue_full)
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
            status.text = getString(R.string.backup_no_picker)
        }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != EXPORT) return
        val name = exporting
        exporting = null
        val uri = data?.data
        if (resultCode != RESULT_OK || uri == null || name == null) return
        status.text = getString(R.string.backup_exporting)
        scope.launch {
            status.text = withContext(Dispatchers.IO) {
                guarded("a backup couldn't be exported") { exportTo(this@BackupsActivity, phone(), name, uri) }
            }.fold({ getString(R.string.backup_exported) }, { getString(R.string.backup_export_failed, why(it)) })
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
        status.text = getString(R.string.backup_restoring)
        scope.launch {
            val over = guarded("a restore couldn't be queued") { queued { phone -> BackupRunner(phone.parts).restore(backup) } }
            over.onFailure { failed(R.string.restore_failed, it); return@launch }
            status.text = over.getOrNull()?.let { JobViews.line(it).text } ?: getString(R.string.backup_queue_full)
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
        const val ZIP = "application/zip"
        /** A backup line's ⋯ is tagged this and the backup's file name. */
        const val MENU_TAG = "more:"
        private const val RESTORE = 1
        private const val SAVE_COPY = 2
        private const val EXPORTING = "exporting"
        private const val RESTORE_KIND = "restore"

        /** A backup's label as the list says it. */
        fun labelOf(context: Context, label: String?): String = context.getString(when (label) {
            Backups.BY_HAND -> R.string.backup_by_hand
            Backups.DAILY -> R.string.backup_daily
            Backups.BEFORE_SYNC -> R.string.backup_before_sync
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
