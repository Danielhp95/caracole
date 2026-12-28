package io.github.danielhp95.caracole.server.routes.share

import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.names.SongNames
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.py.PyUrl
import io.github.danielhp95.caracole.core.share.ShareLinks
import io.github.danielhp95.caracole.server.http.LibraryName
import io.github.danielhp95.caracole.server.http.MessagePage
import io.github.danielhp95.caracole.server.http.Parts
import io.github.danielhp95.caracole.server.http.Response
import io.github.danielhp95.caracole.server.routes.search.SearchQuery

/**
 * What the page of what an app shared shows ([SharePage]): the app that shared it ([app], null for one caracole doesn't
 * know), what it sent ([sent], each extra's text, for the owner to see), and what that names:
 *
 * - an **artist** ([artist]: their name, and what the phone's catalogues hold of theirs);
 * - else a **song** ([names], read_names' or the ones typed): the best match ([best]) and the others ([others]);
 * - else neither: the text that may name a song ([said], whose artist caracole can't tell), or the link alone ([link]).
 *
 * [typed]: the names were typed, over the app's; [read]: what the link's service said of it, asked once (ShareLinks; null
 * for a link of no service caracole asks, or none); [unread]: the service of a link the page didn't ask by itself and the
 * cache doesn't answer (another site sent the page), and [fields], the share's own fields, which Read the link posts
 * again; [note]: what the phone couldn't search; [hero]: the picture at its head. For a YouTube video shared ([video]:
 * its plain address, kept as the names are typed again), whether its sheet may be made from it ([fromVideo]).
 */
internal data class ShareView(
    val app: String?, val sent: List<Pair<String, String>> = emptyList(), val link: String? = null, val typed: Boolean = false,
    val read: ShareLinks.Read? = null, val unread: ShareLinks.Service? = null, val fields: List<Pair<String, String>> = emptyList(),
    val artist: SharedArtist? = null, val names: Pair<String, String>? = null, val said: String? = null,
    val best: SongLine? = null, val others: List<SongLine> = emptyList(), val note: String? = null,
    val video: String? = null, val fromVideo: FromVideo? = null, val hero: Hero? = null,
)

/** An artist shared: their [name], as the share has it, their most tabbed [songs], how many songs of theirs the phone's
 * catalogues hold in all ([held]), on which [sites], and songs of theirs in your library that aren't among those
 * ([yours]), of the [mine] it has. */
internal data class SharedArtist(val name: String, val songs: List<SongLine>, val held: Long, val sites: List<Site>,
                                 val yours: List<SongLine> = emptyList(), val mine: Int = 0)

/**
 * A sheet from the YouTube video shared (the phone-youtube design's §5.2): [why] null where this phone makes one for
 * the song named (YouTubeRoutes.whyNotFromVideo: the route ready, a song not ignored, no audio of its own), else the one
 * hint the page says in its place; [first] where no site has the song's sheet, so that making it from this video is the
 * page's main button and Fetch comes second.
 */
internal data class FromVideo(val why: String?, val first: Boolean)

/**
 * The page of a song or an artist shared to the app (ShareRoutes' `GET /share`), a page of the phone's own
 * (MessagePage: no script, its style by its hash, forms to the server alone) in the look the owner picked on 2026-12-28:
 * the same for every app that shares, its picture at its head where it has one ([Hero]).
 *
 * **A song**: whose it is and its title; then what to do, as wide as the page, the likeliest filled: Open its sheet (a
 * song of yours that has one), Fetch its sheet (POST /lookup, the library page's own, with the form token), Make it from
 * this video for a YouTube video shared (POST /request with `youtube`, the library page's request form's own: nothing
 * downloaded before the owner presses it); what the sites have of it, a tile a kind, each version there to open or to
 * fetch; and, behind Not this song?, the other matches, the names to type again (`GET /share`) and what the app sent.
 *
 * **An artist**: their name, See all their songs (the library page's search for them), their most tabbed songs, each a
 * page like the above and its own ⬇, and Not this artist?.
 *
 * **Neither**: what the share said, in a line, and the names to type; for a link the page didn't ask its service of by
 * itself, Read the link (POST /share, with the form token).
 *
 * Its × ([CANCEL]) leaves the share, as the app takes it.
 */
internal object SharePage {
    const val PATH = "/share"
    const val CANCEL = "/share/cancel"

    fun page(v: ShareView, csrf: String, name: LibraryName): Response {
        val title = v.app?.let { "Shared from $it" } ?: "Shared with caracole"
        val names = v.names
        val body = when {
            v.unread != null -> unread(v, v.unread, csrf)
            v.artist != null -> artist(v, v.artist, csrf)
            names != null -> song(v, names, csrf)
            else -> neither(v)
        }
        return MessagePage.answer(200, MessagePage.html(title, body.joinToString("\n"), name, close = CANCEL,
                                                        top = v.hero?.let { ShareParts.hero(it, title, CANCEL) }), pictures = true)
    }

    // --- a song --------------------------------------------------------------------------------------------------

