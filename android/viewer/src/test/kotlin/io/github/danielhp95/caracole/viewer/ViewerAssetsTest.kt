package io.github.danielhp95.caracole.viewer

import io.github.danielhp95.caracole.core.testing.ForbiddenApis
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Test
import java.io.File
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNotNull
import kotlin.test.assertSame
import kotlin.test.assertTrue

/** :viewer's build carries viewer/'s assets byte for byte, none with a CR; ViewerAssets decodes strict UTF-8 with
 * Python's newlines; ViewerData reads each module's data once, refusing any other name; and :viewer's code asks the
 * JDK nothing about text. */
class ViewerAssetsTest {
    private val source = File(System.getProperty("caracole.conformance")).resolve("../../../src/caracole/viewer")
    private val names = source.listFiles()!!.map { it.name }.filter {
        it.endsWith(".js") || it.endsWith(".css") || (it.startsWith("voicings") && it.endsWith(".json")) ||
            it == "LICENSE-chords-db"
    }.sorted()

    @Test fun everyAssetIsOnTheClasspathByteForByteAndNoneHoldsACr() {
        assertTrue("viewer.js" in names && "voicings.json" in names, names.toString())
        for (name in names) {
            val copied = assertNotNull(Viewer.asset(name), name)
            assertContentEquals(File(source, name).readBytes(), copied, name)
            assertEquals(-1, copied.indexOf('\r'.code.toByte()), "$name holds a CR")
        }
        assertEquals(null, Viewer.asset("viewer.py"))
    }

    @Test fun textIsStrictUtf8WithPythonsNewlines() {
        assertEquals("a﻿é😀", ViewerAssets.strictUtf8("a﻿é😀".toByteArray(Charsets.UTF_8), "x"))
        for (bytes in listOf(byteArrayOf(0xC3.toByte()), byteArrayOf(0xED.toByte(), 0xA0.toByte(), 0x80.toByte()),
                             byteArrayOf(0xC0.toByte(), 0xAF.toByte()), byteArrayOf(0xFF.toByte()))) {
            assertFailsWith<IllegalStateException> { ViewerAssets.strictUtf8(bytes, "x") }
        }
        assertEquals("a\nb\nc\n\nd", ViewerAssets.universalNewlines("a\r\nb\rc\n\r\nd"))
    }

    @Test fun aModulesDataIsReadOnceFromTheClasspath() {
        val theory = ViewerData.table("theory")
        assertSame(theory, ViewerData.table("theory"))
        assertEquals(listOf("ionian", "dorian", "phrygian", "lydian", "mixolydian", "aeolian", "locrian"),
                     theory.getValue("MODES").jsonArray.map { it.jsonPrimitive.content })
        for (name in listOf("", "../theory", "Theory", "theory.json", "a/b", "voicings", "voicings_ukulele")) {
            assertFailsWith<IllegalArgumentException>(name) { ViewerData.table(name) }
        }
        assertFailsWith<IllegalStateException> { ViewerData.table("no_module_here") }
    }

    @Test fun viewerNeverAsksTheJdkOrIcuAboutText() {
        val found = ForbiddenApis.check(File("src/main/kotlin"))
        assertTrue(found.isEmpty(), "forbidden in :viewer:\n" + found.joinToString("\n"))
    }
}
