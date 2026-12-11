package io.github.danielhp95.caracole

import android.app.Activity
import android.app.ActivityManager
import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Bundle
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import io.github.danielhp95.caracole.core.health.Alerts
import io.github.danielhp95.caracole.core.lookup.LookupWords
import io.github.danielhp95.caracole.core.web.Dates
import java.time.Instant
import java.util.Collections
import java.util.WeakHashMap
import java.util.concurrent.atomic.AtomicInteger

/**
 * The phone's alerts as Android notifications on their own channel, [CHANNEL] (Caracole gives it to the phone, made
 * once a process at its start):
 *
 * - [blocked]: a block a lookup met, titled by what happened ("Ultimate Guitar blocked caracole"), saying when its
 *   cooldown ends ("Nothing is asked of it until 28 Nov, 13:00"), its button Open Sites: once a cooldown, so a second block within it (the same cooldown's end) posts none,
 *   even after the app starts again (the cooldown posted is kept in [PREFS]);
 * - [outdated]: the app's yt-dlp out of date (Outdated), "YouTube audio out of date", Open Settings: once a version, ever: out of date set again for the same
 *   version after its 7 days posts no second alert (the version told is kept in [PREFS]);
 * - [failed]: a job that failed while the app was in the background, none for a quiet one (an automatic job's: the
 *   phone's afterJob asks none), titled by its line ("Not imported: GitHub answered 503"), its text the job's
 *   name, its button Open the Journal. In the
 *   background means no screen of the app's is started, by the activities' lifecycle; a screen that started before
 *   this was made (the phone is made on another thread as the library screen opens) is counted by the process being
 *   in the foreground then, until a screen stops.
 *
 * The app's name is never in a title: Android prints it above each. Nothing is posted while the owner hasn't let the
 * app notify. A tap on one opens the library screen. Being
 * made at the phone's start, it also keeps the daily backup scheduled ([BackupWorker.schedule]).
 */
class AndroidAlerts(context: Context) : Alerts {
    private val context: Context = context.applicationContext
    private val prefs = this.context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
    private val started: MutableSet<Activity> = Collections.newSetFromMap(WeakHashMap())
    @Volatile private var seenInForeground = false
    private val failures = AtomicInteger(firstFailure(System.currentTimeMillis()))

    init {
        channel(this.context)
        val info = ActivityManager.RunningAppProcessInfo()
        ActivityManager.getMyMemoryState(info)
        seenInForeground = info.importance <= ActivityManager.RunningAppProcessInfo.IMPORTANCE_FOREGROUND
        (this.context as? Application)?.registerActivityLifecycleCallbacks(object : Application.ActivityLifecycleCallbacks {
            override fun onActivityStarted(activity: Activity) {
                synchronized(started) { started.add(activity) }
            }

            override fun onActivityStopped(activity: Activity) {
                synchronized(started) { started.remove(activity) }
                seenInForeground = false
            }

            override fun onActivityCreated(activity: Activity, savedInstanceState: Bundle?) {}
            override fun onActivityResumed(activity: Activity) {}
            override fun onActivityPaused(activity: Activity) {}
            override fun onActivitySaveInstanceState(activity: Activity, outState: Bundle) {}
            override fun onActivityDestroyed(activity: Activity) {}
        })
        try {
            BackupWorker.schedule(this.context)
        } catch (_: IllegalStateException) {
            // WorkManager isn't there (a test's context): no daily backup is scheduled from here.
        }
    }

    /** Whether the owner is in the app: one of its screens started (or, before any stopped, its process in the
     * foreground as this was made). */
    fun inForeground(): Boolean = seenInForeground || synchronized(started) { started.isNotEmpty() }

    override fun blocked(provider: String, until: Instant?, message: String) {
        val mark = until?.toString() ?: "-"
        val key = BLOCKED + provider
        synchronized(this) {
            if (prefs.getString(key, null) == mark) return
            prefs.edit().putString(key, mark).apply()
        }
        val name = LookupWords.NAMES[provider] ?: provider
        val title = context.getString(R.string.alert_blocked, name)
        val end = until?.let { context.getString(R.string.alert_until, Dates.said(it, Instant.now())) }
        val text = listOfNotNull(end, message.trim().takeIf { it.isNotEmpty() }).joinToString("\n")
        val id = BLOCKED_ID + (provider.hashCode() and 0x3ff)
        post(id, title, text, context.getString(R.string.open_sites) to library(id, "sites"))
    }

