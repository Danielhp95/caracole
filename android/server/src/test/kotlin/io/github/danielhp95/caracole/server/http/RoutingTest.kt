package io.github.danielhp95.caracole.server.http

import io.github.danielhp95.caracole.core.py.PyText
import kotlinx.coroutines.cancel
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.CoroutineScope
import io.github.danielhp95.caracole.server.testing.TestParts
import io.github.danielhp95.caracole.server.routes.RequestsRoutes
import io.github.danielhp95.caracole.server.routes.LookupRoutes
import io.github.danielhp95.caracole.core.web.Inline
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.server.testing.replays.WebReplay
import io.github.danielhp95.caracole.server.routes.GuitarRoutes
import io.github.danielhp95.caracole.server.routes.ExportRoutes
import io.github.danielhp95.caracole.server.routes.ReviewRoutes
import io.github.danielhp95.caracole.server.routes.HarmonicaRoutes
import io.github.danielhp95.caracole.server.routes.VersionsRoutes
import io.github.danielhp95.caracole.server.routes.SongbookRoutes
import io.github.danielhp95.caracole.server.testing.TestApp
import io.github.danielhp95.caracole.server.testing.bytes
import io.github.danielhp95.caracole.server.testing.header
import io.github.danielhp95.caracole.server.testing.json
import io.github.danielhp95.caracole.server.testing.text
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** web/app.py's router on the phone: every request of vectors/web/routing.jsonl answered as WebApp.handle answers it,
 * behind the launch's secret (WebReplay.routing, which the device runs too); the modules' table. */
class RoutingTest {
    @get:Rule val tmp = TemporaryFolder()

    @Test fun everyRoutingVectorIsAnsweredAsWebAppAnswersIt() =
        Misses("web/routing.jsonl").also { WebReplay.routing(it) }.assertNone()

    private val finished = listOf("Content-Security-Policy" to "frame-ancestors 'none'",
                                  "X-Content-Type-Options" to "nosniff", "X-Frame-Options" to "DENY",
                                  "Referrer-Policy" to "same-origin", "Cross-Origin-Resource-Policy" to "same-origin",
                                  "Cross-Origin-Opener-Policy" to "same-origin", "Cache-Control" to "no-store")

    @Test fun withoutTheLaunchsSecretNothingIsAnsweredNotEvenAHostCheck() {
        TestApp(tmp.root).use { test ->
            for (secret in listOf(null, "", "wrong", test.secret + "0", test.secret.uppercase())) {
                for (host in listOf(TestApp.HOST, "evil.example")) {
                    val response = test.handle(TestApp.request("GET", "/api/youtube/video?id=dQw4w9WgXcQ",
                                                               mapOf("host" to host), ByteArray(0), secret))
                    assertEquals(403, response.status, "$secret at $host")
                    assertEquals("Not this app's caracole.\n", response.text)
                    assertEquals(listOf("Content-Type" to "text/plain; charset=utf-8") + finished, response.headers)
                    assertNull(response.data)
                }
            }
            val posted = test.handle(TestApp.request("POST", "/request", mapOf(
                "content-type" to "application/x-www-form-urlencoded", "accept" to "application/json",
            ), TestApp.form(listOf("csrf" to test.csrf)), "wrong"))
            assertEquals(403, posted.status)
            assertEquals("Not this app's caracole.\n", posted.text, "never JSON: no page of ours asked")
            assertEquals(404, test.get("/lookup").status, "with it, the router")
        }
    }

