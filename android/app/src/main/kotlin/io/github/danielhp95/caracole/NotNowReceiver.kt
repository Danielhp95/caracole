package io.github.danielhp95.caracole

import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import androidx.core.app.NotificationManagerCompat

/**
 * A notification's Not now (the conflicts' a sync left, Notifications.conflictsLeft): the notification named by
 * [EXTRA_ID] taken away, nothing else done. The app's own (the manifest's, not exported): only its own pending intent
 * reaches it.
 */
class NotNowReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val id = intent.getIntExtra(EXTRA_ID, -1)
        if (id >= 0) NotificationManagerCompat.from(context).cancel(id)
    }

    companion object {
        /** The notification to take away. */
        const val EXTRA_ID = "id"

        /** The broadcast that takes notification [id] away, its pending intent's request code [code]. */
        fun intent(context: Context, id: Int, code: Int): PendingIntent = PendingIntent.getBroadcast(context, code,
            Intent(context, NotNowReceiver::class.java).putExtra(EXTRA_ID, id),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
    }
}
