package io.github.danielhp95.caracole

import android.graphics.Bitmap
import android.net.Uri
import android.os.Bundle
import android.os.SystemClock
import android.util.Log
import android.view.KeyEvent
import android.view.View
import android.webkit.RenderProcessGoneDetail
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.webkit.WebSettingsCompat
import androidx.webkit.WebViewFeature
import io.github.danielhp95.caracole.Pages.evaluate
import io.github.danielhp95.caracole.Pages.url
import io.github.danielhp95.caracole.Pages.waitUntil
import io.github.danielhp95.caracole.mirror.ServerAddress
import io.github.danielhp95.caracole.mirror.SyncEngine
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.util.Collections

/**
 * The WebView's back/forward cache (MainActivity: `WebSettingsCompat.setBackForwardCacheEnabled`), on a device or an
 * emulator, with the copy synced from a real caracole serve first, as android/scripts/device-test.sh runs it:
 *
 *     android/scripts/device-test.sh BackForwardCacheTest="$(mktemp -d)"
 *
 * The library page, sent `private, no-cache`, is kept alive under a sheet a tile's press opened: Back shows the very
 * document left (`pageshow` persisted, the test's own token still in its `window`), with no request, at the reader's
 * place (`scrollY` as it was, three seconds on: the WebView puts the page at its top as it commits it, and
 * MainActivity puts it back), the bar ended and hidden.
 * A restore sends the app `onPageStarted` and `onPageCommitVisible` but no `onPageFinished`: a message the app had for
 * the library page while it came back is said on it, and one after it at once. The screen recreated over a sheet, then
 * Back, finds the library at the reader's place. What each measured is logged as `RESULT`. Without `server` it is
 * skipped.
 */
