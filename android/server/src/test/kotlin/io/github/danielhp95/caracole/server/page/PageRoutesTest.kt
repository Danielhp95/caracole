package io.github.danielhp95.caracole.server.page

import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.testing.RefusingTransport
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.server.Phone
import io.github.danielhp95.caracole.server.PhoneDeps
import io.github.danielhp95.caracole.server.routes.SyncSettings
import io.github.danielhp95.caracole.viewer.sheet.KeyMemo
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import io.github.danielhp95.caracole.core.py.PyHtml
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.server.http.Response
import io.github.danielhp95.caracole.server.testing.TestApp
import io.github.danielhp95.caracole.server.testing.bytes
import io.github.danielhp95.caracole.server.testing.text
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import org.junit.After
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/** GET /, /index.html and /favicon.ico through the phone's App (TestApp), as caracole serve answers them: their
 * status and every header (vectors/web/library_page.json's `routes`), a HEAD as its GET, and nothing without the
 * launch's cookie. */
class PageRoutesTest {
    @get:Rule val tmp = TemporaryFolder()

    private val vector = Corpus.json("web/library_page.json")
    private val served = vector.getValue("routes").jsonObject
    private val page = LibraryPage(LibraryAssets.load())
    private val opened = ArrayList<TestApp>()

    @After fun close() = opened.forEach { it.close() }

    /** The App with the page's routes alone, over a mirror of the computer's page of two songs. */
    private fun app(controls: ServerControls = ServerControls(TestApp.CSRF, sync = true),
                    libraryName: String = ""): TestApp {
        val mirror = mirrorOf(tmp.newFolder(), libraryPage(mirroredData(listOf(
            mirroredCard(10, "estopa/tu-calorro", "Estopa", "Tu Calorro"), mirroredCard(11, "oasis/wonderwall", "Oasis", "Wonderwall")))))
        return TestApp(tmp.newFolder(), modules = { database ->
            listOf(PageRoutes(database, page, MirrorPageData(mirror), { controls }, { libraryName }))
        }).also { opened.add(it) }
    }

    private fun headers(response: Response) = response.headers.map { listOf(it.first, it.second) }

    private fun pythons(path: String): List<List<String>> =
        served.getValue(path).jsonObject.getValue("headers").jsonArray.map { pair -> pair.jsonArray.map { it.jsonPrimitive.content } }

    @Test
    fun `the routes are the page's three`() {
        val routes = PageRoutes(app().database, page, MirrorPageData(null), { ServerControls("tok") }).routes
        assertEquals(listOf("GET /", "GET /index.html", "GET /favicon.ico"), routes.map { "${it.method} ${it.path}" })
        assertTrue(routes.all { it.doc.isNotEmpty() && !it.scriptOnly && !it.under })
    }

    @Test
    fun `the library page is answered with caracole serve's status and headers, built of the phone's data`() {
        val test = app()
        val calorro = addSong(test.database, "estopa/tu-calorro", "Estopa", "Tu Calorro")
        for (path in listOf("/", "/index.html")) {
            val response = test.get(path)
            assertEquals(served.getValue(path).jsonObject.getValue("status").jsonPrimitive.int, response.status)
            assertEquals(pythons(path), headers(response), path)
            val html = response.text
            val data = MirrorPageData.dataBlock(html.toByteArray())!!
            assertEquals(listOf(calorro, -1L), data.getValue("songs").jsonArray.map { it.jsonObject.getValue("id").jsonPrimitive.long })
            assertEquals(TestApp.CSRF, data.getValue("server").jsonObject.getValue("csrf").jsonPrimitive.content)
            assertTrue("<title>Phone · caracole</title>" in html, "the badge and caracole: no name before a sync gives one")
            assertTrue(page.assets.template("sync-sheet.html") in html && "id=\"tab-sync\"" !in html, "the sheet, no tab")
            // The page is the page of the data it carries, for these controls: nothing of the route's own in it.
            assertEquals(page.served(data, ServerControls(TestApp.CSRF, sync = true), ""), html)
        }
    }

