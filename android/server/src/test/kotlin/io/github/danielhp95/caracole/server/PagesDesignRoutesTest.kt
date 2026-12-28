package io.github.danielhp95.caracole.server

import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.http.HttpAnswer
import io.github.danielhp95.caracole.core.http.HttpRequest
import io.github.danielhp95.caracole.core.http.Transport
import io.github.danielhp95.caracole.core.json.Canonical
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.sync.Units
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Fixtures
import io.github.danielhp95.caracole.core.testing.RefusingTransport
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.mirror.Mirror
import io.github.danielhp95.caracole.server.http.Body
import io.github.danielhp95.caracole.server.http.Request
import io.github.danielhp95.caracole.server.http.Response
import io.github.danielhp95.caracole.server.http.Security
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.JobViews
import io.github.danielhp95.caracole.server.lookups.CataloguesCheck
import io.github.danielhp95.caracole.server.routes.SyncSettings
import io.github.danielhp95.caracole.viewer.render.PagesDesign
import io.github.danielhp95.caracole.viewer.render.PhoneRender
import io.github.danielhp95.caracole.viewer.render.RenderNames
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** What the library page's card offers (after.js): the sheets' design on the phone (PagesDesign, the spec of 2026-12-04;
 * `server.redraw`), and a newer file of the site catalogues (CataloguesCheck; `server.catalogues`); and its answers,
 * POST /pages/redraw and /pages/not-now (PagesRoutes), as pages_routes.py's. */
class PagesDesignRoutesTest {
    @get:Rule val tmp = TemporaryFolder()

    private object NoAddress : SyncSettings {
        override val address: String? = null
        override fun remember(address: String) = Unit
    }

    private val own = mapOf("cookie" to "${Security.SECRET_COOKIE}=${"s".repeat(64)}", "host" to "127.0.0.1:8738",
                            "sec-fetch-site" to "same-origin")

    private fun text(r: Response): String = when (val b = r.body) {
        Body.Empty -> ""
        is Body.Bytes -> b.bytes.toString(Charsets.UTF_8)
        is Body.FromFile -> b.open().use { it.readBytes().toString(Charsets.UTF_8) }
    }

    private fun Phone.post(target: String): Response = app.handle(Request(
        "POST", target, own + ("content-type" to "application/x-www-form-urlencoded") +
            ("origin" to "http://127.0.0.1:8738") + ("accept" to "application/json"), "csrf=tok".toByteArray()))

    /** The served library page's `server` member. */
    private fun Phone.server(): JsonObject? {
        val page = text(app.handle(Request("GET", "/", own, ByteArray(0))))
        val start = page.indexOf("<script type=\"application/json\" id=\"songs\">")
        val json = page.substring(page.indexOf('>', start) + 1, page.indexOf("</script>", start))
        return Json.parseToJsonElement(json).jsonObject["server"]?.jsonObject
    }

    private fun load(database: Database, library: File) {
        val record = Corpus.records("viewer/render.jsonl").first { it.extra["case"] == JsonPrimitive("own_versions") }
        database.writeBlocking { db -> Fixtures.loadRecords(db, record.args[0].jsonArray.map { it.jsonObject }, library) }
    }

    /** What the phone asked of any site: none, for a redraw (the question says "no data used"). */
    private val sent = java.util.concurrent.CopyOnWriteArrayList<String>()
    private val counting = object : Transport {
        override fun send(request: HttpRequest): HttpAnswer {
            sent += request.url
            return RefusingTransport.send(request)
        }
    }

    private fun phone(mirror: (Database) -> Mirror? = { null }, block: (Phone, Database) -> Unit) {
        val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
        try {
            TestDb.fresh(tmp.root).use { database ->
                val library = tmp.newFolder("library")
                load(database, library)
                val deps = PhoneDeps(database, library, tmp.newFolder("state"), mirror(database), scope, NoAddress,
                                     secret = "s".repeat(64), csrf = "tok", transport = { counting })
                block(Phone(deps), database)
            }
        } finally {
            scope.cancel()
        }
    }

    private fun Phone.settle() = runBlocking {
        withTimeout(120_000) { for (job in queue.snapshot().filter { it.active }) queue.await(job.id) }
    }

    @Test fun aFreshPhoneTakesThisDesignAtItsStartAndAsksNothing() = phone { phone, database ->
        phone.start()
        assertEquals(PagesDesign.VERSION.toString(), database.read { db -> db.kvGet(PagesDesign.DESIGN_KEY) })
        phone.settle()
        assertTrue(phone.pagesCurrent())
        assertFalse("redraw" in phone.server()!!)
    }

