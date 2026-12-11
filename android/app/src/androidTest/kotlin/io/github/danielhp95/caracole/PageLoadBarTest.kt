package io.github.danielhp95.caracole

import android.animation.ValueAnimator
import android.graphics.Bitmap
import android.os.SystemClock
import android.util.Log
import android.view.KeyEvent
import android.view.View
import android.view.ViewGroup
import android.webkit.RenderProcessGoneDetail
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.runner.lifecycle.ActivityLifecycleMonitorRegistry
import androidx.test.runner.lifecycle.Stage
import io.github.danielhp95.caracole.Pages.evaluate
import io.github.danielhp95.caracole.Pages.url
import io.github.danielhp95.caracole.Pages.waitUntil
import io.github.danielhp95.caracole.mirror.ServerAddress
import io.github.danielhp95.caracole.mirror.SyncEngine
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/**
 * The bar at the top of the page area while a page is on its way (PageLoad, LoadBar), on a device or an emulator,
 * with the copy synced from a real caracole serve first, as android/scripts/device-test.sh runs it:
 *
 *     android/scripts/device-test.sh PageLoadBarTest="$(mktemp -d)"
 *
 * A page held back by the test (`Held`: the screen's own WebViewClient, one main-frame request kept waiting until
 * released) comes slowly for certain: a link's press to it, Back to it, and a link with no fragment pressed on that very
 * page at a fragment (a new load, by the HTML standard) each start the bar at once, show it within 150 ms of the
 * finger's lift or the Back key, drawn on the real view (faded in, its segment sliding), and hide it once the page
 * painted. A sheet, quick, starts its load at the press, any bar within 150 ms of it, none needed before
 * [PageLoad.DELAY_MS]. Back over a layer of the sheet (its settings, one history entry of the same document) starts
 * none, and the page stays; the tab row's Settings (`/app/settings`, answered natively) starts none. A link answered
 * 204 ends its load at once, the page staying, and so does a Guitar Pro tile whose 303 the app hands to another app.
 * What each measured is logged as `RESULT`. Without `server` it is skipped.
 */
