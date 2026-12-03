package io.github.danielhp95.caracole

import android.content.Context
import android.content.SharedPreferences
import androidx.core.content.edit

/** The settings and the last unattended sync's outcome, in the app's own preferences. */
class Settings(private val prefs: SharedPreferences) {
    constructor(context: Context) : this(context.applicationContext.getSharedPreferences("caracole", Context.MODE_PRIVATE))

    /** caracole serve's address, as typed. */
    var server: String
        get() = prefs.getString(SERVER, "") ?: ""
        set(value) = prefs.edit { putString(SERVER, value) }

    /** Whether the app syncs on Wi-Fi by itself. */
    var syncOnWifi: Boolean
        get() = prefs.getBoolean(WIFI, false)
        set(value) = prefs.edit { putBoolean(WIFI, value) }

    /** The pages' text size, in percent of their own ([TextZoom]): as the last pinch left it. */
    var textZoom: Int
        get() = TextZoom.fitted(prefs.getInt(TEXT_ZOOM, TextZoom.DEFAULT))
        set(value) = prefs.edit { putInt(TEXT_ZOOM, TextZoom.fitted(value)) }

    /** The last catalogues job whose metered question was answered (SiteCatalogues.keyOf), so no screen asks it
     * again. */
    var cataloguesAnswered: String?
        get() = prefs.getString(CATALOGUES_ANSWERED, null)
        set(value) = prefs.edit { if (value == null) remove(CATALOGUES_ANSWERED) else putString(CATALOGUES_ANSWERED, value) }

    /** How the last unattended sync ended (Sync on Wi-Fi by itself: [Syncs.run]). */
    var lastOutcome: Outcome?
        get() = if (prefs.contains(LAST_AT)) Outcome(prefs.getLong(LAST_AT, 0), prefs.getBoolean(LAST_OK, false),
                                                     prefs.getString(LAST_TEXT, "") ?: "", prefs.getString(LAST_NEXT, null))
                else null
        set(value) = prefs.edit {
            if (value == null) remove(LAST_AT).remove(LAST_OK).remove(LAST_TEXT).remove(LAST_NEXT)
            else {
                putLong(LAST_AT, value.at).putBoolean(LAST_OK, value.ok).putString(LAST_TEXT, value.text)
                if (value.next == null) remove(LAST_NEXT) else putString(LAST_NEXT, value.next)
            }
        }

    private companion object {
        const val SERVER = "server"
        const val WIFI = "sync_on_wifi"
        const val TEXT_ZOOM = "text_zoom"
        const val LAST_AT = "last_sync_at"
        const val LAST_OK = "last_sync_ok"
        const val LAST_TEXT = "last_sync_text"
        const val LAST_NEXT = "last_sync_next"
        const val CATALOGUES_ANSWERED = "catalogues_answered"
    }
}
