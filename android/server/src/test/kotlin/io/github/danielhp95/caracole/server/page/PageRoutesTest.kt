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
import io.github.danielhp95.caracole.core.json.Canonical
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
import io.github.danielhp95.caracole.server.testing.header

/** GET /, /index.html and /favicon.ico through the phone's App (TestApp), as caracole serve answers them: their
 * status and every header (vectors/web/library_page.json's `routes`: the library page's ETag, `ETAG` there, the
 * SHA-256 of the body answered), a 304 for the page asked again unchanged, a HEAD as its GET, and nothing without the
 * launch's cookie. */
class PageRoutesTest {
    private companion object {
        /** The library page's ETag as the vector writes it (test_conformance_library_page.py's ETAG). */
        const val ETAG = "<the body's SHA-256, its first 32 hex digits, quoted>"
    }

    @get:Rule val tmp = TemporaryFolder()

    private val vector = Corpus.json("web/library_page.json")
    private val served = vector.getValue("routes").jsonObject
    private val page = LibraryPage(LibraryAssets.load())
    private val opened = ArrayList<TestApp>()

    @After fun close() {
        try {
            opened.forEach { it.close() }
        } finally {
            KeyMemo.clear()  // the shared memo the phone's pages filled, for the next test
        }
    }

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

    /** The vector's headers of [response]: its ETag written as the vector writes it (`ETAG`), once it is the SHA-256
     * of the very body answered. */
    private fun written(response: Response, tag: String = etag(response.bytes)) = response.headers.map { (name, value) ->
        if (name == "ETag") listOf(name, ETAG.also { assertEquals(tag, value) }) else listOf(name, value)
    }

    private fun etag(bytes: ByteArray) = "\"" + Canonical.sha256Hex(bytes).substring(0, 32) + "\""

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
            assertEquals(pythons(path), written(response), path)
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
    fun theLibraryPageAloneMayBeKept() {
        val test = app()
        for (path in listOf("/", "/index.html")) {
            val response = test.get(path)
            assertEquals(200, response.status, path)
            assertEquals(listOf("private, no-cache"), response.headers.filter { it.first == "Cache-Control" }.map { it.second })
            assertEquals(etag(response.bytes), response.header("ETag"), path)
            assertTrue(Regex("\"[0-9a-f]{32}\"").matches(response.header("ETag")!!))
        }
        // Every other answer keeps no-store, with no ETag, and a validator makes none of them a 304.
        for (path in listOf("/favicon.ico", "/nowhere", "/Estopa/Tu Calorro/sheet.html")) {
            val response = test.get(path)
            assertEquals("no-store", response.header("Cache-Control"), path)
            assertEquals(null, response.header("ETag"), path)
            assertTrue(test.get(path, "if-none-match" to "*").status != 304, path)
        }
    }

    @Test
    fun aMatchingIfNoneMatchIs304() {
        val test = app()
        val page = test.get("/")
        val tag = page.header("ETag")!!
        for (asked in listOf(tag, "W/$tag", "\"0\", $tag", "*")) {
            for (method in listOf("GET", "HEAD")) {
                val again = test.handle(test.request(method, "/", mapOf("sec-fetch-site" to "same-origin", "if-none-match" to asked)))
                assertEquals(304, again.status, "$asked $method")
                assertEquals(0, again.bytes.size)
                assertEquals(pythons("/ 304"), written(again, tag), "$asked $method: caracole serve's 304")
            }
        }
        assertEquals(304, served.getValue("/ 304").jsonObject.getValue("status").jsonPrimitive.int)
        for (asked in listOf("\"0\"", tag.removeSurrounding("\""), "\"$tag\"", "")) {
            assertContentEquals(page.bytes, test.get("/", "if-none-match" to asked).bytes, asked)
        }
    }

