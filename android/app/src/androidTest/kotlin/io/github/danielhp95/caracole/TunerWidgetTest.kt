package io.github.danielhp95.caracole

import android.Manifest
import android.app.Activity
import android.app.Application
import android.appwidget.AppWidgetHost
import android.appwidget.AppWidgetHostView
import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Intent
import android.os.Bundle
import android.os.ParcelFileDescriptor
import android.os.SystemClock
import android.view.Gravity
import android.view.InputDevice
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.View
import android.webkit.WebView
import android.widget.FrameLayout
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.runner.lifecycle.ActivityLifecycleMonitorRegistry
import androidx.test.runner.lifecycle.Stage
import io.github.danielhp95.caracole.Pages.waitUntil
import org.json.JSONArray
import org.json.JSONObject
import org.json.JSONTokener
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/**
 * The tuner's button for the home screen, on a device or an emulator, with no computer:
 *
 *     android/scripts/device-test.sh TunerWidgetTest
 *
 * The test is the home screen: a widget host of its own, given leave to bind by the shell, whose widget, drawn from what
 * TunerWidget answered Android, lies over Settings (the one screen of caracole's that is no library screen) and is
 * pressed by a finger. Settings lies over the library screen where there is one, as the home screen does.
 *
 * With no library screen, the tuner is the first page it opens, and Back leaves it; so it is where Android makes that
 * screen again before its first page (the phone's colours or font changed as it opens). Over a sheet, Back is the sheet;
 * pressed again with the tuner open, the same page goes on, none stacked. A library screen Android had put away comes
 * back with its history under the tuner.
 *
 * The library screen is reached through the lifecycle monitor, as ShareLinkTest's.
 */
