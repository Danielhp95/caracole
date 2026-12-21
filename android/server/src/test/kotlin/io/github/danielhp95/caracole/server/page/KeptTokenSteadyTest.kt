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
import io.github.danielhp95.caracole.viewer.render.PhoneRender
import io.github.danielhp95.caracole.viewer.sheet.KeyMemo
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.SupervisorJob
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.time.Instant
import kotlin.test.assertEquals

class KeptTokenSteadyTest {
    @get:Rule val tmp = TemporaryFolder()

    private object NoAddress : SyncSettings {
        override val address: String? = null
        override fun remember(address: String) = Unit
    }

    /** A new process's phone over these files; [owesNoPages]: its start queues no render job (the pages made). */
    private fun phone(db: File, library: File, state: File, mirror: File, owesNoPages: Boolean = false): Pair<Phone, PageRoutes> {
        KeyMemo.clear()
        val database = Database(db)
        val mirrored = Mirror(mirror)
        val render = if (!owesNoPages) null else object : PhoneRender(database, library, mirrored, "1.0") {
            override fun stale() = false
        }
        val phone = Phone(PhoneDeps(database, library, state, mirrored, CoroutineScope(SupervisorJob()), NoAddress,
                                    secret = "s".repeat(64), csrf = "tok", transport = { RefusingTransport },
                                    version = "1.0", build = "7"), render)
        return phone to phone.modules.filterIsInstance<PageRoutes>().single()
    }

    private fun page(routes: PageRoutes): JsonObject = MirrorPageData.dataBlock(routes.library().bytes)!!
    private fun token(page: JsonObject) = page.getValue("server").jsonObject.getValue("page").jsonPrimitive.content
    private fun check(phone: Phone): String {
        val answer = phone.app.handle(TestApp.request("GET", "/jobs.json?page=1", mapOf(
            "sec-fetch-site" to "same-origin", "accept" to "application/json", TestApp.TOKEN_HEADER to "tok"),
            ByteArray(0), "s".repeat(64)))
        assertEquals(200, answer.status, answer.text)
        return Json.parseToJsonElement(answer.text).jsonObject.getValue("page").jsonPrimitive.content
    }

    private fun diff(a: JsonObject, b: JsonObject): String =
        (a.keys + b.keys).filter { it != "server" && a[it] != b[it] }.joinToString { "$it: ${a[it].toString().take(300)} -> ${b[it].toString().take(300)}" }

    /** A phone with no computer (no mirror's page): the next start, a few seconds later, nothing changed. */
    @Test
    fun aPhoneWithNoComputerKeepsItsTokenAtTheNextStart() {
        val db = File(tmp.newFolder(), "caracole.sqlite"); val library = tmp.newFolder(); val state = tmp.newFolder(); val mirror = tmp.newFolder()
        Database(db).writeBlocking { d -> LibraryStore(library).add(d, "Eagles", "Hotel California", now = "2026-11-04T00:00:00Z") }
        File(library, "Eagles/Hotel California").mkdirs()
        val (_, first) = phone(db, library, state, mirror)
        val built = page(first)
        first.kept.flush()
        Thread.sleep(2100)
        val (next, routes) = phone(db, library, state, mirror)
        val served = page(routes)
        assertEquals(0L, routes.kept.builds, "from the file")
        val now = check(next)
        val after = page(routes)
        assertEquals(token(served), now, "token moved; differing members: ${diff(served, after)}")
    }

    /** A lookup's request 59 min 58 s before the last build: the next start is after its hour. */
    @Test
    fun aLookupOfTheLastHourKeepsTheTokenAtTheNextStart() {
        val db = File(tmp.newFolder(), "caracole.sqlite"); val library = tmp.newFolder(); val state = tmp.newFolder()
        val mirror = tmp.newFolder().also { mirrorOf(it, libraryPage(mirroredData(listOf(mirroredCard(10, "oasis/wonderwall", "Oasis", "Wonderwall"))))) }
        val at = Instant.now().minusSeconds(3597).truncatedTo(java.time.temporal.ChronoUnit.SECONDS).toString()
        Database(db).writeBlocking { d ->
            LibraryStore(library).add(d, "Eagles", "Hotel California", now = "2026-11-04T00:00:00Z")
            d.execute("INSERT INTO events (run, at, provider, url, status, decision, message) VALUES (?, ?, ?, ?, ?, ?, ?)",
                      "lookup:$at", at, "ug", "https://example.invalid/", 200, "ok", "")
        }
        File(library, "Eagles/Hotel California").mkdirs()
        val (_, first) = phone(db, library, state, mirror)
        page(first)
        first.kept.flush()
        Thread.sleep(4000)
        val (next, routes) = phone(db, library, state, mirror)
        val served = page(routes)
        assertEquals(0L, routes.kept.builds, "from the file")
        val now = check(next)
        val after = page(routes)
        assertEquals(token(served), now, "token moved; differing members: ${diff(served, after)}")
    }

    /** A start that goes on after the first page (startLater), the page built by this process; the app writes a kv
     * record once the page is ready (a newer catalogues' note recorded as said), then the start ends. */
    @Test
    fun aWriteRightAfterTheFirstPageOfALaterStartKeepsTheToken() {
        val db = File(tmp.newFolder(), "caracole.sqlite"); val library = tmp.newFolder(); val state = tmp.newFolder()
        val mirror = tmp.newFolder().also { mirrorOf(it, libraryPage(mirroredData(listOf(mirroredCard(10, "oasis/wonderwall", "Oasis", "Wonderwall"))))) }
        Database(db).writeBlocking { d -> LibraryStore(library).add(d, "Eagles", "Hotel California", now = "2026-11-04T00:00:00Z") }
        File(library, "Eagles/Hotel California").mkdirs()
        val (phone, routes) = phone(db, library, state, mirror, owesNoPages = true)
        phone.startLater()
        val served = page(routes)
        assertEquals("true", served.getValue("server").jsonObject["check"]?.jsonPrimitive?.content)
        phone.parts.database.writeBlocking { d -> d.kvSet("catalogues:said", "x") }
        phone.start()
        val now = check(phone)
        val after = page(routes)
        // the check built once to see (the write moved the fingerprint), found the same library, and kept the token
        assertEquals(listOf(token(served), 2L, ""), listOf(now, routes.kept.builds, diff(served, after)))
    }
}
