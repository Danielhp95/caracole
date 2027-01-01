package io.github.danielhp95.caracole.viewer.pages.internal

import io.github.danielhp95.caracole.core.py.PyRegex
import io.github.danielhp95.caracole.viewer.ViewerAssets
import io.github.danielhp95.caracole.viewer.ViewerData
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

/**
 * viewer/page.py's HTML and constants, as tests/test_conformance_viewer_pages.py wrote them from the module into
 * caracole/viewer/page.json (that file's docstring is the format's), never retyped; and the page's icon, page_icon.py's
 * `LINK`, from caracole/page/icon.json (M2's). Each read once.
 */
internal object PageConstants {
    private val data: JsonObject by lazy { ViewerData.table("page") }
    private fun text(name: String): String = data.getValue(name).jsonPrimitive.content

    /** page.LIBRARY_PAGE: the library's index.html, two folders up, relative to a song's page. */
    val LIBRARY_PAGE: String by lazy { text("LIBRARY_PAGE") }
    val CREDIT_URL: String by lazy { text("CREDIT_URL") }
    val TEMPO_FACT: String by lazy { text("_TEMPO_FACT") }
    val MODEL_FACT: String by lazy { text("_MODEL_FACT") }
    val VIDEO_FACT: String by lazy { text("_VIDEO_FACT") }
    val VERSIONS: String by lazy { text("_VERSIONS") }
    val VERSION_LIST: String by lazy { text("_VERSION_LIST") }
    val GUITAR_AFTER: String by lazy { text("_GUITAR_AFTER") }
    val GUITAR_ROW: String by lazy { text("_GUITAR_ROW") }
    val EXPORT_ROW: String by lazy { text("_EXPORT_ROW") }
    val EXPORT_ASK: String by lazy { text("_EXPORT_ASK") }
    val CONTROLS: String by lazy { text("_CONTROLS") }
    val SHEET_CONTROLS: String by lazy { text("_SHEET_CONTROLS") }
    val PLAY_BEFORE: String by lazy { text("_PLAY_BEFORE") }
    val PLAY: String by lazy { text("_PLAY") }
    val PLAYER: String by lazy { text("_PLAYER") }
    val RECORDING_PLACE: String by lazy { text("RECORDING_PLACE") }
    val NOTHING: String by lazy { text("_NOTHING") }

    /** page.PAGES_VERSION: the sheets' design, which every page's head says (PageFrame), and the bytes of a page it is
     * read in at most (page.PAGES_HEAD). */
    val PAGES_VERSION: Int by lazy { text("PAGES_VERSION").toInt() }
    val PAGES_HEAD: Int by lazy { text("PAGES_HEAD").toInt() }

    /** page._PAGES_TAG, a bytes pattern, as [META_POLICY] is. */
    val PAGES_TAG: Regex by lazy { pattern("_PAGES_TAG") }

    /** page._credit_notice(): chords-db's copyright and permission notice, as a page's comment holds it. */
    val CREDIT_NOTICE: String by lazy { text("credit_notice") }

    /** page._META_POLICY, a bytes pattern Python runs over the page's bytes: compiled over a text whose characters
     * are those bytes (Latin-1, one character a byte). */
    val META_POLICY: Regex by lazy { pattern("_META_POLICY") }
    val HEADER_TEXT: Regex by lazy { pattern("_HEADER_TEXT") }

    private fun pattern(name: String): Regex =
        PyRegex.compile(data.getValue("patterns").jsonObject.getValue(name).jsonPrimitive.content)

    /** sung.py's numbers, page.json's `sung` (viewer.sung.Sung's): the ratio two lines' keys meet at, the share of the
     * sheet's lines with words a match must light and the lines it must light at least, and the seconds a timed
     * line's time stays under; Doubles but [SUNG_MIN_LINES], as Python compares a float with each. */
    private val sung: JsonObject by lazy { data.getValue("sung").jsonObject }
    val SUNG_LINE_MATCH: Double by lazy { sung.getValue("LINE_MATCH").jsonPrimitive.content.toDouble() }
    val SUNG_MIN_SHARE: Double by lazy { sung.getValue("MIN_SHARE").jsonPrimitive.content.toDouble() }
    val SUNG_MIN_LINES: Int by lazy { sung.getValue("MIN_LINES").jsonPrimitive.content.toInt() }
    val SUNG_MAX_SECONDS: Double by lazy { sung.getValue("MAX_SECONDS").jsonPrimitive.content.toDouble() }

    /** page_icon.LINK: the page's icon, a data: URI, for its head. */
    val ICON: String by lazy {
        val path = "caracole/page/icon.json"
        val stream = PageConstants::class.java.classLoader?.getResourceAsStream(path)
            ?: PageConstants::class.java.getResourceAsStream("/$path")
            ?: throw IllegalStateException("$path is not on the classpath")
        val icons = Json.parseToJsonElement(ViewerAssets.strictUtf8(stream.use { it.readBytes() }, path)).jsonObject
        icons.getValue("link").jsonPrimitive.content
    }
}
