package io.github.danielhp95.caracole.server.page

import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.testing.RefusingTransport
import io.github.danielhp95.caracole.mirror.Mirror
import io.github.danielhp95.caracole.server.Phone
import io.github.danielhp95.caracole.server.PhoneDeps
import io.github.danielhp95.caracole.server.routes.SyncSettings
import io.github.danielhp95.caracole.server.testing.TestApp
import io.github.danielhp95.caracole.server.testing.bytes
import io.github.danielhp95.caracole.server.testing.text
import io.github.danielhp95.caracole.viewer.sheet.KeyMemo
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.After
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNotEquals
import kotlin.test.assertNull
import kotlin.test.assertTrue

/**
 * The library page's data kept on disk across the app's starts (KeptPage's file, the Phone's stamp): a start with the
 * library as the last build left it answers the page from the file, building nothing, its data the build's byte for
 * byte, and says `server.check`, whose ask (`/jobs.json?page=1`) builds once and keeps the page's token when it found
 * the same data; a library that changed while no page was built is served at most once before the check moves the
 * token (the page's one reload); a sync's pages, a new build of the app and a broken file are never served from it.
 */
class KeptAcrossStartsTest {
    @get:Rule val tmp = TemporaryFolder()

    private object NoAddress : SyncSettings {
        override val address: String? = null
        override fun remember(address: String) = Unit
    }

    @Before @After fun clearMemo() = KeyMemo.clear()

    /** One phone's files across its starts; each [start] a new process's Phone over them. */
    private inner class Home : AutoCloseable {
        val library: File = tmp.newFolder()
        val state: File = tmp.newFolder()
        val mirrorDir: File = tmp.newFolder().also {
            mirrorOf(it, libraryPage(mirroredData(listOf(mirroredCard(10, "oasis/wonderwall", "Oasis", "Wonderwall")))))
        }
        val dbDir: File = tmp.newFolder()
        private val open = ArrayList<Pair<CoroutineScope, Database>>()

        init {
            val database = Database(File(dbDir, "caracole.sqlite"))
            database.writeBlocking { db -> LibraryStore(library).add(db, "Eagles", "Hotel California", now = "2026-11-04T00:00:00Z") }
            open.add(CoroutineScope(SupervisorJob()) to database)
            File(library, "Eagles/Hotel California").mkdirs()
        }

        /** A new process's phone: a new database connection and mirror over the same files, nothing in memory. The
         * process before is left as Android leaves one it ends: its connection never closed (no checkpoint). */
        private val started = ArrayList<Started>()

        fun start(version: String = "1.0", build: String = "7"): Started {
            // what the processes before wrote in the background, on disk (as it would be well before a next start)
            for (before in started) before.routes.kept.flush()
            KeyMemo.clear()
            val scope = CoroutineScope(SupervisorJob())
            val database = Database(File(dbDir, "caracole.sqlite"))
            open.add(scope to database)
            val phone = Phone(PhoneDeps(database, library, state, Mirror(mirrorDir), scope, NoAddress,
                                        secret = "s".repeat(64), csrf = "tok", transport = { RefusingTransport },
                                        version = version, build = build))
            return Started(phone, database).also { started.add(it) }
        }

        fun keptFile() = File(state, Phone.KEPT_PAGE)

        override fun close() {
            for ((scope, database) in open) {
                scope.cancel()
                database.close()
            }
        }
    }

    private class Started(val phone: Phone, val database: Database) {
        val routes = phone.modules.filterIsInstance<PageRoutes>().single()

        fun page(): JsonObject {
            val response = routes.library()
            assertEquals(200, response.status)
            return MirrorPageData.dataBlock(response.bytes)!!
        }

        /** What the page's check asks: `/jobs.json?page=1`'s token of now. */
        fun check(): String {
            val answer = phone.app.handle(TestApp.request("GET", "/jobs.json?page=1", mapOf(
                "sec-fetch-site" to "same-origin", "accept" to "application/json", TestApp.TOKEN_HEADER to "tok"),
                ByteArray(0), "s".repeat(64)))
            assertEquals(200, answer.status, answer.text)
            return Json.parseToJsonElement(answer.text).jsonObject.getValue("page").jsonPrimitive.content
        }
    }

    private fun server(page: JsonObject) = page.getValue("server").jsonObject
    private fun token(page: JsonObject) = server(page).getValue("page").jsonPrimitive.content
    private fun checks(page: JsonObject) = server(page)["check"]?.jsonPrimitive?.content == "true"
    private fun withoutServer(page: JsonObject) = JsonObject(page - "server")
    private fun titles(page: JsonObject) =
        page.getValue("songs").jsonArray.map { it.jsonObject.getValue("title").jsonPrimitive.content }