    /** yt-dlp out of date: once a version (the version told kept in [PREFS]), its words the row's and the job's. */
    override fun outdated(version: String, words: String) {
        synchronized(this) {
            if (prefs.getString(OUTDATED, null) == version) return
            prefs.edit().putString(OUTDATED, version).apply()
        }
        val settings = PendingIntent.getActivity(context, OUTDATED_ID,
            Intent(context, SettingsActivity::class.java).putExtra(Answered.EXTRA, OUTDATED_ID)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        post(OUTDATED_ID, context.getString(R.string.alert_outdated), words,
             context.getString(R.string.open_settings) to settings)
    }

    /** A job that failed: titled by its [line] (what happened), its text the job's [title]. */
    override fun failed(title: String, line: String) {
        if (inForeground()) return
        val id = failedId(failures.getAndIncrement())
        post(id, line, title, context.getString(R.string.open_journal) to library(id, "journal"))
    }

    /** The library page at [at] (LibraryAt.EXTRA), from notification [id]'s button, which it takes away ([Answered]);
     * the id is its pending intent's request code, so each notification's button keeps its own. */
    private fun library(id: Int, at: String): PendingIntent = PendingIntent.getActivity(context, id,
        Intent(context, MainActivity::class.java).putExtra(LibraryAt.EXTRA, at).putExtra(Answered.EXTRA, id)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP),
        PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)

    /** Notification [id]: [title], [text] (its first line shown, the whole pulled down), and one button, [action]'s
     * words and what it opens. */
    private fun post(id: Int, title: String, text: String, action: Pair<String, PendingIntent>) {
        val manager = NotificationManagerCompat.from(context)
        if (!manager.areNotificationsEnabled()) return
        val open = PendingIntent.getActivity(context, 0, Intent(context, MainActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val notification = NotificationCompat.Builder(context, CHANNEL)
            .setSmallIcon(R.drawable.ic_notify)
            .setContentTitle(title)
            .setContentText(text.lineSequence().firstOrNull().orEmpty())
            .setStyle(NotificationCompat.BigTextStyle().bigText(text))
            .setContentIntent(open)
            .addAction(0, action.first, action.second)
            .setAutoCancel(true)
            .build()
        try {
            manager.notify(id, notification)
        } catch (_: SecurityException) {
            // The owner took the right to notify back meanwhile: nothing is said.
        }
    }

    companion object {
        /** The alerts' notification channel (its name: R.string.alerts_channel). */
        const val CHANNEL = "alerts"

        /** Where the cooldown each provider's last block alert was for is kept. */
        const val PREFS = "alerts"
        private const val BLOCKED = "blocked:"
        private const val OUTDATED = "outdated"
        internal const val OUTDATED_ID = 3000

        /** The notifications' ids, each also its button's request code: a block's, a failure's. */
        private const val BLOCKED_ID = 1000
        private const val FAILED_ID = 2000

        /** The failures' ids: FAILED_ID and up, round [FAILURES] of them, clear of [OUTDATED_ID]. */
        private const val FAILURES = 1000

        /** Failure [n]'s notification id. */
        internal fun failedId(n: Int): Int = FAILED_ID + Math.floorMod(n, FAILURES)

        /** A process's first failure, seeded from the clock as Notifications' shares are, so that its first
         * notification never replaces one an earlier process posted and the owner hasn't read. */
        internal fun firstFailure(nowMillis: Long): Int = (nowMillis / 1000 % FAILURES).toInt()

        /** The alerts' channel, made once. */
        fun channel(context: Context) {
            val manager = context.getSystemService(NotificationManager::class.java) ?: return
            if (manager.getNotificationChannel(CHANNEL) != null) return
            manager.createNotificationChannel(
                NotificationChannel(CHANNEL, context.getString(R.string.alerts_channel), NotificationManager.IMPORTANCE_DEFAULT))
        }
    }
}