@RunWith(AndroidJUnit4::class)
class BackForwardCacheTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context get() = instrumentation.targetContext
    private val server: String? = InstrumentationRegistry.getArguments().getString("server")
    private val found = JSONObject()

    @Before
    fun setUp() {
        assumeTrue("needs -e server http://10.0.2.2:<port>", server != null)
        SyncDevice.mayNotify()
        if (Caracole.mirror(context).manifest() == null) {
            Settings(context).server = server!!
            SyncEngine(Caracole.mirror(context), Caracole.http()).sync(ServerAddress.parse(server))
            Caracole.started()?.search?.invalidate()
            Caracole.mirror(context).reload()!!
        }
    }

    @Test
    fun theLibraryComesBackAliveFromASheet() = comesBackAlive("sheet", LAST_SHEET)

    @Test
    fun aMessageWaitingIsSaidOnTheRestoredPage() {
        val waiting = PageMessage("Said as the library came back")
        val after = PageMessage("Said on the library kept alive")
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val watch = Watch.on(main)
            library(main)
            leave(main, LAST_SHEET, "sheet")
            // Offered as the restore begins, before the page could be said to be ready: the app keeps it.
            watch.armed = { url ->
                if (url?.substringBefore('#') == Pages.address("")) {
                    watch.armed = null
                    watch.offered = PageMessages.offer(waiting)
                }
            }
            back()
            val restored = backAtLibrary(main)
            record("message: restored", restored)
            assertTrue("restored: $restored", restored.getBoolean("kept"))
            assertEquals("the app took the message as the library came back", true, watch.offered)
            waitUntil("the waiting message said", 5_000) { said(main) == waiting.text }
            var taken = false
            instrumentation.runOnMainSync { taken = PageMessages.offer(after) }
            assertTrue("the restored library takes a message", taken)
            waitUntil("the next message said at once", 2_000) { said(main) == after.text }
        }
        Log.i(TAG, "RESULT $found")
    }

    /**
     * The screen recreated with its saved state (as after Android let the process go with a sheet in front), then
     * Back: the library, a history entry the new WebView never held, at the reader's place. The WebView puts it there
     * itself, from the state it saved (as it did with the cache off), and the app, holding no place for it, does
     * nothing.
     */
    @Test
    fun theLibraryComesBackAtItsPlaceAfterTheScreenIsRecreated() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            library(main)
            val before = leave(main, LAST_SHEET, "sheet")
            val sheet = url(main)
            main.recreate()
            // Back only once the recreated screen can go back, or it would leave the app.
            waitUntil("the sheet again after the recreation, its history back", 60_000) {
                url(main).substringBefore('#') == sheet.substringBefore('#') && evaluate(main, "document.readyState") == "complete" &&
                    canGoBack(main) && hasFocus(main)
            }
            record("recreated: places held", JSONObject(placesHeld(main).mapKeys { it.key.toString() }))
            back()
            backAtLibrary(main)
            val settled = placeKept(main, "recreated", before)
            record("recreated: back", JSONObject().put("settled", settled).put("placed", placed(main)))
            assertEquals("recreated: the WebView's own place, the app putting none back", null, placedFor(main))
        }
        Log.i(TAG, "RESULT $found")
    }

    /** The library's place [before] reached and kept: still there [SETTLE_MS] after it was. */
    private fun placeKept(main: ActivityScenario<MainActivity>, what: String, before: JSONObject): JSONObject {
        val y = before.getDouble("scrollY")
        try {
            waitUntil("$what: the reader's place", 5_000) { Math.abs((evaluate(main, "scrollY") as Number).toDouble() - y) <= 1.0 }
        } catch (e: AssertionError) {
            throw AssertionError("$what: the reader's place $y never reached: ${state(main)}", e)
        }
        Thread.sleep(SETTLE_MS)
        val settled = state(main)
        assertEquals("$what: the reader's place, ${SETTLE_MS / 1000} s on: $settled", y, settled.getDouble("scrollY"), 1.0)
        return settled
    }

    /**
     * The library, a tile ([selector]) pressed to the [what] page, then Back: the library restored, alive, at its
     * place, with no request, the bar ended and hidden.
     */
    private fun comesBackAlive(what: String, selector: String, mark: (ActivityScenario<MainActivity>) -> Unit = {},
                               away: (ActivityScenario<MainActivity>) -> Unit = {}) {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            var supported = false
            var enabled = false
            main.onActivity {
                supported = WebViewFeature.isFeatureSupported(WebViewFeature.BACK_FORWARD_CACHE)
                enabled = supported && WebSettingsCompat.getBackForwardCacheEnabled(it.findViewById<WebView>(R.id.web).settings)
            }
            record("cache", JSONObject().put("supported", supported).put("enabled", enabled))
            assertTrue("the WebView's back/forward cache, supported and on", enabled)
            val watch = Watch.on(main)
            library(main)
            mark(main)
            val before = leave(main, selector, what)
            away(main)
            assertAlive(main, watch, what, before)
        }
        Log.i(TAG, "RESULT $found")
    }

    /** Back from the page shown to the library left at [before]: restored, its place kept, no request, the bar done. */
    private fun assertAlive(main: ActivityScenario<MainActivity>, watch: Watch, what: String, before: JSONObject,
                            leaveBy: () -> Unit = ::back) {
        watch.clear()
        val key = SystemClock.uptimeMillis()
        leaveBy()
        val after = backAtLibrary(main)
        val seen = SystemClock.uptimeMillis() - key
        Thread.sleep(SETTLE_MS)
        val settled = state(main)
        record("$what: back", JSONObject().put("before", before).put("after", after).put("settled", settled)
            .put("seenMs", seen).put("requests", JSONArray(watch.requests())).put("placed", placed(main)))
        assertTrue("$what: the library restored, alive: $after", after.getBoolean("kept"))
        assertTrue("$what: pageshow persisted: $after", after.getJSONArray("shows").let {
            it.length() == 1 && it.getJSONObject(0).getBoolean("persisted") })
        assertEquals("$what: no request for the library: ${watch.requests()}", emptyList<String>(), watch.requests())
        val load = load(main)
        assertTrue("$what: the bar's load ended: $load", load.first)
        assertFalse("$what: the bar hidden", load.second)
        assertEquals("$what: the reader's place, ${SETTLE_MS / 1000} s on: $settled",
                     before.getDouble("scrollY"), settled.getDouble("scrollY"), 1.0)
        assertEquals("$what: put back as a restored page", "restored", placedFor(main))
        // The first frame painted after the restore is at the reader's place (within a row), never at the top, with
        // every put-back acting: library.js's pageshow handler and its frame run before this test's (registered at
        // load, first), so whether the WebView itself reset scrollY is not what this tells, only what the reader sees
        // first; and one ask of /jobs.json and of /requests.json for the showing, whichever of visibilitychange and pageshow
        // came first.
        val show = settled.getJSONArray("shows").getJSONObject(0)  // its frames' marks written by now
        val row = before.optJSONObject("mid")?.optInt("h", 0)?.takeIf { it > 0 } ?: 80
        val jobs = watch.asked("jobs.json")
        val requests = watch.asked("requests.json")
        record("$what: first frames", JSONObject().put("pageshow_y", show.opt("y")).put("frame1_y", show.opt("frame"))
            .put("frame2_y", show.opt("frame2")).put("runs_on_frame1", show.opt("runs")).put("row", row)
            .put("events", settled.getJSONArray("events")).put("jobs", JSONArray(jobs)).put("requests", JSONArray(requests))
            .put("placeConfirmed", placeConfirmedOf(main)).put("placeEnded", placeEndedOf(main)))
        assertEquals("$what: the first frame after the restore at the reader's place (within a row): $show",
                     before.getDouble("scrollY"), show.getDouble("frame"), row.toDouble())
        // The showing's ask carries page=1 (library.js's ``again``); a job's own poll would not.
        assertTrue("$what: one /jobs.json ask for the showing at most: $jobs", jobs.count { "page=1" in it } <= 1)
        assertTrue("$what: one /requests.json ask for the showing at most: $requests", requests.size <= 1)
    }

    private fun placeConfirmedOf(main: ActivityScenario<MainActivity>): Any {
        var v: String? = null
        main.onActivity { v = it.placeConfirmed }
        return v ?: JSONObject.NULL
    }

    private fun placeEndedOf(main: ActivityScenario<MainActivity>): Any {
        var v: String? = null
        main.onActivity { v = it.placeEnded }
        return v ?: JSONObject.NULL
    }

    /** The library page loaded, the opening screen gone and the window focused, the bar hidden. */
    private fun library(main: ActivityScenario<MainActivity>) {
        waitUntil("the library page", 60_000) {
            url(main).substringBefore('#') == Pages.address("") &&
                evaluate(main, "document.readyState === 'complete' && !!document.querySelector('a.play[data-kind=\"sheet\"]')") == true
        }
        waitUntil("the opening screen gone, the window focused") {
            var ready = false
            main.onActivity {
                ready = it.findViewById<View>(R.id.loading).visibility == View.GONE && it.hasWindowFocus() &&
                    !it.loadBarShowing
            }
            ready
        }
        Thread.sleep(500)
    }

    /**
     * On the library: its last tile of a kind named by [selector] marked, the page's token, its `pageshow`s and every
     * call that scrolls it noted ([WATCH_JS]), then [selector] pressed and the [what] page it opened loaded: the
     * library's place as it was left.
     */
    private fun leave(main: ActivityScenario<MainActivity>, selector: String, what: String): JSONObject {
        evaluate(main, """(() => { const all = document.querySelectorAll('a.play[data-kind="sheet"]');
            if (all.length) all[all.length - 1].id = '$LAST_SHEET_ID';
            const h = document.querySelectorAll('a.play[data-kind="harmonica"]');
            if (h.length) h[h.length - 1].id = '$HARMONICA_ID'; return true; })()""")
        val from = url(main).substringBefore('#')
        val q = JSONObject.quote(selector)
        assertEquals("a $what tile on the library", true, evaluate(main, "!!document.querySelector($q)"))
        evaluate(main, "document.querySelector($q).scrollIntoView({block: 'center'}); true")
        // The page's scroll, and the WebView's view, which follows it a frame later: what the app notes as it goes.
        waitUntil("the $what tile in view") { (evaluate(main, "scrollY") as Number).toDouble() > 0 && scrollOf(main) > 0 }
        evaluate(main, WATCH_JS)
        // Its place as it is left (the press scrolls its tile to the middle, where it is already).
        val before = JSONObject(evaluate(main, "JSON.stringify({scrollY: scrollY, href: location.href, mid: ($MID_JS)()})") as String)
        Pages.press(main, selector)
        waitUntil("the $what page", 60_000) {
            val now = url(main).substringBefore('#')
            now != from && now.isNotEmpty() && evaluate(main, "document.readyState") == "complete" &&
                load(main).let { (ended, showing) -> ended && !showing }
        }
        record("$what: left", before)
        assertTrue("the library left scrolled down, so its place is worth keeping: $before", before.getDouble("scrollY") > 0)
        return before
    }

    /** The library again, its document complete, as it is then. */
    private fun backAtLibrary(main: ActivityScenario<MainActivity>): JSONObject {
        waitUntil("the library again") {
            url(main).substringBefore('#') == Pages.address("") && evaluate(main, "document.readyState") == "complete" &&
                evaluate(main, "!!document.querySelector('a.play[data-kind=\"sheet\"]')") == true
        }
        return state(main)
    }

    private fun state(main: ActivityScenario<MainActivity>): JSONObject = JSONObject(evaluate(main, """(() => {
        const n = performance.getEntriesByType('navigation')[0];
        const w = window.__bf;
        return JSON.stringify({kept: !!w && w.token === '$TOKEN', shows: w ? w.shows : [], events: w ? w.events : [], scrollY: scrollY,
          type: n ? n.type : null, url: location.href});
        })()""") as String)

    /** The words at the library page's foot now. */
    private fun said(main: ActivityScenario<MainActivity>): String? =
        evaluate(main, "(() => { const b = document.getElementById('say-box'); return b && !b.hidden ? document.getElementById('say-text').textContent : null; })()") as String?

    /** Whether the bar's last load ended, and whether the bar shows. */
    private fun load(main: ActivityScenario<MainActivity>): Pair<Boolean, Boolean> {
        var load: Pair<Boolean, Boolean>? = null
        main.onActivity { load = (it.loadEndedAt >= 0) to it.loadBarShowing }
        return load!!
    }

    private fun scrollOf(main: ActivityScenario<MainActivity>): Int {
        var y = -1
        main.onActivity { y = it.findViewById<WebView>(R.id.web).scrollY }
        return y
    }

    private fun placed(main: ActivityScenario<MainActivity>): String {
        var placed = ""
        main.onActivity { placed = "${it.placedFor} ${it.placeEnded} held=${it.placesHeld} commit=${it.committedAs} confirmed=${it.placeConfirmed}" }
        return placed
    }

    private fun placesHeld(main: ActivityScenario<MainActivity>): Map<Int, Int> {
        var held: Map<Int, Int> = emptyMap()
        main.onActivity { held = it.placesHeld }
        return held
    }

    private fun canGoBack(main: ActivityScenario<MainActivity>): Boolean {
        var can = false
        main.onActivity { can = it.findViewById<WebView>(R.id.web).canGoBack() }
        return can
    }

    private fun placedFor(main: ActivityScenario<MainActivity>): String? {
        var placed: String? = null
        main.onActivity { placed = it.placedFor }
        return placed
    }

    private fun hasFocus(main: ActivityScenario<MainActivity>): Boolean {
        var focused = false
        main.onActivity { focused = it.hasWindowFocus() }
        return focused
    }

    private fun back() {
        instrumentation.sendKeyDownUpSync(KeyEvent.KEYCODE_BACK)
        instrumentation.waitForIdleSync()
    }

    private fun record(what: String, value: Any) {
        found.put(what, value)
        Log.i(TAG, "$what: $value")
        instrumentation.sendStatus(2, Bundle().apply { putString("bfcache", "$what: $value") })
    }

    /**
     * The library screen's own WebViewClient, every callback MainActivity overrides passed on to it, each main-frame
     * request noted; [armed] run at each `doUpdateVisitedHistory`, after the screen's own.
     */
    private class Watch(private val inner: WebViewClient) : WebViewClient() {
        private val requests: MutableList<String> = Collections.synchronizedList(mutableListOf())
        private val asks: MutableList<String> = Collections.synchronizedList(mutableListOf())
        @Volatile var armed: ((String?) -> Unit)? = null
        @Volatile var offered: Boolean? = null

        fun clear() { requests.clear(); asks.clear() }
        fun requests(): List<String> = synchronized(requests) { requests.toList() }
        /** The page's own asks since [clear] (not the main frame's) whose path ends [name] ("jobs.json"). */
        fun asked(name: String): List<String> = synchronized(asks) { asks.filter { Uri.parse(it).path?.endsWith("/$name") == true } }

        override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? {
            if (request.isForMainFrame) requests.add(request.url.toString()) else asks.add(request.url.toString())
            return inner.shouldInterceptRequest(view, request)
        }

        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest) =
            inner.shouldOverrideUrlLoading(view, request)
        override fun onPageCommitVisible(view: WebView, url: String?) = inner.onPageCommitVisible(view, url)
        override fun onPageStarted(view: WebView, url: String?, favicon: Bitmap?) = inner.onPageStarted(view, url, favicon)
        override fun onPageFinished(view: WebView, url: String?) = inner.onPageFinished(view, url)
        override fun doUpdateVisitedHistory(view: WebView, url: String?, isReload: Boolean) {
            inner.doUpdateVisitedHistory(view, url, isReload)
            armed?.invoke(url)
        }
        override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) =
            inner.onReceivedError(view, request, error)
        override fun onReceivedHttpError(view: WebView, request: WebResourceRequest, response: WebResourceResponse) =
            inner.onReceivedHttpError(view, request, response)
        override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail) =
            inner.onRenderProcessGone(view, detail)

        companion object {
            fun on(main: ActivityScenario<MainActivity>): Watch {
                var watch: Watch? = null
                main.onActivity {
                    val web = it.findViewById<WebView>(R.id.web)
                    watch = Watch(web.webViewClient).also { w -> web.webViewClient = w }
                }
                return watch!!
            }
        }
    }

    private companion object {
        const val TAG = "CaracoleBackForwardCache"
        const val TOKEN = "kept-alive"
        const val LAST_SHEET_ID = "bf-last-sheet"
        const val HARMONICA_ID = "bf-last-harmonica"
        const val LAST_SHEET = "a.play[data-kind=\"sheet\"]#$LAST_SHEET_ID"
        /** How long after the library came back its place is read again. */
        const val SETTLE_MS = 3_000L

        /** The song line at the screen's middle: its id, its index among the page's lines, its height (px). */
        val MID_JS = """() => {
            const x = Math.round(innerWidth / 2), y0 = Math.round(innerHeight / 2);
            for (const dy of [0, 10, -10, 20, -20, 30, -30, 45, -45, 60, -60]) {
              const e = document.elementFromPoint(x, y0 + dy);
              const l = e && e.closest ? e.closest('[data-id]') : null;
              if (l) return {id: l.dataset.id, index: [...document.querySelectorAll('[data-id]')].indexOf(l),
                             h: Math.round(l.getBoundingClientRect().height)};
            }
            return null; }"""

        /** The page's token, which a page loaded again has not, and its `pageshow`s: its scroll then (`y`), and at the
         * first animation frame after it (`frame`: the place, or the top the WebView restored it at, drawn). */
        val WATCH_JS = """(() => {
            const w = window.__bf = {token: '$TOKEN', shows: [], events: []};
            const t0 = performance.now();
            const event = (e) => w.events.push({e: e, t: Math.round(performance.now() - t0), v: document.visibilityState});
            // The list's runs on the screen, and of them those held laid out (library.js's kept).
            const runs = () => {
              let on = 0, kept = 0;
              for (const cv of document.querySelectorAll('#list .cv')) {
                const b = cv.getBoundingClientRect();
                if (b.bottom > 0 && b.top < innerHeight) { on++; if (cv.classList.contains('kept')) kept++; }
              }
              return {on: on, kept: kept};
            };
            document.addEventListener('visibilitychange', () => event('visibilitychange'));
            addEventListener('pagehide', (e) => event(e.persisted ? 'pagehide persisted' : 'pagehide'));
            addEventListener('pageshow', (e) => {
              event(e.persisted ? 'pageshow persisted' : 'pageshow');
              const show = {persisted: e.persisted, y: scrollY};
              w.shows.push(show);
              requestAnimationFrame(() => {
                show.frame = scrollY;
                show.runs = runs();
                requestAnimationFrame(() => { show.frame2 = scrollY; });
              });
            });
            return true; })()"""
    }
}