    private fun song(v: ShareView, names: Pair<String, String>, csrf: String): List<String> = buildList {
        val best = v.best
        add(Parts.who(names.first, names.second))
        when {
            best == null -> add(Parts.lead(NOT_HERE))
            best.songId != null && !best.held -> add(Parts.lead(WANTED))
        }
        if (best != null && Normalize.identityKey(best.artist, best.title) != Normalize.identityKey(names.first, names.second)) {
            add(Parts.lead("Best match: ${dashed(best.artist to best.title)}."))
        }
        add(wides(whatToDo(v, names, csrf)))
        v.fromVideo?.why?.let { add(Parts.lead(it)) }
        val kinds = best?.kinds.orEmpty()
        if (kinds.isNotEmpty()) {
            add(Parts.section("What the sites have", Parts.tiles(kinds.map { ShareParts.kind(it, best!!, csrf) }),
                              held = "${"%,d".format(java.util.Locale.ROOT, best!!.count)} on ${Site.said(best.sites)}"))
        }
        if (best == null && v.others.isNotEmpty()) add(others(v, "Maybe one of these"))
        v.note?.let { add(Parts.lead(it)) }
        add(ShareParts.fold("pencil", "Not this song?", if (best != null && v.others.isNotEmpty()) others(v, "Other matches") else "",
                            typing(v, names.first, names.second, "Search again", second = true), sent(v)))
    }

    /** What to do with the song, the likeliest first and filled. */
    private fun whatToDo(v: ShareView, names: Pair<String, String>, csrf: String): List<(String) -> String> {
        val best = v.best
        val fetch = { cls: String ->
            val fields = best?.pick() ?: listOf("artist" to names.first, "title" to names.second)
            Parts.form("/lookup", listOf("csrf" to csrf) + fields,
                       Parts.wide(if (best?.held == true) "Fetch it again" else "Fetch its sheet", "download", cls = cls))
        }
        val make = v.fromVideo?.takeIf { it.why == null }?.let {
            { cls: String ->
                val song = best?.yours() ?: listOf("artist" to names.first, "title" to names.second)
                Parts.form("/request", listOf("csrf" to csrf) + song + ("youtube" to v.video.orEmpty()),
                           Parts.wide(MAKE, "play", cls = cls))
            }
        }
        val open = best?.takeIf { it.held }?.open()
        return when {
            open != null -> listOfNotNull({ cls: String -> Parts.wide("Open its sheet", "sheet", href = open, cls = cls) }, make, fetch)
            make != null && v.fromVideo.first -> listOf(make, fetch)
            else -> listOfNotNull(fetch, make)
        }
    }

    /** The first of [buttons] filled, the others raised, each as wide as the page. */
    private fun wides(buttons: List<(String) -> String>): String =
        "<div class=\"wides\">" + buttons.mapIndexed { n, b -> b(if (n == 0) "" else "second") }.joinToString("") + "</div>"

    /** Other [songs] the text may name, each a page like this one. */
    private fun others(v: ShareView, heading: String, songs: List<SongLine> = v.others): String = Parts.section(heading, Parts.tiles(songs.map { l ->
        ShareParts.song(l, listOf(l.artist, if (l.held) YOURS else said(l)).filter { it.isNotEmpty() }.joinToString(" · "),
                        at(l.artist, l.title, v))
    }))

    private fun said(l: SongLine): String = if (l.count > 0) many(l.count, "version") else ""

    // --- an artist -----------------------------------------------------------------------------------------------

    private fun artist(v: ShareView, a: SharedArtist, csrf: String): List<String> = buildList {
        add(ShareParts.artist(a.name))
        val none = a.songs.isEmpty() && a.yours.isEmpty()
        if (none) add(Parts.lead(NONE_OF_THEIRS))
        if (!SearchQuery.short(a.name)) {  // else the library's search takes no such name
            add(Parts.wide(if (none) "Search for them" else "See all their songs", "search",
                           href = "/#q=${PyUrl.quote(a.name, safe = "")}&all=1"))
        }
        if (a.yours.isNotEmpty()) {
            add(Parts.section(YOURS, Parts.tiles(a.yours.map { l ->
                ShareParts.song(l, if (l.held) "" else NO_SHEET, l.open()!!, sites = emptyList())
            }), held = many(a.mine.toLong(), "song")))
        }
        if (a.songs.isNotEmpty()) {
            add(Parts.section("Their most tabbed", Parts.tiles(a.songs.map { l ->
                val open = if (l.held) l.open() else null
                if (open != null) ShareParts.song(l, YOURS, open, sites = emptyList())
                else ShareParts.song(l, said(l), at(l.artist, l.title, v), ShareParts.get(l, csrf))
            }), held = "${"%,d".format(java.util.Locale.ROOT, a.held)} on ${Site.said(a.sites)}"))
        }
        v.note?.let { add(Parts.lead(it)) }
        add(ShareParts.fold("pencil", "Not this artist?", typing(v, a.name, "", "Search again", second = true), sent(v)))
    }

