package io.github.danielhp95.caracole.server.http

import io.github.danielhp95.caracole.core.py.PyText

/**
 * web/parts.py: the parts of the pages the phone writes itself (MessagePage's), as markup: the library page's tiles,
 * rows and buttons, drawn from the stylesheets and the glyphs a song's card is, for a page with no script. Every text
 * and address given is escaped here; what is markup already says so. The bytes are parts.py's (the corpus's pages:
 * vectors/web/versions_routes.jsonl, harmonica_routes.jsonl, review.jsonl), the glyphs message.json's.
 */
internal object Parts {
    /** A glyph as inline SVG, a text's height unless the stylesheet sizes it, unheard: the words beside it say it. */
    fun glyph(name: String): String =
        "<svg class=\"glyph glyph-$name\" viewBox=\"0 0 24 24\" width=\"1em\" height=\"1em\" fill=\"none\" " +
            "stroke=\"currentColor\" stroke-width=\"1.8\" stroke-linecap=\"round\" stroke-linejoin=\"round\" " +
            "focusable=\"false\" aria-hidden=\"true\">" +
            MessagePage.glyphs.getValue(name).joinToString("") { "<path d=\"$it\"></path>" } + "</svg>"

    fun esc(text: String): String = PyText.escape(text)

    /** Whose song the page is about: its artist in small capitals over its title. */
    fun who(artist: String, title: String): String =
        "<div class=\"who\"><p class=\"who-by\">${esc(artist)}</p><h2>${esc(title)}</h2></div>"

    /** A sentence of the page's own, muted. */
    fun lead(text: String): String = "<p class=\"lead\">${esc(text)}</p>"

    /** A heading over what is in it (markup), [held] at the heading's end: "2 on Ultimate Guitar". */
    fun section(heading: String, vararg body: String, held: String = ""): String =
        "<section class=\"card-sect\"><div class=\"versions-head\"><p class=\"card-label\">${esc(heading)}</p>" +
            (if (held.isNotEmpty()) "<span class=\"versions-held\">${esc(held)}</span>" else "") + "</div>" +
            body.joinToString("") + "</section>"

    fun tiles(each: List<String>): String = "<div class=\"tiles\">${each.joinToString("")}</div>"

    fun tiles(vararg each: String): String = tiles(each.toList())

    /** A thing the song has, as its card draws it: a glyph in a square, its name over a muted line, and [end] (markup)
     * after them. It is a link to [href], or a button of the form it is in that sends [submit], a name and its value;
     * else it opens nothing. */
    fun tile(ico: String, name: String, said: String = "", end: String = "", href: String = "",
             submit: Pair<String, String>? = null, cls: String = ""): String {
        val words = "<span class=\"tile-ico\">${glyph(ico)}</span><span class=\"tile-words\"><span class=\"tile-name\">" +
            "${esc(name)}</span>" + (if (said.isNotEmpty()) "<span class=\"tile-from\">${esc(said)}</span>" else "") + "</span>"
        val opens = when {
            href.isNotEmpty() -> "<a class=\"tile-open\" href=\"${esc(href)}\">$words</a>"
            submit != null -> "<button class=\"tile-open\" type=\"submit\" name=\"${esc(submit.first)}\" " +
                "value=\"${esc(submit.second)}\">$words</button>"
            else -> "<div class=\"tile-open\">$words</div>"
        }
        return "<div class=\"tile${if (cls.isNotEmpty()) " $cls" else ""}\">$opens$end</div>"
    }

    /** The site a tile's thing is from, its letters in a square: with [href], a link to its page there in a new tab,
     * named [label]. */
    fun mark(letters: String, href: String = "", label: String = ""): String {
        val badge = "<span class=\"source letters\">${esc(letters)}</span>"
        if (href.startsWith("https://") || href.startsWith("http://")) {
            return "<a class=\"tile-source\" href=\"${esc(href)}\" target=\"_blank\" rel=\"noopener noreferrer\" " +
                "aria-label=\"${esc(label)}\" title=\"${esc(label)}\">$badge</a>"
        }
        return "<span class=\"tile-source\">$badge</span>"
    }

    /** The › at the end of a tile that opens a page. */
    fun to(): String = "<span class=\"tile-to\">${glyph("right")}</span>"

    /** What a tile is now, at its end, ticked: "✓ Now", "✓ Default". */
    fun state(words: String): String = "<span class=\"tile-state\">${glyph("check")}${esc(words)}</span>"

    /** The bar along a tile's foot while its request runs: how far is not known, so it only moves. */
    fun bar(): String = "<span class=\"bar\" aria-hidden=\"true\"></span>"

    fun rows(vararg each: String): String = "<div class=\"card-rows\">${each.joinToString("")}</div>"

    /** A row of a box: a glyph, its name over a muted line, › at its end where it leads somewhere (a link to [href], or
     * a button of its form that sends [submit]). */
    fun row(ico: String, name: String, said: String = "", href: String = "", submit: Pair<String, String>? = null,
            cls: String = ""): String {
        val words = "<span class=\"row-ico\">${glyph(ico)}</span><span class=\"row-name\">${esc(name)}" +
            (if (said.isNotEmpty()) "<small>${esc(said)}</small>" else "") + "</span>"
        val classes = "card-row${if (cls.isNotEmpty()) " $cls" else ""}"
        return when {
            href.isNotEmpty() -> "<a class=\"$classes\" href=\"${esc(href)}\">$words${to()}</a>"
            submit != null -> "<button class=\"$classes\" type=\"submit\" name=\"${esc(submit.first)}\" " +
                "value=\"${esc(submit.second)}\">$words${to()}</button>"
            else -> "<div class=\"$classes still\">$words</div>"
        }
    }

    /** A button as wide as the page, filled with the accent, or raised with [cls] "second", red with "danger": a link to
     * [href], else its form's. */
    fun wide(words: String, ico: String = "", href: String = "", cls: String = ""): String {
        val inner = (if (ico.isNotEmpty()) glyph(ico) else "") + esc(words)
        val classes = "wide${if (cls.isNotEmpty()) " $cls" else ""}"
        if (href.isNotEmpty()) return "<a class=\"$classes\" href=\"${esc(href)}\">$inner</a>"
        return "<button class=\"$classes\" type=\"submit\">$inner</button>"
    }

    /** A form posted to [action] with [fields], hidden, and its [body] (markup). */
    fun form(action: String, fields: List<Pair<String, String>>, vararg body: String): String =
        "<form method=\"post\" action=\"${esc(action)}\">" + fields.joinToString("") { (name, value) ->
            "<input type=\"hidden\" name=\"${esc(name)}\" value=\"${esc(value)}\">"
        } + body.joinToString("") + "</form>"

    /** The box of a request that never came to its end: failed, with the last thing it said ([last]), taken out of the
     * queue, or stopped by the server's own restart ([state], a Job's); it leads to [output], what it printed. "" for
     * any other state. */
    fun stopped(state: String, last: String, output: String): String = when (state) {
        "failed" -> rows(row("info", "It didn't work", last.ifEmpty { "See what it did" }, href = output, cls = "failed"))
        "cancelled" -> rows(row("info", "Cancelled", "It never ran"))
        "interrupted" -> rows(row("info", "Interrupted", "caracole stopped part-way", href = output))
        else -> ""
    }
}
