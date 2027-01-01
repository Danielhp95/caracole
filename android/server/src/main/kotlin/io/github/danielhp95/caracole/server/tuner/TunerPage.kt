package io.github.danielhp95.caracole.server.tuner

import io.github.danielhp95.caracole.core.py.PyText
import io.github.danielhp95.caracole.core.web.Inline
import io.github.danielhp95.caracole.server.guitar.GuitarPage
import io.github.danielhp95.caracole.server.http.LibraryName
import io.github.danielhp95.caracole.server.http.MessagePage
import io.github.danielhp95.caracole.server.http.caracoleResource

/**
 * web/tuner_page.py on the phone: the tuner a sheet's bar opens, a chromatic one that hears the phone's microphone in
 * the WebView, the page byte for byte caracole serve's for the same library (vectors/web/tuner.jsonl).
 *
 * tuner.html with its blanks filled: the style caracole serve's own pages share (MessagePage's), theme.css and
 * tuner.css, and its scripts (GuitarPage's THEME_HEAD, tuner_pitch.js, what it hears, and tuner.js, the rest), all
 * copied from caracole's own files at build time. Nothing of the library is in it but its name, in its title, and its
 * policy ([policy]) allows it those and its icon alone. The microphone is the app's to give (MainActivity), to this page
 * and no other.
 */
object TunerPage {
    private fun read(name: String): String =
        caracoleResource("caracole/web/$name").replace("\r\n", "\n").replace('\r', '\n')

    private val styleText: String by lazy { MessagePage.style + GuitarPage.themeStyle() + read("tuner.css") }
    private val pitchText: String by lazy { read("tuner_pitch.js") }
    private val scriptText: String by lazy { read("tuner.js") }

    /** tuner_page.style: PAGE_STYLE, theme.css, then tuner.css. */
    fun style(): String = styleText

    /** tuner_page.scripts: tuner_pitch.js and tuner.js. */
    fun scripts(): Pair<String, String> = pitchText to scriptText

    /** tuner_page.policy: the page's Content-Security-Policy, without `frame-ancestors`, which the route adds. */
    fun policy(): String {
        val allowed = listOf(GuitarPage.THEME_HEAD, pitchText, scriptText).joinToString(" ") { Inline.sha256Source(it) }
        return "default-src 'none'; script-src $allowed; style-src ${Inline.sha256Source(style())}; img-src data:; " +
            "base-uri 'none'; form-action 'none'"
    }

    /** tuner_page.build_page: the page for the library [libraryName] names; its title goes in last, as a library may be
     * called anything. */
    fun build(libraryName: LibraryName): String =
        read("tuner.html").replace("__ICON__", libraryName.icon()).replace("__STYLE__", style())
            .replace("__THEME__", GuitarPage.THEME_HEAD).replace("__PITCH__", pitchText).replace("__SCRIPT__", scriptText)
            .replace("__TITLE__", PyText.escape(libraryName.title("Tuner")))
}