@RunWith(AndroidJUnit4::class)
class TunerWidgetTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context get() = instrumentation.targetContext
    private lateinit var host: AppWidgetHost
    private var widget = AppWidgetManager.INVALID_APPWIDGET_ID

    @Before fun theWidgetBound() {
        shell("appwidget grantbind --package ${context.packageName} --user 0")
        // Android's own question for the microphone is TunerPageTest's: here it would lie over the page.
        instrumentation.uiAutomation.grantRuntimePermission(context.packageName, Manifest.permission.RECORD_AUDIO)
        onMain {
            host = AppWidgetHost(context, HOST)
            host.startListening()
            widget = host.allocateAppWidgetId()
        }
        assertTrue("Android binds it", AppWidgetManager.getInstance(context)
            .bindAppWidgetIdIfAllowed(widget, ComponentName(context, TunerWidget::class.java)))
    }

    @After fun leave() {
        onMain {
            host.stopListening()
            host.deleteHost()
            for (stage in STAGES) for (activity in all(stage)) activity.finish()
        }
        shell("appwidget revokebind --package ${context.packageName} --user 0")
        waitUntil("every screen gone") { onMain { STAGES.all { all(it).isEmpty() } } }
    }

    @Test fun withNoScreenOpenTheTunerIsTheFirstPageAndBackLeavesIt() {
        press()
        waitUntil("the tuner", 60_000) { path() == "/tuner" }
        assertEquals("the first page, none under it", listOf("/tuner"), history())
        back()
        waitUntil("the screen the button was on") {
            onMain { library() == null && all(Stage.RESUMED).any { it is SettingsActivity } }
        }
    }

    @Test fun overASheetBackIsTheSheetAndPressedAgainTheTunerGoesOn() {
        sheetOpen()
        press()
        waitUntil("the tuner") { path() == "/tuner" }
        val once = history()
        evaluate("window.same = true")

        press()
        waitUntil("the library screen in front again") { onMain { all(Stage.RESUMED).any { it is MainActivity } } }
        instrumentation.waitForIdleSync()
        assertEquals("none stacked", once, history())
        assertEquals("the same page, never loaded again", true, evaluate("window.same === true"))

        back()
        waitUntil("the sheet") { path() == SHEET }
    }

    @Test fun aScreenMadeAgainBeforeItsFirstPageStillOpensTheTuner() {
        whenNextMade { it.recreate() }
        press()
        waitUntil("the tuner") { path() == "/tuner" }
        assertEquals("the first page, none under it", listOf("/tuner"), history())
    }

    @Test fun aScreenAndroidHadPutAwayHasItsSheetUnderTheTuner() {
        sheetOpen()
        // The button's intent comes to the screen as it is made again, its history only saved.
        whenNextMade {
            instrumentation.callActivityOnNewIntent(it, Intent(context, MainActivity::class.java)
                .putExtra(SharedLink.PAGE, AskedPage.TUNER))
        }
        onMain { library()!!.recreate() }
        waitUntil("the tuner") { path() == "/tuner" }
        back()
        waitUntil("the sheet") { path() == SHEET }
    }

    /** [act] on the next library screen Android makes, once, as it is made. */
    private fun whenNextMade(act: (MainActivity) -> Unit) {
        val app = context.applicationContext as Application
        onMain {
            app.registerActivityLifecycleCallbacks(object : Made() {
                override fun onActivityCreated(activity: Activity, savedInstanceState: Bundle?) {
                    if (activity !is MainActivity) return
                    app.unregisterActivityLifecycleCallbacks(this)
                    act(activity)
                }
            })
        }
    }

    /** The library screen open at a song's sheet. */
    private fun sheetOpen() {
        TestSheet.make(context)
        context.startActivity(Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        waitUntil("the library page", 60_000) { path() == "/" }
        onMain { library()!!.findViewById<WebView>(R.id.web).loadUrl(Pages.address(TestSheet.PATH)) }
        waitUntil("the sheet") { path() == SHEET }
    }

    /** The widget laid over Settings, in front, as a home screen draws it, and a finger's press on its middle. */
    private fun press() {
        val settings = instrumentation.startActivitySync(
            Intent(context, SettingsActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        var view: AppWidgetHostView? = null
        onMain {
            val side = (80 * settings.resources.displayMetrics.density).toInt()
            view = host.createView(settings, widget, AppWidgetManager.getInstance(context).getAppWidgetInfo(widget))
            settings.addContentView(view, FrameLayout.LayoutParams(side, side, Gravity.CENTER))
        }
        waitUntil("the button, as TunerWidget answered it") {
            onMain { view!!.findViewById<View>(android.R.id.background)?.let { it.isLaidOut && it.hasOnClickListeners() } == true &&
                settings.hasWindowFocus() }
        }
        val at = IntArray(2)
        onMain { view!!.getLocationOnScreen(at) }
        val x = at[0] + view!!.width / 2f
        val y = at[1] + view!!.height / 2f
        val down = SystemClock.uptimeMillis()
        for ((action, time) in listOf(MotionEvent.ACTION_DOWN to down, MotionEvent.ACTION_UP to down + 50)) {
            val event = MotionEvent.obtain(down, time, action, x, y, 0).apply { source = InputDevice.SOURCE_TOUCHSCREEN }
            assertTrue("the press taken", instrumentation.uiAutomation.injectInputEvent(event, true))
            event.recycle()
        }
        waitUntil("the library screen in front") { onMain { all(Stage.RESUMED).any { it is MainActivity } } }
    }

    private fun back() {
        waitUntil("the library screen hears keys") { onMain { library()?.hasWindowFocus() == true } }
        instrumentation.sendKeyDownUpSync(KeyEvent.KEYCODE_BACK)
    }

    /** The path of the document the library screen shows, once it is whole; null before. */
    private fun path(): String? =
        evaluate("document.readyState === 'complete' ? decodeURIComponent(location.pathname) : null") as String?

    /** The paths of the WebView's history, oldest first. */
    private fun history(): List<String> = onMain {
        val list = library()!!.findViewById<WebView>(R.id.web).copyBackForwardList()
        (0 until list.size).map { list.getItemAtIndex(it).url.removePrefix(Pages.origin()).substringBefore('#') }
    }

    /** [script]'s value in the library screen's page; null with no such screen. */
    private fun evaluate(script: String): Any? {
        var raw: String? = null
        val latch = CountDownLatch(1)
        onMain {
            val web = library()?.findViewById<WebView>(R.id.web)
            if (web == null) latch.countDown() else web.evaluateJavascript(script) { raw = it; latch.countDown() }
        }
        check(latch.await(10, TimeUnit.SECONDS)) { "no answer from the page to: $script" }
        val value = (JSONTokener("[${raw ?: "null"}]").nextValue() as JSONArray).get(0)
        return if (value == JSONObject.NULL) null else value
    }

    /** The library screen, wherever it is (main thread). */
    private fun library(): MainActivity? = STAGES.firstNotNullOfOrNull { all(it).filterIsInstance<MainActivity>().firstOrNull() }

    private fun all(stage: Stage): Collection<Activity> =
        ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(stage)

    private fun <T> onMain(block: () -> T): T {
        var got: Result<T>? = null
        instrumentation.runOnMainSync { got = runCatching(block) }
        return got!!.getOrThrow()
    }

    /** A shell command, run to its end. */
    private fun shell(command: String) =
        ParcelFileDescriptor.AutoCloseInputStream(instrumentation.uiAutomation.executeShellCommand(command)).use { it.readBytes() }

    /** Application's callbacks, every one but the creation's empty. */
    private abstract class Made : Application.ActivityLifecycleCallbacks {
        override fun onActivityStarted(activity: Activity) = Unit
        override fun onActivityResumed(activity: Activity) = Unit
        override fun onActivityPaused(activity: Activity) = Unit
        override fun onActivityStopped(activity: Activity) = Unit
        override fun onActivitySaveInstanceState(activity: Activity, outState: Bundle) = Unit
        override fun onActivityDestroyed(activity: Activity) = Unit
    }

    private companion object {
        const val HOST = 7
        const val SHEET = "/" + TestSheet.PATH
        val STAGES = listOf(Stage.RESUMED, Stage.PAUSED, Stage.STOPPED, Stage.CREATED, Stage.STARTED)
    }
}
