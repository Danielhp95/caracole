package io.github.danielhp95.caracole.viewer.render.internal

import kotlinx.serialization.json.JsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

class SourcesTest {
    @get:Rule val tmp = TemporaryFolder()

    private fun doc(json: String): File = File(tmp.root, "sheet.json").apply { writeText(json) }

    @Test
    fun aSheetJsonHoldingALoneSurrogateIsARenderErrorNamingTheFile() {
        // "\ud83d" is valid JSON, a text no UTF-8 encoder takes: render.py's _ug_sheet refuses it, as the phone does
        val file = doc("""{"content": "[ch]C[/ch]\nhello \ud83d world\n", "meta": []}""")
        val e = assertThrows(RenderError::class.java) { Sources.ug(file, JsonObject(emptyMap())) }
        assertTrue(e.message!!, e.message!!.startsWith("cannot read ${file.path}: "))
    }

    @Test
    fun aSurrogatePairEscapedInASheetJsonIsOneCharacterAndReadAsAnyOther() {
        val file = doc("""{"content": "[ch]C[/ch]\nhello 😀 world\n", "meta": []}""")
        assertEquals("[ch]C[/ch]\nhello 😀 world\n", Sources.ug(file, JsonObject(emptyMap())).markup)
    }
}
