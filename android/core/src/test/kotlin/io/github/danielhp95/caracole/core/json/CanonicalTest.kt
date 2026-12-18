package io.github.danielhp95.caracole.core.json

import io.github.danielhp95.caracole.core.testing.Corpus
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.boolean
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNotEquals
import kotlin.test.assertTrue

/** Canonical against caracole.canonical's vectors (tests/conformance/vectors/canonical/), and the spec's rules. */
class CanonicalTest {
    private fun JsonElement?.textOrNull(): String? = if (this == null || this is JsonNull) null else jsonPrimitive.content

    @Test fun writeIsPythonsDumpsForEveryVector() {
        val records = Corpus.records("canonical/dumps.jsonl")
        assertTrue(records.size > 50)
        for (r in records) {
            assertEquals(r.out!!.jsonPrimitive.content, Canonical.write(r.args[0]), "dumps of ${r.args[0].toString().take(80)}")
        }
    }

    @Test fun digestIsPythonsDigestForEveryVector() {
        val records = Corpus.records("canonical/digest.jsonl")
        assertTrue(records.size > 50)
        for (r in records) {
            assertEquals(r.out!!.jsonPrimitive.content, Canonical.digest(r.args[0]), "digest of ${r.args[0].toString().take(80)}")
        }
    }

    @Test fun hashStoredJsonIsPythonsStoredHashForEveryVector() {
        val records = Corpus.records("canonical/stored_hash.jsonl")
        assertTrue(records.size > 150)
        for (r in records) {
            val text = r.args[0].textOrNull()
            val shown = text?.take(60)
            assertEquals(r.out.textOrNull(), Canonical.hashStoredJson(text), "stored_hash of $shown")
            if (text == null) continue
            val reads = r.extra.getValue("reads").jsonPrimitive.boolean
            val canonical = r.extra["canonical"].textOrNull()
            if (!reads) {
                assertFailsWith<CanonicalError>("$shown is no JSON") { Canonical.parse(text) }
                continue
            }
            val value = Canonical.parse(text)
            if (canonical != null) {
                assertEquals(canonical, Canonical.write(value), "C of $shown")
                assertEquals(Canonical.sha256Hex(JsonText.utf8(canonical)), Canonical.hashStoredJson(text))
            } else {
                assertFailsWith<CanonicalError>("$shown is not canonicalizable") { Canonical.write(value) }
            }
        }
    }

    @Test fun hashStoredJsonWithoutMembersIsPythonsForEveryVector() {
        val records = Corpus.records("canonical/stored_hash_without.jsonl")
        assertTrue(records.size > 150)
        for (r in records) {
            val text = r.args[0].textOrNull()
            val without = r.kw.getValue("without").jsonArray.map { it.jsonPrimitive.content }.toSet()
            assertEquals(r.out.textOrNull(), Canonical.hashStoredJson(text, without), "stored_hash of ${text?.take(60)} without $without")
        }
    }

    @Test fun aTextWithARawLoneSurrogateHashesAsPythonsSurrogatepassBytes() {
        val records = Corpus.records("canonical/stored_hash_utf16.jsonl")
        assertTrue(records.size > 10)
        for (r in records) {
            val units = r.extra.getValue("utf16").jsonArray.map { it.jsonPrimitive.int.toChar() }
            val text = String(units.toCharArray())
            assertEquals(r.out.textOrNull(), Canonical.hashStoredJson(text), "stored_hash of ${units.map { it.code }}")
            val reads = r.extra.getValue("reads").jsonPrimitive.boolean
            if (reads) Canonical.parse(text) else assertFailsWith<CanonicalError> { Canonical.parse(text) }
            r.extra["canonical"].textOrNull()?.let { assertEquals(it, Canonical.write(Canonical.parse(text))) }
        }
    }

    @Test fun keysSortByCodePointNotByUtf16() {
        val keys = listOf("\uD83D\uDE00", "\uFF61", "a", "", "\uD83C\uDFB8", "\uE000", "\uD800")
        assertEquals(listOf("", "a", "\uD800", "\uE000", "\uFF61", "\uD83C\uDFB8", "\uD83D\uDE00"), keys.sortedWith(Canonical.KEY_ORDER))
        assertNotEquals(keys.sorted(), keys.sortedWith(Canonical.KEY_ORDER)) // String.compareTo is UTF-16's
        val value = JsonObject(mapOf("\uD83D\uDE00" to JsonPrimitive(1), "\uFF61" to JsonPrimitive(2)))
        assertEquals("{\"\uFF61\":2,\"\uD83D\uDE00\":1}", Canonical.write(value))
        assertEquals(0, Canonical.KEY_ORDER.compare("ab", "ab"))
        assertTrue(Canonical.KEY_ORDER.compare("a", "ab") < 0 && Canonical.KEY_ORDER.compare("ab", "a") > 0)
    }

    @Test fun aDoubleDigestsAsPythonsFloatThroughPyJsonFloatNeverThroughJsonPrimitive() {
        val tiny = Double.MIN_VALUE
        assertEquals("0." + "0".repeat(323) + "5", Canonical.write(PyJson.float(tiny))) // canonical.dumps(5e-324)
        assertEquals("200000000000000000000000", Canonical.write(PyJson.float(2e23)))
        // JsonPrimitive(Double) carries Double.toString's literal, 4.9E-324: another number's exact value, so another
        // digest than Python's (as 1.9999999999999998E23 is, where a JDK before 19 writes 2e23 so).
        assertEquals("0." + "0".repeat(323) + "49", Canonical.write(JsonPrimitive(tiny)))
        assertNotEquals(Canonical.digest(PyJson.float(tiny)), Canonical.digest(JsonPrimitive(tiny)))
    }

    private fun nested(depth: Int) = "[".repeat(depth) + "]".repeat(depth)

    @Test fun nestingDeeperThanMaxDepthIsNotCanonicalizableAndNoDepthOverflowsTheReading() {
        assertEquals(nested(512), Canonical.write(Canonical.parse(nested(512))))
        assertFailsWith<CanonicalError> { Canonical.write(Canonical.parse(nested(513))) }
        val deep = nested(300_000)
        Canonical.parse(deep)
        assertEquals(Canonical.sha256Hex(deep.toByteArray(Charsets.US_ASCII)), Canonical.hashStoredJson(deep))
    }
}