@RunWith(AndroidJUnit4::class)
class PageLoadBarTest {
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
    fun aPressOfALinkToAHeldPageShowsTheBarWithin150MsAndHidesItOncePainted() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val held = Held.on(main)
            library(main)
            Pages.press(main, SHEET)
            sheet(main)
            link(main, Pages.address(""))
            held.hold(Pages.address(""))
            val up = Pages.press(main, "#$LINK")
            barShown(main, "a link's press", up)
            held.release()
            libraryAgain(main)
            record("link: press", load(main).from(up))
            load(main).hidden("a link's press")
        }
        Log.i(TAG, "RESULT $found")
    }

    /** Back to a sheet, held: a sheet is sent `no-store`, which keeps it out of the WebView's back/forward cache, so
     * Back loads it again (Back to the library, sent `private, no-cache`, restores it with no request:
     * BackForwardCacheTest). */
    @Test
    fun backToAHeldPageShowsTheBarWithin150MsAndHidesItOncePainted() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val held = Held.on(main)
            library(main)
            Pages.press(main, SHEET)
            sheet(main)
            val sheet = url(main).substringBefore('#')
            link(main, Pages.address(""))
            Pages.press(main, "#$LINK")
            libraryAgain(main)
            held.hold(sheet)
            val key = SystemClock.uptimeMillis()
            back()
            barShown(main, "Back", key)
            held.release()
            sheet(main)
            assertTrue("Back asked for the sheet again", held.asked)
            record("back: key", load(main).from(key))
            load(main).hidden("Back")
        }
        Log.i(TAG, "RESULT $found")
    }

    /** A link to the library page with no fragment, pressed on the library page at `#q=…`: the page loads again (no
     * fragment navigation), with the bar. */
    @Test
    fun aLinkWithNoFragmentFromTheSamePageAtAFragmentLoadsItAgainWithTheBar() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val held = Held.on(main)
            library(main)
            evaluate(main, "location.hash = 'q=muse'; window.marker = 1")
            waitUntil("the library at a fragment") { '#' in url(main) }
            link(main, Pages.address(""))
            held.hold(Pages.address(""))
            val up = Pages.press(main, "#$LINK")
            barShown(main, "a link to / from /#q=muse", up)
            held.release()
            libraryAgain(main)
            record("reload: press", load(main).from(up))
            load(main).hidden("a link to / from /#q=muse")
            assertEquals("another document", true, evaluate(main, "window.marker === undefined"))
        }
        Log.i(TAG, "RESULT $found")
    }

    /**
     * A link answered 204 brings no page and commits none (no `onPageStarted`): the load ends at what the WebView says
     * of it (its `onPageFinished` of that address), at once, never at the 30 s stop, and the page shown stays.
     */
    @Test
    fun aLinkAnswered204EndsItsLoadAtOnceAndThePageStays() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val held = Held.on(main)
            library(main)
            evaluate(main, "window.marker = 1")
            val nothing = Pages.origin() + "/caracole-test-no-content"
            held.noContent(nothing)
            link(main, nothing)
            held.calls.clear()
            val up = Pages.press(main, "#$LINK")
            waitUntil("the address asked") { held.asked }
            waitUntil("the load ended", 5_000) { load(main).done }
            val load = load(main)
            record("204: press", load.from(up))
            record("204: callbacks", held.calls.toList().toString())
            instrumentation.sendStatus(0, android.os.Bundle().apply {
                putString("stream", "PageLoadBarTest 204: ${load.from(up)} callbacks ${held.calls.toList()}\n")
            })
            assertTrue("the press started the load: ${load.from(up)}", load.started in up..up + 150)
            assertTrue("ended ${load.ended - up} ms after the press, never at the 30 s stop", load.ended - up < 2_000)
            assertEquals("the library still shown", Pages.address(""), url(main).substringBefore('#'))
            assertEquals("the same document", 1, (evaluate(main, "window.marker") as Number).toInt())
        }
        Log.i(TAG, "RESULT $found")
    }

    /**
     * A Guitar Pro tile of a file only the computer's pages list (the synced copy's: the phone holds none of its own
     * here): `/guitar?file=` answers 303 to the file, whose hop the app takes over and hands to another app
     * (GuitarRoutes, MainActivity's `follow`). The WebView cancels that hop, with no `onPageStarted`, so the load its
     * first hop began ends at the hop taken over: within a second of it, never at the 30 s stop, the library staying.
     */
    @Test
    fun aRedirectHandedToAnotherAppEndsTheBarWithinASecond() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val held = Held.on(main)
            library(main)
            val href = evaluate(main, """(() => { const a = document.querySelector('a.play[data-kind="guitar"]');
                if (!a) return null; a.id = '$GUITAR'; return a.getAttribute('href'); })()""")
            record("redirect: tile", href ?: JSONObject.NULL)
            assertTrue("a Guitar Pro tile opening its page: $href", (href as? String)?.startsWith("guitar?file=") == true)
            evaluate(main, "document.getElementById('$GUITAR').scrollIntoView({block: 'center'}); true")
            held.calls.clear()
            val up = Pages.press(main, "#$GUITAR")
            waitUntil("the redirect hop taken over", 10_000) { held.redirectAt > 0 }
            try {
                waitUntil("the load ended", 5_000) { load(main).done }
            } finally {
                record("redirect: callbacks", held.calls.toList().toString())
                // Whatever the hand-off put in front (a chooser, a viewer, Android's "no app"), gone.
                instrumentation.runOnMainSync {
                    ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED)
                        .filter { it !is MainActivity }.forEach { it.finish() }
                }
                instrumentation.uiAutomation.executeShellCommand(
                    "am broadcast -a android.intent.action.CLOSE_SYSTEM_DIALOGS").close()
            }
            val load = load(main)
            record("redirect: press", load.from(up).put("redirect", held.redirectAt - up))
            // Taken over: the hop the WebView would otherwise load or download (its onPageFinished or the download's
            // listener would end the bar too) is the app's, handed to another app.
            assertEquals("the redirect hop taken over by the screen", true, held.redirectTaken)
            assertTrue("the press started the load: ${load.from(up)}", load.started in up..up + 150)
            assertTrue("ended ${load.ended - held.redirectAt} ms after the redirect hop, within a second",
                       load.ended - held.redirectAt <= 1_000)
            assertEquals("the library still shown", Pages.address(""), url(main).substringBefore('#'))
        }
        Log.i(TAG, "RESULT $found")
    }

    /** A sheet, which the phone serves quickly: the load starts at the press, and a bar, if any, within 150 ms of it;
     * a sheet painted before [PageLoad.DELAY_MS] needs none. */
    @Test
    fun aQuickSheetsPressStartsTheLoadAtOnce() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            library(main)
            val up = Pages.press(main, SHEET)
            val load = sheet(main)
            record("sheet: press", load.from(up))
            assertTrue("the press started the load: ${load.from(up)}", load.started in up..up + 150)
            if (load.shown < 0) {
                assertTrue("no bar, though the sheet took ${load.ended - load.started} ms: ${load.from(up)}",
                           load.ended - load.started < PageLoad.DELAY_MS + LATE_MS)
            } else {
                assertTrue("the bar ${load.shown - up} ms after the press: ${load.from(up)}", load.shown - up <= 150)
            }
            load.hidden("a sheet's press")
        }
        Log.i(TAG, "RESULT $found")
    }

    @Test
    fun backOverALayerStartsNoBar() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            library(main)
            Pages.press(main, SHEET)
            sheet(main)
            waitUntil("the viewer's script") { evaluate(main, "document.documentElement.dataset.ready === '1'") == true }
            evaluate(main, "window.marker = 1")
            Pages.tapElement(main, "#more")
            waitUntil("the settings open") { evaluate(main, "!document.getElementById('panel').hidden") == true }
            val before = load(main)

            back()
            val seen = watched(main)
            waitUntil("the settings closed") { evaluate(main, "document.getElementById('panel').hidden") == true }
            record("back over a layer: bar seen", seen)
            assertFalse("the bar showed for Back over a layer", seen)
            assertEquals("no load started", before.started, load(main).started)
            assertTrue(url(main), url(main).substringBefore('#').endsWith("/sheet.html"))
            assertEquals("the same document", 1, (evaluate(main, "window.marker") as Number).toInt())
        }
        Log.i(TAG, "RESULT $found")
    }

    @Test
    fun settingsStartsNoBar() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            library(main)
            val before = load(main)
            try {
                Pages.tapElement(main, "#app-more")
                val seen = watched(main)
                waitUntil("Settings in front") {
                    var settings = false
                    instrumentation.runOnMainSync {
                        settings = ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED)
                            .any { it is SettingsActivity }
                    }
                    settings
                }
                record("settings: bar seen", seen)
                assertFalse("the bar showed for /app/settings", seen)
                assertEquals("no load started", before.started, load(main).started)
            } finally {
                instrumentation.runOnMainSync {
                    ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED)
                        .filterIsInstance<SettingsActivity>().forEach { it.finish() }
                }
            }
        }
        Log.i(TAG, "RESULT $found")
    }

    /** The library page loaded, the opening screen gone and the window focused (no dialog over it). */
    private fun library(main: ActivityScenario<MainActivity>) {
        waitUntil("the library page") {
            url(main).substringBefore('#') == Pages.address("") &&
                evaluate(main, "document.readyState === 'complete' && !!document.querySelector(${JSONObject.quote(SHEET)})") == true
        }
        waitUntil("the opening screen gone, the window focused") {
            var ready = false
            main.onActivity {
                ready = it.findViewById<View>(R.id.loading).visibility == View.GONE && it.hasWindowFocus() &&
                    !it.loadBarShowing
            }
            ready
        }
    }

    /** The sheet a tile's press opened, painted. */
    private fun sheet(main: ActivityScenario<MainActivity>): Load {
        waitUntil("the sheet") {
            url(main).substringBefore('#').endsWith("/sheet.html") &&
                evaluate(main, "document.readyState") == "complete" && load(main).done
        }
        return load(main)
    }

    /**
     * The bar of a load held back ([Held]) shown, and drawn on the real view: started and shown within 150 ms of [at],
     * then visible, faded in whole, its segment a third of its width or so and, with animations on, sliding.
     */
    private fun barShown(main: ActivityScenario<MainActivity>, what: String, at: Long) {
        waitUntil("$what: the bar shown", 2_000) { load(main).showing }
        val load = load(main)
        record("$what: shown", load.from(at))
        // The spec's 150 ms: a miss says each instant, so a late UI thread (a cold emulator) can be told from a late
        // start.
        val instants = "key or press at $at, started at ${load.started} (+${load.started - at} ms), shown at " +
            "${load.shown} (+${load.shown - at} ms; shown - started ${load.shown - load.started} ms)"
        assertTrue("$what: the load started more than 150 ms after it: $instants", load.started in at..at + 150)
        assertTrue("$what: the bar shown more than 150 ms after it: $instants", load.shown in at..at + 150)
        assertEquals("$what: still on its way, held", -1L, load.ended)
        Thread.sleep(PageLoad.FADE_MS + 100)
        val first = drawn(main)
        Thread.sleep(120)
        val second = drawn(main)
        record("$what: drawn", JSONObject().put("first", first.toString()).put("second", second.toString()))
        assertTrue("$what: visible", first.visible && second.visible)
        assertEquals("$what: faded in whole", 1f, second.alpha, 0.001f)
        assertTrue("$what: the bar laid out: $first", first.width > 0 && first.height > 0)
        assertTrue("$what: its segment: $first", first.segment in (first.width / 5)..(first.width / 2))
        if (first.animated) assertTrue("$what: the segment slides: $first, $second", first.slide != second.slide)
    }

    /** The bar's view as drawn now. */
    private data class Drawn(val visible: Boolean, val alpha: Float, val width: Int, val height: Int, val segment: Int,
                             val slide: Float, val animated: Boolean)

    private fun drawn(main: ActivityScenario<MainActivity>): Drawn {
        var drawn: Drawn? = null
        main.onActivity {
            val bar = it.findViewById<ViewGroup>(R.id.page_load)
            val segment = bar.getChildAt(0)
            drawn = Drawn(bar.visibility == View.VISIBLE, bar.alpha, bar.width, bar.height, segment.width,
                          segment.translationX, ValueAnimator.areAnimatorsEnabled())
        }
        return drawn!!
    }

    /** A link of the test's own to [address], over the whole page ([LINK]), to press. */
    private fun link(main: ActivityScenario<MainActivity>, address: String) {
        evaluate(main, """(() => { const a = document.createElement('a'); a.id = '$LINK';
            a.href = ${JSONObject.quote(address)}; a.textContent = 'go';
            a.style.cssText = 'position:fixed;inset:0;z-index:2147483647;display:block;background:transparent';
            document.body.appendChild(a); return true; })()""")
    }

    /** The library page again, painted, its load ended. */
    private fun libraryAgain(main: ActivityScenario<MainActivity>) = waitUntil("the library page again") {
        url(main).substringBefore('#') == Pages.address("") &&
            evaluate(main, "document.readyState") == "complete" && load(main).done
    }

    /**
     * The library screen's own WebViewClient, every callback MainActivity overrides passed on to it, but a main-frame
     * request for the address [hold] names held back (in `shouldInterceptRequest`, on the WebView's own thread) until
     * [release]: a page that comes slowly for certain, whatever the phone's server keeps.
     */
    private class Held(private val inner: WebViewClient) : WebViewClient() {
        @Volatile private var address: String? = null
        @Volatile private var gate = CountDownLatch(0)
        /** An address answered 204, no page ([noContent]). */
        @Volatile private var empty: String? = null
        /** Whether the held, or the empty, address was asked for. */
        @Volatile var asked = false
        /** The page callbacks, each with its address, in order. */
        val calls: MutableList<String> = java.util.Collections.synchronizedList(mutableListOf())
        /** When (SystemClock.uptimeMillis) the last main-frame redirect hop came to `shouldOverrideUrlLoading`. */
        @Volatile var redirectAt = -1L
        /** Whether the screen took that hop over (its `shouldOverrideUrlLoading` answered true), null before one. */
        @Volatile var redirectTaken: Boolean? = null

        /** [address] answered 204 No Content, from now on. */
        fun noContent(address: String) {
            asked = false
            empty = address.substringBefore('#')
        }

        fun hold(address: String) {
            gate = CountDownLatch(1)
            this.address = address.substringBefore('#')
        }

        fun release() {
            address = null
            gate.countDown()
        }

        override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? {
            if (request.isForMainFrame && request.url.toString().substringBefore('#') == empty) {
                asked = true
                return WebResourceResponse("text/html", "utf-8", 204, "No Content", emptyMap(),
                                           java.io.ByteArrayInputStream(ByteArray(0)))
            }
            if (request.isForMainFrame && request.url.toString().substringBefore('#') == address) {
                asked = true
                gate.await(HOLD_MOST_S, TimeUnit.SECONDS)
            }
            return inner.shouldInterceptRequest(view, request)
        }

        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
            val taken = inner.shouldOverrideUrlLoading(view, request)
            if (request.isForMainFrame) {
                calls += "override ${request.url} redirect=${request.isRedirect} taken=$taken"
                if (request.isRedirect) {
                    redirectTaken = taken
                    redirectAt = SystemClock.uptimeMillis()
                }
            }
            return taken
        }
        override fun onPageCommitVisible(view: WebView, url: String?) {
            calls += "commitVisible $url"
            inner.onPageCommitVisible(view, url)
        }
        override fun onPageStarted(view: WebView, url: String?, favicon: Bitmap?) {
            calls += "started $url"
            inner.onPageStarted(view, url, favicon)
        }
        override fun onPageFinished(view: WebView, url: String?) {
            calls += "finished $url"
            inner.onPageFinished(view, url)
        }
        override fun doUpdateVisitedHistory(view: WebView, url: String?, isReload: Boolean) =
            inner.doUpdateVisitedHistory(view, url, isReload)
        override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
            if (request.isForMainFrame) calls += "error ${request.url} ${error.errorCode}"
            inner.onReceivedError(view, request, error)
        }
        override fun onReceivedHttpError(view: WebView, request: WebResourceRequest, response: WebResourceResponse) {
            if (request.isForMainFrame) calls += "httpError ${request.url} ${response.statusCode}"
            inner.onReceivedHttpError(view, request, response)
        }
        override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail) =
            inner.onRenderProcessGone(view, detail)

        companion object {
            /** At most this long held, should a test never release it. */
            const val HOLD_MOST_S = 10L

            fun on(main: ActivityScenario<MainActivity>): Held {
                var held: Held? = null
                main.onActivity {
                    val web = it.findViewById<WebView>(R.id.web)
                    held = Held(web.webViewClient).also { client -> web.webViewClient = client }
                }
                return held!!
            }
        }
    }

    /** Whether the bar showed at any point in the next [WATCH_MS]. */
    private fun watched(main: ActivityScenario<MainActivity>): Boolean {
        var activity: MainActivity? = null
        main.onActivity { activity = it }
        val end = SystemClock.uptimeMillis() + WATCH_MS
        var seen = false
        while (SystemClock.uptimeMillis() < end) {
            instrumentation.runOnMainSync { seen = seen || activity!!.loadBarShowing }
            Thread.sleep(16)
        }
        return seen
    }

    private fun back() {
        instrumentation.sendKeyDownUpSync(KeyEvent.KEYCODE_BACK)
        instrumentation.waitForIdleSync()
    }

    /** The last load, as MainActivity's PageLoad has it (SystemClock.uptimeMillis; -1: not yet), and the bar now. */
    private data class Load(val started: Long, val shown: Long, val ended: Long, val showing: Boolean) {
        /** It ended, and the bar is hidden. */
        val done get() = ended >= 0 && !showing

        fun from(at: Long) = JSONObject().put("started", started - at)
            .put("shown", if (shown < 0) JSONObject.NULL else shown - at).put("ended", ended - at)

        /** Ended, the bar hidden once the page painted. */
        fun hidden(what: String) {
            assertTrue("$what: the load ended", ended >= 0)
            assertFalse("$what: the bar still shown once the page painted", showing)
        }
    }

    private fun load(main: ActivityScenario<MainActivity>): Load {
        var load: Load? = null
        main.onActivity { load = Load(it.loadStartedAt, it.loadShownAt, it.loadEndedAt, it.loadBarShowing) }
        return load!!
    }

    private fun record(what: String, value: Any) {
        found.put(what, value)
        Log.i(TAG, "$what: $value")
    }

    private companion object {
        const val TAG = "CaracolePageLoadBar"
        /** A line's sheet tile on the library page. */
        const val SHEET = "a.play[data-kind=\"sheet\"]"
        const val WATCH_MS = 500L
        /** The link [link] lays over the page. */
        const val LINK = "page-load-link"
        /** The Guitar Pro tile the redirect's test presses. */
        const val GUITAR = "page-load-guitar"
        /** How late the UI thread may run the bar's posted show. */
        const val LATE_MS = 50L
    }
}
