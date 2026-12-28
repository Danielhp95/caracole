package io.github.danielhp95.caracole

import android.app.Activity
import android.app.Instrumentation
import android.content.Intent
import android.net.Uri
import android.util.Log
import androidx.core.content.FileProvider
import androidx.test.core.app.ActivityScenario
import androidx.test.espresso.Espresso.onView
import androidx.test.espresso.action.ViewActions.click
import androidx.test.espresso.action.ViewActions.scrollTo
import androidx.test.espresso.intent.Intents
import androidx.test.espresso.intent.Intents.intending
import androidx.test.espresso.intent.matcher.IntentMatchers.hasAction
import androidx.test.espresso.matcher.ViewMatchers.withId
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.runner.lifecycle.ActivityLifecycleMonitorRegistry
import androidx.test.runner.lifecycle.Stage
import android.webkit.WebView
import org.json.JSONArray
import org.json.JSONTokener
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import io.github.danielhp95.caracole.Pages.waitUntil
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.FixMethodOrder
import org.junit.Test
import org.junit.runner.RunWith
import org.junit.runners.MethodSorters
import java.io.File
import java.util.zip.ZipInputStream

/**
 * Settings' Export and Import a file on the phone, through Android's share sheet and its file picker (Espresso-Intents
 * answers both: nothing outside the app opens), against a real caracole serve for the library exported, as
 * android/scripts/device-test.sh runs it:
 *
 *     android/scripts/device-test.sh --computer "$(mktemp -d)" io.github.danielhp95.caracole.ExportImportTest
 *
 * Export: the phone agreed with the computer first (Sync on Wi-Fi's sync), Settings' Export opens the sync sheet alone
 * at its export over Settings (SyncSheetActivity: Settings stays open under it), whose Export makes the file and
 * downloads it, which the app reads in its own process and hands
 * to the share sheet (ACTION_CHOOSER of an ACTION_SEND of application/zip): the URI shared is the file, a zip whose
 * first member is caracole.json; Done closes the sheet's screen, Settings shown again. Import a file: Settings'
 * Import a file opens the sheet alone at its import, its Choose a
 * file (tapped, as a file input opens its chooser only on a user's gesture) opens the picker (ACTION_OPEN_DOCUMENT,
 * answered with the corpus's `full.caracole` copied to the app's cache), and the sheet sends the file, compares, and
 * syncs with it, "Synced with a file from Desk", and Done is back at Settings; Settings' Sync opens the sheet alone over it too, its
 * Cancel back there. The export runs first, so the computer is given nothing of the file's. Without
 * `server` it is skipped.
 */
