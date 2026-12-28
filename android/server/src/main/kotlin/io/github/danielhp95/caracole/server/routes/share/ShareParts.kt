package io.github.danielhp95.caracole.server.routes.share

import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.server.http.MessagePage
import io.github.danielhp95.caracole.server.http.Parts

/**
 * The picture at the head of what was shared, as wide as the page: a video's thumbnail, its [title] over its foot and a
 * ▶ that opens it ([href]); a song's cover, itself again behind it, out of focus; an artist's photo. [src]: where the
 * phone serves it (SharePictures), null where none may be asked for: the shape it has is drawn alone, as it is until the
 * picture comes.
 */
internal data class Hero(val kind: Kind, val src: String?, val title: String = "", val href: String = "") {
    enum class Kind { VIDEO, COVER, PHOTO }
}

/** The parts the pages of what an app shared alone draw (Parts has the ones every page of the phone's own does): the
 * picture at their head, a tile that opens what it holds, a box that opens from its one row, a name to type. */
internal object ShareParts {
    /** The page's head as its picture ([MessagePage.html]'s `top`): × at its corner, to [close]; [heading], what the head
     * would have said, for a screen reader. */
    fun hero(h: Hero, heading: String, close: String): String {
        val img = { cls: String -> h.src?.let { "<img class=\"$cls\" src=\"${Parts.esc(it)}\" alt=\"\" loading=\"lazy\">" }.orEmpty() }
        val shown = when (h.kind) {
            Hero.Kind.VIDEO -> img("hero-img") + "<a class=\"hero-play\" href=\"${Parts.esc(h.href)}\" target=\"_blank\" " +
                "rel=\"noopener noreferrer\" aria-label=\"Watch it on YouTube\" title=\"Watch it on YouTube\">${Parts.glyph("play")}</a>" +
                (if (h.title.isNotEmpty()) "<p class=\"hero-title\">${Parts.esc(h.title)}</p>" else "")
            Hero.Kind.COVER -> img("hero-img behind") + "<span class=\"hero-art\">${Parts.glyph("note")}${img("hero-img")}</span>"
            Hero.Kind.PHOTO -> "<span class=\"hero-who\">${Parts.glyph("person")}</span>${img("hero-img")}"
        }
        return "<header class=\"hero ${Py.asciiLower(h.kind.name)}\">${MessagePage.close(close)}" +
            "<h1 class=\"visually-hidden\">${Parts.esc(heading)}</h1>$shown</header>"
    }

    /** An artist, as [Parts.who] says a song. */
    fun artist(name: String): String =
        "<div class=\"who\"><p class=\"who-kind\">Artist</p><h2>${Parts.esc(name)}</h2></div>"

    /** A heading alone, where the page can't say whose song it is. */
    fun heading(words: String): String = "<div class=\"who\"><h2>${Parts.esc(words)}</h2></div>"

    /** The marks of the [sites] a tile's things are on. */
    fun marks(sites: List<Site>): String = if (sites.isEmpty()) "" else "<span class=\"tile-source\">" +
        sites.joinToString("") { "<span class=\"source letters\">${it.letters}</span>" } + "</span>"