    /** A sheet runs in a sandbox and asks for its recording with no cookie: a route that knows a key of its own in the
     * address is read by who has it, and by nobody else; nothing else is. */
    @Test fun aRightKeyReadsItsOneRouteWithoutTheLaunchsSecret() {
        val right = { target: String -> "key=right" in target }
        TestApp(tmp.root, { listOf(module(route("GET", "/sound", "sound", keyed = right), route("GET", "/x", "x"),
                                          route("POST", "/sound", "posted"))) }).use { test ->
            fun asked(method: String, target: String, host: String = TestApp.HOST) = test.handle(
                TestApp.request(method, target, mapOf("host" to host, "sec-fetch-site" to "cross-site"), ByteArray(0), null))
            assertEquals("sound", asked("GET", "/sound?key=right").text)
            assertEquals(200, asked("HEAD", "/sound?key=right").status)
            for ((method, target) in listOf("GET" to "/sound?key=wrong", "GET" to "/sound", "GET" to "/x?key=right",
                                            "GET" to "/library.html?key=right", "POST" to "/sound?key=right")) {
                assertEquals(403, asked(method, target).status, "$method $target")
            }
            assertEquals(421, asked("GET", "/sound?key=right", "evil.example").status)
            assertEquals("sound", test.get("/sound").text, "the app's own pages need no key")
        }
    }

    private fun route(method: String, path: String, said: String, under: Boolean = false, limit: Int = 16_384,
                      keyed: ((String) -> Boolean)? = null) =
        Route(method, path, said, under = under, limit = limit, keyed = keyed,
              get = if (method == "GET") GetAnswer { Response(200, Body.Bytes(said.toByteArray())) } else null,
              post = if (method == "POST") PostAnswer { _, form -> Response(200, Body.Bytes((said + form).toByteArray())) } else null)

    private fun module(vararg routes: Route) = object : RouteModule {
        override val routes = routes.toList()
    }

    @Test fun twoModulesAnsweringOneRouteRefuseToConstruct() {
        TestApp(tmp.newFolder()).use { test ->
            val twice = assertFailsWith<IllegalArgumentException> {
                App(AppConfig("c", "s"), listOf(module(route("GET", "/x", "a")), module(route("GET", "/x", "b"))),
                    test.files)
            }
            assertTrue("GET /x" in twice.message!!, twice.message)
            assertFailsWith<IllegalArgumentException> {
                App(AppConfig("c", "s"), listOf(module(route("POST", "/x", "a"), route("POST", "/x", "b"))),
                    test.files)
            }
            // one path, two methods, is two routes
            App(AppConfig("c", "s"), listOf(module(route("GET", "/x", "a")), module(route("POST", "/x", "b"))),
                test.files)
            assertFailsWith<IllegalArgumentException> {
                App(AppConfig("c", "s"), listOf(module(Route("GET", "/x", "no answer"))), test.files)
            }
            assertFailsWith<IllegalArgumentException> {
                App(AppConfig("c", "s"), listOf(module(Route("PUT", "/x", "a", get = GetAnswer { Response(200) }))),
                    test.files)
            }
        }
    }

    @Test fun anExactRouteAnswersBeforeAPrefix() {
        TestApp(tmp.root, { listOf(module(route("GET", "/z/", "module z/", true), route("GET", "/x", "module x")),
                                   module(route("GET", "/z/1", "module z/1"), route("POST", "/p", "module p"))) }).use { test ->
            assertEquals("module x", test.get("/x").text)
            assertEquals("module z/1", test.get("/z/1").text)
            assertEquals("module z/", test.get("/z/2").text)
            assertEquals("module p{csrf=${test.csrf}, a=1}", test.post("/p", listOf("a" to "1")).text)
            assertEquals("module x", test.handle(test.request("HEAD", "/x")).text, "a GET route answers HEAD")
        }
    }

    @Test fun aRouteSaysHowLongItsFormMayBe() {
        val big = "x".repeat(20_000)
        TestApp(tmp.root, { listOf(module(route("POST", "/big", "big", limit = 1_048_576), route("POST", "/small", "s"))) }).use { test ->
            assertEquals(200, test.post("/big", listOf("pad" to big)).status)
            assertEquals(413, test.post("/small", listOf("pad" to big)).status)
            assertEquals(1_048_576, test.app.bodyLimit("POST", "/big?x=1"))
            assertEquals(16_384, test.app.bodyLimit("POST", "/small"))
            assertEquals(16_384, test.app.bodyLimit("POST", "/nowhere"))
            assertEquals(16_384, test.app.bodyLimit("GET", "/%ff"))
        }
    }

