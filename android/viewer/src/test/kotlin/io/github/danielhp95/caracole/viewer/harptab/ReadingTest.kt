package io.github.danielhp95.caracole.viewer.harptab

import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.viewer.testing.replays.HarptabReplay
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** viewer.harptab reads a tab as viewer/harptab.py does: every record of vectors/viewer/harptab_read.jsonl
 * (HarptabReplay), and its data the module's; here what the JDK would read otherwise than Python: a column in code
 * points, a letter in either case, str's methods, and the errors a pin that can't be read raises. */
class ReadingTest {
    @Test fun theDataIsTheModules() = Misses("harptab.json").let { HarptabReplay.dataIsTheModules(it); it.assertNone() }
    @Test fun everyReadingRecordIsHarptabPys() = HarptabReplay.read()

    private val signs = HarpTabs.SIGNS
    private val letters = HarpTabs.LETTERS

    @Test fun aColumnIsACodePointAsPythonCountsIt() {
        // 🎵 is two UTF-16 units and one code point: the hole after it is at Python's column 2
        val found = HarpTabs.scan("🎵 4 -5", signs)
        assertEquals(listOf(2, 4), found.groups.filter { it.holes.isNotEmpty() }.map { it.col })
        assertEquals(6, found.groups.last().end)
        // a tab is expanded by code points too
        assertEquals("🎵       4", HarpTabs.expand("🎵\t4"))
    }

    private fun spec(text: String): JsonElement = Json.parseToJsonElement(text)

    @Test fun aPinThatCantBeReadSaysWhatItTakes() {
        for ((text, said) in listOf(
            "\"staff\"" to "expected signs, brackets, letters, signs after, barrett or legend, got 'staff'",
            """{"as": "staff"}""" to "as: expected signs, brackets, letters, signs after or barrett, got 'staff'",
            """{"*": 2}""" to "'*': expected what a symbol means",
            """{"": "bend"}""" to "expected a symbol, as the tab writes it, got ''",
            """{"(4)": "bend"}""" to "'(4)': a hole alone, or in brackets, can only be a blow or a draw",
            "3" to "expected a notation's name or a table of what its symbols mean, got 3",
            "[1.5, true, null]" to "expected a notation's name or a table of what its symbols mean, got [1.5, True, None]",
            """{"as": ["signs"]}""" to "as: expected signs, brackets, letters, signs after or barrett, got ['signs']",
            """{"as": {"signs": 1}}""" to "as: expected signs, brackets, letters, signs after or barrett, got {'signs': 1}",
        )) {
            val e = assertFailsWith<IllegalArgumentException>(text) { HarpTabs.checkSpec(spec(text)) }
            assertTrue(e.message!!.startsWith(said), "$text: ${e.message}")
        }
    }

    @Test fun aLetterInEitherCaseMeansWhatItsTokenizerReadsItAs() {
        // IGNORECASE reads a dotless ı and a dotted İ as an i, which casefold keeps apart: the symbol meant is the i's
        val wah = letters.changed(listOf(Symbol("i", "wah", "after")))
        for (written in listOf("4bi", "4bI", "4bı", "4bİ")) {
            val found = HarpTabs.scan(written, wah)
            assertEquals(listOf("4" to listOf("wah")), found.groups.map { it.label() to it.effects.toList() }, written)
            assertEquals(1, found.used[Used(written.takeLast(1), "wah", "after", 1)], written)
        }
        assertEquals(Symbol("i", "wah", "after"), wah.meaning("ı", "after"))
        assertEquals(Symbol("i", "wah", "after"), wah.meaning("İ", "after"))
        assertNull(signs.meaning("B", "after"))  // a notation that reads one case alone reads no other
        val reading = HarpTabs.readings("I = wah\nB = blow\nD = draw\n\n4B 5D 4BI 6D\n4Bı 5D\n")[0]
        assertEquals("legend", reading.source)
        assertTrue(reading.used.any { (u, _) -> u == Used("ı", "wah", "after", 1) }, reading.used.toString())
    }

    @Test fun pythonsStringMethodsAsPythonsAre() {
        assertEquals("aς", HarpTabText.swapcase("AΣ"))
        assertEquals("aσb", HarpTabText.swapcase("AΣB"))
        assertEquals("ας", HarpTabText.swapcase("ΑΣ"))
        assertEquals("ǅ", HarpTabText.swapcase("ǅ"))
        assertEquals("SS", HarpTabText.swapcase("ß"))
        assertEquals("cafe", HarpTabText.foldAccents("café"))
        assertTrue(HarpTabText.isWord("tue", alone = true))
        assertFalse(HarpTabText.isWord("SB", alone = true))
        assertTrue(HarpTabText.isWord("u", alone = false))
        assertEquals("a       b", HarpTabText.expand("a\tb"))
    }
}