    @Test
    fun aStartWithTheLibraryAsLeftAnswersTheKeptFileAndItsCheckKeepsTheToken() {
        Home().use { home ->
            val first = home.start()
            val built = first.page()
            assertEquals(1L, first.routes.kept.builds)
            assertFalse(checks(built), "built by this process: nothing to check")
            assertTrue(home.keptFile().isFile)

            val next = home.start()
            val served = next.page()
            assertEquals(0L, next.routes.kept.builds, "answered from the file")
            assertEquals(withoutServer(built), withoutServer(served), "the data the build made, byte for byte")
            assertTrue(checks(served), "a page no build of this process vouched for asks its check")
            // The check: built once, the same data found, the same token (no reload).
            assertEquals(token(served), next.check())
            assertEquals(1L, next.routes.kept.builds)
            val after = next.page()
            assertFalse(checks(after), "vouched for")
            assertEquals(token(served), token(after))
            assertEquals(withoutServer(served), withoutServer(after))
            assertEquals(1L, next.routes.kept.builds)
        }
    }

    @Test
    fun aLibraryChangedWhileNoPageWasBuiltIsNeverServedPastOneReload() {
        Home().use { home ->
            val first = home.start()
            first.page()
            // A song added after the last page built, then the process ended with no page built again.
            first.database.writeBlocking { db -> LibraryStore(home.library).add(db, "Muse", "Hysteria", now = "2026-11-05T00:00:00Z") }

            val next = home.start()
            val served = next.page()
            assertTrue(checks(served))
            val now = next.check()
            assertNotEquals(token(served), now, "the check's token moved: the page loads again, once")
            val again = next.page()
            assertTrue("Hysteria" in titles(again), titles(again).toString())
            assertFalse(checks(again), "the page after the reload asks nothing more")
            assertEquals(now, token(again))
            assertEquals(now, next.check(), "and stays current")
        }
    }

    /** A Play that got a recording from the computer, then the app closed from the sheet: the next start waits for no
     * build; its check finds the card's recording here now. */
    @Test
    fun aRecordingGotFromTheComputerSinceIsForTheCheckToFind() {
        Home().use { home ->
            home.start().page()
            File(home.state, "cache/recordings").apply { mkdirs() }.resolve("1-00112233aabbccdd.mp3").writeText("got")
            val next = home.start()
            assertTrue(checks(next.page()))
            assertEquals(0L, next.routes.kept.builds, "answered from the file")
            val here = next.phone.pageFingerprint()
            File(home.state, "cache/recordings/1-00112233aabbccdd.mp3").delete()
            assertNotEquals(here, next.phone.pageFingerprint(), "a running phone sees it as before")
        }
    }

    @Test
    fun aNewBuildOfTheAppOrASyncsPagesBuildTheFirstPageAfresh() {
        Home().use { home ->
            home.start(version = "1.0", build = "7").page()

            val updated = home.start(version = "1.1", build = "8")
            assertFalse(checks(updated.page()))
            assertEquals(1L, updated.routes.kept.builds, "a new version: built")

            val rebuilt = home.start(version = "1.1", build = "9")
            rebuilt.page()
            assertEquals(1L, rebuilt.routes.kept.builds, "a new build of one version (a debug install): built")

            // A sync's pages: the mirror's list written anew.
            val synced = libraryPage(mirroredData(listOf(mirroredCard(11, "estopa/tu-calorro", "Estopa", "Tu Calorro"))))
            mirrorOf(home.mirrorDir, synced)
            val afterSync = home.start(version = "1.1", build = "9")
            val page = afterSync.page()
            assertEquals(1L, afterSync.routes.kept.builds, "the mirror's list moved: built")
            assertFalse(checks(page))
            assertTrue("Tu Calorro" in titles(page), titles(page).toString())
        }
    }

    @Test
    fun aBrokenKeptFileIsBuiltAgainNeverServed() {
        Home().use { home ->
            val built = home.start().page()
            val file = home.keptFile()
            file.writeBytes(file.readBytes().let { it.copyOf(it.size / 2) })
            val next = home.start()
            val page = next.page()
            assertEquals(1L, next.routes.kept.builds)
            assertFalse(checks(page))
            assertEquals(withoutServer(built), withoutServer(page))
        }
    }

    @Test
    fun aPhoneWithNoStateKeepsNoFileAndAsksNoCheck() {
        Home().use { home ->
            val phone = home.start()
            val page = phone.page()
            assertNull(server(page)["check"])
            assertEquals(token(page), phone.check())
        }
    }
}