    @Test fun aJobQueuedIsARedirectToItsLineOrItsViewToTheScript() {
        TestApp(tmp.root).use { test ->
            val sync = JsonObject(mapOf("id" to JsonPrimitive(3), "kind" to JsonPrimitive("sync"),
                                        "details" to JsonPrimitive("#tab=sync")))
            val queued = test.app.queued(sync)
            assertEquals(303, queued.status)
            assertEquals("/#tab=sync", queued.header("Location"))
            assertEquals(JsonObject(mapOf("job" to sync)), queued.data)
            val plain = test.app.queued(JsonObject(mapOf("id" to JsonPrimitive(4))))
            assertEquals("/#tab=requests&job=4", plain.header("Location"))
            val json = test.app.json(JsonObject(mapOf("a" to JsonArray(listOf(JsonPrimitive("é<"), JsonNull)))), 202)
            assertEquals(202, json.status)
            assertEquals("""{"a":["é<",null]}""", json.text)
            assertEquals("application/json; charset=utf-8", json.header("Content-Type"))
        }
    }

    @Test fun aRefusalThatSaysReloadTellsTheScriptSo() {
        val reloading = module(Route("POST", "/r", "reload", post = PostAnswer { _, _ ->
            throw Refused(403, "Refused", "Reload it.", reload = true)
        }))
        TestApp(tmp.root, { listOf(reloading) }).use { test ->
            val answer = test.postScript("/r")
            assertEquals(403, answer.status)
            assertEquals("""{"error":"Reload it.","reload":true}""", answer.text)
            assertTrue("<h1>Refused</h1>" in test.post("/r").text)
        }
    }

    @Test fun aRouteThePhoneNeverAnswersIsNotFound() {
        TestApp(tmp.root).use { test ->
            assertEquals(404, test.post("/peer/push").status)
            assertEquals(404, test.get("/review").status)
        }
    }

    @Test fun aModulesFormsAreCheckedBeforeItAnswers() {
        val scope = CoroutineScope(SupervisorJob())
        try {
            TestApp(tmp.root, modules = { db ->
                val parts = TestParts.of(db, tmp.root, scope)
                listOf(LookupRoutes(parts), RequestsRoutes(parts), SongbookRoutes(parts),
                       VersionsRoutes(parts, TestApp.CSRF), HarmonicaRoutes(parts, TestApp.CSRF), ReviewRoutes(parts, TestApp.CSRF),
                       ExportRoutes(parts), GuitarRoutes(parts))
            }).use { test ->
                // The library page's lookups are LookupRoutes' own now (LookupRoutesTest), a sheet's versions and a
                // harmonica tab's readings VersionsRoutes' and HarmonicaRoutes' (VersionsRoutesTest,
                // HarmonicaRoutesTest), Export PDF ExportRoutes' (ExportRoutesTest), the Songbooks tab's forms
                // SongbookRoutes' (SongbookRoutesTest) and the picker ReviewRoutes' (ReviewRoutesTest).
                for (path in listOf("/songbook/make", "/songbook/add", "/songbook/add-song", "/songbook/get",
                                    "/songbook/remove", "/songbook/move", "/songbook/set", "/songbook/rename",
                                    "/songbook/delete", "/review")) {
                    assertEquals(403, test.postScript(path, token = "old").status, "$path: the form's checks come first")
                }
            }
        } finally {
            scope.cancel()
        }
    }

    @Test fun everyJsonAnswerAndDataBlockIsWrittenAsPythonWritesIt() =
        Misses("web/routing.jsonl's JSON").also { WebReplay.jsonAnswers(it) }.assertNone()

    @Test fun inlineIsInlinePys() {
        assertEquals("'sha256-47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU='", Inline.sha256Source(""))
        val block = Inline.jsonBlock("songs\"x", JsonObject(mapOf("t" to JsonPrimitive("</script><!--é"))))
        assertEquals("<script type=\"application/json\" id=\"songs&quot;x\">{\"t\":\"\\u003c/script>\\u003c!--é\"}</script>\n",
                     block)
        assertContentEquals("x".toByteArray(), Response(200, Body.Bytes("x".toByteArray())).bytes)
    }
}