    /** What the sites have of the song [l] of one kind [k], as its card's tile: one version, its page there and its Fetch
     * at the tile's end; several, the tile opens on them, a row each; a site's one page, the tile a link to it. */
    fun kind(k: SiteKind, l: SongLine, csrf: String): String {
        val page = k.page
        if (page != null) {
            return "<div class=\"tile\"><a class=\"tile-open\" href=\"${Parts.esc(page.url)}\" target=\"_blank\" " +
                "rel=\"noopener noreferrer\">${words(k.glyph, k.name, k.said)}</a>${marks(k.sites)}<span class=\"tile-ends\">" +
                "<span class=\"away\">${Parts.glyph("away")}</span></span></div>"
        }
        val one = k.versions.singleOrNull()
        if (one != null) {
            val said = listOf(k.said, one.note.takeIf { it != k.said }.orEmpty()).filter { it.isNotEmpty() }.joinToString(" · ")
            return "<div class=\"tile\"><div class=\"tile-open\">${words(k.glyph, k.name, said)}</div>${marks(k.sites)}" +
                "<div class=\"tile-ends\">${ends(one, l, csrf)}</div></div>"
        }
        val rows = k.versions.joinToString("") { v ->
            "<li class=\"vrow site-row\"><span class=\"vmark\"><span class=\"source letters\">${v.site.letters}</span></span>" +
                "<div class=\"vmain\"><span class=\"ver\">${Parts.esc(v.name)}</span>" +
                (if (v.note.isNotEmpty()) "<span class=\"note\">${Parts.esc(v.note)}</span>" else "") +
                "</div><div class=\"vbtns\">${ends(v, l, csrf)}</div></li>"
        }
        return "<details class=\"tile-fold\"><summary class=\"tile folds\"><span class=\"tile-open\">" +
            "${words(k.glyph, k.name, k.said)}</span>${marks(k.sites)}</summary>" +
            "<div class=\"drawer\"><ol class=\"vrows\">$rows</ol></div></details>"
    }

    /** A version's own: its page on its site, in a new tab, and the Fetch that keeps it. */
    private fun ends(v: SiteVersion, l: SongLine, csrf: String): String {
        val song = "${l.title} by ${l.artist}"
        val away = if (!v.url.startsWith("https://")) "" else
            "<a class=\"away\" href=\"${Parts.esc(v.url)}\" target=\"_blank\" rel=\"noopener noreferrer\" " +
                "aria-label=\"${Parts.esc("${v.name} of $song on ${v.site.shown}")}\">${Parts.glyph("away")}</a>"
        if (v.pick == null) return away
        return away + Parts.form("/lookup", listOf("csrf" to csrf) + l.pick(v),
                                 "<button class=\"btn\" type=\"submit\" aria-label=\"${Parts.esc("Fetch ${v.name} of $song from ${v.site.shown}")}\">Fetch</button>")
    }

    /** A tile's own words, [Parts.tile]'s. */
    private fun words(glyph: String, name: String, said: String): String =
        "<span class=\"tile-ico\">${Parts.glyph(glyph)}</span><span class=\"tile-words\"><span class=\"tile-name\">" +
            "${Parts.esc(name)}</span><span class=\"tile-from\">${Parts.esc(said)}</span></span>"

    /** A song of a list, its tile a link to [href]: [said] of it, the sites that have it and, at its end, [end], its ⬇,
     * else ›. */
    fun song(l: SongLine, said: String, href: String, end: String = "", sites: List<Site> = l.sites): String =
        Parts.tile(l.kinds.firstOrNull()?.glyph ?: "sheet", l.title, said, marks(sites) + end.ifEmpty { Parts.to() }, href)

    /** A tile's ⬇: [l] fetched. */
    fun get(l: SongLine, csrf: String): String = Parts.form("/lookup", listOf("csrf" to csrf) + l.pick(),
        "<button class=\"tile-get\" type=\"submit\" aria-label=\"${Parts.esc("Fetch ${l.title} by ${l.artist}")}\">" +
            "${Parts.glyph("download")}</button>")

    /** A box of one row, [name], that opens on its [body] (markup). */
    fun fold(ico: String, name: String, vararg body: String): String =
        "<details class=\"card-rows fold\"><summary class=\"card-row\"><span class=\"row-ico\">${Parts.glyph(ico)}</span>" +
            "<span class=\"row-name\">${Parts.esc(name)}</span></summary><div class=\"fold-in\">${body.joinToString("")}</div></details>"

    /** A name to type, over what it is. */
    fun field(label: String, name: String, value: String, capitals: String, required: Boolean = false): String =
        "<label class=\"f\">$label <input name=\"$name\" value=\"${Parts.esc(value)}\"${if (required) " required" else ""} " +
            "autocomplete=\"off\" autocapitalize=\"$capitals\"></label>"
}