    @Test fun aPhoneWhosePagesCameBeforeTheTagAsksAndRedrawQueuesTheRenderJob() = phone { phone, database ->
        phone.start()
        phone.settle()  // its pages made
        database.writeBlocking { db -> db.kvDelete(PagesDesign.DESIGN_KEY) }  // as an app before the tag left them
        phone.start()
        assertEquals("1", database.read { db -> db.kvGet(PagesDesign.DESIGN_KEY) })
        assertFalse(phone.pagesCurrent())
        assertEquals(JsonObject(mapOf("sheets" to JsonPrimitive(3), "version" to JsonPrimitive(PagesDesign.VERSION),
                                      "here" to JsonPrimitive("phone"))),
                     phone.server()!!["redraw"])
        val answer = phone.post("/pages/redraw")
        assertEquals(200, answer.status, text(answer))
        val id = Json.parseToJsonElement(text(answer)).jsonObject.getValue("job").jsonObject.getValue("id")
            .jsonPrimitive.int
        val over = runBlocking { withTimeout(120_000) { phone.queue.await(id) } }
        assertEquals(Job.DONE, over.state, over.stages.single().detail)
        // every song drawn again, named as a redraw (the notification's "Redrawing sheets · 1 of 3" as it goes)
        assertEquals("redraw" to "Sheets redrawn · 3 songs", over.spec.kind to over.stages.single().detail)
        // and as numbers, which the library page follows in the row that asked: "3 of 3", its bar full
        val seen = JobViews.view(over, 0, null)
        assertEquals("redraw" to "3 of 3", seen.getValue("kind").jsonPrimitive.content to
                         seen.getValue("count").jsonPrimitive.content)
        val step = seen.getValue("steps").jsonArray.single().jsonObject
        assertEquals(3 to 3, step.getValue("done").jsonPrimitive.int to step.getValue("total").jsonPrimitive.int)
        assertEquals(emptyList(), sent.toList(), "a redraw asks no site")
        assertTrue(database.read { db -> phone.render.owed(db).isEmpty() })
        assertTrue(phone.pagesCurrent())
        assertFalse("redraw" in phone.server()!!)
        assertEquals(phone.render.build(), database.read { db -> db.kvGet(RenderNames.BUILD_KEY) })
    }

    /** The copy a sync leaves of a computer that drew its sheets in this design: each song's page, at its unit's digest. */
    private fun drawnAnew(database: Database): Mirror {
        val mirror = Mirror(tmp.newFolder("mirror"))
        mirror.blobs.mkdirs()
        val page = "<head><meta name=\"caracole-pages\" content=\"${PagesDesign.VERSION}\"></head>".toByteArray()
        val sha = Canonical.sha256Hex(page)
        File(mirror.blobs, sha).writeBytes(page)
        fun entry(path: String, of: Map<String, String> = emptyMap()) = JsonObject(mapOf(
            "path" to JsonPrimitive(path), "url" to JsonPrimitive("/$path"), "size" to JsonPrimitive(page.size),
            "sha256" to JsonPrimitive(sha), "type" to JsonPrimitive("text/html; charset=utf-8"),
            "headers" to JsonObject(emptyMap())) + of.mapValues { JsonPrimitive(it.value) })
        val songs = database.read { db ->
            Songs.list(db).map { song ->
                val unit = RenderNames.unitOf(song.key)
                entry("song-${song.id}/sheet.html", mapOf("unit" to unit, "digest" to Units.digestOf(db, unit)!!))
            }
        }
        mirror.manifestFile.writeText(JsonObject(mapOf("format" to JsonPrimitive(1), "start" to JsonPrimitive("index.html"),
                                                       "files" to JsonArray(songs + entry("index.html")))).toString())
        return mirror
    }

    @Test fun anAppUpdatedOverPagesTheComputerDrewAnewAlreadyAsksNothing() = phone(mirror = { database ->
        // the app before this one drew the songs itself, then synced with a computer whose sheets were redrawn first
        PhoneRender(database, File(tmp.root, "library"), null, "0.1.0").renderStale(between = {})
        database.writeBlocking { db -> db.kvSet(PagesDesign.DESIGN_KEY, "1") }
        drawnAnew(database)
    }) { phone, database ->
        phone.start()
        assertNull(database.read { db -> PagesDesign.question(db) })
        assertTrue(phone.pagesCurrent())
        phone.settle()
    }

    @Test fun notNowIsNotedAndTheQuestionGoesWhileThePagesStayAsTheyAre() = phone { phone, database ->
        phone.start()
        phone.settle()
        database.writeBlocking { db -> db.kvSet(PagesDesign.DESIGN_KEY, "1") }
        val answer = phone.post("/pages/not-now")
        assertEquals(200, answer.status, text(answer))
        assertEquals(PagesDesign.VERSION.toString(), database.read { db -> db.kvGet(PagesDesign.DECLINED_KEY) })
        assertFalse("redraw" in phone.server()!!)
        assertFalse(phone.pagesCurrent())  // Settings still offers Redraw sheets
        assertNull(phone.queue.snapshot().firstOrNull { it.active })
    }

    /** A newer file of the site catalogues the weekly look noted is offered, by its day and size, until Not now puts it
     * away, which declines no design the page didn't ask about; a file newer still is offered again, and Settings says
     * either. */
    @Test fun aNewerFileOfTheCataloguesIsOfferedUntilNotNow() = phone { phone, database ->
        phone.start()
        phone.settle()
        assertFalse("catalogues" in phone.server()!!)
        fun note(name: String) = database.writeBlocking { db ->
            db.kvSet(CataloguesCheck.NEWER, """{"name": "$name", "bytes": 52000000}""")
            CataloguesCheck.newer(db)!!.words()
        }
        val said = note("indexes-s${Database.SCHEMA_VERSION}-20261201T0312Z.sqlite.gz")
        assertTrue(said.endsWith(" · 52 MB"), said)
        assertEquals(JsonObject(mapOf("said" to JsonPrimitive(said))), phone.server()!!["catalogues"])
        assertEquals(200, phone.post("/pages/not-now").status)
        assertFalse("catalogues" in phone.server()!!)
        assertEquals(said, database.read { db -> CataloguesCheck.newer(db)?.words() }, "Settings says it still")
        assertNull(database.read { db -> db.kvGet(PagesDesign.DECLINED_KEY) })
        val later = note("indexes-s${Database.SCHEMA_VERSION}-20261208T0312Z.sqlite.gz")
        assertEquals(JsonObject(mapOf("said" to JsonPrimitive(later))), phone.server()!!["catalogues"])
    }
}