@RunWith(AndroidJUnit4::class)
@FixMethodOrder(MethodSorters.NAME_ASCENDING)
class ExportImportTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context get() = instrumentation.targetContext
    private val server: String? = InstrumentationRegistry.getArguments().getString("server")
    private val found = JSONObject()

    @Before
    fun setUp() {
        assumeTrue("needs -e server http://10.0.2.2:<port>", server != null)
        Settings(context).server = server!!
        SyncDevice.mayNotify()
        Intents.init()
    }

    @After
    fun tearDown() {
        if (server == null) return
        Intents.release()
        // A test that failed half way leaves nothing for the next: Android's question dismissed, the screens closed.
        if (allow() != null) instrumentation.uiAutomation.performGlobalAction(android.accessibilityservice.AccessibilityService.GLOBAL_ACTION_BACK)
        instrumentation.runOnMainSync {
            val monitor = ActivityLifecycleMonitorRegistry.getInstance()
            Stage.values().filter { it != Stage.DESTROYED }.flatMap { monitor.getActivitiesInStage(it) }
                .filter { it is SyncSheetActivity || it is SettingsActivity }.forEach { it.finish() }
        }
    }

    @Test
    fun exportFromSettingsOpensTheSheetAndItsFileGoesToTheShareSheet() {
        val agreed = runBlocking { Syncs.run(context, probe = false) }!!
        record("agreed", agreed.text)
        assertTrue(agreed.text, agreed.ok)
        intending(hasAction(Intent.ACTION_CHOOSER)).respondWith(Instrumentation.ActivityResult(Activity.RESULT_OK, null))

        ActivityScenario.launch<MainActivity>(library()).use { main ->
            SyncSheet { script -> Pages.evaluate(main, script) }.libraryLoaded()
            settingsRow(main, R.id.export)
            val over = sheetOverSettings()
            val sheet = SyncSheet { script -> evaluate(over, script) }

            // The sheet at its export: the parts with their sizes, Site catalogues off.
            waitUntil("the export's sizes") {
                val s = sheet.state()
                s.getBoolean("open") && s.getString("flow") == "export" && s.getString("go") == "Export" &&
                    !s.getBoolean("goDisabled")
            }
            val asked = sheet.state()
            record("export", asked)
            assertEquals("Export this library", asked.getString("title"))
            val parts = asked.getJSONArray("parts").toString()
            assertTrue(parts, "indexes-" in parts && "library+" in parts && "songbooks+" in parts)

            // Export: the file made, downloaded, and handed to the share sheet.
            sheet.click("sync-go")
            var chooser: Intent? = null
            waitUntil("the share sheet", 2 * 60_000) {
                chooser = Intents.getIntents().lastOrNull { it.action == Intent.ACTION_CHOOSER }
                chooser != null
            }
            val send = (@Suppress("DEPRECATION") chooser!!.getParcelableExtra<Intent>(Intent.EXTRA_INTENT))!!
            @Suppress("DEPRECATION") val uri = send.getParcelableExtra<Uri>(Intent.EXTRA_STREAM)!!
            val name = send.getStringExtra(Intent.EXTRA_TITLE).orEmpty()
            record("shared", JSONObject().put("action", send.action).put("type", send.type).put("uri", uri.toString())
                .put("name", name).put("flags", send.flags))
            assertEquals(Intent.ACTION_SEND, send.action)
            assertEquals("application/zip", send.type)
            assertTrue(name, name.endsWith(".caracole"))
            assertTrue("the URI readable by the app it goes to", send.flags and Intent.FLAG_GRANT_READ_URI_PERMISSION != 0)
            assertEquals("content", uri.scheme)

            // The bytes shared are the export: a zip whose first member is its manifest, of the songs the phone took.
            val (first, manifest) = context.contentResolver.openInputStream(uri)!!.use { input ->
                ZipInputStream(input).use { zip ->
                    val entry = zip.nextEntry!!
                    entry.name to JSONObject(zip.readBytes().toString(Charsets.UTF_8))
                }
            }
            record("manifest", manifest)
            assertEquals("caracole.json", first)
            assertTrue(manifest.toString(), manifest.getInt("songs") > 0)
            assertEquals(manifest.toString(), listOf("library", "songbooks"),
                         manifest.getJSONArray("parts").let { p -> (0 until p.length()).map { p.getString(it) } })

            // The sheet says the file was made, and the page stays where it is.
            waitUntil("the sheet's word of the file") { sheet.state().getString("status").startsWith("Made ") }
            val made = sheet.state()
            record("made", made)
            assertTrue(made.toString(), name in made.getString("status"))
            assertEquals("Done", made.getString("go"))
            sheet.click("sync-go")
            backAtSettings()
        }
        Log.i(TAG, "RESULT $found")
    }

    /** The sheet's screen closed the moment its export is handed over, before the copy for the share sheet is made
     * (Done pressed at once, Back, the screen gone): the file still comes to the share sheet, the export being sent
     * once. */
    @Test
    fun exportFromSettingsStillReachesTheShareSheetWhenItsScreenClosesAsItIsHandedOver() {
        val agreed = runBlocking { Syncs.run(context, probe = false) }!!
        assertTrue(agreed.text, agreed.ok)
        intending(hasAction(Intent.ACTION_CHOOSER)).respondWith(Instrumentation.ActivityResult(Activity.RESULT_OK, null))
        SyncSheetActivity.exportHandedForTests = { it.finish() }
        try {
            ActivityScenario.launch<MainActivity>(library()).use { main ->
                SyncSheet { script -> Pages.evaluate(main, script) }.libraryLoaded()
                settingsRow(main, R.id.export)
                val over = sheetOverSettings()
                val sheet = SyncSheet { script -> evaluate(over, script) }
                waitUntil("the export's sizes") {
                    val s = sheet.state()
                    s.getBoolean("open") && s.getString("flow") == "export" && !s.getBoolean("goDisabled")
                }
                sheet.click("sync-go")
                backAtSettings()
                var chooser: Intent? = null
                waitUntil("the share sheet, the screen closed", 2 * 60_000) {
                    chooser = Intents.getIntents().lastOrNull { it.action == Intent.ACTION_CHOOSER }
                    chooser != null
                }
                val send = (@Suppress("DEPRECATION") chooser!!.getParcelableExtra<Intent>(Intent.EXTRA_INTENT))!!
                @Suppress("DEPRECATION") val uri = send.getParcelableExtra<Uri>(Intent.EXTRA_STREAM)!!
                record("shared after the screen closed", JSONObject().put("uri", uri.toString()).put("type", send.type))
                val first = context.contentResolver.openInputStream(uri)!!.use { input ->
                    ZipInputStream(input).use { zip -> zip.nextEntry!!.name }
                }
                assertEquals("caracole.json", first)
            }
        } finally {
            SyncSheetActivity.exportHandedForTests = null
        }
        Log.i(TAG, "RESULT $found")
    }

    @Test
    fun importAFilePicksThroughAndroidsPickerAndSyncsWithTheFile() {
        // The file another caracole exported: the corpus's full.caracole (a library named Desk), copied to the cache.
        val copy = File(context.cacheDir, "${Exports.FOLDER}/picked/full.caracole")
        copy.parentFile!!.mkdirs()
        instrumentation.context.assets.open("conformance/sync/files/full.caracole").use { input ->
            copy.outputStream().use { input.copyTo(it) }
        }
        val uri = FileProvider.getUriForFile(context, "${context.packageName}.files", copy)
        intending(hasAction(Intent.ACTION_OPEN_DOCUMENT)).respondWith(Instrumentation.ActivityResult(
            Activity.RESULT_OK, Intent().setData(uri).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)))

        ActivityScenario.launch<MainActivity>(library()).use { main ->
            SyncSheet { script -> Pages.evaluate(main, script) }.libraryLoaded()
            Pages.evaluate(main, "window.here = true")
            settingsRow(main, R.id.import_file)
            val over = sheetOverSettings()
            val js = { script: String -> evaluate(over, script) }
            val sheet = SyncSheet(js)

            waitUntil("the sheet at its import") {
                val s = sheet.state()
                s.getBoolean("open") && s.getString("flow") == "import" && s.getString("go") == "Choose a file" &&
                    !s.getBoolean("goDisabled")
            }
            record("import", sheet.state())

            // Choose a file, tapped: Android's picker, answered with the copy.
            SyncDevice.tap(over, js, "sync-go")
            waitUntil("the picker asked for") { Intents.getIntents().any { it.action == Intent.ACTION_OPEN_DOCUMENT } }
            val picker = Intents.getIntents().last { it.action == Intent.ACTION_OPEN_DOCUMENT }
            record("picker", JSONObject().put("type", picker.type).put("categories", picker.categories?.toString()))
            assertEquals("*/*", picker.type)
            assertTrue(picker.categories.orEmpty().contains(Intent.CATEGORY_OPENABLE))

            // The file sent and compared: a sync with it, the indexes not in it.
            val compared = sheet.compared()
            record("compared", compared)
            assertEquals("Sync with a file from Desk", compared.getString("title"))
            assertTrue(compared.toString(), "full.caracole" in compared.getString("sub"))
            val parts = compared.getJSONArray("parts").toString()
            assertTrue(parts, "indexes- off: Not in this file" in parts)
            assertTrue(compared.toString(), compared.getInt("take") > 0)

            // Sync: each conflict, if any (a songbook of the same name as the computer's, say), the file's.
            sheet.click("sync-go")
            waitUntil("the sync under way, or a card") { sheet.state().getString("view") in setOf("conflict", "going", "done") }
            if (sheet.state().getString("view") == "conflict") {
                val card = sheet.card()
                record("card", card)
                assertEquals("In the file", card.getString("thereOn"))
                if (card.getBoolean("same")) js("document.getElementById('sync-same').checked = true")
                sheet.click("sync-keep-there")
            }
            val done = sheet.done()
            record("done", done)
            assertEquals("Synced with a file from Desk", done.getString("title"))
            assertTrue("a file takes nothing back: $done", done.getBoolean("fileNote"))
            val taken = done.getJSONArray("lists").objects().first { it.getString("kind") == "taken" }
            assertTrue(taken.toString(), taken.getJSONArray("rows").toString().contains("Radiohead"))
            sheet.click("sync-go")
            backAtSettings()

            // Back from Settings: the library page, never left, loads again and has the file's songs in its list.
            assertEquals(true, Pages.evaluate(main, "window.here === true"))
            onView(withId(R.id.back)).perform(click())
            waitUntil("the file's songs in the list") {
                Pages.evaluate(main, "window.here === undefined && document.getElementById('list') !== null && " +
                    "document.getElementById('list').textContent.includes('Radiohead')") == true
            }
        }
        Log.i(TAG, "RESULT $found")
    }

    /** A sync that runs by itself (Sync on Wi-Fi, a pull) while the library page is in front: the page asks after it, and
     * loads again as the library moved, its words still at the foot; with a card open it stays as it is. */
    @Test
    fun theLibraryPageInFrontCatchesUpWithASyncThatRanByItself() {
        val agreed = runBlocking { Syncs.run(context, probe = false) }!!  // its songs in the list
        assertTrue(agreed.text, agreed.ok)
        ActivityScenario.launch<MainActivity>(library()).use { main ->
            SyncSheet { script -> Pages.evaluate(main, script) }.libraryLoaded()
            Pages.evaluate(main, "window.here = true; document.querySelector('#list article .line-more').click()")
            waitUntil("a card open") {
                Pages.evaluate(main, "document.querySelector('.line-more[aria-expanded=\"true\"]') !== null") == true
            }
            val first = runBlocking { Syncs.run(context, probe = false) }!!
            assertTrue(first.text, first.ok)
            Thread.sleep(2_000)
            assertEquals(true, Pages.evaluate(main, "window.here === true"))

            Pages.evaluate(main, "document.querySelector('.line-more[aria-expanded=\"true\"]').click()")
            val second = runBlocking { Syncs.run(context, probe = false) }!!
            assertTrue(second.text, second.ok)
            waitUntil("the page loaded again") {
                Pages.evaluate(main, "window.here === undefined && document.readyState === 'complete'") == true
            }
            waitUntil("the sync's words at its foot") {
                Pages.evaluate(main, "document.getElementById('say-text').textContent") == second.text
            }
        }
    }

    /** Settings' Sync: the sheet alone at its sync over Settings, comparing with the computer; its × is back at
     * Settings, nothing taken or given. */
    @Test
    fun syncFromSettingsOpensTheSheetOverSettingsAndCancelIsBackThere() {
        ActivityScenario.launch<MainActivity>(library()).use { main ->
            SyncSheet { script -> Pages.evaluate(main, script) }.libraryLoaded()
            Pages.tapElement(main, "#app-more")
            atSettings()
            onView(withId(R.id.open_sync)).perform(scrollTo(), click())
            val over = sheetOverSettings()
            val sheet = SyncSheet { script -> evaluate(over, script) }
            waitUntil("the sheet at its sync, compared") {
                val s = sheet.state()
                s.getBoolean("open") && s.getString("flow") == "sync" && !s.getBoolean("goDisabled")
            }
            record("sync", sheet.state())
            sheet.click("sync-cancel")
            backAtSettings()
        }
        Log.i(TAG, "RESULT $found")
    }

    /** Settings' Sync tapped twice at once: one sheet's screen over Settings, never two stacked. */
    @Test
    fun syncFromSettingsTappedTwiceOpensOneSheet() {
        ActivityScenario.launch<MainActivity>(library()).use { main ->
            SyncSheet { script -> Pages.evaluate(main, script) }.libraryLoaded()
            Pages.tapElement(main, "#app-more")
            atSettings()
            onView(withId(R.id.open_sync)).perform(scrollTo())
            instrumentation.runOnMainSync {
                val settings = ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED)
                    .filterIsInstance<SettingsActivity>().single()
                val row = settings.findViewById<android.view.View>(R.id.open_sync)
                row.performClick()
                row.performClick()
            }
            val over = sheetOverSettings()
            Thread.sleep(2_000)  // a second screen, were one started, is up by now
            var sheets = 0
            instrumentation.runOnMainSync {
                val monitor = ActivityLifecycleMonitorRegistry.getInstance()
                sheets = Stage.values().filter { it != Stage.DESTROYED }
                    .flatMap { monitor.getActivitiesInStage(it) }.count { it is SyncSheetActivity }
            }
            assertEquals("one sheet's screen", 1, sheets)
            SyncSheet { script -> evaluate(over, script) }.click("sync-cancel")
            backAtSettings()
        }
    }

    /** Settings' Export with the right to notify not given yet: Android's question comes first, over Settings, and the
     * sheet's screen opens once it is answered, never with the question left under it. */
    @Test
    fun exportFromSettingsAsksToNotifyFirstAndOpensTheSheetOnceAnswered() {
        assumeTrue("the right to notify is asked from Android 13", android.os.Build.VERSION.SDK_INT >= 33)
        revokeTheRightToNotify()
        try {
            ActivityScenario.launch<MainActivity>(library()).use { main ->
                SyncSheet { script -> Pages.evaluate(main, script) }.libraryLoaded()
                settingsRow(main, R.id.export)
                waitUntil("Android's question in front", 20_000) { allow() != null }
                var sheets = 0
                instrumentation.runOnMainSync {
                    val monitor = ActivityLifecycleMonitorRegistry.getInstance()
                    sheets = Stage.values().filter { it != Stage.DESTROYED }
                        .flatMap { monitor.getActivitiesInStage(it) }.count { it is SyncSheetActivity }
                }
                assertEquals("no sheet's screen while Android asks", 0, sheets)
                assertTrue(allow()!!.performAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_CLICK))
                val over = sheetOverSettings()
                val sheet = SyncSheet { script -> evaluate(over, script) }
                waitUntil("the sheet at its export") {
                    val s = sheet.state()
                    s.getBoolean("open") && s.getString("flow") == "export"
                }
                sheet.click("sync-cancel")
                backAtSettings()
            }
        } finally {
            SyncDevice.mayNotify()
        }
    }

    /** The right to notify taken back without killing this process (which a plain revoke does), as ShareTest does. */
    private fun revokeTheRightToNotify() {
        val manager = context.getSystemService("permission")!!  // Context.PERMISSION_SERVICE: PermissionManager, a system API
        instrumentation.uiAutomation.adoptShellPermissionIdentity()
        try {
            manager.javaClass
                .getMethod("revokePostNotificationPermissionWithoutKillForTest", String::class.java, Int::class.javaPrimitiveType)
                .invoke(manager, context.packageName, android.os.Process.myUid() / 100_000)
        } finally {
            instrumentation.uiAutomation.dropShellPermissionIdentity()
        }
        assertEquals(android.content.pm.PackageManager.PERMISSION_DENIED,
                     context.checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS))
    }

    /** The permission question's Allow, as the screen shows it now; null while it doesn't. */
    private fun allow(): android.view.accessibility.AccessibilityNodeInfo? {
        val root = instrumentation.uiAutomation.rootInActiveWindow ?: return null
        return listOf("com.android.permissioncontroller", "com.google.android.permissioncontroller").firstNotNullOfOrNull {
            root.findAccessibilityNodeInfosByViewId("$it:id/permission_allow_button").firstOrNull()
        }
    }

    /** The Journal's Export for debugging (JournalExportRoutes): its file to the share sheet as JSON, the phone's,
     * holding its requests and sites and never the computer's address. Runs after the export (its name's order). */
    @Test
    fun exportTheJournalForDebuggingGoesToTheShareSheetAsJson() {
        intending(hasAction(Intent.ACTION_CHOOSER)).respondWith(Instrumentation.ActivityResult(Activity.RESULT_OK, null))
        ActivityScenario.launch<MainActivity>(library()).use { main ->
            SyncSheet { script -> Pages.evaluate(main, script) }.libraryLoaded()
            Pages.evaluate(main, "location.hash = '#tab=requests'")
            waitUntil("the Journal's export") {
                Pages.evaluate(main, "!!document.querySelector('#requests .reqs-export button')") == true
            }
            Pages.tapElement(main, "#requests .reqs-export button")
            var chooser: Intent? = null
            waitUntil("the share sheet", 60_000) {
                chooser = Intents.getIntents().lastOrNull { it.action == Intent.ACTION_CHOOSER }
                chooser != null
            }
            val send = (@Suppress("DEPRECATION") chooser!!.getParcelableExtra<Intent>(Intent.EXTRA_INTENT))!!
            @Suppress("DEPRECATION") val uri = send.getParcelableExtra<Uri>(Intent.EXTRA_STREAM)!!
            val name = send.getStringExtra(Intent.EXTRA_TITLE).orEmpty()
            record("journal", JSONObject().put("type", send.type).put("name", name))
            assertEquals("application/json", send.type)
            assertTrue(name, name.startsWith("caracole-journal-") && name.endsWith(".json"))
            val text = context.contentResolver.openInputStream(uri)!!.use { it.readBytes().toString(Charsets.UTF_8) }
            val file = JSONObject(text)
            assertEquals("phone", file.getString("side"))
            assertTrue(text, file.has("requests") && file.has("sites"))
            assertTrue("the computer's address is left out", server!! !in text)
        }
        Log.i(TAG, "RESULT $found")
    }

    /** The library screen as Settings starts it (MainActivity is single-task: its intent, Settings' then, is the one
     * the screen holds): an ActivityScenario follows the activity whose intent is the one it started with, so it is
     * started with this one, never the launcher's. */
    private fun library(): Intent = Intent(context, MainActivity::class.java)

    /** Settings, from the tab row's ⋮, and its row [id] pressed (Export, Import a file): the sheet's screen over it. */
    private fun settingsRow(main: ActivityScenario<MainActivity>, id: Int) {
        Pages.tapElement(main, "#app-more")
        atSettings()
        onView(withId(id)).perform(scrollTo(), click())
    }

    /** Settings in front, resumed (its rows what Espresso looks at next). */
    private fun atSettings() {
        waitUntil("Settings in front") {
            var resumed: List<Activity> = emptyList()
            instrumentation.runOnMainSync {
                resumed = ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED).toList()
            }
            resumed.any { it is SettingsActivity }
        }
    }

    /** The sheet's screen Settings opened over itself, its page loaded and shown, Settings under it still there. */
    private fun sheetOverSettings(): SyncSheetActivity {
        var over: SyncSheetActivity? = null
        waitUntil("the sheet's screen over Settings") {
            instrumentation.runOnMainSync {
                val monitor = ActivityLifecycleMonitorRegistry.getInstance()
                val settings = Stage.values().filter { it != Stage.DESTROYED }
                    .flatMap { monitor.getActivitiesInStage(it) }.any { it is SettingsActivity }
                over = monitor.getActivitiesInStage(Stage.RESUMED).filterIsInstance<SyncSheetActivity>()
                    .firstOrNull()?.takeIf { settings && it.findViewById<WebView>(R.id.web).isShown }
            }
            over != null
        }
        return over!!
    }

    /** The sheet closed: its screen gone and Settings resumed, never the library page. */
    private fun backAtSettings() {
        waitUntil("Settings shown again") {
            var resumed: List<Activity> = emptyList()
            instrumentation.runOnMainSync {
                resumed = ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED).toList()
            }
            resumed.any { it is SettingsActivity } && resumed.none { it is SyncSheetActivity || it is MainActivity }
        }
    }

    /** [script]'s value in the sheet's page: a string, a number, a boolean, or null. */
    private fun evaluate(activity: Activity, script: String): Any? {
        var raw: String? = null
        val latch = CountDownLatch(1)
        instrumentation.runOnMainSync {
            activity.findViewById<WebView>(R.id.web).evaluateJavascript(script) { raw = it; latch.countDown() }
        }
        check(latch.await(10, TimeUnit.SECONDS)) { "no answer from the page to: $script" }
        val value = (JSONTokener("[${raw ?: "null"}]").nextValue() as JSONArray).get(0)
        return if (value == JSONObject.NULL) null else value
    }

    private fun record(what: String, value: Any) {
        found.put(what, value)
        Log.i(TAG, "$what: $value")
    }

    private companion object {
        const val TAG = "CaracoleExportImport"
    }
}