    @Test
    fun `overrides that can't be read are caracole serve's 503 in its words, never a bug's 500`() {
        val mirror = mirrorOf(tmp.newFolder(), libraryPage(mirroredData(emptyList())))
        val test = TestApp(tmp.newFolder(), modules = { database ->
            listOf(PageRoutes(database, page, PhonePageData(MirrorPageData(mirror), LibraryStore(File(tmp.root, "library"))),
                              { ServerControls(TestApp.CSRF, sync = true) }))
        }).also { opened.add(it) }
        addSong(test.database, "muse/hysteria", "Muse", "Hysteria")
        test.database.writeBlocking { db ->
            db.execute("INSERT INTO phone_overrides (tbl, key, written, value) VALUES ('transpose', 'muse/hysteria', " +
                           "'Muse - Hysteria', '99')")
        }
        for (path in listOf("/", "/index.html")) {
            val response = test.get(path)
            assertEquals(503, response.status, path)
            // library_routes.library's app.overrides(" Fix it, then reload this page."), the reader's words.
            assertTrue("Can't read overrides.toml: [transpose] 'Muse - Hysteria': expected semitones between -11 and " +
                           "11. Fix it, then reload this page." in PyHtml.unescape(response.text), response.text)
        }
    }

    @Test
    fun `the page carries the server's controls as they are now`() {
        var controls = ServerControls(TestApp.CSRF)
        val mirror = mirrorOf(tmp.newFolder(), libraryPage(mirroredData(emptyList())))
        val test = TestApp(tmp.newFolder(), modules = { database ->
            listOf(PageRoutes(database, page, MirrorPageData(mirror), { controls }))
        }).also { opened.add(it) }
        val song = addSong(test.database, "estopa/tu-calorro", "Estopa", "Tu Calorro")
        fun server() = MirrorPageData.dataBlock(test.get("/").bytes)!!.getValue("server").jsonObject
        assertEquals(0, server().getValue("active").jsonPrimitive.int)
        controls = ServerControls(TestApp.CSRF, busy = setOf(song), active = 1)
        assertEquals(listOf(song), server().getValue("busy").jsonArray.map { it.jsonPrimitive.long })
        assertEquals(1, server().getValue("active").jsonPrimitive.int)
    }

    @Test
    fun `a HEAD is answered as its GET`() {
        val test = app()
        for (path in listOf("/", "/index.html", "/favicon.ico")) {
            val get = test.get(path)
            val head = test.handle(test.request("HEAD", path, mapOf("sec-fetch-site" to "same-origin")))
            assertEquals(get.status, head.status, path)
            assertEquals(headers(get), headers(head), path)
            if (path == "/favicon.ico") assertContentEquals(get.bytes, head.bytes)
        }
    }

    @Test
    fun `without the launch's cookie there is no page`() {
        val test = app()
        for (path in listOf("/", "/index.html", "/favicon.ico")) {
            val response = test.handle(TestApp.request("GET", path, emptyMap(), ByteArray(0), secret = null))
            assertEquals(403, response.status, path)
            assertEquals("Not this app's caracole.\n", response.text)
            assertFalse("<script" in response.text)
        }
    }

    @Test
    fun `the page names the library the App is configured with`() {
        val html = app(libraryName = "Dani's songs").get("/").text
        assertTrue("<title>Phone · caracole · Dani&#x27;s songs</title>" in html)
        assertTrue("<p class=\"libname\"><span class=\"name\">Dani&#x27;s songs</span>" in html)
    }

    @Test
    fun `each page built is followed by afterBuild, a refused one by nothing`() {
        var builds = 0
        val mirror = mirrorOf(tmp.newFolder(), libraryPage(mirroredData(emptyList())))
        val test = TestApp(tmp.newFolder(), modules = { database ->
            listOf(PageRoutes(database, page, PhonePageData(MirrorPageData(mirror), LibraryStore(File(tmp.root, "library"))),
                              { ServerControls(TestApp.CSRF, sync = true) }, afterBuild = { builds++ }))
        }).also { opened.add(it) }
        addSong(test.database, "muse/hysteria", "Muse", "Hysteria")
        assertEquals(200, test.get("/").status)
        assertEquals(200, test.get("/index.html").status)
        assertEquals(2, builds)
        test.database.writeBlocking { db ->
            db.execute("INSERT INTO phone_overrides (tbl, key, written, value) VALUES ('transpose', 'muse/hysteria', " +
                           "'Muse - Hysteria', '99')")
        }
        assertEquals(503, test.get("/").status)
        assertEquals(2, builds)
    }

