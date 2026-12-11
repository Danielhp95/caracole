package io.github.danielhp95.caracole

/**
 * A page on its way, from the press or Back that asked for it until the new page paints (MainActivity: the starts and
 * ends; [LoadBar] what shows it). [start] begins one toward an address; [began], a main-frame `onPageStarted`, says its
 * page began, and begins one of its own when none runs (a script's `history.back()`, a form's POST: no start saw them
 * begin). [arrived], a main-frame `onPageCommitVisible` or `onPageFinished`, ends it only once its page began, or when
 * it names the address it went to (a navigation answered 204 or dropped: the WebView's `onPageFinished` of that
 * address, with no `onPageStarted`): the page left, still finishing, ends no load begun after it. A [start] while one
 * runs before its page began changes only the address it goes to (the first navigation dropped, its end no longer the
 * load's); after its page began (the page shown still on its way): then it is a new load, the bar as
 * it was. It is [show]n [DELAY_MS] after its start, so a quick page never flashes it, and [hide]s at its end or
 * [LIMIT_MS] after its start, whatever came of the page; [end] ends it whatever the page (an error, a download). [post]
 * runs a block after a delay; a block of a load that ended does nothing. [clock] is the time in ms ([startedAt],
 * [shownAt], [endedAt]: a device test's). On the UI thread alone.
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
    private var running = false
    /** Whether the running load's page began (its `onPageStarted`), and the address it went to, its fragment off. */
    private var begun = false
    private var to: String? = null

    /** When the load running, or the last one, started (a load begun over one still on its way: that one's start, the
     * bar's); when it was shown and when it ended, -1 for not yet. */
    var startedAt = -1L
        private set
    var shownAt = -1L
        private set
    var endedAt = -1L
        private set

    /** A load toward [address] (a press, Back, a page the app opens). */
    fun start(address: String?) {
        if (running && !begun) {
            // A press before the first page began: the first one is dropped, and its onPageFinished must end nothing.
            to = address?.substringBefore('#')
            return
        }
        val again = running
        running = true
        begun = false
        to = address?.substringBefore('#')
        val mine = ++load
        if (!again) {
            shown = false
            startedAt = clock()
            shownAt = -1L
            endedAt = -1L
        }
        if (!shown) {
            post((startedAt + DELAY_MS - clock()).coerceAtLeast(0L)) {
                if (mine != load || !running) return@post
                shown = true
                shownAt = clock()
                show()
            }
        }
        post(LIMIT_MS) { if (mine == load && running) end() }
    }

    /** A main-frame `onPageStarted`: the running load's page began, or a load of its own when none runs. */
    fun began() {
        if (!running) start(null)
        begun = true
    }

    /** A main-frame page at [url] painted or finished: the running load's end once its page began, or when [url] is
     * the address it went to. */
    fun arrived(url: String?) {
        if (running && (begun || (url != null && url.substringBefore('#') == to))) end()
    }

    /** A navigation the app took over (MainActivity's `follow`: a file handed to another app, the web, a print), which
     * the WebView then cancels: a [redirect] hop's ends the load its first hop began, as no `onPageStarted` comes and
     * any `onPageFinished` names another address; a first hop's began none, and a load running goes on. */
    fun takenOver(redirect: Boolean) {
        if (redirect) end()
    }

    fun end() {
        if (!running) return
        running = false
        begun = false
        to = null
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