    // --- neither ------------------------------------------------------------------------------------------------

    /** A link shared alone the page didn't ask its service of by itself: Read the link, the share posted again with the
     * form token, which asks once. */
    private fun unread(v: ShareView, service: ShareLinks.Service, csrf: String): List<String> = listOf(
        ShareParts.heading("What is it?"),
        Parts.lead("${sender(v)} shared a link alone. One request to ${service.name} says what it is."),
        Parts.form(PATH, listOf("csrf" to csrf) + v.fields, Parts.wide("Read the link", "search")),
        sent(v),
    )

    /** What the share said that names no song caracole can tell, and the names to type. */
    private fun neither(v: ShareView): List<String> = buildList {
        val read = v.read
        val heading = v.said?.takeIf { it.isNotEmpty() }
        add(ShareParts.heading(heading ?: if (read is ShareLinks.Read.NotRead) "Couldn't read the link" else "Which song?"))
        add(Parts.lead(when {
            heading != null -> "caracole can't tell whose song it is. Type its artist."
            read is ShareLinks.Read.NoSong -> "${sentence(read.why)}. Type the artist and the title."
            read is ShareLinks.Read.NotRead -> "${sentence(read.why)}. Type the artist and the title, or share it again later."
            v.link != null -> "${sender(v)} shared a link that names no song, and caracole doesn't ask " +
                "${v.app ?: "its site"} what it is. Type the artist and the title."
            v.typed -> "Type the artist and the title."
            else -> "Nothing shared names a song. Type the artist and the title."
        }))
        add(typing(v, "", heading?.let { SongNames.clean(it).ifEmpty { it } }.orEmpty(), "Search", second = false))
        val maybe = listOfNotNull(v.best) + v.others
        if (maybe.isNotEmpty()) add(others(v, "Maybe one of these", maybe))
        v.fromVideo?.why?.let { add(Parts.lead(it)) }
        v.note?.let { add(Parts.lead(it)) }
        add(sent(v))
    }

    // --- parts ----------------------------------------------------------------------------------------------------

    /** The names, typed again and searched again (`GET /share`), the app and the video kept with them. */
    private fun typing(v: ShareView, artist: String, title: String, button: String, second: Boolean): String {
        val kept = listOfNotNull(v.app?.let { "app" to it }, v.video?.let { "youtube" to it })
        return "<form method=\"get\" action=\"$PATH\">" + kept.joinToString("") { (name, value) ->
            "<input type=\"hidden\" name=\"$name\" value=\"${Parts.esc(value)}\">"
        } + ShareParts.field("Artist", "artist", artist, "words") + ShareParts.field("Title", "title", title, "sentences") +
            Parts.wide(button, "search", cls = if (second) "second" else "") + "</form>"
    }

    /** What the app sent, as it came, and what the link's service said of it. */
    private fun sent(v: ShareView): String {
        val lines = v.sent.map { (what, text) ->
            if (what == TEXT) "${sender(v)} sent “$text”." else "Its ${Py.asciiLower(what)}: “$text”."
        } + when (val read = v.read) {
            is ShareLinks.Read.Named -> listOf("Read from ${read.service.source}: " +
                (if (read.video) "${read.title}, by ${read.artist}" else dashed(read.artist to read.title)) + ".")
            is ShareLinks.Read.Artist -> listOf("Read from " + (if (read.picture == null && read.service.provider == "youtube-oembed")
                "the channel's link" else read.service.source) + ": ${read.name}.")
            else -> emptyList()
        }
        return if (lines.isEmpty()) "" else "<div class=\"sent\">${lines.joinToString("") { Parts.lead(it) }}</div>"
    }

    /** The page of the song [artist]'s [title], the app and the video kept: `GET /share`, no request. */
    private fun at(artist: String, title: String, v: ShareView): String = PATH + "?" +
        (listOf("artist" to artist, "title" to title) + listOfNotNull(v.app?.let { "app" to it }, v.video?.let { "youtube" to it }))
            .joinToString("&") { (name, value) -> "$name=${PyUrl.quote(value, safe = "")}" }

    private fun sender(v: ShareView): String = v.app ?: "The app"

    private fun sentence(words: String): String = words.replaceFirstChar { c -> if (c in 'a'..'z') c - 32 else c }

    /** "Artist – Title", as the owner reads a song's names. */
    fun dashed(names: Pair<String, String>): String = "${names.first} – ${names.second}"

    /** The design's §5.2: the share page's button for a YouTube video. */
    const val MAKE = "Make it from this video"

    /** [ShareView.sent]'s name for the share's own text. */
    const val TEXT = "Text"

    private const val YOURS = "In your library"
    private const val NO_SHEET = "No sheet yet"
    const val WANTED = "In your library, with no sheet yet."
    private const val NOT_HERE = "Not in the phone's catalogues. Fetch looks it up on the sites."
    private const val NONE_OF_THEIRS = "None of their songs are in the phone's catalogues."
}
