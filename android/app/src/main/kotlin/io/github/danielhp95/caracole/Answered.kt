package io.github.danielhp95.caracole

import android.content.Context
import android.content.Intent
import androidx.core.app.NotificationManagerCompat

/**
 * A notification's button answered: the screen it opens takes that notification away ([cancel], its id the intent's
 * [EXTRA]), as Not now does ([NotNowReceiver]). Android takes an auto-cancel notification away on a tap of its body
 * alone, never on a button.
 */
object Answered {
    /** The notification whose button opened the screen. */
    const val EXTRA = "notification"

    /** The notification named by [intent]'s [EXTRA], if any, taken away. */
    fun cancel(context: Context, intent: Intent?) {
        val id = intent?.getIntExtra(EXTRA, -1) ?: -1
        if (id >= 0) NotificationManagerCompat.from(context).cancel(id)
    }
}