    @Test
    fun `the ETag is of the bytes sent, the phone's words in them`() {
        val mirror = mirrorOf(tmp.newFolder(), libraryPage(mirroredData(emptyList())))
        val test = TestApp(tmp.newFolder(), modules = { database ->
            listOf(PageRoutes(database, page, MirrorPageData(mirror), { ServerControls(TestApp.CSRF) }))
        }, words = { _ -> io.github.danielhp95.caracole.server.http.Words { body, _ -> body.replace("caracole", "CARACOLE") } })
            .also { opened.add(it) }
        val response = test.get("/")
        assertTrue("CARACOLE" in response.text)
        assertEquals(etag(response.bytes), response.header("ETag"))
        assertEquals(304, test.get("/", "if-none-match" to response.header("ETag")).status)
    }

    @Test
    fun `the page and jobs json say one token until something changes`() {
        KeyMemo.clear()
        Started().use { phone ->
            fun token(page: kotlinx.serialization.json.JsonObject) = page.getValue("server").jsonObject.getValue("page").jsonPrimitive.content
            fun now(): String {
                val answer = phone.phone.app.handle(TestApp.request("GET", "/jobs.json?page=1", mapOf(
                    "sec-fetch-site" to "same-origin", "accept" to "application/json", TestApp.TOKEN_HEADER to "tok"),
                    ByteArray(0), "s".repeat(64)))
                assertEquals(200, answer.status, answer.text)
                val json = kotlinx.serialization.json.Json.parseToJsonElement(answer.text).jsonObject
                assertEquals(listOf("active", "jobs", "page"), json.keys.toList())
                return json.getValue("page").jsonPrimitive.content
            }
            val first = token(phone.get())
            assertTrue(Regex("[0-9a-f]{16}").matches(first))
            assertEquals(first, now())
            assertEquals(first, token(phone.get()))
            // A request queued (and started: each moves the queue's changes): both move, and agree again.
            val running = java.util.concurrent.CountDownLatch(1)
            val release = java.util.concurrent.CountDownLatch(1)
            val job = phone.phone.queue.submit(io.github.danielhp95.caracole.server.jobs.JobSpec(
                title = "Hold", key = "hold", kind = "hold", stages = emptyList(), songId = phone.song,
                run = { running.countDown(); release.await() })).first
            assertTrue(running.await(10, java.util.concurrent.TimeUnit.SECONDS))
            val queued = now()
            assertTrue(queued != first)
            assertEquals(queued, token(phone.get()))
            release.countDown()
            kotlinx.coroutines.runBlocking { phone.phone.queue.await(job.id) }
            val ended = now()
            assertTrue(ended != queued)
            assertEquals(ended, token(phone.get()))
            // A database write: both move.
            phone.database.writeBlocking { db -> LibraryStore(phone.library).add(db, "Muse", "Hysteria", now = "2026-11-04T00:00:00Z") }
            val written = now()
            assertTrue(written !in listOf(first, queued, ended))
            assertEquals(written, token(phone.get()))
        }
        KeyMemo.clear()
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
        val logged = ArrayList<java.util.logging.LogRecord>()
        val catcher = object : java.util.logging.Handler() {
            override fun publish(record: java.util.logging.LogRecord) { logged.add(record) }
            override fun flush() = Unit
            override fun close() = Unit
        }
        val log = java.util.logging.Logger.getLogger("caracole.page")
        log.addHandler(catcher)
        val response = try {
            test.get("/")
        } finally {
            log.removeHandler(catcher)
        }
        assertEquals(200, response.status)
        val ids = MirrorPageData.dataBlock(response.bytes)!!.getValue("songs").jsonArray
            .map { it.jsonObject.getValue("id").jsonPrimitive.long }
        assertTrue(song in ids, "the page built, whole: $ids")
        // ...and what it met is said once, in the server's log, never thrown away without a trace.
        assertEquals(1, logged.size, logged.map { it.message }.toString())
        assertEquals(java.util.logging.Level.WARNING, logged.single().level)
        assertTrue("the memo's save broke" in logged.single().message, logged.single().message)
        assertTrue(logged.single().thrown is IllegalStateException)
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

    /** A Phone as the app assembles it, over a mirror of the computer's page of [cards], with one song of its own
     * whose folder is there; its page's routes. */
    private inner class Started(cards: List<kotlinx.serialization.json.JsonObject> = emptyList()) : AutoCloseable {
        val library: File = tmp.newFolder()
        val state: File = tmp.newFolder()
        val mirror = mirrorOf(tmp.newFolder(), libraryPage(mirroredData(cards)))
        val scope = CoroutineScope(SupervisorJob())
        val database = TestDb.fresh(tmp.newFolder())
        val song: Long = database.writeBlocking { db ->
            LibraryStore(library).add(db, "Eagles", "Hotel California", now = "2026-11-04T00:00:00Z").id
        }
        val folder = File(library, "Eagles/Hotel California").apply { mkdirs() }
        val phone = Phone(PhoneDeps(database, library, state, mirror, scope, NoAddress, secret = "s".repeat(64),
                                    csrf = "tok", transport = { RefusingTransport }))
        val routes = phone.modules.filterIsInstance<PageRoutes>().single()

        init {
            // Every folder written long ago: a write now moves its time, whatever the clock's grain.
            for (dir in listOf(folder, folder.parentFile)) java.nio.file.Files.setLastModifiedTime(
                dir.toPath(), java.nio.file.attribute.FileTime.fromMillis(1_000_000_000_000L))
        }

        fun get(): kotlinx.serialization.json.JsonObject {
            val response = routes.library()
            assertEquals(200, response.status)
            return MirrorPageData.dataBlock(response.bytes)!!
        }

        fun titles(page: kotlinx.serialization.json.JsonObject): List<String> =
            page.getValue("songs").jsonArray.map { it.jsonObject.getValue("title").jsonPrimitive.content }

        override fun close() {
            scope.cancel()
            database.close()
        }
    }

    @Test
    fun nothingChangedBuildsNothing() {
        KeyMemo.clear()
        Started().use { phone ->
            val first = phone.get()
            val second = phone.get()
            assertEquals(1L, phone.routes.kept.builds, "the second page is the first's data")
            assertEquals(first, second)
            val writes = phone.database.writeCount
            phone.get()
            assertEquals(writes, phone.database.writeCount, "a page served writes nothing")
            assertEquals(1L, phone.routes.kept.builds)
        }
        KeyMemo.clear()
    }

    @Test
    fun `a page answered from the kept data builds nothing, and saves nothing after it`() {
        var saves = 0
        var writes = 0
        var made: PageRoutes? = null
        val mirror = mirrorOf(tmp.newFolder(), libraryPage(mirroredData(emptyList())))
        val test = TestApp(tmp.newFolder(), modules = { database ->
            listOf(PageRoutes(database, page, MirrorPageData(mirror), { ServerControls(TestApp.CSRF) },
                              keeping = PageRoutes.Keeping({ listOf(writes) }, { emptySet() }), afterBuild = { saves++ }).also { made = it })
        }).also { opened.add(it) }
        val routes = made!!
        assertEquals(200, test.get("/").status)
        assertEquals(200, test.get("/index.html").status)
        assertEquals(1, saves)
        assertEquals(1L, routes.kept.builds)
        writes++
        assertEquals(200, test.get("/").status)
        assertEquals(2, saves)
        routes.forget()
        assertEquals(200, test.get("/").status)
        assertEquals(3, saves, "forgotten: built again")
    }

    @Test
    fun eachKindOfWriteBuildsItAgain() {
        KeyMemo.clear()
        Started().use { phone ->
            var builds = 1L
            fun builtAgain(what: String, check: (kotlinx.serialization.json.JsonObject) -> Unit = {}) {
                val page = phone.get()
                builds++
                assertEquals(builds, phone.routes.kept.builds, "$what: built again")
                check(page)
                phone.get()
                assertEquals(builds, phone.routes.kept.builds, "$what: then kept again")
            }
            phone.get()
            assertEquals(1L, phone.routes.kept.builds)

            // A database write: any job's, the sync's take, a restore, the catalogues' merge, a WorkManager pass.
            phone.database.writeBlocking { db -> LibraryStore(phone.library).add(db, "Muse", "Hysteria", now = "2026-11-04T00:00:00Z") }
            builtAgain("a database write") { assertTrue("Hysteria" in phone.titles(it)) }

            // A file in a song's folder (what a job, a sync or a page made writes there).
            File(phone.folder, "lyrics.txt").writeText("la la\n")
            builtAgain("a file in a song's folder")

            // The mirror's list changed: a sync's pages, read again as its take ends (Phone.afterSync).
            val page = libraryPage(mirroredData(listOf(mirroredCard(11, "oasis/wonderwall", "Oasis", "Wonderwall"))))
            File(phone.mirror.blobs, sha256(page)).writeBytes(page)
            phone.mirror.manifestFile.writeText(
                """{"format": 1, "start": "index.html", "files": [{"path": "index.html", "url": "/offline/index.html", """ +
                    """"size": ${page.size}, "sha256": "${sha256(page)}", "type": "text/html; charset=utf-8", "headers": {}}]}""")
            phone.mirror.reload()
            builtAgain("the mirror's list") { assertTrue("Wonderwall" in phone.titles(it), phone.titles(it).toString()) }

            // A layer taken (an import's pages).
            val start = "<!doctype html><title>its library</title>".toByteArray()
            val layerList = """{"format": 1, "start": "index.html", "files": [{"path": "index.html", "url": "/offline/file-0", """ +
                """"size": ${start.size}, "sha256": "${sha256(start)}", "type": "text/html; charset=utf-8", "headers": {}}]}"""
            phone.mirror.takeLayer("0123456789abcdef", layerList.toByteArray(), emptySet()) { start.inputStream() }
            builtAgain("a layer taken")

            // A request ended (a job that wrote nothing the database or a folder shows: a download's files, say).
            val writes = phone.database.writeCount
            val job = phone.phone.queue.submit(io.github.danielhp95.caracole.server.jobs.JobSpec(
                title = "Nothing", key = "nothing", kind = "nothing", stages = emptyList(), run = { })).first
            kotlinx.coroutines.runBlocking { phone.phone.queue.await(job.id) }
            assertEquals(writes, phone.database.writeCount, "the job wrote nothing")
            builtAgain("a request ended")
        }
        KeyMemo.clear()
    }

    @Test
    fun `the clock, five minutes at most`() {
        var now = 0L
        var made: PageRoutes? = null
        val mirror = mirrorOf(tmp.newFolder(), libraryPage(mirroredData(emptyList())))
        val test = TestApp(tmp.newFolder(), modules = { database ->
            listOf(PageRoutes(database, page, MirrorPageData(mirror), { ServerControls(TestApp.CSRF) },
                              keeping = PageRoutes.Keeping({ listOf(1) }, { emptySet() }), kept = KeptPage(clock = { now })).also { made = it })
        }).also { opened.add(it) }
        val routes = made!!
        test.get("/")
        now += KeptPage.KEPT_MILLIS
        test.get("/")
        assertEquals(1L, routes.kept.builds)
        now += 1
        test.get("/")
        assertEquals(2L, routes.kept.builds)
    }

    @Test
    fun aKeptPageSaysTheRequestsOfNow() {
        KeyMemo.clear()
        Started().use { phone ->
            fun server(page: kotlinx.serialization.json.JsonObject) = page.getValue("server").jsonObject
            fun busy(page: kotlinx.serialization.json.JsonObject) = server(page).getValue("busy").jsonArray.map { it.jsonPrimitive.long }
            fun jobs(page: kotlinx.serialization.json.JsonObject) = server(page).getValue("jobs").jsonArray.size
            val before = phone.get()
            assertEquals(emptyList(), busy(before))
            assertEquals(0, jobs(before))
            val release = java.util.concurrent.CountDownLatch(1)
            val job = phone.phone.queue.submit(io.github.danielhp95.caracole.server.jobs.JobSpec(
                title = "Hold", key = "hold", kind = "hold", stages = emptyList(), songId = phone.song,
                run = { release.await() })).first
            val during = phone.get()
            assertEquals(1L, phone.routes.kept.builds, "a request queued or running builds nothing")
            assertEquals(listOf(phone.song), busy(during), "its song busy: the requests of now")
            assertEquals(1, jobs(during))
            assertEquals(1, server(during).getValue("active").jsonPrimitive.int)
            release.countDown()
            kotlinx.coroutines.runBlocking { phone.phone.queue.await(job.id) }
            val after = phone.get()
            assertEquals(2L, phone.routes.kept.builds, "it ended: built again")
            assertEquals(emptyList(), busy(after))
            assertEquals(0, jobs(after))
        }
        KeyMemo.clear()
    }

    @Test
    fun `two pages asked at once build once, both whole`() {
        val building = java.util.concurrent.CountDownLatch(1)
        val release = java.util.concurrent.CountDownLatch(1)
        var builds = 0
        var made: PageRoutes? = null
        val inner = MirrorPageData(mirrorOf(tmp.newFolder(), libraryPage(mirroredData(listOf(
            mirroredCard(10, "estopa/tu-calorro", "Estopa", "Tu Calorro"))))))
        val slow = object : PageData {
            override fun data(db: io.github.danielhp95.caracole.core.db.Db, now: String): kotlinx.serialization.json.JsonObject {
                builds++
                building.countDown()
                release.await()
                return inner.data(db, now)
            }
        }
        TestApp(tmp.newFolder(), modules = { database ->
            listOf(PageRoutes(database, page, slow, { ServerControls(TestApp.CSRF) },
                              keeping = PageRoutes.Keeping({ listOf(1) }, { emptySet() }))
                       .also { made = it })
        }).also { opened.add(it) }
        val routes = made!!
        val bodies = arrayOfNulls<String>(2)
        val first = Thread { bodies[0] = routes.library().text }.apply { start() }
        building.await()
        val second = Thread { bodies[1] = routes.library().text }.apply { start() }
        val deadline = System.nanoTime() + 10_000_000_000L
        while (!routes.kept.waiting() && System.nanoTime() < deadline) Thread.sleep(5)
        assertTrue(routes.kept.waiting(), "the second waits for the first's build")
        release.countDown()
        first.join(10_000)
        second.join(10_000)
        assertEquals(1, builds)
        assertEquals(bodies[0], bodies[1])
        assertTrue(bodies[0]!!.endsWith("</html>\n") && "Tu Calorro" in bodies[0]!!)
    }

    /** The spec's call 9: `Phone.forgetPages()` leaves the page no cache a new process's first page would not have:
     * the kept data, the mirror's page parsed, and the Sites tab's counts (the key memo read again from its file). */
    @Test
    fun forgetPagesDropsEveryCacheAStartWouldNotHave() {
        Started(listOf(mirroredCard(11, "oasis/wonderwall", "Oasis", "Wonderwall"))).use { phone ->
            fun ugSongs(page: kotlinx.serialization.json.JsonObject): Long? =
                page.getValue("sites").jsonObject.getValue("list").jsonArray.map { it.jsonObject }
                    .first { it.getValue("key").jsonPrimitive.content == "ug" }["indexed"]
                    ?.let { it as? kotlinx.serialization.json.JsonObject }?.getValue("songs")?.jsonPrimitive?.long
            fun tab(id: Int, song: String) = phone.database.writeBlocking { db ->
                db.execute("INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen, path) " +
                           "VALUES (?, 'radiohead', ?, 'Chords', 's', '2026-12-01', ?)", id, song, "tab/radiohead/$song-chords-$id")
            }
            tab(1, "creep")
            val first = phone.get()
            assertTrue("Wonderwall" in phone.titles(first))
            assertEquals(1L, ugSongs(first))
            // A row no site's record moves: the page is built again (a write), its count kept by the records' stamp.
            tab(2, "karma-police")
            assertEquals(1L, ugSongs(phone.get()))
            // The mirror's start page written over in place: the list and every identity the fingerprint reads as they
            // were, so only a page parsed afresh sees it.
            val start = phone.mirror.lookup(phone.mirror.manifest()!!.start)!!.file
            start.setWritable(true)
            start.writeBytes(libraryPage(mirroredData(listOf(mirroredCard(10, "estopa/tu-calorro", "Estopa", "Tu Calorro")))))
            phone.phone.forgetPages()
            val again = phone.get()
            val titles = phone.titles(again)
            assertTrue("Tu Calorro" in titles && "Wonderwall" !in titles, "the mirror's page parsed afresh: $titles")
            assertEquals(2L, ugSongs(again), "the Sites tab counted afresh")
        }
    }

    /** The page's data is kept with each song's `fetchable` of the [PageRoutes.Keeping]'s `held`, read in the build,
     * never the `held` of the request that built it: given together, so a page kept can't be given the one alone. */
    @Test
    fun aKeptPagesFetchableIsItsHeldReadInTheBuild() {
        var held = emptySet<Long>()
        var controlsHeld = emptySet<Long>()
        val mirror = mirrorOf(tmp.newFolder(), libraryPage(mirroredData(emptyList())))
        val test = TestApp(tmp.newFolder(), modules = { database ->
            listOf(PageRoutes(database, page, MirrorPageData(mirror), { ServerControls(TestApp.CSRF, held = controlsHeld) },
                              keeping = PageRoutes.Keeping({ listOf(held) }, { held })))
        }).also { opened.add(it) }
        val song = addSong(test.database, "estopa/tu-calorro", "Estopa", "Tu Calorro")
        fun fetchable(): Boolean = MirrorPageData.dataBlock(test.get("/").bytes)!!.getValue("songs").jsonArray.map { it.jsonObject }
            .single { it.getValue("id").jsonPrimitive.long == song }.getValue("fetchable").jsonPrimitive.content.toBoolean()
        controlsHeld = setOf(song)
        assertTrue(fetchable(), "the controls' held is no part of a kept page")
        held = setOf(song)
        assertFalse(fetchable(), "the Keeping's, read as the page is built again")
        controlsHeld = emptySet()
        assertFalse(fetchable())
    }

    /** `Database.writeCount` is a part of the Phone's fingerprint of its own: the count of this process's writes, the
     * only part that sees a write whose files' identities don't move (a write inside one timestamp tick). */
    @Test
    fun theFingerprintHoldsTheWriteCountItself() {
        Started().use { phone ->
            val before = phone.phone.pageFingerprint()
            assertEquals(phone.database.writeCount, before[1])
            phone.database.writeBlocking { db -> LibraryStore(phone.library).add(db, "Muse", "Hysteria", now = "2026-11-04T00:00:00Z") }
            val after = phone.phone.pageFingerprint()
            assertEquals(phone.database.writeCount, after[1])
            assertTrue(before[1] != after[1], "$before, then $after")
        }
    }

    /** The mirror's list as read is a part of its own (`Same`): a list read again moves the fingerprint, though its
     * file is as it was (a sync's take reloads it, its file put in place within one timestamp tick). */
    @Test
    fun aMirrorsListReadAgainMovesTheFingerprintThoughItsFileDidNot() {
        Started().use { phone ->
            val file = phone.mirror.manifestFile
            phone.mirror.reload()
            file.setLastModified(1_000_000_000_000L)
            val before = phone.phone.pageFingerprint()
            file.writeBytes(file.readBytes())
            file.setLastModified(1_000_000_000_000L)
            assertEquals(before, phone.phone.pageFingerprint(), "the same list, its file as it was: nothing moved")
            phone.mirror.reload()
            assertTrue(before != phone.phone.pageFingerprint(), "the list read again")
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
