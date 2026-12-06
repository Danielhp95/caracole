package io.github.danielhp95.caracole.core.testing.replays

import io.github.danielhp95.caracole.core.http.IRealParseError
import io.github.danielhp95.caracole.core.ireal.IReal
import io.github.danielhp95.caracole.core.ireal.IRealIndexRow
import io.github.danielhp95.caracole.core.ireal.IRealNames
import io.github.danielhp95.caracole.core.ireal.IRealThreadPage
import io.github.danielhp95.caracole.core.ireal.IRealTune
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.testing.AreaReplay
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.core.testing.Record
import io.github.danielhp95.caracole.core.testing.Scenarios
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonPrimitive

/**
 * iReal Pro's forum (vectors/ireal/reader.jsonl, vectors/ireal/hostile.jsonl; tests/test_conformance_ireal.py)
 * answered by core.ireal as Python answered it: thread pages parsed, chart links read, every tune's chart, the names,
 * and hostile input, where the decoder raises its own error alone. IRealTest calls it on the JVM; CorpusOnDeviceTest
 * runs it under ART.
 */
object IRealReplay : AreaReplay {
    override val area = "ireal"

    const val READER = "ireal/reader.jsonl"
    const val HOSTILE = "ireal/hostile.jsonl"

    override fun replay(misses: Misses) {
        for (name in listOf(READER, HOSTILE)) {
            for (r in Corpus.records(name)) {
                if (r.fn.endsWith(".parse_thread_page") || r.fn.endsWith(".parse_link") || r.fn.endsWith(".Tune.chart")) {
                    call(r, misses)
                } else {
                    batch(r, misses)
                }
            }
        }
    }

    // --- what a record holds ---------------------------------------------------------------------------------------

    private fun str(s: String) = JsonPrimitive(s)
    private fun strings(list: Collection<String>) = JsonArray(list.sortedWith(Py.CODE_POINT_ORDER).map { str(it) })

    /** A tune as the record writes it: its fields, tonality, raw, and its reading or its error's words. */
    fun tune(t: IRealTune): JsonObject {
        val out = linkedMapOf<String, JsonElement>(
            "title" to str(t.title), "composer" to str(t.composer), "style" to str(t.style), "key" to str(t.key),
            "music" to str(t.music), "scheme" to str(t.scheme), "tempo" to JsonPrimitive(t.tempo),
            "playlist" to str(t.playlist), "tonality" to str(t.tonality), "raw" to t.raw(),
        )
        try {
            out["chart"] = str(t.chart())
            out["time"] = str(t.time)
        } catch (e: IRealParseError) {
            out["chart_err"] = str(e.message ?: "")
        }
        return JsonObject(out)
    }

    fun page(p: IRealThreadPage): JsonObject = JsonObject(linkedMapOf(
        "path" to str(p.path), "thread" to JsonPrimitive(p.thread), "title" to str(p.title), "forum" to str(p.forum),
        "posts" to JsonArray(p.posts.map { post ->
            JsonObject(linkedMapOf("post" to JsonPrimitive(post.post), "tunes" to JsonArray(post.tunes.map { tune(it) })))
        }),
        "charts" to JsonArray(p.charts().map {
            JsonArray(listOf(JsonPrimitive(it.post.post), JsonPrimitive(it.place), str(it.tune.title)))
        }),
    ))

    private fun row(r: IRealIndexRow?): JsonElement = if (r == null) JsonNull else JsonObject(linkedMapOf(
        "path" to str(r.path), "thread" to JsonPrimitive(r.thread), "slug" to str(r.slug), "key" to str(r.key),
    ))

    private fun raised(e: Exception): String = when (e) {
        is IRealParseError -> "IRealParseError: ${e.message}"
        else -> "${e::class.simpleName}: ${e.message}"
    }

    private fun text(e: JsonElement): String = e.jsonPrimitive.content
    private fun list(e: JsonElement): List<String> = e.jsonArray.map { it.jsonPrimitive.content }

    // --- the calls -------------------------------------------------------------------------------------------------

