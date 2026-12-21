package io.github.danielhp95.caracole

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat

/**
 * The app's notification channels but the alerts' (AndroidAlerts'): [JOBS], for the work the phone's caracole does in
 * the foreground (its job queue's: SyncService), [SYNCS], the unattended sync's word of the conflicts it left
 * ([conflictsLeft]), and [SHARES], what a file shared to the app came to while the library page wasn't in front
 * ([shared]).
 */
object Notifications {
    const val JOBS = "jobs"
    const val SYNCS = "syncs"
    const val SHARES = "shares"

    /** The first of the shares' notifications: each share's own, SHARED, SHARED + 1, … ([nextShare]), so a second
     * share never replaces the first's answer unread. */
    const val SHARED = 6000
    private val shares = java.util.concurrent.atomic.AtomicInteger((System.currentTimeMillis() / 1000 % 1024).toInt())

    /** The next share's notification id: SHARED and up, round 1024 of them. */
    fun nextShare(): Int = SHARED + (shares.getAndIncrement() and 0x3ff)

    /** The conflicts' notification: one, replaced by the next sync's, taken back by one that left none. */
    const val CONFLICTS = 4

    /** The request codes of the conflicts' Choose (and tap) and Not now. */
    private const val CHOOSE = 41
    private const val NOT_NOW = 42

    /** Whether a notification is seen: notifications on for the app, and its channel, of [importance] (null: none
     * made), not blocked by the owner. */
    fun reaches(enabled: Boolean, importance: Int?): Boolean =
        enabled && importance != NotificationManager.IMPORTANCE_NONE

    /** The [JOBS] channel, made once. */
    fun channel(context: Context) = made(context, JOBS, R.string.jobs_channel, NotificationManager.IMPORTANCE_LOW)

    /**
     * Sync on Wi-Fi's [count] conflicts left (each a unit changed on both sides, left as it is on both), on [SYNCS]:
     * titled "2 songs changed on both sides" ([songs]: every one a song's; else "2 changes on both sides"), its text
     * the songs' [names] (Syncs.conflictNames). Its tap and its Choose open the library page's sync sheet
     * ([LibraryAt.EXTRA] "sync"), where the cards ask, and take it away ([Answered]); its Not now takes it away
     * ([NotNowReceiver]).
     * Nothing when the owner took the right to notify back.
     */
    fun conflictsLeft(context: Context, count: Int, songs: Boolean, names: List<String>) {
        made(context, SYNCS, R.string.syncs_channel, NotificationManager.IMPORTANCE_DEFAULT)
        val manager = NotificationManagerCompat.from(context)
        if (!manager.areNotificationsEnabled()) return
        val title = context.resources.getQuantityString(
            if (songs) R.plurals.conflicts_title else R.plurals.conflicts_title_changes, count, count)
        val text = Syncs.conflictNames(names, count)
        val sheet = PendingIntent.getActivity(context, CHOOSE,
            Intent(context, MainActivity::class.java).putExtra(LibraryAt.EXTRA, MainActivity.SYNC)
                .putExtra(Answered.EXTRA, CONFLICTS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val notification = NotificationCompat.Builder(context, SYNCS)
            .setSmallIcon(R.drawable.ic_notify)
            .setContentTitle(title)
            .setContentText(text)
            .setStyle(NotificationCompat.BigTextStyle().bigText(text))
            .setContentIntent(sheet)
            .addAction(0, context.getString(R.string.choose), sheet)
            .addAction(0, context.getString(R.string.not_now), NotNowReceiver.intent(context, CONFLICTS, NOT_NOW))
            .setAutoCancel(true)
            .build()
        try {
            manager.notify(CONFLICTS, notification)
        } catch (_: SecurityException) {
            // The right to notify taken back meanwhile: nothing is said.
        }
    }

    /**
     * A file shared to the app answered ([answer]: "Filed in Greensleeves", its file's name) as notification [id], on
     * [SHARES]; a share of several said once ([ShareAnswer.journal]), its button Open the Journal; where it was filed
     * for a song, its button Open the song opens the library page at the song's card
     * ([LibraryAt.EXTRA] "song:<id>") and takes it away ([Answered]). A tap elsewhere opens the library. Nothing when
     * the owner took the right to notify back or blocked the shares' channel (false then: ShareRoute keeps it for the
     * library page).
     */
    fun shared(context: Context, id: Int, answer: ShareAnswer): Boolean {
        made(context, SHARES, R.string.shares_channel, NotificationManager.IMPORTANCE_DEFAULT)
        val manager = NotificationManagerCompat.from(context)
        if (!reaches(manager.areNotificationsEnabled(), manager.getNotificationChannel(SHARES)?.importance)) return false
        val library = PendingIntent.getActivity(context, 0, Intent(context, MainActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val builder = NotificationCompat.Builder(context, SHARES)
            .setSmallIcon(R.drawable.ic_notify)
            .setContentTitle(answer.title)
            .setContentText(answer.text)
            .setStyle(NotificationCompat.BigTextStyle().bigText(answer.text))
            .setContentIntent(library)
            .setAutoCancel(true)
        if (answer.journal) {
            val journal = PendingIntent.getActivity(context, id, Intent(context, MainActivity::class.java)
                .putExtra(LibraryAt.EXTRA, "journal").putExtra(Answered.EXTRA, id)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP),
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
            builder.addAction(0, context.getString(R.string.open_journal), journal)
        }
        if (!answer.journal) answer.songId?.let { song ->
            val open = PendingIntent.getActivity(context, id, Intent(context, MainActivity::class.java)
                .putExtra(LibraryAt.EXTRA, "song:$song").putExtra(Answered.EXTRA, id)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP),
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
            builder.addAction(0, context.getString(R.string.open_song), open)
        }
        return try {
            manager.notify(id, builder.build())
            true
        } catch (_: SecurityException) {
            false  // the right to notify taken back meanwhile
        }
    }

    /** A sync that left no conflict: the notification of the conflicts an earlier one left, if any, taken back (they
     * were settled since, in the sheet or on the computer). */
    fun noConflictsLeft(context: Context) {
        NotificationManagerCompat.from(context).cancel(CONFLICTS)
    }

    private fun made(context: Context, id: String, name: Int, importance: Int) {
        val manager = context.getSystemService(NotificationManager::class.java) ?: return
        if (manager.getNotificationChannel(id) != null) return
        manager.createNotificationChannel(NotificationChannel(id, context.getString(name), importance))
    }
}
