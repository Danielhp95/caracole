package io.github.danielhp95.caracole

/**
 * Where the reader was on each page the library screen left for another document, by its index in the WebView's
 * history: its address, the WebView's scroll then and the view's width it was in. MainActivity puts a page a history
 * step brings back at that place (WebView 133 puts a page its back/forward cache restored at its top as it commits it,
 * and puts no place back on an entry the cache held and let go). A step that opens a new entry drops every place past
 * the page left, as the WebView drops that forward history. A place waits for the page left at its index: another
 * address committed there drops it, as does a view of another width (the screen turned or resized: the page reflowed,
 * and the place, in pixels of the old width, means nothing; the WebView's own restoration stands), and a page opened
 * anew there ([committed]). It is used up once it is put back, or the reader or the WebView moved the page first
 * ([used]); a reload of the page before then finds it still waiting. On the UI thread alone.
 */
class Places {
    private class Place(val url: String, val y: Int, val width: Int)

    private val left = LinkedHashMap<Int, Place>()

    /** The page at [index] ([url]) left at [y] in a view [width] wide; [opensNew]: for a new entry after it (a link, a
     * page the app opens). */
    fun leaving(index: Int, url: String, y: Int, width: Int, opensNew: Boolean) {
        if (opensNew) left.keys.removeAll { it > index }
        left.remove(index)
        left[index] = Place(url, y, width)
        while (left.size > MOST) left.remove(left.keys.first())
    }

    /** The place waiting for the page at [index] ([url]) in a view [width] wide: the one it was left at, below its top,
     * kept until [used]; a place of another address, at the top, or of another width is dropped. */
    fun waiting(index: Int, url: String?, width: Int): Int? {
        val place = left[index] ?: return null
        if (place.url == url && place.y > 0 && place.width == width) return place.y
        left.remove(index)
        return null
    }

    /**
     * The page at [index] committed with a place waiting: how it came, as the place is put back, "restored" (the
     * back/forward cache's, [restored]), "loaded" (a history step's load: its navigation [type] `back_forward`) or
     * "reloaded" (`reload`); or null, a page opened anew, never placed, whose place is used up so that a later reload
     * of the new page is never pulled to it. But for one whole already at its commit ([complete]): a restored page
     * whose own reload asked for the page before its commit was heard reads so, and its place waits for that reload.
     */
    fun committed(index: Int, restored: Boolean, type: String?, complete: Boolean): String? {
        val how = when {
            restored -> "restored"
            type == "back_forward" -> "loaded"
            type == "reload" -> "reloaded"
            else -> null
        }
        if (how == null && !complete) left.remove(index)
        return how
    }

    /** The place at [index] put back, or no longer to put back. */
    fun used(index: Int) {
        left.remove(index)
    }

    /** The places held, by index (a test's). */
    internal val held: Map<Int, Int> get() = left.mapValues { it.value.y }

    companion object {
        /** At most this many places: the WebView keeps 50 history entries. */
        const val MOST = 50
    }
}
