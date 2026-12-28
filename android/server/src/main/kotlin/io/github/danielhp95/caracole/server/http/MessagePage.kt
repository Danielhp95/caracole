package io.github.danielhp95.caracole.server.http

import io.github.danielhp95.caracole.core.py.PyText
import io.github.danielhp95.caracole.core.web.Inline
import io.github.danielhp95.caracole.server.page.LibraryAssets
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

/** A text of caracole's runtime data, on the classpath as caracole/<area>/… (:core's resource root). */
internal fun caracoleResource(name: String): String {
    val stream = MessagePage::class.java.classLoader?.getResourceAsStream(name)
        ?: throw IllegalStateException("the resource $name is missing")
    return stream.use { it.readBytes().toString(Charsets.UTF_8) }
}

/** page_icon.py's marks, from caracole/page/icon.json: the tab's icon ([link]; [scratchLink], its colour for a
 * library with a badge), the browser's /favicon.ico ([svg]) and the bar's logo ([mark]). */
object PageIcon {
    private val icons: JsonObject by lazy { Json.parseToJsonElement(caracoleResource("caracole/page/icon.json")).jsonObject }

    val link: String get() = icons.getValue("link").jsonPrimitive.content
    val scratchLink: String get() = icons.getValue("scratch_link").jsonPrimitive.content
    val svg: String get() = icons.getValue("svg").jsonPrimitive.content
    val mark: String get() = icons.getValue("mark").jsonPrimitive.content
}

/**
 * pages.py's pages, the ones the phone writes itself: one column, an × and the page's own name over it, in the look of
 * the library page's song card ([html]; its parts, Parts), and what a request came to when it is no page ([page]). Its
 * style, policy and glyphs are caracole/page/message.json's (pages.STYLESHEETS, library_assets/' files; PAGE_CSP;
 * parts.GLYPHS). The tab's title and icon name the library the phone shows, with the phone's badge ([PHONE_BADGE]).
 */
object MessagePage {
    /** The badge every page the phone writes itself names its library with (ServerControls.badge's). */
    const val PHONE_BADGE = LibraryName.PHONE_BADGE
    const val HTML = "text/html; charset=utf-8"

    private val page: JsonObject by lazy { Json.parseToJsonElement(caracoleResource("caracole/page/message.json")).jsonObject }

    /** pages.PAGE_STYLE: library_assets/' stylesheets message.json names (base.css, tiles.css and page.css). */
    val style: String by lazy {
        page.getValue("stylesheets").jsonArray.joinToString("") { LibraryAssets.file(it.jsonPrimitive.content) }
    }

    /** parts.GLYPHS: each glyph's paths by its name. */
    internal val glyphs: Map<String, List<String>> by lazy {
        page.getValue("glyphs").jsonObject.mapValues { (_, paths) -> paths.jsonArray.map { it.jsonPrimitive.content } }
    }

    /** pages.PAGE_CSP: no script, the style by its hash (message.json's `__STYLE__`), the icon inline. */
    val csp: String by lazy {
        page.getValue("csp").jsonPrimitive.content.also {
            check(it.split("__STYLE__").size == 2) { "message.json's policy names no style" }
        }.replace("__STYLE__", Inline.sha256Source(style))
    }

    /**
     * pages.message_page as the answer of [status]: [message] said plainly in the middle of the page, and where to go:
     * [link], a sheet it leads to (its address and its words), then back to the library; its data `{"error": message}`,
     * what a page's script reads in its place. A route answers one through App.message (or by throwing Refused), which
     * names the library as the App is configured to (AppConfig.libraryName, read for each page); [name]'s default, the
     * phone's badge with no library's name, names no other library.
     */
    fun page(status: Int, title: String, message: String, link: Pair<String, String>? = null,
             name: LibraryName = LibraryName.phone(null)): Response {
        val home = Parts.wide("Back to your library", href = "/", cls = if (link != null) "second" else "")
        val goes = (if (link != null) Parts.wide(link.second, "sheet", href = link.first) else "") + home
        val body = "<span class=\"msg-ico\">${Parts.glyph(if (link != null) "sheet" else "info")}</span>\n" +
            "<h1>${PyText.escape(title)}</h1>\n<p>${PyText.escape(message)}</p>\n<div class=\"wides\">$goes</div>"
        return answer(status, html(title, body, name, heading = "", main = "in msg"),
                      JsonObject(mapOf("error" to JsonPrimitive(message))))
    }

    /** A page of the phone's own ([html]) as an answer under its policy ([csp]: no script), with [data] for a page's
     * script; one with [pictures] the phone serves may show them. */
    internal fun answer(status: Int, html: String, data: JsonObject? = null, pictures: Boolean = false): Response =
        Response(status, Body.Bytes(html.toByteArray()), mutableListOf(
            "Content-Type" to HTML,
            "Content-Security-Policy" to if (pictures) csp.replace("img-src data:", "img-src 'self' data:") else csp,
        ), data)

    /** The × at a page's corner, leading to [to]. */
    internal fun close(to: String): String = "<a class=\"close\" href=\"${PyText.escape(to)}\" aria-label=\"Close\" " +
        "title=\"Close\">${Parts.glyph("close")}</a>"

    /** pages.page: a page of the phone's own: [title] its tab's, [heading] what its head says ("" for nothing), [close]
     * where its × leads, [head] more of its head (a refresh), [main] its body's class; [body], markup; [top], markup in
     * place of its head (a picture, ShareParts.hero). */
    internal fun html(title: String, body: String, name: LibraryName, heading: String = title, close: String = "/",
                      head: String = "", main: String = "in", top: String? = null): String =
        "<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n" +
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n" +
            "<meta name=\"color-scheme\" content=\"light dark\">\n<meta name=\"referrer\" content=\"same-origin\">\n" +
            "$head${name.icon()}<title>${PyText.escape(name.title(title))}</title>\n<style>$style</style>\n</head>\n" +
            "<body>\n<div class=\"own\">\n" +
            (top ?: ("<header class=\"head\">${close(close)}" +
                (if (heading.isNotEmpty()) "<h1>${PyText.escape(heading)}</h1>" else "") + name.pill() + "</header>")) +
            "\n<main class=\"$main\">\n$body\n</main>\n</div>\n</body>\n</html>\n"
}
