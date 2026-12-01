package io.github.danielhp95.caracole.server.guitar

import io.github.danielhp95.caracole.core.py.PyText
import io.github.danielhp95.caracole.core.py.PyUrl
import io.github.danielhp95.caracole.core.web.Inline
import io.github.danielhp95.caracole.server.http.LibraryName
import io.github.danielhp95.caracole.server.http.PageIcon
import io.github.danielhp95.caracole.server.http.caracoleResource
import java.util.Base64

/** alphatab.AlphaTab: the bundle as the page loads it, its file name under `/assets/alphatab/` ([href]), its bytes
 * (none for the APK's, AlphaTabBundle.installed: the app answers it from its assets), its SRI string, the CSP source
 * that allows it and the one that allows the stylesheet alphaTab adds. */
class AlphaTab(val name: String, val body: ByteArray, val integrity: String, val scriptSource: String,
               val fontFace: String) {
    val href: String get() = AlphaTabBundle.ASSETS + name
}

/**
 * web/guitar_page.py on the phone: a song's kept Guitar Pro file drawn and played by alphaTab, the page byte for byte
 * caracole serve's for the same song, file and bundle (vectors/web/guitar.jsonl).
 *
 * At its top a header as the sheet viewer's: a ‹ back to the song in the library (`/#song=<id>`), the title, the
 * artist and the file it shows, the sheet viewer as an icon when the song has one, and ⋯ (the file itself, as a
 * download, and the view); under it the tracks, then the score, and the player floating at the foot (Play and Pause as
 * the viewer's icons, Stop, the tempo). The page holds the file's bytes (base64, in a `<script type="application/octet-stream">`
 * block, which nothing runs), its stylesheet (base.css, then guitar.css) and its scripts (textab.js, then guitar.js),
 * all copied from caracole's own files at build time, and loads one thing: alphaTab's bundle, by its hash. Its policy
 * ([policy]) is that and nothing else. The files a song keeps are :core's GuitarFiles.of (inbox.guitar_files).
 *
 * A text tab (`tab.txt`, `gametab-N.txt`: :core's TextTabFiles.of) has the same page, `kind` "text": its bytes marked
 * `data-kind="text"`, which guitar.js converts with textab.js in the WebView (no Kotlin converter), its menu's "Text",
 * the file itself, and its own words where JavaScript is off.
 */
object GuitarPage {
    /** guitar_page.SHARED_STUB: the stylesheet named alphaTabStyle, whose being there keeps alphaTab from adding its
     * own shared rules (they are in guitar.css). */
    const val SHARED_STUB = "/* alphaTab's shared rules are in the page's stylesheet */"

    private val styleText: String by lazy {
        caracoleResource("caracole/library_assets/base.css") + readText(caracoleResource("caracole/web/guitar.css"))
    }
    private val scriptText: String by lazy { readText(caracoleResource("caracole/web/guitar.js")) }
    private val textabText: String by lazy { readText(caracoleResource("caracole/web/textab.js")) }

    /** guitar_page.style: BASE_STYLE, then guitar.css. */
    fun style(): String = styleText

    /** guitar_page.script: guitar.js. */
    fun script(): String = scriptText

    /** guitar_page.textab: textab.js, the converter that reads a text tab into alphaTex in the page. */
    fun textab(): String = textabText

    /** guitar_page.policy: the page's Content-Security-Policy, without the sandbox and `frame-ancestors`, which the
     * route adds. */
    fun policy(at: AlphaTab): String =
        "default-src 'none'; script-src ${at.scriptSource} ${Inline.sha256Source(textab())} " +
            "${Inline.sha256Source(script())}; " +
            "style-src ${Inline.sha256Source(style())} ${Inline.sha256Source(SHARED_STUB)} ${at.fontFace}; " +
            "img-src data:; font-src data:; worker-src blob:; base-uri 'none'; form-action 'none'"

