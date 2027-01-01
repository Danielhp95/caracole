package io.github.danielhp95.caracole

import android.Manifest
import android.content.pm.PackageManager
import android.media.AudioManager
import android.view.accessibility.AccessibilityNodeInfo
import android.webkit.WebView
import androidx.lifecycle.Lifecycle
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.danielhp95.caracole.Pages.evaluate
import io.github.danielhp95.caracole.Pages.url
import io.github.danielhp95.caracole.Pages.waitUntil
import io.github.danielhp95.caracole.core.keys.SafeName
import io.github.danielhp95.caracole.core.library.Kept
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.library.Versions
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

/**
 * The tuner on the phone, on a device or an emulator, with no computer:
 *
 *     android/scripts/device-test.sh TunerPageTest
 *
 * A sheet's Tuner opens the phone's own page, which asks for the microphone: Android asks the owner the first time. Told
 * no, the page says so; asked again by its Listen and told yes, it listens, the screen kept on, and Android counts the
 * microphone in use. With the app out of sight it is closed, and open again once the page is back; ‹ comes back to the
 * sheet as it was left, the microphone closed. No other page is given it, though caracole now may have it.
 *
 * An emulator's microphone gives a faint noise, never the computer's (its `-allow-host-audio` isn't given). What the page
 * makes of a note is the browser tests' to check.
 */
@RunWith(AndroidJUnit4::class)
class TunerPageTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context get() = instrumentation.targetContext

    @Test
    fun theTunerHearsOnceAndroidAllowsItWhileItIsShownAndNoOtherPageDoes() {
        assertFalse("caracole may use the microphone already: clear the app's data first (pm clear)", allowed())
        // A first start with no computer named opens Settings over the library screen: name one, never asked here.
        Settings(context).server = "http://10.0.2.2:9"
        sheet()
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            fun js(script: String) = evaluate(main, script)
            fun state() = js("document.documentElement.dataset.tuner") as String?
            waitUntil("the library page", 60_000) {
                url(main).startsWith(Pages.address("")) && js("document.readyState") == "complete"
            }
            val sheet = Pages.address(SHEET) + "#t=2"
            main.onActivity { it.findViewById<WebView>(R.id.web).loadUrl(sheet) }
            waitUntil("the sheet, its Tuner there") {
                js("document.documentElement.dataset.ready === '1' && document.getElementById('tuner').checkVisibility()") == true
            }

            Pages.tapElement(main, "#tuner")
            waitUntil("the tuner") { url(main).startsWith(Pages.origin() + "/tuner#") }
            answer(NO)
            waitUntil("the page told no") { state() == "refused" }
            Pages.tapElement(main, "#listen")
            answer(YES)
            waitUntil("it listens") { state() in LISTENS && inUse() }
            assertTrue("caracole may have it now", allowed())
            waitUntil("the screen kept on as it listens") { keptOn(main) }

            main.moveToState(Lifecycle.State.CREATED)
            waitUntil("out of sight, the microphone closed") { !inUse() }
            main.moveToState(Lifecycle.State.RESUMED)
            waitUntil("shown again, open again") { state() in LISTENS && inUse() }

            Pages.tapElement(main, "#back")
            waitUntil("the sheet as it was left") { url(main) == sheet && js("document.documentElement.dataset.ready") == "1" }
            waitUntil("the microphone closed") { !inUse() }
            assertEquals("a sheet can't have it, in its sandbox", "SecurityError", asked(main))

            main.onActivity { it.findViewById<WebView>(R.id.web).loadUrl(Pages.address("")) }
            waitUntil("the library page again") {
                js("location.pathname") == "/" && js("document.readyState") == "complete"  // the document's own, not yet url(main)'s
            }
            assertEquals("the library page isn't given it", "NotAllowedError", asked(main))
        }
    }

    /** What the page shown is told when it asks for the microphone: the error's name, or `open`. */
    private fun asked(main: ActivityScenario<MainActivity>): String {
        evaluate(main, """delete window.told; navigator.mediaDevices.getUserMedia({ audio: true })
            .then(() => { window.told = 'open'; }, (e) => { window.told = e.name; }); 0""")
        waitUntil("the page's answer") { evaluate(main, "window.told") != null }
        return evaluate(main, "window.told") as String
    }

    private fun keptOn(main: ActivityScenario<MainActivity>): Boolean {
        var on = false
        main.onActivity { it.findViewById<WebView>(R.id.web).let { web -> on = web.keepScreenOn } }
        return on
    }

    private fun allowed() =
        context.checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED

    /** Whether anything on the device hears its microphone now, as Android counts it. */
    private fun inUse() = context.getSystemService(AudioManager::class.java).activeRecordingConfigurations.isNotEmpty()

    /** Android's own question for the microphone, answered by its button ([NO] or [YES], by its names) once it is up. */
    private fun answer(button: List<String>) {
        fun there(): AccessibilityNodeInfo? {
            val root = instrumentation.uiAutomation.rootInActiveWindow ?: return null
            return button.firstNotNullOfOrNull { name ->
                root.findAccessibilityNodeInfosByViewId("com.android.permissioncontroller:id/$name").firstOrNull()
            }
        }
        waitUntil("Android's question") { there() != null }
        assertTrue(there()!!.performAction(AccessibilityNodeInfo.ACTION_CLICK))
        waitUntil("Android's question gone") { there() == null }
    }

    /** A song's sheet in the phone's library, its page made by the phone's own render. */
    private fun sheet() {
        val phone = Caracole.phone(context)
        val first = phone.queue.snapshot().filter { it.state == "queued" || it.state == "running" }
        runBlocking { withTimeout(120_000) { for (job in first) phone.queue.await(job.id) } }
        val store = LibraryStore(phone.parts.store.libraryDir)
        phone.parts.database.writeBlocking { db ->
            val song = store.add(db, ARTIST, TITLE, now = NOW)
            val raw = buildJsonObject { put("id", 85002); put("tonality_name", "G") }
            val version = Versions.upsert(db, "ug", "85002", song.id, "sheet", "chords", 4.5, 10, 1, null,
                                          "https://tabs.ultimate-guitar.com/tab/x/y-chords-85002", raw, NOW)
            Kept.keepFile(db, store, song, version, "sheet.txt", "G D\nPalabras\n".toByteArray(), 1, NOW)
            val (artist, title) = SafeName.songFolder(ARTIST, TITLE)
            File(store.libraryDir, "$artist/$title/sheet.json").writeText(
                """{"content": "[tab][ch]G[/ch]           [ch]D[/ch]\r\nPalabras de prueba[/tab]\r\n", "meta": []}""")
            val made = phone.render.render(db, listOf(song.id), null)
            assertTrue("its page made: ${made.failed}", made.failed.isEmpty())
        }
    }

    private companion object {
        const val ARTIST = "caracole tests"
        const val TITLE = "Synthetic Strings"
        const val SHEET = "caracole tests/Synthetic Strings/sheet.html"
        const val NOW = "2026-12-31T10:00:00Z"
        val LISTENS = setOf("waiting", "dumb", "low", "near", "high", "tuned", "last")
        val YES = listOf("permission_allow_foreground_only_button", "permission_allow_button")
        val NO = listOf("permission_deny_button", "permission_deny_and_dont_ask_again_button")
    }
}
