package io.github.danielhp95.caracole.viewer.pages

import io.github.danielhp95.caracole.core.json.Canonical
import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.viewer.testing.ViewerMasked
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/** viewer/book.py on the phone: every songbook page of the corpus (vectors/viewer/songbook_pages.jsonl, which the
 * songbook-tab area replays on the device too), byte for byte but for the files it inlines and its policy's hashes,
 * which the corpus masks (ViewerMasked). */
class SongbookPageTest {
    @Test fun everySongbookPageIsBookPysByteForByte() {
        val records = Corpus.records("viewer/songbook_pages.jsonl")
        assertTrue(records.size >= 15, "${records.size} pages")
        val wrong = ArrayList<String>()
        for (r in records) {
            val name = r.args[0].jsonPrimitive.content
            val songs = r.args[1].jsonArray.map { song ->
                val o = song.jsonObject
                fun text(key: String) = (o[key] as? JsonPrimitive)?.takeIf { it !is JsonNull }?.content
                BookSong(text("title")!!, text("artist")!!, cho = text("cho"), key = text("key"),
                         keySource = text("key_source"), transpose = o.getValue("transpose").jsonPrimitive.int,
                         missing = text("missing"), id = text("id") ?: "", start = text("start"))
            }
            fun kw(key: String) = (r.kw[key] as? JsonPrimitive)?.takeIf { it !is JsonNull }?.content
            val built = SongbookPage.build(name, songs, pdf = kw("pdf"), cho = kw("cho"), pdfTraditional = kw("pdf_traditional"))
            val html = ViewerMasked.page(built)
            val want = r.out!!.jsonObject
            if (sha(html) != want.getValue("masked").jsonPrimitive.content) {
                val mine = pieces(html)
                val theirs = want.getValue("pieces").jsonArray.map { it.jsonArray.map { p -> p.jsonPrimitive.content } }
                val at = mine.indices.firstOrNull { it >= theirs.size || mine[it] != theirs[it] }
                wrong += "$name (${songs.size} songs, ${r.kw}): piece $at ${at?.let { mine.getOrNull(it) }}, " +
                    "Python's ${at?.let { theirs.getOrNull(it) }}"
            }
        }
        assertEquals(emptyList(), wrong)
    }

    private fun sha(text: String) = Canonical.sha256Hex(text.toByteArray())

    /** The generator's pieces: the page cut at its JSON blocks. */
    private fun pieces(html: String): List<List<String>> {
        val block = "<script type=\"application/json\" id=\""
        val out = ArrayList<List<String>>()
        var at = 0
        while (true) {
            val start = html.indexOf(block, at)
            if (start < 0) break
            out += listOf("text", sha(html.substring(at, start)).take(16))
            val nameEnd = html.indexOf("\">", start)
            val name = html.substring(start + block.length, nameEnd)
            val end = html.indexOf("</script>", nameEnd)
            val payload = html.substring(nameEnd + 2, end)
            out += listOf(name, if (!name.startsWith("data-")) sha(payload).take(16) else
                (Json.parseToJsonElement(payload) as JsonObject).entries.joinToString(" ") { (k, v) ->
                    "$k=${sha(PyJson.dumps(v, compact = true)).take(8)}"
                })
            at = end
        }
        out += listOf("text", sha(html.substring(at)).take(16))
        return out
    }
}
