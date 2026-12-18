package io.github.danielhp95.caracole.core.ug

import io.github.danielhp95.caracole.core.http.PageParseError
import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.testing.replays.UgPagesReplay
import io.github.danielhp95.caracole.core.ug.internal.pages.PyValues
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Test
import java.math.BigInteger
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** ug/page.py's tab pages and ug/lookup.py's index reads against Python's answers (vectors/sites/ug_pages.jsonl and
 * ug_pages_lookup.jsonl), and the cases a corpus line can't hold. */
class UgPageTest {
    @Test fun everyRecordAnswersAsPythonDid() = UgPagesReplay.pages()

    @Test fun theIndexsReadsAnswerAsPythonsDid() = UgPagesReplay.lookup()

    @Test fun aNumberPastWhatThePhoneKeepsIsNone() {
        assertEquals(BigInteger.TEN.pow(20), UgPage.jsonInt(JsonPrimitive("1e20")))
        assertNull(UgPage.parseVersion(PyJson.loads("""{"id": 1e20, "type": "Chords"}""")))
        assertEquals(0, UgPage.parseVersion(PyJson.loads("""{"id": 1, "type": "Chords", "votes": 3e9}"""))!!.votes)
    }

    @Test fun aLoneSurrogateIsReplacementAndAWholePairStays() {
        val loaded = PyJson.loads("""{"\udc00": ["a\ud83d", "😀", "\ude00\ud83d"], "k\ud800": "\ud800𐀀"}""")
        val whole = PyValues.whole(loaded).jsonObject
        assertEquals(listOf("�", "k�"), whole.keys.toList())
        assertEquals("[\"a�\", \"😀\", \"��\"]", PyJson.dumps(whole.getValue("�")))
        assertEquals("�𐀀", whole.getValue("k�").jsonPrimitive.content)
        val merged = PyValues.whole(PyJson.loads("""{"\ud800": 1, "x": 2, "\udc00": 3}""")).jsonObject
        assertEquals(JsonObject(linkedMapOf("�" to JsonPrimitive(3), "x" to JsonPrimitive(2))).toString(), merged.toString())
        assertTrue(PyValues.escapesASurrogate("""x\uDBFFy"""))
        assertTrue(!PyValues.escapesASurrogate("""xé ퟿"""))
    }

    @Test fun aPageNestedPastWhatThePhoneReadsIsAParseError() {
        val html = "<div class=\"js-store\" data-content=\"${"[".repeat(PyJson.MAX_DEPTH + 1)}\"></div>"
        val e = assertFailsWith<PageParseError> { UgPage.parseTabPage(html.toByteArray(), "https://u/x") }
        assertTrue(e.message!!.startsWith("ug: https://u/x: js-store is not valid JSON: "), e.message)
        assertTrue(e.cause is PyJson.RecursionError)
    }
}
