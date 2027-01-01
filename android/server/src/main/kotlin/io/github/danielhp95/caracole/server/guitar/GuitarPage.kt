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
 * artist and the file it shows on one line (no library's name: the tab's title and icon say it), and the sheet viewer
 * as an icon when the song has one; then the score, and one bar at the foot in the sheet viewer's form: Play (Pause
 * while it plays), Tempo (Count-in and Metronome beside it), Tracks (a sheet of them; from 1200 px the bar is one row
 * holding the slider and the chips), Loop, which guitar.js adds as it does the clicks, View (Tab only or Score and
 * tab) and More, which opens Settings (the tab's size and the theme, kept in the page's
 * address; the file itself, as a download, and Back to the start). The page holds the file's bytes (base64, in a
 * `<script type="application/octet-stream">` block, which nothing runs), its stylesheet (base.css, theme.css, then guitar.css)
 * and its scripts ([THEME_HEAD] in its head, then textab.js and guitar.js), all copied from caracole's own files at
 * build time, and loads one thing: alphaTab's bundle, by its hash. Its policy ([policy]) is that and nothing else. The
 * files a song keeps are :core's GuitarFiles.of (inbox.guitar_files).
 *
 * A text tab (`tab.txt`, `gametab-N.txt`: :core's TextTabFiles.of) has the same page, `kind` "text": its bytes marked
 * `data-kind="text"`, which guitar.js converts with textab.js in the WebView (no Kotlin converter), Settings' "Text",
 * the file itself, and its own words where JavaScript is off.
 */
object GuitarPage {
    /** guitar_page.SHARED_STUB: the stylesheet named alphaTabStyle, whose being there keeps alphaTab from adding its
     * own shared rules (they are in guitar.css). */
    const val SHARED_STUB = "/* alphaTab's shared rules are in the page's stylesheet */"

    /** guitar_page.THEME_HEAD: the head's one script, which puts the theme the address names (`#theme=light` or
     * `dark`) on `<html data-theme>` before the body is drawn. */
    const val THEME_HEAD = """(()=>{try{const t=new URLSearchParams(location.hash.slice(1)).get("theme");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t;}catch(e){}})();"""

    private val styleText: String by lazy {
        caracoleResource("caracole/library_assets/base.css") + themeStyle() +
            readText(caracoleResource("caracole/web/guitar.css"))
    }
    private val scriptText: String by lazy { readText(caracoleResource("caracole/web/guitar.js")) }
    private val textabText: String by lazy { readText(caracoleResource("caracole/web/textab.js")) }

    /** guitar_page.theme_style: theme.css, base.css's two palettes for the theme [THEME_HEAD] sets. */
    fun themeStyle(): String = readText(caracoleResource("caracole/web/theme.css"))

    /** guitar_page.style: BASE_STYLE, theme.css, then guitar.css. */
    fun style(): String = styleText

    /** guitar_page.script: guitar.js. */
    fun script(): String = scriptText

    /** guitar_page.textab: textab.js, the converter that reads a text tab into alphaTex in the page. */
    fun textab(): String = textabText

    /** guitar_page.policy: the page's Content-Security-Policy, without the sandbox and `frame-ancestors`, which the
     * route adds. */
    fun policy(at: AlphaTab): String =
        "default-src 'none'; script-src ${at.scriptSource} ${Inline.sha256Source(THEME_HEAD)} " +
            "${Inline.sha256Source(textab())} ${Inline.sha256Source(script())}; " +
            "style-src ${Inline.sha256Source(style())} ${Inline.sha256Source(SHARED_STUB)} ${at.fontFace}; " +
            "img-src data:; font-src data:; worker-src blob:; base-uri 'none'; form-action 'none'"

    /**
     * guitar_page.build_page: the page for the Guitar Pro file at [path] (its library path, [label] naming it:
     * "Guitar Pro 1"), of the song [songId] ([title] by [artist]), its bytes [data]; [sheet], the library path of the
     * song's sheet viewer, when it has one; [libraryName], the library the server shows, in the tab's title and icon
     * alone. [kind] "text": a text tab's page (`data-kind="text"` on its bytes, More's "Text", its own `<noscript>`
     * words). [tempo], the song's tempo its sheets state (GuitarRoutes.songTempo), as `data-tempo="N"` on the bytes,
     * which guitar.js hands textab.js for a tab that states none; the page is the same without it.
     */
    fun build(title: String, artist: String, songId: Long, path: String, label: String, data: ByteArray, at: AlphaTab,
              sheet: String? = null, libraryName: LibraryName? = null, kind: String = "gp",
              tempo: Int? = null): String {
        val text = kind == "text"
        val href = "/" + PyUrl.quote(path)
        // The head's one action, the sheet viewer as an icon, where the song has one (More is in the bar).
        val acts = if (!sheet.isNullOrEmpty()) {
            "<nav class=\"gp-acts\" aria-label=\"This song\">\n" +
                "<a class=\"gp-icon gp-sheet\" href=\"/${esc(PyUrl.quote(sheet))}\" aria-label=\"Sheet\" title=\"Sheet\">" +
                "$SHEET_GLYPH</a>\n</nav>\n"
        } else {
            ""
        }
        val fileLink = if (text) "<a class=\"gp-menu-item\" id=\"gp-file\" href=\"${esc(href)}\">Text</a>"
                       else "<a class=\"gp-menu-item\" id=\"gp-file\" href=\"${esc(href)}\" download>Download</a>"
        val noscript = if (text) "Turn on JavaScript to hear the tab, or open it as text."
                       else "Turn on JavaScript to see and hear the tab, or download the file."
        val name = path.substringAfterLast('/')
        // The artist and the file, one "·" between them (none without an artist), on one line: no library's name,
        // which the tab's title and icon say.
        val subLine = (if (artist.isNotEmpty())
                           "<span class=\"by\">${esc(artist)}</span><span class=\"sep\" aria-hidden=\"true\">·</span>"
                       else "") +
            "<span class=\"file\" title=\"${esc(name)}\">${esc(label)}</span>"
        val tabTitle = libraryName?.title("$title · $label") ?: "$title · $label · caracole"
        return "<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n" +
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n" +
            "<meta name=\"color-scheme\" content=\"light dark\">\n<meta name=\"referrer\" content=\"same-origin\">\n" +
            (libraryName?.icon() ?: PageIcon.link) +
            "<title>${esc(tabTitle)}</title>\n" +
            "<style>${style()}</style>\n" +
            "<style id=\"alphaTabStyle\">$SHARED_STUB</style>\n" +
            "<script>$THEME_HEAD</script>\n" +
            "</head>\n<body>\n<div class=\"page gp\">\n" +
            "<header class=\"gp-head\">\n" +
            "<a class=\"gp-back\" href=\"/#song=$songId\" aria-label=\"Back to the song\" title=\"Back to the song\">‹</a>\n" +
            "<div class=\"gp-titles\"><h1>${esc(title)}</h1>\n<p class=\"gp-sub\">$subLine</p></div>\n" +
            acts +
            "</header>\n" +
            "<p class=\"gp-status\" id=\"gp-status\" role=\"status\">Loading alphaTab</p>\n" +
            "<div class=\"score\" id=\"score\"></div>\n" +
            "<noscript><p class=\"gp-status\">$noscript</p></noscript>\n" +
            FOOT_HEAD + fileLink + FOOT_TAIL +
            "</div>\n" +
            "<script type=\"application/octet-stream\" id=\"gp\"${if (text) " data-kind=\"text\"" else ""}" +
            "${if (tempo != null) " data-tempo=\"$tempo\"" else ""}>" +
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

    /** guitar_page._VIEW: Tab only or Score and tab, in View. */
    private const val VIEW = """<fieldset class="view" id="view"><legend class="gp-menu-head">Show</legend>
<label><input type="radio" name="view" value="tab"><span>Tab only</span></label>
<label><input type="radio" name="view" value="score"><span>Score and tab</span></label></fieldset>
"""

    /** guitar_page._FOOT_HEAD: the bar at the foot, in the sheet viewer's form: Play, Tempo (its value, and the
     * slider with its word and "96 bpm · 100%"), the tracks' chips and Tracks, View, and More, its Settings (Text: the
     * tab's size and the theme; File) up to the file's link, which [build] writes before [FOOT_TAIL]. */
    private const val FOOT_HEAD = """<div class="gp-foot" id="gp-foot" role="region" aria-label="Player">
<div class="gp-foot-in">
<button type="button" class="gp-tool gp-play" id="play" title="Play" disabled><span class="gp-disc"><svg class="i-play" viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 2.4v11.2c0 .6.7 1 1.2.6l8.8-5.6a.7.7 0 0 0 0-1.2L5.7 1.8c-.5-.4-1.2 0-1.2.6z"/></svg><svg class="i-pause" viewBox="0 0 16 16" aria-hidden="true"><rect x="3" y="2" width="3.6" height="12" rx="1"/><rect x="9.4" y="2" width="3.6" height="12" rx="1"/></svg></span><span class="gp-w">Play</span></button>
<div class="gp-tempo" id="tempo-box">
<button type="button" class="gp-tool" id="tempo-open" title="Tempo: 100%" aria-expanded="false" aria-controls="tempo-panel"><span class="gp-val" id="tempo-val" aria-hidden="true">100%</span><span class="gp-w">Tempo</span></button>
<div class="gp-panel" id="tempo-panel"><label class="tempo" for="tempo"><span class="gp-tempo-w" id="tempo-w">Tempo</span><input type="range" id="tempo" min="50" max="125" step="5" value="100" title="Tempo" aria-labelledby="tempo-w">
<output id="tempo-now" for="tempo"><span id="tempo-bpm"></span><span id="tempo-pct">100%</span></output></label></div>
</div>
<div class="gp-tracks" id="tracks" role="group" aria-label="Tracks" hidden></div>
<button type="button" class="gp-tool" id="tracks-open" aria-haspopup="dialog" aria-expanded="false" aria-controls="tracks-sheet" hidden><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2 3.25h12v1.5H2zM2 7.25h12v1.5H2zM2 11.25h12v1.5H2z"/></svg><span class="gp-w">Tracks</span></button>
<details class="gp-pop" id="gp-view"><summary class="gp-tool"><svg viewBox="0 0 16 16" aria-hidden="true"><path fill-rule="evenodd" d="M3 1.5h10A1.5 1.5 0 0 1 14.5 3v10a1.5 1.5 0 0 1-1.5 1.5H3A1.5 1.5 0 0 1 1.5 13V3A1.5 1.5 0 0 1 3 1.5zM3 3v10h10V3zM4.5 5h7v1h-7zm0 2.5h7v1h-7zm0 2.5h7v1h-7z"/></svg><span class="gp-w">View</span></summary>
<div class="gp-menu">
""" + VIEW + """</div></details>
<details class="gp-pop gp-more" id="gp-more"><summary class="gp-tool"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="2.5" cy="8" r="1.6"/><circle cx="8" cy="8" r="1.6"/><circle cx="13.5" cy="8" r="1.6"/></svg><span class="gp-w">More</span></summary>
<section class="gp-settings" id="gp-settings" aria-labelledby="gp-settings-title">
<header class="gp-settings-head"><h2 id="gp-settings-title">Settings</h2><button type="button" class="gp-x" id="gp-settings-x" aria-label="Close" title="Close">×</button></header>
<div class="gp-set" role="group" aria-labelledby="gp-set-text"><h3 class="gp-set-head" id="gp-set-text">Text</h3><div class="gp-text-line">
<span class="gp-size" role="group" aria-label="Tab size"><button type="button" id="smaller" aria-label="Smaller tab" aria-disabled="false">A−</button><output id="size-now">100%</output><button type="button" id="bigger" aria-label="Bigger tab" aria-disabled="false">A+</button></span>
<span class="gp-seg" id="theme" role="group" aria-label="Theme"><button type="button" id="theme-auto" aria-pressed="true">Auto</button><button type="button" id="theme-light" aria-pressed="false">Light</button><button type="button" id="theme-dark" aria-pressed="false">Dark</button></span>
</div></div>
<div class="gp-set" role="group" aria-labelledby="gp-set-file"><h3 class="gp-set-head" id="gp-set-file">File</h3>
"""

    /** guitar_page._FOOT_TAIL: Settings' Back to the start, and the bar's end. */
    private const val FOOT_TAIL = """
<button type="button" class="gp-menu-item" id="stop" disabled>Back to the start</button>
</div>
</section></details>
</div>
</div>
"""
}
