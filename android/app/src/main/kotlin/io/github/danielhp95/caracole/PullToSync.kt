package io.github.danielhp95.caracole

import java.net.URI

/**
 * A pull down at the top of the library page syncs (the owner's ask of 2026-11-30, the usual gesture for "bring this
 * up to date"): the quiet sync Sync on Wi-Fi runs ([Syncs.run]), never the sheet. [MainActivity] wraps its WebView in a
 * SwipeRefreshLayout that asks [mayPull] whether a pull may start, the page having said yes at the finger's point
 * ([pullableAt]); [OPEN_LAYER_JS] checks again once it fires.
 */
object PullToSync {
    /** Whether [url] is the phone's library page (at [origin], its path `/` or `/index.html`) showing its Library tab
     * (no `tab=` in its address, or `tab=library`: the Songbooks tab's grips drag songs down, the other tabs aren't
     * the library) and it is at its top. */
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
        if (!(at.rawPath.isNullOrEmpty() || at.rawPath == "/" || at.rawPath == "/index.html")) return false
        val tab = at.rawFragment.orEmpty().split('&').firstOrNull { it.startsWith("tab=") }?.removePrefix("tab=")
        return tab == null || tab == "library"
    }

    /** True while a dialog is open over the page: a pull then syncs nothing. */
    const val OPEN_LAYER_JS = "document.querySelector('dialog[open]') !== null"

    /**
     * Asked as a finger goes down at ([x], [y]) CSS pixels of the page: true when a pull may start there, no dialog
     * open (the sync sheet, the filter sheet) and nothing under the finger scrolled down (a sheet's or the pane's own
     * box, the Journal's output), so a drag down there scrolls it back up, never pulls (the review of 2026-11-30), and
     * nothing under it that takes its own touches (`touch-action: none`: a songbook song's grip, whose drag down is
     * the page's).
     * Until the page answers true, no pull starts.
     */
    fun pullableAt(x: Float, y: Float): String =
        "(() => { if (document.querySelector('dialog[open]')) return false; " +
            "for (let n = document.elementFromPoint($x, $y); n && n !== document.documentElement; n = n.parentElement) " +
            "{ if (n.scrollTop > 0 || getComputedStyle(n).touchAction === 'none') return false; } return true; })()"
}
