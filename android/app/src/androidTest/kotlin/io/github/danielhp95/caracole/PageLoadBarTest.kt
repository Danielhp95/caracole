package io.github.danielhp95.caracole

import android.os.SystemClock
import android.util.Log
import android.view.KeyEvent
import android.view.View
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

/**
 * The bar at the top of the page area while a page is on its way (PageLoad, LoadBar), on a device or an emulator,
 * with the copy synced from a real caracole serve first, as android/scripts/device-test.sh runs it:
 *
 *     android/scripts/device-test.sh PageLoadBarTest="$(mktemp -d)"
 *
 * A line's sheet tile pressed (a finger down, then up 50 ms later) starts the bar, shown within 150 ms of the finger's
 * lift unless the sheet painted before [PageLoad.DELAY_MS], and hidden once the sheet painted; Back to the library
 * the same, timed from the key; Back over a layer of the sheet (its settings, one history entry of the same
 * document) starts none, and the page stays; the tab row's Settings (`/app/settings`, answered natively) starts none.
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
    fun aSheetsPressShowsTheBarWithin150Ms() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            library(main)
            val up = Pages.press(main, SHEET)
            val load = sheet(main)
            record("sheet: press", load.from(up))
            load.answered("a sheet's press", up)
        }
        Log.i(TAG, "RESULT $found")
    }

    @Test
    fun backShowsTheBar() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            library(main)
            Pages.press(main, SHEET)
            sheet(main)
            val key = SystemClock.uptimeMillis()
            back()
            waitUntil("the library page again") {
                url(main).substringBefore('#') == Pages.address("") &&
                    evaluate(main, "document.readyState") == "complete" && load(main).done
            }
            val load = load(main)
            record("back: key", load.from(key))
            assertTrue("Back started the load: ${load.from(key)}", load.started in key..key + 150)
            load.answered("Back", key)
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

        /**
         * The bar drawn within 150 ms of [at], or no bar at all for a page painted before [PageLoad.DELAY_MS] had
         * passed (the handler's lateness allowed for); hidden once the page painted.
         */
        fun answered(what: String, at: Long) {
            if (shown < 0) {
                assertTrue("$what: no bar, though the page took ${ended - started} ms: ${from(at)}",
                           ended - started < PageLoad.DELAY_MS + LATE_MS)
            } else {
                assertTrue("$what: the bar ${shown - at} ms after it: ${from(at)}", shown - at <= 150)
            }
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
        /** How late the UI thread may run the bar's posted show. */
        const val LATE_MS = 50L
    }
}
