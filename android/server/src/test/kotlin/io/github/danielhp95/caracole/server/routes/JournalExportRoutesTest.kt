package io.github.danielhp95.caracole.server.routes

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.server.http.Response
import io.github.danielhp95.caracole.server.jobs.JobQueue
import io.github.danielhp95.caracole.server.jobs.JobSpec
import io.github.danielhp95.caracole.server.testing.TestApp
import io.github.danielhp95.caracole.server.testing.bytes
import io.github.danielhp95.caracole.server.testing.header
import io.github.danielhp95.caracole.server.testing.json
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.After
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.time.Instant
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/** web/journal_export_routes.py on the phone (tests/test_web_debug_export.py's routes): a file made with the form
 * token, sent once as an attachment, holding no secret; a request the Journal doesn't hold 404, a `job` that isn't
 * one 400. */
class JournalExportRoutesTest {
    @get:Rule val tmp = TemporaryFolder()
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)

    @After fun stop() = scope.cancel()

    private val address = "http://192.168.1.20:8737"

    private fun app(queue: JobQueue, says: String = address, secrets: List<String> = listOf(TestApp.CSRF, TestApp.SECRET, address)) =
        TestApp(tmp.newFolder(), modules = { database ->
        listOf(JournalExportRoutes(queue, database, { PhoneConfig.DEFAULTS }, { jobs, _ ->
            // the Journal as it draws it, here each request's line saying the computer's address and the token
            JsonObject(mapOf("groups" to Json.parseToJsonElement(
                """[{"name":"Today","requests":[${jobs.joinToString(",") { """{"id":${it.id},"says":"$says ${TestApp.CSRF}"}""" }}]}]""")))
        }, "1.0.1", "1.0.1-debug", secrets = { secrets },
            now = { Instant.parse("2026-12-05T17:40:00Z") }))
    })

    private fun TestApp.json(target: String, doc: JsonElement): Response = handle(request(
        "POST", target, mapOf("sec-fetch-site" to "same-origin", "accept" to "application/json",
                              TestApp.TOKEN_HEADER to csrf, "content-type" to "application/json"),
        PyJson.dumps(doc).toByteArray()))

    @Test fun aFileIsMadeSentOnceAndHoldsNoSecret() {
        val queue = JobQueue(scope)
        val job = runBlocking {
            queue.await(queue.submit(JobSpec("Add a/b", "a/b", "add", emptyList(), display = "a - b", run = {})).first.id)
        }
        app(queue).use { app ->
            for ((doc, name) in listOf(JsonObject(emptyMap()) to "caracole-journal-2026-12-05.json",
                                       JsonObject(mapOf("job" to JsonPrimitive(job.id))) to "caracole-request-1-2026-12-05.json")) {
                val made = app.json("/journal/export", doc)
                assertEquals(200, made.status, made.bytes.toString(Charsets.UTF_8))
                val answer = made.json.jsonObject
                assertEquals(name, answer.getValue("name").jsonPrimitive.content)
                val target = "/api/journal/export?export=${answer.getValue("export").jsonPrimitive.content}"
                val got = app.get(target)
                assertEquals(200, got.status)
                assertEquals("application/json; charset=utf-8", got.header("Content-Type"))
                assertTrue(got.header("Content-Disposition")!!.contains(name))
                val text = got.bytes.toString(Charsets.UTF_8)
                assertEquals(answer.getValue("size").jsonPrimitive.int, got.bytes.size)
                for (secret in listOf(TestApp.CSRF, TestApp.SECRET, address)) assertFalse(secret in text, secret)
                val file = Json.parseToJsonElement(text).jsonObject
                assertEquals(listOf("phone", "1.0.1-debug"), listOf("side", "app").map { file.getValue(it).jsonPrimitive.content })
                assertEquals(404, app.get(target).status, "sent once")
            }
            assertEquals(404, app.json("/journal/export", JsonObject(mapOf("job" to JsonPrimitive(99)))).status)
            assertEquals(400, app.json("/journal/export", JsonObject(mapOf("job" to JsonPrimitive("1")))).status)
            assertEquals(404, app.get("/api/journal/export?export=0123456789abcdef").status)
        }
    }

    @Test fun aHeadIsRefusedAndLeavesTheFileForItsOneGet() {
        app(JobQueue(scope)).use { app ->
            val made = app.json("/journal/export", JsonObject(emptyMap())).json.jsonObject
            val target = "/api/journal/export?export=${made.getValue("export").jsonPrimitive.content}"
            val head = app.handle(app.request("HEAD", target, mapOf("sec-fetch-site" to "same-origin")))
            assertEquals(405, head.status, "a HEAD would spend its one GET")
            assertEquals("GET", head.header("Allow"))
            assertEquals(200, app.get(target).status)
        }
    }

    @Test fun theWholeJournalsFileHoldsEachRequestAndWhatItAsked() {
        val queue = JobQueue(scope)
        runBlocking { queue.await(queue.submit(JobSpec("Add a/b", "a/b", "add", emptyList(), run = {})).first.id) }
        app(queue).use { app ->
            val made = app.json("/journal/export", JsonObject(emptyMap())).json.jsonObject
            val file = Json.parseToJsonElement(
                app.get("/api/journal/export?export=${made.getValue("export").jsonPrimitive.content}").bytes
                    .toString(Charsets.UTF_8)).jsonObject
            val one = file.getValue("requests").jsonArray.single().jsonObject
            assertEquals("add", one.getValue("request").jsonObject.getValue("kind").jsonPrimitive.content)
            assertEquals("true", one.getValue("asks").jsonObject.getValue("said").jsonPrimitive.content)
        }
    }

    @Test fun theComputersAddressIsLeftOutAsTypedAndAsCaracoleAsksIt() {
        val queue = JobQueue(scope)
        runBlocking { queue.await(queue.submit(JobSpec("Add a/b", "a/b", "add", emptyList(), run = {})).first.id) }
        // as typed in Settings, and as the messages say it: peer_address's reading (http:// added, no trailing /),
        // the mirror's (the scheme lower-cased), the host and port alone
        val cases = listOf(
            "http://lenovo:8737/" to listOf("http://lenovo:8737", "lenovo:8737"),
            "192.168.1.20:8737/" to listOf("http://192.168.1.20:8737", "192.168.1.20:8737"),
            "HTTP://lenovo:8737" to listOf("http://lenovo:8737", "HTTP://lenovo:8737"),
            " lenovo:8737 " to listOf("http://lenovo:8737"),
        )
        for ((typed, said) in cases) for (form in said) {
            app(queue, says = "asked $form, no answer",
                secrets = listOf(TestApp.CSRF, TestApp.SECRET) + JournalExportRoutes.addressForms(typed)).use { app ->
                val made = app.json("/journal/export", JsonObject(emptyMap())).json.jsonObject
                val text = app.get("/api/journal/export?export=${made.getValue("export").jsonPrimitive.content}").bytes
                    .toString(Charsets.UTF_8)
                val host = form.substringAfter("://")
                assertFalse(host in text, "$typed: $form in $text")
                assertTrue("asked " in text, text)
            }
        }
        assertEquals(emptyList(), JournalExportRoutes.addressForms(null))
        assertEquals(emptyList(), JournalExportRoutes.addressForms("  "))
    }
}