    /**
     * guitar_page.build_page: the page for the Guitar Pro file at [path] (its library path, [label] naming it:
     * "Guitar Pro 1"), of the song [songId] ([title] by [artist]), its bytes [data]; [sheet], the library path of the
     * song's sheet viewer, when it has one; [libraryName], the library the server shows, on the file's line with its
     * badge. [kind] "text": a text tab's page (`data-kind="text"` on its bytes, its ⋯'s "Text", its own `<noscript>`
     * words).
     */
    fun build(title: String, artist: String, songId: Long, path: String, label: String, data: ByteArray, at: AlphaTab,
              sheet: String? = null, libraryName: LibraryName? = null, kind: String = "gp"): String {
        val text = kind == "text"
        val href = "/" + PyUrl.quote(path)
        val acts = if (!sheet.isNullOrEmpty()) {
            "<a class=\"gp-icon gp-sheet\" href=\"/${esc(PyUrl.quote(sheet))}\" aria-label=\"Sheet\" title=\"Sheet\">" +
                "$SHEET_GLYPH</a>\n"
        } else {
            ""
        }
        val fileLink = if (text) "<a class=\"gp-menu-item\" id=\"gp-file\" href=\"${esc(href)}\">Text</a>"
                       else "<a class=\"gp-menu-item\" id=\"gp-file\" href=\"${esc(href)}\" download>Download</a>"
        val noscript = if (text) "Turn on JavaScript to hear the tab, or open it as text."
                       else "Turn on JavaScript to see and hear the tab, or download the file."
        val name = path.substringAfterLast('/')
        val subLine = (if (artist.isNotEmpty()) "<span class=\"by\">${esc(artist)}</span> · " else "") +
            "<span class=\"file\" title=\"${esc(name)}\">${esc(label)}</span>" +
            (if (libraryName != null && (libraryName.name.isNotEmpty() || !libraryName.badge.isNullOrEmpty()))
                 " · " + libraryName.markup() else "")
        val tabTitle = libraryName?.title("$title · $label") ?: "$title · $label · caracole"
        return "<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n" +
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n" +
            "<meta name=\"color-scheme\" content=\"light dark\">\n<meta name=\"referrer\" content=\"same-origin\">\n" +
            (libraryName?.icon() ?: PageIcon.link) +
            "<title>${esc(tabTitle)}</title>\n" +
            "<style>${style()}</style>\n" +
            "<style id=\"alphaTabStyle\">$SHARED_STUB</style>\n" +
            "</head>\n<body>\n<div class=\"page gp\">\n" +
            "<header class=\"gp-head\">\n" +
            "<a class=\"gp-back\" href=\"/#song=$songId\" aria-label=\"Back to the song\" title=\"Back to the song\">‹</a>\n" +
            "<div class=\"gp-titles\"><h1>${esc(title)}</h1>\n<p class=\"gp-sub\">$subLine</p></div>\n" +
            "<nav class=\"gp-acts\" aria-label=\"This song\">\n" +
            acts +
            "<details class=\"gp-more\" id=\"gp-more\"><summary class=\"gp-icon\" aria-label=\"More\" title=\"More\">" +
            "$DOTS_GLYPH</summary>\n<div class=\"gp-menu\">\n$fileLink\n$VIEW</div></details>\n" +
            "</nav>\n</header>\n" +
            BAR +
            "<p class=\"gp-status\" id=\"gp-status\" role=\"status\">Loading alphaTab…</p>\n" +
            "<div class=\"score\" id=\"score\"></div>\n" +
            "<noscript><p class=\"gp-status\">$noscript</p></noscript>\n" +
            PILL +
            "</div>\n" +
            "<script type=\"application/octet-stream\" id=\"gp\"${if (text) " data-kind=\"text\"" else ""}>" +
            "${Base64.getEncoder().encodeToString(data)}</script>\n" +
            "<script src=\"${esc(at.href)}\" integrity=\"${esc(at.integrity)}\" crossorigin=\"anonymous\"></script>\n" +
            "<script>${textab()}</script>\n<script>${script()}</script>\n</body>\n</html>\n"
    }

    /** html.escape(text, quote=True). */
    private fun esc(text: String): String = PyText.escape(text)

    /** Path.read_text's newlines: universal, each `\r\n` and `\r` read as `\n`. */
    private fun readText(text: String): String = text.replace("\r\n", "\n").replace('\r', '\n')

    /** guitar_page.SHEET_GLYPH: the header's sheet icon. */
    private const val SHEET_GLYPH = "<svg viewBox=\"0 0 24 24\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M14 2.5H6.5A1.5 1.5 0 0 0 5 4v16" +
        "a1.5 1.5 0 0 0 1.5 1.5h11A1.5 1.5 0 0 0 19 20V7.5z\"/><path d=\"M14 2.5v5h5\"/><path d=\"M8.7 17a1.8 1.8 0 1 0 " +
        "3.6 0a1.8 1.8 0 1 0-3.6 0\"/><path d=\"M12.3 17v-6.2l2.7.9\"/></svg>"

    /** guitar_page.DOTS_GLYPH: ⋯. */
    private const val DOTS_GLYPH = "<svg class=\"dots\" viewBox=\"0 0 16 16\" aria-hidden=\"true\" focusable=\"false\">" +
        "<circle cx=\"3\" cy=\"8\" r=\"1.5\"/><circle cx=\"8\" cy=\"8\" r=\"1.5\"/><circle cx=\"13\" cy=\"8\" r=\"1.5\"/></svg>"

    /** guitar_page._VIEW: Tab only or Score and tab, in ⋯. */
    private const val VIEW = """<fieldset class="view" id="view"><legend class="gp-menu-head">Show</legend>
<label><input type="radio" name="view" value="tab"><span>Tab only</span></label>
<label><input type="radio" name="view" value="score"><span>Score and tab</span></label></fieldset>
"""

    /** guitar_page._BAR: the row of tracks. */
    private const val BAR = """<div class="gp-bar" id="gp-bar">
<div class="gp-tracks" id="tracks" role="group" aria-label="Tracks" hidden></div>
</div>
"""

    /** guitar_page._PILL: the player at the foot, Play (Pause), Stop and the tempo. */
    private const val PILL = """<div class="gp-pill" id="gp-pill" role="toolbar" aria-label="Playback">
<button type="button" class="gp-go" id="play" aria-label="Play" title="Play" disabled><svg class="i-play" viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 2.4v11.2c0 .6.7 1 1.2.6l8.8-5.6a.7.7 0 0 0 0-1.2L5.7 1.8c-.5-.4-1.2 0-1.2.6z"/></svg><svg class="i-pause" viewBox="0 0 16 16" aria-hidden="true"><rect x="3" y="2" width="3.6" height="12" rx="1"/><rect x="9.4" y="2" width="3.6" height="12" rx="1"/></svg></button>
<button type="button" class="gp-icon" id="stop" aria-label="Stop" title="Stop: back to the start" disabled><svg viewBox="0 0 16 16" aria-hidden="true"><rect x="3.5" y="3.5" width="9" height="9" rx="1.5"/></svg></button>
<label class="tempo" for="tempo"><span class="visually-hidden">Tempo</span><input type="range" id="tempo" min="50" max="125" step="5" value="100" title="Tempo">
<output id="tempo-now" for="tempo">100%</output></label>
</div>
"""
}
