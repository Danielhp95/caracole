package io.github.danielhp95.caracole

import android.content.Intent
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
import androidx.lifecycle.Lifecycle
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.runner.lifecycle.ActivityLifecycleMonitorRegistry
import androidx.test.runner.lifecycle.Stage
import androidx.webkit.WebSettingsCompat
import androidx.webkit.WebViewFeature
import io.github.danielhp95.caracole.Pages.evaluate
import io.github.danielhp95.caracole.Pages.url
import io.github.danielhp95.caracole.Pages.waitUntil
import io.github.danielhp95.caracole.core.library.Kept
import io.github.danielhp95.caracole.core.library.Versions
import io.github.danielhp95.caracole.mirror.ServerAddress
import io.github.danielhp95.caracole.mirror.SyncEngine
import kotlinx.serialization.json.JsonObject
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
 * The library page, sent `private, no-cache`, is kept alive under the page a tile's press opened: Back from a sheet, a
 * harmonica tab or the Guitar Pro page (of a file the phone holds itself: one only the computer's pages list is handed
 * to another app, GuitarRoutes) shows the very document left (`pageshow` persisted, the test's own token still in its
 * `window`), with no request, at the reader's place (`scrollY` as it was, three seconds on: the WebView puts the page
 * at its top as it commits it, and MainActivity puts it back), the bar ended and hidden. Each Back's callbacks, the
 * page's own calls that scroll it and the WebView's scroll (who moved it) are recorded beside it.
 * A restore sends the app `onPageStarted` and `onPageCommitVisible` but no `onPageFinished`: a message the app had for
 * the library page while it came back is said on it, and one after it at once. Settings opened over a sheet, and the
 * app sent to the background, evict nothing. A page not restored (a pinch's text size evicts it: a settings change)
 * comes back whole from the WebView's HTTP cache, and a reload, revalidated by the phone's 304 (its `Content-Length:
 * 0`), draws it whole too, twice. What each measured is logged as `RESULT`. Without `server` it is skipped.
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
    fun theLibraryComesBackAliveFromAHarmonicaTab() = comesBackAlive("harmonica", HARMONICA)

    @Test
    fun theLibraryComesBackAliveFromTheGuitarProPage() {
        val path = guitarFile()
        comesBackAlive("guitar", "a.play[data-kind=\"guitar\"]#$GUITAR_TILE", mark = { main ->
            val id = evaluate(main, """(() => { const a = [...document.querySelectorAll('a.play[data-kind="guitar"]')]
                .find((e) => new URL(e.href).searchParams.get('file') === ${JSONObject.quote(path)});
                if (!a) return null; a.id = '$GUITAR_TILE'; return a.getAttribute('href'); })()""")
            record("guitar: tile", id ?: JSONObject.NULL)
            if (id == null) record("guitar: tiles", evaluate(main, """JSON.stringify({path: ${JSONObject.quote(path)},
                tiles: [...document.querySelectorAll('a.play[data-kind="guitar"]')].map((a) => a.getAttribute('href')),
                named: document.body.textContent.includes('Zz Synthetic'),
                guitar: (() => { try { return JSON.parse(document.getElementById('songs').textContent).server.guitar } catch (e) { return String(e) } })()})""") ?: "none")
            assertTrue("a Guitar Pro tile opening the phone's own file's page: $id", (id as? String)?.startsWith("guitar?file=") == true)
        }, away = { main ->
            waitUntil("alphaTab to draw the score", 90_000) {
                evaluate(main, "Number(document.documentElement.dataset.rendered) >= 1") == true
            }
        })
    }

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

    /** Settings opened from a sheet and closed: the library behind the sheet still comes back alive. */
    @Test
    fun aVisitToSettingsLeavesTheLibraryAlive() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val watch = Watch.on(main)
            library(main)
            val before = leave(main, LAST_SHEET, "sheet")
            val zoom = textZoom(main)
            try {
                Pages.tapLink(main, Pages.origin() + "/app/settings")
                waitUntil("Settings in front") { resumed().any { it is SettingsActivity } }
            } finally {
                instrumentation.runOnMainSync {
                    ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED)
                        .filterIsInstance<SettingsActivity>().forEach { it.finish() }
                }
            }
            waitUntil("the main screen again") { resumed().any { it is MainActivity } && hasFocus(main) }
            assertEquals("the text size as it was", zoom, textZoom(main))
            assertAlive(main, watch, "settings", before)
        }
        Log.i(TAG, "RESULT $found")
    }

    /** The app sent to the background over a sheet (stopped) and brought back: the library still comes back alive. */
    @Test
    fun theAppInTheBackgroundLeavesTheLibraryAlive() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val watch = Watch.on(main)
            library(main)
            val before = leave(main, LAST_SHEET, "sheet")
            main.moveToState(Lifecycle.State.CREATED)
            main.moveToState(Lifecycle.State.RESUMED)
            waitUntil("the main screen again") { resumed().any { it is MainActivity } && hasFocus(main) }
            assertAlive(main, watch, "background", before)
        }
        Log.i(TAG, "RESULT $found")
    }

    /**
     * A library the cache let go (a pinch on the sheet changed the text size: a settings change, which evicts) comes
     * back by Back whole, every line of it, and at the reader's place (the WebView puts no place back on an entry its
     * cache held: MainActivity does, once the page is tall enough); then a reload, which the phone answers 304 with
     * `Content-Length: 0`, draws it whole, and a second one too (the length never taken into the page the WebView
     * keeps).
     */
    @Test
    fun aLibraryNotRestoredComesBackWholeAtItsPlaceAndARevalidatedReloadDrawsItWhole() {
        val saved = Settings(context).textZoom
        try {
            ActivityScenario.launch(MainActivity::class.java).use { main ->
                val watch = Watch.on(main)
                library(main)
                val lines = lines(main)
                assertTrue("a library of lines: $lines", lines > 0)
                val before = leave(main, LAST_SHEET, "sheet")
                val zoom = textZoom(main)
                Pages.pinch(main, 0.25f, 0.6f)
                waitUntil("the text size changed") { textZoom(main) != zoom }
                watch.clear()
                back()
                val back = backAtLibrary(main)
                assertFalse("evicted by the text size: $back", back.getBoolean("kept"))
                assertEquals("Back drew the library whole", lines, lines(main))
                val settled = placeKept(main, "not restored", before)
                assertEquals("put back as a history step's load", "loaded", placedFor(main))
                record("not restored: back", back.put("requests", JSONArray(watch.requests())).put("settled", settled)
                    .put("viewScrolls", JSONArray(watch.viewScrolls())))
                for (n in 1..2) {
                    watch.clear()
                    evaluate(main, "window.__reloading = $n; true")
                    main.onActivity { it.findViewById<WebView>(R.id.web).reload() }
                    waitUntil("reload $n loaded") {
                        evaluate(main, "window.__reloading === undefined && document.readyState === 'complete' && " +
                            "!!document.querySelector('a.play[data-kind=\"sheet\"]')") == true
                    }
                    val timing = navigation(main)
                    record("not restored: reload $n", JSONObject().put("timing", timing).put("requests", JSONArray(watch.requests())))
                    assertEquals("reload $n asked the page", 1, watch.requests().size)
                    assertTrue("reload $n revalidated, a 304 (only headers came): $timing",
                               timing.getLong("transferSize") in 1 until timing.getLong("encodedBodySize"))
                    assertEquals("reload $n drew the library whole", lines, lines(main))
                }
            }
        } finally {
            Settings(context).textZoom = saved
        }
        Log.i(TAG, "RESULT $found")
    }

    /**
     * Back from a sheet scrolled down, then the same sheet opened again from the library: a new page, at its top,
     * never at the place the reader left the earlier one.
     */
    @Test
    fun aSheetOpenedAgainAfterBackOpensAtItsTop() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val watch = Watch.on(main)
            library(main)
            val before = leave(main, LAST_SHEET, "sheet")
            val sheet = url(main)
            evaluate(main, "window.scrollTo(0, 400); true")
            // The page's scroll, and the WebView's view, which follows it a frame later: what the app notes as it goes.
            waitUntil("the sheet scrolled down") {
                (evaluate(main, "scrollY") as Number).toDouble() > 100 && scrollOf(main) > 100
            }
            val at = historyIndex(main)
            assertAlive(main, watch, "sheet again: back", before)
            val held = placesHeld(main)
            record("sheet again: places held after Back", JSONObject(held.mapKeys { it.key.toString() }))
            assertTrue("the sheet's place noted as it was left, below its top: $held at $at", (held[at] ?: 0) > 100)
            Pages.press(main, LAST_SHEET)
            waitUntil("the same sheet again") {
                url(main).substringBefore('#') == sheet.substringBefore('#') &&
                    evaluate(main, "document.readyState") == "complete" && load(main).first
            }
            val since = SystemClock.uptimeMillis()
            var y = 0.0
            while (SystemClock.uptimeMillis() - since < SETTLE_MS) {
                y = maxOf(y, (evaluate(main, "scrollY") as Number).toDouble())
                Thread.sleep(50)
            }
            record("sheet again: highest scrollY", y)
            assertEquals("the sheet opened again at its top, never at the place left", 0.0, y, 1.0)
            assertEquals("no place put back on a page loaded anew", null, placedFor(main))
        }
        Log.i(TAG, "RESULT $found")
    }

    /** A share's page the app opened over the library (`showPage`), then Back: the library restored at its place. */
    @Test
    fun theLibraryComesBackAtItsPlaceFromASharePage() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val watch = Watch.on(main)
            library(main)
            evaluate(main, "(() => { const all = document.querySelectorAll('a.play[data-kind=\"sheet\"]'); all[all.length - 1].id = '$LAST_SHEET_ID'; return true; })()")
            evaluate(main, "document.getElementById('$LAST_SHEET_ID').scrollIntoView({block: 'center'}); true")
            // The page's scroll, and the WebView's view, which follows it a frame later: what the app notes as it goes.
            waitUntil("the library scrolled down") { (evaluate(main, "scrollY") as Number).toDouble() > 0 && scrollOf(main) > 0 }
            evaluate(main, WATCH_JS)
            val before = JSONObject(evaluate(main, "JSON.stringify({scrollY: scrollY, href: location.href})") as String)
            // The screen's onNewIntent, then showPage, as a share's or a notification's intent reaches it.
            val intent = Intent(context, MainActivity::class.java)
                .putExtra("io.github.danielhp95.caracole.PAGE", "/share?text=" + Uri.encode("Greensleeves Traditional"))
            var launched: Intent? = null
            main.onActivity { launched = it.intent }
            context.startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            waitUntil("the share page", 60_000) {
                url(main).contains("/share") && evaluate(main, "document.readyState") == "complete" && load(main).first
            }
            assertAlive(main, watch, "share", before)
            // onNewIntent keeps the new intent (setIntent), and the scenario finds its activity by the one it
            // launched: given back, so that its close finds the screen.
            main.onActivity { it.intent = launched }
        }
        Log.i(TAG, "RESULT $found")
    }

    /** Back twice at once from two pages deep (the library, a sheet, a harmonica tab): the library at its place. */
    @Test
    fun twoQuickBacksFromTwoPagesDeepFindTheLibraryAtItsPlace() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val watch = Watch.on(main)
            library(main)
            val harmonica = evaluate(main, "document.querySelector('a.play[data-kind=\"harmonica\"]').href") as String
            val before = leave(main, LAST_SHEET, "sheet")
            Pages.tapLink(main, harmonica)
            waitUntil("the harmonica tab") {
                url(main).substringBefore('#') == harmonica.substringBefore('#') &&
                    evaluate(main, "document.readyState") == "complete" && load(main).first
            }
            watch.clear()
            instrumentation.sendKeyDownUpSync(KeyEvent.KEYCODE_BACK)
            instrumentation.sendKeyDownUpSync(KeyEvent.KEYCODE_BACK)
            instrumentation.waitForIdleSync()
            // Where two Backs that quick land is the WebView's: a third goes on to the library if they took one step.
            try {
                waitUntil("the library", 5_000) { url(main).substringBefore('#') == Pages.address("") }
            } catch (e: AssertionError) {
                record("two backs: landed", url(main))
                back()
            }
            val after = backAtLibrary(main)
            record("two backs: back", JSONObject().put("after", after).put("callbacks", JSONArray(watch.calls())))
            placeKept(main, "two backs", before)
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

    /** The restored library reloads itself as it is shown again, before its place is back: it ends at that place. */
    @Test
    fun aLibraryThatReloadsItselfAsItIsShownAgainComesBackAtItsPlace() = reloadsItself("reload at once", null)

    /**
     * The restored library reloads itself a second after it is shown again, its place back by then: it ends at that
     * place; and a reload the reader makes later from the top of it is left at the top.
     */
    @Test
    fun aLibraryThatReloadsItselfAfterItsPlaceIsBackStaysThereAndTheReadersReloadFromItsTopIsLeftThere() {
        reloadsItself("reload after", 1_000) { main ->
            evaluate(main, "window.scrollTo(0, 0); true")
            waitUntil("the reader at the library's top") { (evaluate(main, "scrollY") as Number).toDouble() == 0.0 && scrollOf(main) == 0 }
            evaluate(main, "window.__reloading = 1; true")
            main.onActivity { it.findViewById<WebView>(R.id.web).reload() }
            waitUntil("the reader's reload loaded") {
                evaluate(main, "window.__reloading === undefined && document.readyState === 'complete' && " +
                    "!!document.querySelector('a.play[data-kind=\"sheet\"]')") == true
            }
            val since = SystemClock.uptimeMillis()
            var y = 0.0
            while (SystemClock.uptimeMillis() - since < SETTLE_MS) {
                y = maxOf(y, (evaluate(main, "scrollY") as Number).toDouble(), scrollOf(main).toDouble())
                Thread.sleep(50)
            }
            record("reload after: the reader's reload, highest scrollY", y)
            assertEquals("the reader's reload from the top left at the top", 0.0, y, 1.0)
            assertEquals("no place put back on the reader's reload from the top", null, placedFor(main))
        }
    }

    /**
     * The library left for a sheet, with a script that reloads it once as a Back shows it restored ([afterMs] after
     * its `pageshow`, or in it when null), then Back: the library reloaded once, at the reader's place; then [then].
     */
    private fun reloadsItself(what: String, afterMs: Int?, then: (ActivityScenario<MainActivity>) -> Unit = {}) {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val watch = Watch.on(main)
            library(main)
            val reload = "sessionStorage.setItem('bfReloads', String(Number(sessionStorage.getItem('bfReloads') || 0) + 1)); location.reload();"
            val later = if (afterMs == null) reload else "setTimeout(() => { $reload }, $afterMs);"
            evaluate(main, "sessionStorage.removeItem('bfReloads'); " +
                "addEventListener('pageshow', (e) => { if (e.persisted) { $later } }, {once: true}); true")
            val before = leave(main, LAST_SHEET, "sheet")
            watch.clear()
            back()
            waitUntil("the library reloaded", 30_000) {
                url(main).substringBefore('#') == Pages.address("") &&
                    evaluate(main, "document.readyState === 'complete' && sessionStorage.getItem('bfReloads') === '1' && " +
                        "performance.getEntriesByType('navigation')[0].type === 'reload' && " +
                        "!!document.querySelector('a.play[data-kind=\"sheet\"]')") == true
            }
            val settled = try {
                placeKept(main, what, before)
            } catch (e: AssertionError) {
                throw AssertionError("${e.message}; placed: ${placed(main)}; callbacks: ${watch.calls()}", e)
            }
            record("$what: back", JSONObject().put("settled", settled).put("placed", placed(main))
                .put("callbacks", JSONArray(watch.calls())))
            assertEquals("$what: reloaded once", "1", evaluate(main, "sessionStorage.getItem('bfReloads')"))
            then(main)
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
    private fun assertAlive(main: ActivityScenario<MainActivity>, watch: Watch, what: String, before: JSONObject) {
        watch.clear()
        val key = SystemClock.uptimeMillis()
        back()
        val after = backAtLibrary(main)
        val seen = SystemClock.uptimeMillis() - key
        Thread.sleep(SETTLE_MS)
        val settled = state(main)
        record("$what: back", JSONObject().put("before", before).put("after", after).put("settled", settled)
            .put("seenMs", seen).put("callbacks", JSONArray(watch.calls())).put("requests", JSONArray(watch.requests()))
            .put("viewScrolls", JSONArray(watch.viewScrolls())).put("placed", placed(main)))
        assertTrue("$what: the library restored, alive: $after", after.getBoolean("kept"))
        assertTrue("$what: pageshow persisted: $after", after.getJSONArray("shows").let {
            it.length() == 1 && it.getJSONObject(0).getBoolean("persisted") })
        assertEquals("$what: no request for the library: ${watch.requests()}", emptyList<String>(), watch.requests())
        val load = load(main)
        assertTrue("$what: the bar's load ended: $load", load.first)
        assertFalse("$what: the bar hidden", load.second)
        assertEquals("$what: the reader's place, ${SETTLE_MS / 1000} s on: $settled; ${settled.opt("scrolls")}",
                     before.getDouble("scrollY"), settled.getDouble("scrollY"), 1.0)
        assertEquals("$what: put back as a restored page", "restored", placedFor(main))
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
        Thread.sleep(400)
        evaluate(main, WATCH_JS)
        // Its place as it is left (the press scrolls its tile to the middle, where it is already).
        val before = JSONObject(evaluate(main, "JSON.stringify({scrollY: scrollY, href: location.href})") as String)
        Pages.press(main, selector)
        waitUntil("the $what page", 60_000) {
            val now = url(main).substringBefore('#')
            now != from && now.isNotEmpty() && evaluate(main, "document.readyState") == "complete"
        }
        Thread.sleep(1000)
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
        let nrr = null;
        try { nrr = n && n.notRestoredReasons ? JSON.parse(JSON.stringify(n.notRestoredReasons)) : null; } catch (e) { nrr = String(e); }
        const w = window.__bf;
        return JSON.stringify({kept: !!w && w.token === '$TOKEN', shows: w ? w.shows : [], scrolls: w ? w.scrolls : [], leftAt: w ? w.leftAt : null,
          scrollY: scrollY, type: n ? n.type : null, nrr: nrr, url: location.href,
          active: document.activeElement ? document.activeElement.tagName + '#' + document.activeElement.id : null});
        })()""") as String)

    private fun navigation(main: ActivityScenario<MainActivity>): JSONObject = JSONObject(evaluate(main, """(() => {
        const n = performance.getEntriesByType('navigation')[0];
        return JSON.stringify({type: n.type, transferSize: n.transferSize, encodedBodySize: n.encodedBodySize,
          decodedBodySize: n.decodedBodySize, responseStatus: n.responseStatus}); })()""") as String)

    /** The library's lines drawn. */
    private fun lines(main: ActivityScenario<MainActivity>): Int =
        (evaluate(main, "document.querySelectorAll('a.play[data-kind=\"sheet\"]').length") as Number).toInt()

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
        main.onActivity { placed = "${it.placedFor} ${it.placeEnded} held=${it.placesHeld}" }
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

    private fun historyIndex(main: ActivityScenario<MainActivity>): Int {
        var index = -1
        main.onActivity { index = it.findViewById<WebView>(R.id.web).copyBackForwardList().currentIndex }
        return index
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

    private fun textZoom(main: ActivityScenario<MainActivity>): Int {
        var zoom = 0
        main.onActivity { zoom = it.findViewById<WebView>(R.id.web).settings.textZoom }
        return zoom
    }

    /** A Guitar Pro file kept in the phone's own library, so its tile opens the phone's Guitar Pro page: its path. */
    private fun guitarFile(): String {
        val phone = Caracole.phone(context)
        val data = instrumentation.context.assets.open("fixtures/guitar/synthetic.gp").use { it.readBytes() }
        return phone.parts.database.writeBlocking { db ->
            val song = phone.parts.store.add(db, "Zz caracole tests", "Zz Synthetic Etude", now = STAMP)
            val version = Versions.upsert(db, "gtptabs", "12", song.id, "guitar", "guitar-pro", 4.0, 0, 1, null,
                                          "https://gtptabs.com/tabs/12.html", JsonObject(emptyMap()), STAMP)
            Kept.keepFile(db, phone.parts.store, song, version, "guitar-1.gp", data, 1, STAMP)
            db.one("SELECT path FROM files WHERE song_id = ? AND name = ?", song.id, "guitar-1.gp") { it.text(0)!! }!!
        }
    }

    private fun resumed(): List<android.app.Activity> {
        var list: List<android.app.Activity> = emptyList()
        instrumentation.runOnMainSync {
            list = ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED).toList()
        }
        return list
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
     * request and page callback noted with its time; [armed] run at each `doUpdateVisitedHistory`, after the screen's
     * own; and the WebView's own scroll noted with who moved it.
     */
    private class Watch(private val inner: WebViewClient) : WebViewClient() {
        private val requests: MutableList<String> = Collections.synchronizedList(mutableListOf())
        private val calls: MutableList<String> = Collections.synchronizedList(mutableListOf())
        private val scrolls: MutableList<String> = Collections.synchronizedList(mutableListOf())
        @Volatile var armed: ((String?) -> Unit)? = null
        @Volatile var offered: Boolean? = null

        fun clear() { requests.clear(); calls.clear(); scrolls.clear() }
        fun requests(): List<String> = synchronized(requests) { requests.toList() }
        fun calls(): List<String> = synchronized(calls) { calls.toList() }
        fun viewScrolls(): List<String> = synchronized(scrolls) { scrolls.toList() }

        @Volatile var web: WebView? = null
        /** Each noted with its time in tenths of a ms (System.nanoTime) and the WebView's scroll then. */
        private fun note(s: String) { calls.add("${System.nanoTime() / 100_000} $s y=${web?.scrollY}") }

        override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? {
            if (request.isForMainFrame) requests.add(request.url.toString())
            return inner.shouldInterceptRequest(view, request)
        }

        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest) =
            inner.shouldOverrideUrlLoading(view, request)
        override fun onPageCommitVisible(view: WebView, url: String?) { note("commitVisible $url"); inner.onPageCommitVisible(view, url); note("commitVisible ran") }
        override fun onPageStarted(view: WebView, url: String?, favicon: Bitmap?) { note("started $url"); inner.onPageStarted(view, url, favicon) }
        override fun onPageFinished(view: WebView, url: String?) { note("finished $url"); inner.onPageFinished(view, url) }
        override fun doUpdateVisitedHistory(view: WebView, url: String?, isReload: Boolean) {
            note("history $url")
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
                    val w = Watch(web.webViewClient)
                    web.webViewClient = w
                    w.web = web
                    web.setOnScrollChangeListener { _, _, y, _, oldY ->
                        if (w.scrolls.size < 40) {
                            val by = Throwable().stackTrace.drop(4).take(20)
                                .joinToString(" < ") { e -> "${e.className.substringAfterLast('.')}.${e.methodName}" }
                            w.scrolls.add("${System.nanoTime() / 100_000} $oldY->$y by $by")
                        }
                    }
                    watch = w
                }
                return watch!!
            }
        }
    }

    private companion object {
        const val TAG = "CaracoleBackForwardCache"
        const val STAMP = "2026-10-01T00:00:00Z"
        const val TOKEN = "kept-alive"
        const val LAST_SHEET_ID = "bf-last-sheet"
        const val HARMONICA_ID = "bf-last-harmonica"
        const val GUITAR_TILE = "bf-guitar"
        const val LAST_SHEET = "a.play[data-kind=\"sheet\"]#$LAST_SHEET_ID"
        const val HARMONICA = "a.play[data-kind=\"harmonica\"]#$HARMONICA_ID"
        /** How long after the library came back its place is read again. */
        const val SETTLE_MS = 3_000L

        /**
         * The page's token, its `pageshow`s, its place as it went (`leftAt`, at `pagehide`), and every call of the page's that
         * scrolls it (`scrollTo`, `scroll`, `scrollBy`, `scrollIntoView`, `focus` without `preventScroll`, a
         * `scrollTop` set) with its stack, beside each `scroll` event's time and place: who moved it, if the page did.
         */
        val WATCH_JS = """(() => {
            const w = window.__bf = {token: '$TOKEN', shows: [], scrolls: [], leftAt: scrollY};
            const now = () => Math.round(performance.now());
            const note = (what) => { if (w.scrolls.length < 60) w.scrolls.push({t: now(), y: scrollY, what: what,
              stack: String(new Error().stack).split('\n').slice(2, 8).join(' | ')}); };
            addEventListener('pageshow', (e) => w.shows.push({persisted: e.persisted, t: now(), y: scrollY}));
            addEventListener('pagehide', () => { w.leftAt = scrollY; });
            addEventListener('scroll', () => { if (w.scrolls.length < 60) w.scrolls.push({t: now(), y: scrollY, what: 'event'}); }, true);
            addEventListener('popstate', () => note('popstate'));
            addEventListener('hashchange', () => note('hashchange'));
            for (const name of ['scrollTo', 'scroll', 'scrollBy']) {
              const f = window[name]; window[name] = function (...a) { note('window.' + name + ' ' + JSON.stringify(a)); return f.apply(this, a); };
            }
            for (const name of ['scrollIntoView', 'scrollTo', 'scroll', 'scrollBy']) {
              const f = Element.prototype[name];
              Element.prototype[name] = function (...a) { note(name + ' ' + (this.id || this.className || this.tagName)); return f.apply(this, a); };
            }
            const focus = HTMLElement.prototype.focus;
            HTMLElement.prototype.focus = function (o) { if (!(o && o.preventScroll)) note('focus ' + (this.id || this.tagName)); return focus.call(this, o); };
            const top = Object.getOwnPropertyDescriptor(Element.prototype, 'scrollTop');
            Object.defineProperty(Element.prototype, 'scrollTop', {configurable: true, get: top.get,
              set(v) { if (this === document.scrollingElement) note('scrollTop=' + v); top.set.call(this, v); }});
            return true; })()"""
    }
}