    private fun call(r: Record, misses: Misses) {
        val case = r.extra["case"]?.jsonPrimitive?.content ?: r.fn
        val got: Result<JsonElement> = try {
            Result.success(when {
                r.fn.endsWith(".parse_thread_page") -> {
                    val url = (r.kw["url"] as? JsonPrimitive)?.takeIf { it.isString }?.content
                    page(IReal.parseThreadPage(Scenarios.body(r.args[0]), url))
                }
                r.fn.endsWith(".parse_link") -> JsonArray(IReal.parseLink(text(r.args[0])).map { tune(it) })
                else -> {
                    val a = r.args.map { text(it) }
                    tune(IRealTune(a[0], a[1], a[2], a[3], a[4], a[5]))
                }
            })
        } catch (e: Exception) {
            Result.failure(e)
        }
        val error = got.exceptionOrNull() as? Exception
        if (r.err != null) {
            misses.check(error != null && raised(error) == r.err) {
                "${r.fn} ($case): ${error?.let { raised(it) } ?: got.getOrNull()}, Python raised ${r.err}"
            }
        } else {
            misses.check(error == null && got.getOrNull() == r.out) {
                "${r.fn} ($case): ${error?.let { raised(it) } ?: got.getOrNull()}, Python's ${r.out}"
            }
        }
    }

    // --- the batches -----------------------------------------------------------------------------------------------

    private fun batch(r: Record, misses: Misses) {
        val inputs = r.args.firstOrNull() as? JsonArray ?: return misses.check(false) { "${r.fn}: no inputs" }
        val answer: (JsonElement) -> JsonElement = when (r.fn) {
            "caracole.ireal.unscramble" -> { x -> str(IReal.unscramble(text(x))) }
            "caracole.ireal.decoded" -> { x -> str(IReal.decoded(text(x.jsonArray[0]), text(x.jsonArray[1]))) }
            "caracole.ireal.chord_name" -> { x -> str(IReal.chordName(text(x))) }
            "caracole.ireal.title_key" -> { x -> str(IReal.titleKey(text(x))) }
            "caracole.ireal.begins_with" -> { x ->
                JsonPrimitive(IReal.beginsWith(text(x.jsonArray[0]), text(x.jsonArray[1])))
            }
            "caracole.ireal.slug_key_of" -> { x -> str(IReal.slugKeyOf(text(x))) }
            "caracole.ireal.parse_page_url" -> { x -> row(IReal.parsePageUrl(text(x))) }
            "caracole.ireal.thread_of" -> { x -> IReal.threadOf(text(x))?.let { JsonPrimitive(it) } ?: JsonNull }
            "caracole.ireal.page_url" -> { x -> str(IReal.pageUrl(text(x))) }
            "caracole.ireal.composer_name" -> { x -> str(IReal.composerName(text(x))) }
            "caracole.ireal.composer_words" -> { x -> strings(IReal.composerWords(text(x))) }
            "caracole.ireal_fetch.artist_names" -> { x ->
                val names = IRealNames.artistNames(list(x.jsonArray[0]), text(x.jsonArray[1]))
                JsonObject(linkedMapOf("whole" to JsonArray(names.whole.map { strings(it) }),
                                       "surnames" to strings(names.surnames)))
            }
            "caracole.ireal_fetch.composer_surnames" -> { x -> strings(IRealNames.composerSurnames(text(x))) }
            "caracole.ireal_fetch.composer_fits" -> { x ->
                val (artists, artist, composer) = x.jsonArray
                JsonPrimitive(IRealNames.composerFits(list(artists), text(artist), text(composer)))
            }
            "caracole.ireal_fetch.names_an_artist" -> { x ->
                val (artists, artist, words, surnames) = x.jsonArray
                JsonPrimitive(IRealNames.namesAnArtist(list(artists), text(artist), list(words), list(surnames)))
            }
            else -> return misses.check(false) { "${r.fn}: no replay of it" }
        }
        val want = r.out!!.jsonArray
        inputs.forEachIndexed { i, x ->
            val got = try {
                answer(x)
            } catch (e: Exception) {
                str("raised ${raised(e)}")
            }
            misses.check(got == want[i]) { "${r.fn}($x) = $got, Python's ${want[i]}" }
        }
    }
}
