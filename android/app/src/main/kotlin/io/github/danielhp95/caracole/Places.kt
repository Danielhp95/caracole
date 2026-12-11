package io.github.danielhp95.caracole

/**
 * Where the reader was on each page the library screen left for another document, by its index in the WebView's
 * history: its address and the WebView's scroll then. MainActivity puts a page a history step brings back at that place
 * (WebView 133 puts a page its back/forward cache restored at its top as it commits it, and puts no place back on an
 * entry the cache held and let go). A step that opens a new entry drops every place past the page left, as the WebView
 * drops that forward history. A place waits for the page left at its index: another address committed there drops it,
 * and it is used up only once it is put back, or the reader or the WebView moved the page first ([used]); a reload of
 * the page before then finds it still waiting. On the UI thread alone.
 */
class Places {
    private val left = LinkedHashMap<Int, Pair<String, Int>>()

    /** The page at [index] ([url]) left at [y]; [opensNew]: for a new entry after it (a link, a page the app opens). */
    fun leaving(index: Int, url: String, y: Int, opensNew: Boolean) {
        if (opensNew) left.keys.removeAll { it > index }
        left.remove(index)
        left[index] = url to y
        while (left.size > MOST) left.remove(left.keys.first())
    }

    /** The place waiting for the page at [index] ([url]): the one it was left at, below its top, kept until [used];
     * a place of another address, or at the top, is dropped. */
    fun waiting(index: Int, url: String?): Int? {
        val (address, y) = left[index] ?: return null
        if (address == url && y > 0) return y
        left.remove(index)
        return null
    }

    /** The place at [index] put back, or no longer to put back. */
    fun used(index: Int) {
        left.remove(index)
    }

    /** The places held, by index (a test's). */
    internal val held: Map<Int, Int> get() = left.mapValues { it.value.second }

    companion object {
        /** At most this many places: the WebView keeps 50 history entries. */
        const val MOST = 50
    }
}