    @Test
    fun `an error after the build never fails the page built`() {
        val mirror = mirrorOf(tmp.newFolder(), libraryPage(mirroredData(emptyList())))
        val test = TestApp(tmp.newFolder(), modules = { database ->
            listOf(PageRoutes(database, page, MirrorPageData(mirror), { ServerControls(TestApp.CSRF) },
                              afterBuild = { throw IllegalStateException("the memo's save broke") }))
        }).also { opened.add(it) }
        val song = addSong(test.database, "estopa/tu-calorro", "Estopa", "Tu Calorro")
        val response = test.get("/")
        assertEquals(200, response.status)
        val ids = MirrorPageData.dataBlock(response.bytes)!!.getValue("songs").jsonArray
            .map { it.jsonObject.getValue("id").jsonPrimitive.long }
        assertTrue(song in ids, "the page built, whole: $ids")
    }

    private object NoAddress : SyncSettings {
        override val address: String? = null
        override fun remember(address: String) = Unit
    }

    /** The phone's library page saves the keys it estimated in `stateDir/cache/page/keys.json`, under the app's
     * version, and the next start of the app reads them before any page is asked for. */
    @Test
    fun `a build saves the memo and a start reads it`() {
        val library = tmp.newFolder("memo-library")
        val state = tmp.newFolder("memo-state")
        val keys = File(state, "cache/page/keys.json")
        fun <T> start(db: String, version: String, block: (Phone, io.github.danielhp95.caracole.core.db.Database) -> T): T {
            val scope = CoroutineScope(SupervisorJob())
            try {
                return TestDb.fresh(tmp.newFolder(db)).use { database ->
                    block(Phone(PhoneDeps(database, library, state, null, scope, NoAddress, secret = "s".repeat(64),
                                          csrf = "tok", transport = { RefusingTransport }, version = version)), database)
                }
            } finally {
                scope.cancel()
            }
        }
        KeyMemo.clear()
        try {
            start("db1", "1.0.5") { phone, database ->
                assertEquals(0, KeyMemo.size(), "no file yet: nothing read")
                database.writeBlocking { db ->
                    val song = LibraryStore(library).add(db, "Eagles", "Hotel California", now = "2026-11-04T00:00:00Z").id
                    db.execute("INSERT INTO versions (provider, tab_id, song_id, slot, kind, rating, votes, version, url, raw, " +
                               "fetched_at) VALUES ('ug', '1', ?, 'sheet', 'chords', 4.5, 10, 1, 'https://example.invalid/1', " +
                               "'{\"tonality_name\": \"A\"}', '2026-11-04T00:00:00Z')", song)
                    val version = db.lastRowid()
                    File(library, "Eagles/Hotel California").mkdirs()
                    File(library, "Eagles/Hotel California/sheet.json").writeText(
                        "{\"content\": \"[ch]Am[/ch] [ch]E7[/ch] [ch]G[/ch] [ch]D[/ch] [ch]F[/ch] [ch]C[/ch] [ch]Dm[/ch] [ch]E[/ch]\\n\"}")
                    File(library, "Eagles/Hotel California/sheet.txt").writeText("Am E7 G D\n")
                    for (name in listOf("sheet.json", "sheet.txt")) {
                        db.execute("INSERT INTO files (version_id, song_id, name, path, sha256, kept_rank, created_at) " +
                                   "VALUES (?, ?, ?, ?, '0', 1, '2026-11-04T00:00:00Z')", version, song, name,
                                   "Eagles/Hotel California/$name")
                    }
                }
                val routes = phone.modules.filterIsInstance<PageRoutes>().single()
                assertEquals(200, routes.library().status)
                assertTrue(keys.isFile, "the memo saved after the build")
                assertTrue("\"A minor\"" in keys.readText(), keys.readText())
                fun inode() = java.nio.file.Files.readAttributes(keys.toPath(),
                                                                 java.nio.file.attribute.BasicFileAttributes::class.java).fileKey()
                val written = inode()
                assertEquals(200, routes.library().status)
                assertEquals(written, inode(), "nothing new: not written again (a save renames a new file over it)")
            }
            KeyMemo.clear()
            start("db2", "1.0.5") { _, _ -> assertEquals(1, KeyMemo.size(), "the next start reads what the last saved") }
            KeyMemo.clear()
            start("db3", "1.0.6") { _, _ -> assertEquals(0, KeyMemo.size(), "another version of the app reads none") }
        } finally {
            KeyMemo.clear()
        }
    }

    @Test
    fun `the icon is caracole serve's, an SVG that may load and run nothing`() {
        val response = app().get("/favicon.ico")
        assertEquals(200, response.status)
        assertEquals(pythons("/favicon.ico"), headers(response))
        assertEquals(served.getValue("svg").jsonPrimitive.content, response.text)
    }
}
