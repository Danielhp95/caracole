package io.github.danielhp95.caracole

import android.os.SystemClock
import android.view.InputDevice
import android.view.MotionEvent
import android.webkit.WebView
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.danielhp95.caracole.Pages.evaluate
import io.github.danielhp95.caracole.Pages.waitUntil
import org.junit.Assert.assertEquals
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

/**
 * A pull down at the library page's top syncs (PullToSync, the owner's ask of 2026-11-30), on a device or an emulator,
 * against a real caracole serve:
 *
 *     android/scripts/device-test.sh PullToSyncDeviceTest=DIR
 *
 * One pull queues one sync with the computer (the quiet one, Sync on Wi-Fi's: a job of kind "sync"), its spinner
 * gone once it is over, and a pull while it runs queues no other and keeps the spinner; with a dialog open over the
 * page (the filter panel) a pull queues none. Without `server` it is
 * skipped.
 */
@RunWith(AndroidJUnit4::class)
class PullToSyncDeviceTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context get() = instrumentation.targetContext
    private val server: String? = InstrumentationRegistry.getArguments().getString("server")

    @Before
    fun aServerIsGiven() = assumeTrue("needs -e server http://10.0.2.2:<port>", server != null)

    private fun syncs(): Int = Caracole.phone(context).queue.snapshot().count { it.spec.kind == "sync" }

    /** One finger from near the WebView's top down half its height, as a hand pulls to refresh. */
    private fun pull(scenario: ActivityScenario<MainActivity>) {
        val origin = IntArray(2)
        var width = 0
        var height = 0
        scenario.onActivity {
            val web = it.findViewById<WebView>(R.id.web)
            web.getLocationOnScreen(origin)
            width = web.width
            height = web.height
        }
        val x = origin[0] + width / 2f
        val top = origin[1] + 40f
        val down = SystemClock.uptimeMillis()
        fun send(action: Int, y: Float) {
            val event = MotionEvent.obtain(down, SystemClock.uptimeMillis(), action, x, y, 0)
            event.source = InputDevice.SOURCE_TOUCHSCREEN
            check(instrumentation.uiAutomation.injectInputEvent(event, true)) { "the pull's touch wasn't taken" }
            event.recycle()
        }
        send(MotionEvent.ACTION_DOWN, top)
        for (step in 1..20) {
            Thread.sleep(16)
            send(MotionEvent.ACTION_MOVE, top + height / 2f * step / 20)
        }
        send(MotionEvent.ACTION_UP, top + height / 2f)
        instrumentation.waitForIdleSync()
    }

    @Test
    fun aPullAtTheLibraryPagesTopSyncsOnceAndNotUnderADialog() {
        Settings(context).server = server!!
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            waitUntil("the library page") { evaluate(scenario, "document.readyState === 'complete' && " +
                "!!document.getElementById('q')") == true }
            evaluate(scenario, "window.scrollTo(0, 0)")
            val before = syncs()
            pull(scenario)
            waitUntil("a sync queued by the pull") { syncs() == before + 1 }
            // Pulled again while it runs: nothing more queued, the spinner still on (it follows the sync).
            waitUntil("the bar saying it syncs") { Caracole.status.value is SyncState.Running }
            pull(scenario)
            if (Caracole.status.value is SyncState.Running) {
                var spinning = false
                scenario.onActivity { spinning = it.findViewById<SwipeRefreshLayout>(R.id.pull).isRefreshing }
                assertEquals(true, spinning)
            }
            assertEquals(before + 1, syncs())
            waitUntil("the sync over", timeoutMs = 600_000) {
                Caracole.phone(context).queue.snapshot().filter { it.spec.kind == "sync" }.none { it.active }
            }
            waitUntil("the spinner gone") {
                var refreshing = true
                scenario.onActivity { refreshing = it.findViewById<SwipeRefreshLayout>(R.id.pull).isRefreshing }
                !refreshing
            }
            // A dialog over the page: a pull takes it back, nothing queued.
            evaluate(scenario, "document.getElementById('filter-panel').show()")
            waitUntil("the filter panel open") { evaluate(scenario, PullToSync.OPEN_LAYER_JS) == true }
            pull(scenario)
            Thread.sleep(2_000)
            assertEquals(before + 1, syncs())
        }
    }

    /** A drag down on what takes its own touches (a songbook song's grip, `touch-action: none`) is the page's, and a
     * pull on any tab but the Library syncs nothing (the bug hunt of 2026-12-01: a grip's drag started a sync). */
    @Test
    fun aGripsDragAndAPullOnAnotherTabQueueNoSync() {
        Settings(context).server = server!!
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            waitUntil("the library page") { evaluate(scenario, "document.readyState === 'complete' && " +
                "!!document.getElementById('q')") == true }
            evaluate(scenario, "window.scrollTo(0, 0)")
            val before = syncs()
            // A grip at the page's top, as songbooks.js draws one: the finger's drag is its.
            evaluate(scenario, "(() => { const d = document.createElement('div'); d.id = 'grip-test'; " +
                "d.style.position = 'fixed'; d.style.top = '0'; d.style.left = '0'; d.style.right = '0'; " +
                "d.style.height = '70%'; d.style.zIndex = '99'; d.style.touchAction = 'none'; " +
                "document.body.appendChild(d); return true; })()")
            pull(scenario)
            Thread.sleep(2_000)
            assertEquals(before, syncs())
            evaluate(scenario, "document.getElementById('grip-test').remove()")
            // The Songbooks tab: no pull there at all.
            evaluate(scenario, "document.getElementById('tab-songbooks').click()")
            waitUntil("the songbooks tab in the address") {
                var url: String? = null
                scenario.onActivity { url = it.findViewById<WebView>(R.id.web).url }
                url.orEmpty().contains("tab=songbooks")
            }
            evaluate(scenario, "window.scrollTo(0, 0)")
            pull(scenario)
            Thread.sleep(2_000)
            assertEquals(before, syncs())
        }
    }
}
