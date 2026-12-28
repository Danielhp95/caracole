package io.github.danielhp95.caracole

import android.webkit.WebView
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.danielhp95.caracole.Pages.evaluate
import io.github.danielhp95.caracole.Pages.url
import io.github.danielhp95.caracole.Pages.waitUntil
import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.py.PyUrl
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Fixtures
import io.github.danielhp95.caracole.mirror.ServerAddress
import io.github.danielhp95.caracole.mirror.SyncEngine
import io.github.danielhp95.caracole.server.testing.replays.ChoicesReplay
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

/**
 * The versions page in the app (CaracoleTestRunner: every site refused), reached from a sandboxed viewer, a
 * computer's copy synced:
 *
 *     android/scripts/device-test.sh VersionsPageTest=DIR
 *
 * The phone's database holds the choices vectors' base library (De Música Ligera). A sheet viewer of the computer's
 * copy, in its sandbox (an opaque origin), reaches the page, the server's own with its one form, by a plain GET of its
 * own: the launch's cookie, Lax, goes with a top-level navigation from any page. Without `server` it is skipped.
 */
@RunWith(AndroidJUnit4::class)
class VersionsPageTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context get() = instrumentation.targetContext
    private val server: String? = InstrumentationRegistry.getArguments().getString("server")

    @Before fun theLibrary() {
        Corpus.open = { name -> runCatching { instrumentation.context.assets.open("conformance/$name") }.getOrNull() }
        Corpus.openFixture = { name -> runCatching { instrumentation.context.assets.open("fixtures/$name") }.getOrNull() }
        // No Settings over the library screen (a first start with no address and no copy opens it): the computer the
        // test was given, else an address no computer answers.
        if (Settings(context).server.isBlank()) Settings(context).server = server ?: "http://127.0.0.1:9"
        // The vectors' base library in the phone's database, once a process (the tests of a class share it).
        val phone = Caracole.phone(context)
        phone.parts.database.writeBlocking { db ->
            if (Songs.byKey(db, Normalize.identityKey("Soda Stereo", "De Música Ligera")) == null) {
                Fixtures.loadRecords(db, ChoicesReplay.scene(ChoicesReplay.VERSIONS, "base"), phone.parts.store.libraryDir)
            }
        }
    }

    private fun versions(tab: String, doing: String): String =
        Pages.origin() + "/versions?" + PyUrl.urlencode(listOf("sheet" to SHEET, "tab" to tab, "do" to doing))

    /** The page at an address that [starts] so, once its document is the one [shows] tells (the WebView names the
     * address it goes to before the document it leaves is gone). */
    private fun loaded(main: ActivityScenario<MainActivity>, starts: String, shows: String) = waitUntil("$starts loaded") {
        url(main).startsWith(starts) && evaluate(main, "document.readyState") == "complete" &&
            evaluate(main, shows) == true
    }

    /** The library screen, once its start has shown the library page: nothing loads over a page opened after. */
    private fun started(body: (ActivityScenario<MainActivity>) -> Unit) =
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val library = Pages.address("")
            waitUntil("the library page") {
                url(main).substringBefore('#') == library && evaluate(main, "document.readyState") == "complete"
            }
            body(main)
        }

    private fun open(main: ActivityScenario<MainActivity>, address: String) =
        main.onActivity { it.findViewById<WebView>(R.id.web).loadUrl(address) }

    private fun text(main: ActivityScenario<MainActivity>): String = evaluate(main, "document.body.innerText") as String

    @Test fun aSandboxedViewerReachesThePageByAPlainGet() {
        assumeTrue("needs -e server http://10.0.2.2:<port>", server != null)
        Settings(context).server = server!!
        // The computer's copy alone (a sync's mirror stage by itself, mirror.SyncEngine): the phone's library stays
        // the choices vectors' base, given nothing and taking nothing.
        SyncEngine(Caracole.mirror(context), Caracole.http()).sync(ServerAddress.parse(server))
        Caracole.started()?.search?.invalidate()
        val manifest = Caracole.mirror(context).reload()!!
        val sheet = manifest.entries.first { it.name == "sheet.html" }.path
        started { main ->
            val viewer = Pages.address(sheet)
            open(main, viewer)
            loaded(main, viewer, "document.documentElement.dataset.ready === '1'")
            waitUntil("the viewer's script") { evaluate(main, "document.documentElement.dataset.ready === '1'") == true }
            assertEquals("the viewer runs in its sandbox", "null", evaluate(main, "String(window.origin)"))
            val address = versions(OTHER, "choose")
            evaluate(main, "location.assign(${JSONObject.quote(address.removePrefix(Pages.origin()))})")
            loaded(main, address, "document.title.includes('Another version')")
            assertTrue(text(main), "Make it the default" in text(main))
            assertTrue("a page of the server's own",
                       evaluate(main, "document.querySelector('form[action=\"/versions/choose\"]') !== null") == true)
        }
    }

    /** The computer's page of a song a sync brought, most of what a paired phone shows: its list's Keep reaches the page
     * that asks for the version, whose one button is taken. No site is asked here, so the request ends without it. */
    @Test fun aSyncedSongsOtherVersionIsAskedForFromItsSheet() {
        assumeTrue("needs -e server http://10.0.2.2:<port>", server != null)
        Settings(context).server = server!!
        SyncDevice.mayNotify()
        started { main ->
            val sheet = SyncSheet { script -> evaluate(main, script) }
            sheet.libraryLoaded()
            Pages.tapElement(main, "#app-sync")
            sheet.compared()
            sheet.click("sync-go")
            waitUntil("the sync's summary", timeoutMs = 5 * 60_000) {
                when (sheet.state().getString("view")) {
                    "conflict" -> { sheet.click("sync-keep-there"); false }
                    "done" -> true
                    else -> false
                }
            }
            val viewer = Pages.address(SYNCED)
            open(main, viewer)
            loaded(main, viewer, "document.documentElement.dataset.ready === '1'")
            val keep = "a.ver-do[href*=\"do=keep\"]"
            assertTrue("the list offers the other version", evaluate(main, "document.querySelector('$keep') !== null") == true)
            evaluate(main, "document.querySelector('$keep').click()")
            loaded(main, "${Pages.origin()}/versions?", "document.title.length > 0")
            assertTrue(text(main), "Keep this version" in text(main))
            evaluate(main, "document.querySelector('form[action=\"/versions/keep\"] button').click()")
            loaded(main, "${Pages.origin()}/versions?", "location.search.includes('job=')")
            assertTrue(text(main), "No such sheet" !in text(main) && "gone" !in text(main))
        }
    }

    private companion object {
        const val SYNCED = "Traditional/Greensleeves/sheet.html"  // of its two versions the computer chose one
        const val SHEET = "Soda Stereo/De Música Ligera/sheet.html"
        const val OTHER = "1064463"
    }
}
