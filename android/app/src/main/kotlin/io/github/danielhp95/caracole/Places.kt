package io.github.danielhp95.caracole

/**
 * Where the reader was on each page the library screen left for another document, by its index in the WebView's
 * history: its address, the WebView's scroll then and the view's width it was in. MainActivity puts a page a history
 * step brings back at that place (WebView 133 puts a page its back/forward cache restored at its top as it commits it,
 * and puts no place back on an entry the cache held and let go). A step that opens a new entry drops every place past
 * the page left, as the WebView drops that forward history. A place waits for the page left at its index: another
 * address committed there drops it, as does a view of another width (the screen turned or resized: the page reflowed,
 * and the place, in pixels of the old width, means nothing; the WebView's own restoration stands), and a page opened
 * anew there ([committed]). A text size changed since (a pinch on the page above it, which also evicts the page from
 * the cache) makes every line taller or shorter: the place is then scaled by the ratio of the page's scrollable
 * heights, then and once the page's has settled ([Spot.at]), about where the reader was. It is used up once it is put
 * back, or the reader or the WebView moved the page first ([used]); a reload of the page before then finds it still
 * waiting. On the UI thread alone.
 */
class Places {
    private class Place(val url: String, val y: Int, val width: Int, val zoom: Int, val most: Int)

    /** A place waiting: [y], the scroll it was left at; [at], where to put the page now. */
    class Spot internal constructor(val y: Int, private val most: Int, private val rescaled: Boolean) {
        /** Where to put the page whose scrollable height is now [most] ([before]: at the step before, -1 for none), or
         * null, not yet: at the same text size, [y] once the page is tall enough for it; at another, [y] scaled by
         * the scrollable heights ([scaled]) once the page's has settled (the same at two steps) and has some. */
        fun at(most: Int, before: Int): Int? = when {
            !rescaled -> if (most >= y) y else null
            most > 0 && most == before -> scaled(y, this.most, most)
            else -> null
        }
    }

    private val left = LinkedHashMap<Int, Place>()

    /** The page at [index] ([url]) left at [y] in a view [width] wide, at text size [zoom] (percent), its scrollable
     * height then [most]; [opensNew]: for a new entry after it (a link, a page the app opens). */
    fun leaving(index: Int, url: String, y: Int, width: Int, opensNew: Boolean, zoom: Int, most: Int) {
        if (opensNew) left.keys.removeAll { it > index }
        left.remove(index)
        left[index] = Place(url, y, width, zoom, most)
        while (left.size > MOST) left.remove(left.keys.first())
    }

    /** The place waiting for the page at [index] ([url]) in a view [width] wide at text size [zoom]: the one it was
     * left at, below its top, kept until [used], scaled when the text size changed; a place of another address, at the
     * top, or of another width is dropped. */
    fun waiting(index: Int, url: String?, width: Int, zoom: Int): Spot? {
        val place = left[index] ?: return null
        if (place.url == url && place.y > 0 && place.width == width) return Spot(place.y, place.most, place.zoom != zoom)
        left.remove(index)
        return null
    }

    /** What a commit is, known at the commit itself from the main-frame requests ([commitOf]). */
    enum class Commit {
        /** No main-frame request for it: the back/forward cache restored the page. It is placed at once, at its
         * commit, with no round trip to the page first, so no frame is drawn at the top the WebView put it at. */
        RESTORED,
        /** Asked for, at another history entry than the last page committed: a history step's page loaded (its
         * navigation `back_forward`), or a restored page whose own reload asked for it before its commit was heard
         * (its navigation the one it was first loaded by). Placed by its type; else its place waits for that reload. */
        STEPPED,
        /** Asked for, at the history entry of the last page committed: a reload (`reload`), placed, or a page opened
         * anew over the one shown (a same-address link, the app's own page), whose place is used up. */
        SAME_ENTRY,
    }

    /**
     * The page at [index] committed with a place waiting, as [commit]: how it came, as the place is put back,
     * "restored" (the back/forward cache's), "loaded" (a history step's load: its navigation [type] `back_forward`) or
     * "reloaded" (`reload`); or null, never placed: a page opened anew over the one shown ([Commit.SAME_ENTRY]), whose
     * place is used up so that a later reload of the new page is never pulled to it, or a restored page reloading
     * itself ([Commit.STEPPED]), whose place waits for that reload. [type] is needed of a commit that was asked for
     * alone (null for a restored one).
     */
    fun committed(index: Int, commit: Commit, type: String?): String? {
        val how = when {
            commit == Commit.RESTORED -> "restored"
            type == "back_forward" -> "loaded"
            type == "reload" -> "reloaded"
            else -> null
        }
        if (how == null && commit == Commit.SAME_ENTRY) left.remove(index)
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

        /** [y] of a page whose scrollable height was [then], on one of [now]: scaled by their ratio, within the page. */
        fun scaled(y: Int, then: Int, now: Int): Int =
            if (then <= 0) 0 else (y.toLong() * now / then).toInt().coerceIn(0, maxOf(now, 0))

        /** What a commit is: [asked], a main-frame request was made for its address; [sameEntry], it is at the history
         * index of the last page committed. (Which of a request and an `onPageStarted` came first can't tell a restored
         * page's own reload from a page opened anew: the request is heard on the WebView's thread, the start on the UI
         * thread, and the emulator heard the reload's request before the restore's start.) */
        fun commitOf(asked: Boolean, sameEntry: Boolean): Commit = when {
            !asked -> Commit.RESTORED
            sameEntry -> Commit.SAME_ENTRY
            else -> Commit.STEPPED
        }
    }
}
