package io.github.danielhp95.caracole

/**
 * Where the reader was on each page the library screen left for another document, by its index in the WebView's
 * history: its address and the WebView's scroll then. MainActivity puts a page a history step brings back at that place
 * (WebView 133 puts a page its back/forward cache restored at its top as it commits it, and puts no place back on an
 * entry the cache held and let go). A step that opens a new entry drops every place past the page left, as the WebView
 * drops that forward history; a place is used once, by the next page committed at its index, and only for the page left
 * there. On the UI thread alone.
 */
class Places {
    private val left = HashMap<Int, Pair<String, Int>>()

    /** The page at [index] ([url]) left at [y]; [opensNew]: for a new entry after it (a link, a page the app opens). */
    fun leaving(index: Int, url: String, y: Int, opensNew: Boolean) {
        if (opensNew) left.keys.removeAll { it > index }
        left[index] = url to y
    }

    /** The page committed at [index] ([url]): the place it was left at, when it is the page left there and was left
     * below its top; its place is gone either way. */
    fun committed(index: Int, url: String?): Int? {
        val (address, y) = left.remove(index) ?: return null
        return y.takeIf { address == url && it > 0 }
    }

    /** The indexes holding a place (a test's). */
    internal val indexes: Set<Int> get() = left.keys.toSet()
}
