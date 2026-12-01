package io.github.danielhp95.caracole

import java.net.URI

/**
 * A pull down at the top of the library page syncs (the owner's ask of 2026-11-30, the usual gesture for "bring this
 * up to date"): the quiet sync Sync on Wi-Fi runs ([Syncs.run]), never the sheet. [MainActivity] wraps its WebView in a
 * SwipeRefreshLayout that asks [mayPull] whether a pull may start, and, once it does, [OPEN_LAYER_JS] whether a dialog
 * is open over the page (the filter panel, the sync sheet), which takes it back.
 */
object PullToSync {
    /** Whether [url] is the phone's library page (at [origin], its path `/` or `/index.html`) and it is at its top. */
    fun mayPull(url: String?, origin: String?, canScrollUp: Boolean): Boolean {
        if (canScrollUp || url == null || origin == null) return false
        val at = try {
            URI(url)
        } catch (e: Exception) {
            return false
        }
        val home = try {
            URI(origin)
        } catch (e: Exception) {
            return false
        }
        if (at.scheme != home.scheme || at.host != home.host || at.port != home.port) return false
        return at.rawPath.isNullOrEmpty() || at.rawPath == "/" || at.rawPath == "/index.html"
    }

    /** True while a dialog is open over the page: a pull then syncs nothing. */
    const val OPEN_LAYER_JS = "document.querySelector('dialog[open]') !== null"
}
