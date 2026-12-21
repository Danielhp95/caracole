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
        set(value) {
            prefs.edit { putBoolean(WIFI, value) }
            if (!value) unreached = null  // what Wi-Fi found is no news once it no longer looks
        }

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

    /** The last time Sync on Wi-Fi found no caracole at the address ([Syncs.run]'s probe), until a sync reaches it:
     * Settings says it, never a notification. */
    var unreached: Unreached?
        get() = if (prefs.contains(UNREACHED_AT)) Unreached(prefs.getLong(UNREACHED_AT, 0),
                                                            prefs.getString(UNREACHED_ADDRESS, "") ?: "",
                                                            prefs.getString(UNREACHED_WORDS, "") ?: "")
                else null
        set(value) = prefs.edit {
            if (value == null) remove(UNREACHED_AT).remove(UNREACHED_ADDRESS).remove(UNREACHED_WORDS)
            else putLong(UNREACHED_AT, value.at).putString(UNREACHED_ADDRESS, value.address)
                .putString(UNREACHED_WORDS, value.words)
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
        const val UNREACHED_AT = "unreached_at"
        const val UNREACHED_ADDRESS = "unreached_address"
        const val UNREACHED_WORDS = "unreached_words"
    }
}

/** Sync on Wi-Fi found no caracole at [address] (as typed), [at] a time (ms), [words] why (the sheet's words: "No
 * answer from …", a page that isn't caracole's). */
data class Unreached(val at: Long, val address: String, val words: String)
