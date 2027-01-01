package io.github.danielhp95.caracole.server.testing.replays

import io.github.danielhp95.caracole.core.testing.AreaReplay
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Masked
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.server.http.LibraryName
import io.github.danielhp95.caracole.server.http.MessagePage
import io.github.danielhp95.caracole.server.page.LibraryAssets
import io.github.danielhp95.caracole.server.routes.TunerRoutes
import io.github.danielhp95.caracole.server.testing.TestApp
import io.github.danielhp95.caracole.server.testing.text
import io.github.danielhp95.caracole.server.tuner.TunerPage
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import java.nio.file.Files

/**
 * The tuner a sheet's bar opens (vectors/web/tuner.jsonl; tests/test_conformance_tuner.py's docstring has the records'
 * shapes), replayed against the phone's port: tuner_page's policy and build_page, TunerPage's, masked (the files it
 * inlines and its policy's hashes), one page whole; and each GET, the phone's App with TunerRoutes alone for the
 * library named as the phone names it: its status, its headers in order and its page.
 */
object TunerReplay : AreaReplay {
    override val area = "tuner"
    const val VECTOR = "web/tuner.jsonl"

    private val ASSETS: List<Pair<String, String>> by lazy {
        val (pitch, script) = TunerPage.scripts()
        listOf("base.css" to LibraryAssets.file("base.css"), "tiles.css" to LibraryAssets.file("tiles.css"),
               "page.css" to LibraryAssets.file("page.css"),
               "tuner.css" to TunerPage.style().removePrefix(MessagePage.style), "tuner_pitch.js" to pitch, "tuner.js" to script)
    }

    override fun replay(misses: Misses) {
        val dir = Files.createTempDirectory("caracole-tuner").toFile()
        try {
            TestApp(dir, modules = { listOf(TunerRoutes { LibraryName.phone("Music") }) }, libraryName = "Music").use { app ->
                for (r in Corpus.lines(VECTOR).filter { it["header"] != JsonPrimitive(true) }) {
                    when (val fn = r.getValue("fn").jsonPrimitive.content) {
                        "caracole.web.tuner_page.policy" ->
                            misses.expect(fn, "", r["out"]) { JsonPrimitive(Masked.hashes(TunerPage.policy())) }
                        "caracole.web.tuner_page.build_page" -> page(misses, r)
                        "GET" -> get(misses, app, r)
                        else -> misses.check(false) { "$VECTOR: a record of $fn, which the replay doesn't know" }
                    }
                }
            }
        } finally {
            dir.deleteRecursively()
        }
    }

    private fun page(misses: Misses, r: JsonObject) {
        val name = r.getValue("library_name").jsonArray.let { LibraryName(it[0].jsonPrimitive.content, it[1].jsonPrimitive.contentOrNull) }
        val masked = Masked.page(TunerPage.build(name), ASSETS, anyOf = true)
        misses.expect("build_page", name.toString(), r["out"]) {
            JsonObject(mapOf("masked" to JsonPrimitive(Masked.sha256(masked))))
        }
        r["page"]?.jsonPrimitive?.content?.let { whole ->
            misses.check(whole == masked) { "build_page whole: first differs at ${whole.zip(masked).indexOfFirst { (a, b) -> a != b }}" }
        }
    }

    private fun get(misses: Misses, app: TestApp, r: JsonObject) {
        val target = r.getValue("target").jsonPrimitive.content
        val out = r.getValue("out").jsonObject
        val answer = app.get(target)
        misses.check(answer.status == out.getValue("status").jsonPrimitive.int) {
            "GET $target: ${answer.status}, caracole serve's ${out["status"]}"
        }
        val headers = JsonArray(answer.headers.map { (n, v) -> JsonArray(listOf(JsonPrimitive(n), JsonPrimitive(Masked.hashes(v)))) })
        misses.check(headers == out.getValue("headers")) { "GET $target: headers $headers, caracole serve's ${out["headers"]}" }
        misses.check(Masked.digest(answer.text, ASSETS, anyOf = true) == out.getValue("masked").jsonPrimitive.content) {
            "GET $target: not caracole serve's page"
        }
    }
}
