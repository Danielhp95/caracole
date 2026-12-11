package io.github.danielhp95.caracole

/**
 * A page on its way, from the press or Back that asked for it until the new page paints (MainActivity: the starts and
 * ends; [LoadBar] what shows it). A [start] while one runs changes nothing; [started], a main-frame `onPageStarted`,
 * starts one only when none runs (a script's `history.back()`, a form's POST: no start saw them begin). It is [show]n
 * [DELAY_MS] after its start, so a quick page never flashes it, and [hide]s at its [end] or [LIMIT_MS] after its start,
 * whatever came of the page. [post] runs a block after a delay; a block of a load that ended does nothing. [clock] is
 * the time in ms ([startedAt], [shownAt], [endedAt]: a device test's). On the UI thread alone.
 */
class PageLoad(
    private val clock: () -> Long,
    private val post: (delayMs: Long, run: () -> Unit) -> Unit,
    private val show: () -> Unit,
    private val hide: () -> Unit,
) {
    /** Which load a posted block belongs to: each start a new one, so an ended load's blocks touch no later one. */
    private var load = 0
    private var shown = false

    var running = false
        private set
    /** When the load running, or the last one, started; when it was shown and when it ended, -1 for not yet. */
    var startedAt = -1L
        private set
    var shownAt = -1L
        private set
    var endedAt = -1L
        private set

    fun start() {
        if (running) return
        running = true
        shown = false
        startedAt = clock()
        shownAt = -1L
        endedAt = -1L
        val mine = ++load
        post(DELAY_MS) {
            if (mine != load || !running) return@post
            shown = true
            shownAt = clock()
            show()
        }
        post(LIMIT_MS) { if (mine == load && running) end() }
    }

    /** A main-frame `onPageStarted`: a load of its own unless one runs. */
    fun started() = start()

    fun end() {
        if (!running) return
        running = false
        endedAt = clock()
        load++
        if (shown) hide()
        shown = false
    }

    companion object {
        /** How long after its start the bar shows: none for a page quicker than that. */
        const val DELAY_MS = 100L
        /** The bar's fade in ([LoadBar]). */
        const val FADE_MS = 100L
        /** The safety stop: a load that never says it ended hides its bar then. */
        const val LIMIT_MS = 30_000L

        /** Whether [a] and [b] name one document: equal once each loses its fragment (a layer, a search, a tab). Two
         * history entries are, so going between them loads no page. */
        fun sameDocument(a: String?, b: String?): Boolean =
            a != null && b != null && a.substringBefore('#') == b.substringBefore('#')

        /** Whether a navigation to [to] from the page shown at [from] stays in its document: only to an address with a
         * fragment (the HTML standard's navigate); to one with none, `/` from `/#q=muse`, the page loads again. */
        fun fragmentNavigation(to: String?, from: String?): Boolean =
            to != null && '#' in to && sameDocument(to, from)
    }
}
