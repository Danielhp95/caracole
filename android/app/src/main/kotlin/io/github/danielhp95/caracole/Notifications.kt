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
 * the foreground (its job queue's: SyncService), and [SYNCS], the unattended sync's word of the conflicts it left
 * ([conflictsLeft]).
 */
object Notifications {
    const val JOBS = "jobs"
    const val SYNCS = "syncs"

    /** The conflicts' notification: one, replaced by the next sync's, taken back by one that left none. */
    const val CONFLICTS = 4

    /** The request codes of the conflicts' Choose (and tap) and Not now. */
    private const val CHOOSE = 41
    private const val NOT_NOW = 42

    /** The [JOBS] channel, made once. */
    fun channel(context: Context) = made(context, JOBS, R.string.jobs_channel, NotificationManager.IMPORTANCE_LOW)

    /**
     * Sync on Wi-Fi's [count] conflicts left (each a unit changed on both sides, left as it is on both), on [SYNCS]:
     * titled "2 songs changed on both sides" ([songs]: every one a song's; else "2 changes on both sides"), its text
     * the songs' [names] (Syncs.conflictNames). Its tap and its Choose open the library page's sync sheet
     * ([LibraryAt.EXTRA] "sync"), where the cards ask; its Not now takes it away ([NotNowReceiver]).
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
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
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
