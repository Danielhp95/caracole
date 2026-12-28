package io.github.danielhp95.caracole.server.routes

import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.names.SongNames
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.py.PyUrl
import io.github.danielhp95.caracole.core.share.ShareLinks
import io.github.danielhp95.caracole.core.share.SharedText
import io.github.danielhp95.caracole.core.youtube.YouTubeData
import io.github.danielhp95.caracole.server.http.Body
import io.github.danielhp95.caracole.server.http.GetAnswer
import io.github.danielhp95.caracole.server.http.LibraryName
import io.github.danielhp95.caracole.server.http.PostAnswer
import io.github.danielhp95.caracole.server.http.Request
import io.github.danielhp95.caracole.server.http.Response
import io.github.danielhp95.caracole.server.http.Route
import io.github.danielhp95.caracole.server.http.RouteModule
import io.github.danielhp95.caracole.server.routes.library.Answers
import io.github.danielhp95.caracole.server.routes.search.ARTIST_PAGE
import io.github.danielhp95.caracole.server.routes.search.Looked
import io.github.danielhp95.caracole.server.routes.search.SearchQuery
import io.github.danielhp95.caracole.server.routes.search.text
import io.github.danielhp95.caracole.server.routes.share.AudioSharePage
import io.github.danielhp95.caracole.server.routes.share.FromVideo
import io.github.danielhp95.caracole.server.routes.share.Hero
import io.github.danielhp95.caracole.server.routes.share.SharePage
import io.github.danielhp95.caracole.server.routes.share.SharePictures
import io.github.danielhp95.caracole.server.routes.share.ShareView
import io.github.danielhp95.caracole.server.routes.share.SharedArtist
import io.github.danielhp95.caracole.server.routes.share.Site
import io.github.danielhp95.caracole.server.routes.share.SongLine
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.longOrNull

/**
 * A song or an artist shared to the app from a music app (the app's ShareLinkActivity: Android's share sheet, text
 * alone), the phone's own page, which caracole serve has none of:
 *
 *     GET /share?text=&subject=&extra_title=&from=   what the app sent (EXTRA_TEXT, EXTRA_SUBJECT, EXTRA_TITLE, the
 *                                                    sender's package): the song it names read (SharedText, then
 *                                                    read_names), searched as /api/search searches, and what to do with
 *                                                    it; or the artist it names, and their songs
 *     GET /share?artist=&title=&app=                 the names typed, searched again; an artist alone, their page
 *     GET /share/picture?link=                       the picture at the page's head (SharePictures): the cover, the photo
 *                                                    or the thumbnail of what the link names
 *     POST /share                                    Read the link: the share's fields again (text, subject,
 *                                                    extra_title, from) with the form token, its link's service asked
 *     GET /share/cancel                              its ×: the library page (303); the app leaves the share instead
 *     GET /share/audio?upload=ID                     an audio file shared to the app (ShareActivity staged it), its
 *                                                    page: the file, its guess, Make sheet (POST /audio); with no
 *                                                    upload (`name=`: a phone that makes no sheet here), why not
 *     POST /share/audio/cancel                       its Cancel: the upload dropped (the form token, `upload`), then
 *                                                    /share/cancel (303), which the app takes as leaving the share
 *
 * The names come of the text (SharedText, then SongNames.readNames, the one parser of a free text), and the search
 * is /api/search's (SearchRoutes.answer: your library and the offline indexes). A text that names no song but a link
 * of Apple Music's, Spotify's, TIDAL's, YouTube's or YouTube Music's is read by asking its service once, the owner's
 * choice of 2026-11-10 ([links]: ShareLinks, ShareAsk, at a lookup's pace, inside one write as a lookup's runner
 * asks; its cached answer first, with no request and no write), and that page's names are read as the text's would
 * be. A GET asks the service by itself only when the browser says no other site sent it there (`Sec-Fetch-Site`
 * `none`, the app's own loadUrl of a share's page, or `same-origin`, a link of caracole's pages, [asks]); else (another
 * site's link or form, the header missing) the page shows what the cache alone says and, for a link it doesn't hold,
 * Read the link, a form that POSTs the share with the form token, so that no other page makes the phone ask a service
 * or write. Nothing is asked of a tab site: the page ([SharePage]) offers the best match, its sites and your song when the
 * library has it, and Fetch posts the library page's own `POST /lookup`, the one that asks the sites, at a lookup's
 * pace, once the owner taps it.
 *
 * An **artist** is what is shared where a link is one's (read from its service whatever text came with it, as no app's
 * words around an artist are known; a YouTube channel's names them itself), where the whole text is the name the search
 * leads with (`lead` "artist"), or where a name is typed with no title. Their songs are the phone's catalogues'
 * (SearchRoutes.theirs), nothing asked.
 *
 * A YouTube video shared ([youtube]: its link's id, kept as the names are typed again, `youtube`)
 * offers to make its sheet from it where this phone makes one for the song named (the phone-youtube design's
 * §5.2, YouTubeRoutes.whyNotFromVideo), first where no site has the song's sheet, else second to Fetch; it posts the
 * library page's own `POST /request` with `youtube` and the form token, which queues `youtube --sheet --url`: nothing
 * downloads before the owner presses it, and its names are theirs to change first. Where none can be made, one hint
 * says why in its place. The video's names are still oEmbed's, the page's one request; the picture ([pictures]) is one
 * more, the page's own once it is there.
 */
class ShareRoutes internal constructor(
    private val database: Database, private val search: SearchRoutes, private val csrf: String,
    private val libraryName: () -> String = { "" }, private val links: LinkReader = LinkReader.NONE,
    private val youtube: YouTubeRoutes? = null, private val audio: AudioRoutes? = null,
    private val pictures: SharePictures? = null,
) : RouteModule {
    /** What a shared link's service says of it ([ShareLinks.Read]): what is known with no request (the service off,
     * the cache's answer), else, when [ask], the service asked once; null for none known and none asked. [NONE] asks
     * nothing (the link is read as no song's, with nothing said). */
    fun interface LinkReader {
        fun read(linked: ShareLinks.Linked, ask: Boolean): ShareLinks.Read?

        companion object {
            val NONE: LinkReader = LinkReader { _, _ -> null }
        }
    }

    override val routes: List<Route> = listOf(
        Route("GET", "/share", "a song shared to the app (text, subject, extra_title, from; or artist, title, app): " +
                  "what it names, searched in your library and the site catalogues, and Fetch", get = GetAnswer {
            SharePage.page(view(PyUrl.query(it.target), ask = asks(it)), csrf, LibraryName.phone(libraryName()))
        }),
        Route("POST", "/share", "Read the link: a link shared alone (text, subject, extra_title, from), its service " +
                  "asked once", page = "the share's page", post = PostAnswer { _, form ->
            SharePage.page(view(form.filterKeys { it in SHARED }, ask = true), csrf, LibraryName.phone(libraryName()))
        }),
        Route("GET", SharePictures.PATH, "the picture of what a shared link names (link): its cover, their photo, its " +
                  "thumbnail", get = GetAnswer {
            val data = pictures?.read(field(PyUrl.query(it.target), "link"), ask = asks(it))
            if (data == null) Answers.json(JsonObject(mapOf("error" to JsonPrimitive("No such picture."))), 404)
            else Response(200, Body.Bytes(data), mutableListOf("Content-Type" to "image/jpeg",
                                                               "Content-Security-Policy" to PICTURE_CSP))
        }),
        Route("GET", SharePage.CANCEL, "the share left: the library page",
              get = GetAnswer { Response(303, Body.Empty, mutableListOf("Location" to "/")) }),
    ) + (audio?.let { audioRoutes(it) } ?: emptyList())

    /** An audio file shared to the app: its page, and its Cancel (the chords-on-the-phone design's §8.2). */
    private fun audioRoutes(audio: AudioRoutes): List<Route> = listOf(
        Route("GET", AudioSharePage.PATH, "an audio file shared to the app (upload; or name): the file, its guess, " +
                  "Make sheet", get = GetAnswer {
            val asked = PyUrl.query(it.target)
            val upload = field(asked, "upload").ifEmpty { null }
            AudioSharePage.page(audio.shareView(upload, field(asked, "name")), csrf, LibraryName.phone(libraryName()))
        }),
        Route("POST", AudioSharePage.CANCEL, "an audio file shared to the app let go (upload): the share left",
              page = "the share's page", post = PostAnswer { _, form ->
            audio.cancelShared(Py.strip(form["upload"].orEmpty()))
            Response(303, Body.Empty, mutableListOf("Location" to SharePage.CANCEL))
        }),
    )

    /**
     * What the page shows of what was shared ([SharedText.read], then read_names), or of the names typed: both, never
     * read, as `caracole get ARTIST TITLE` takes them; one alone, read as every page reads one text, but an artist's,
     * whose page it is.
     */
    internal fun view(asked: Map<String, String>, ask: Boolean = true): ShareView {
        if ("artist" in asked || "title" in asked) return typed(asked)
        val text = field(asked, "text")
        val subject = field(asked, "subject")
        val extra = field(asked, "extra_title")
        val shared = SharedText.read(text, subject, extra, field(asked, "from"))
        val video = shared.link?.let(YouTubeRoutes::videoIdOf)
        val linked = shared.link?.let { ShareLinks.of(it) }
        // A link of a service caracole may ask, alone or beside words that don't say whose song it is ("Watch "Take On
        // Me" on YouTube", a friend's "listen to this"): its answer's names, as a text that said them would give them.
        // An artist's is read whatever its text says.
        val theirs = linked is ShareLinks.Artist || linked is ShareLinks.Handle
        val words = shared.said?.let { readNames(it) }
        val asks = linked?.takeIf { words == null || theirs }
        val read = asks?.let { links.read(it, ask) }
        val view = ShareView(
            app = shared.app, sent = listOf(SharePage.TEXT to text, "Subject" to subject, "Title" to extra).filter { it.second.isNotEmpty() },
            link = shared.link, read = read, video = video?.let { YouTubeData.read().watchUrl(it) },
            fields = SHARED.map { it to field(asked, it) }.filter { it.second.isNotEmpty() },
        )
        val named = read as? ShareLinks.Read.Named
        val said = when {
            named == null -> shared.said
            named.video -> named.title
            else -> "${named.artist} - ${named.title}"
        }
        val seen = when {
            read is ShareLinks.Read.Artist -> artist(view, read.name)
            theirs && shared.said != null -> artist(view, shared.said!!)
            asks != null && said == null && read == null && !ask -> return view.copy(unread = asks.service)
            named != null && !named.video -> song(view, said!!, told(named, readNames(said)))
            named != null -> song(view, said!!, readNames(named.title, channel = named.artist))
            said != null -> song(view, said, words).let { seen ->  // else as Audile's words are with an album ticked
                shared.less?.takeIf { seen.best == null }?.let { song(view, it, readNames(it)) }?.takeIf { it.best != null } ?: seen
            }
            else -> view
        }
        return seen.copy(hero = hero(seen, ask))
    }

    /** What the page shows of the names typed. */
    private fun typed(asked: Map<String, String>): ShareView {
        val artist = field(asked, "artist")
        val title = field(asked, "title")
        val view = ShareView(app = field(asked, "app").ifEmpty { null }, typed = true,
                             video = YouTubeRoutes.videoIdOf(field(asked, "youtube"))?.let { YouTubeData.read().watchUrl(it) })
        val seen = when {
            artist.isNotEmpty() && title.isNotEmpty() -> song(view, "$artist $title", artist to title)
            artist.isNotEmpty() -> artist(view, artist)
            title.isNotEmpty() -> song(view, title, readNames(title))
            else -> view
        }
        return seen.copy(hero = hero(seen, ask = true))
    }

    /** The names of a song whose service told its artist and its title apart, as read_names cleans them ([read]), never
     * turned round for a title that is another artist's name; as the service gave them where it reads none. */
    private fun told(named: ShareLinks.Read.Named, read: Pair<String, String>?): Pair<String, String> = when {
        read == null -> named.artist to named.title
        Normalize.nameWords(read.second) == Normalize.nameWords(named.artist) -> read.second to read.first
        else -> read
    }

    private fun readNames(text: String, channel: String? = null): Pair<String, String>? = database.read { db ->
        val songs = Songs.list(db)
        if (channel == null) SongNames.readNames(db, text, songs) else SongNames.readNames(db, text, songs, channel = channel)
    }

    /** [view] of the song [said] names, [names] those read of it (null: its artist can't be told), searched for; of the
     * artist it is the whole name of, where the search says so. */
    private fun song(view: ShareView, said: String, names: Pair<String, String>?): ShareView {
        // The names read, else the text as read_names cleans it (a video's words gone), as the search box would take it.
        val q = SearchQuery.of(names?.let { "${it.first} ${Normalize.withoutFeaturing(it.second)}" } ?: SongNames.clean(said).ifEmpty { said })
        val answer = if (SearchQuery.short(q)) null else search.answer(q)
        if (names == null && answer?.text("lead") == "artist") return artist(view, q)
        val lines = answer?.let { SongLine.of(it) }.orEmpty()
        val best = answer?.let { SongLine.best(it, lines, names) }
        return view.copy(
            said = said, names = names, best = best, others = lines.filter { it !== best }.take(OTHERS),
            note = noted(answer),
            // A video's sheet, offered once its names are known: your song's, where it is one under other letters.
            fromVideo = if (view.video == null || youtube == null) null
            else FromVideo(youtube.whyNotFromVideo(best?.takeIf { it.songId != null && names != null }?.let { it.artist to it.title } ?: names),
                           first = best?.sheetOnSites() != true),
        )
    }

    /** What a search the phone has no Ultimate Guitar index for says of it. */
    private fun noted(answer: JsonObject?): String? = NO_INDEX.takeIf { answer?.text("hint") == Looked.UG_EMPTY }

    /** [view] of the artist [name]: what the phone's catalogues hold of theirs, the most tabbed first, and your songs of
     * theirs that aren't among those, the ones with a sheet first; many more of a name the library's search is too short
     * for ("U2"). */
    private fun artist(view: ShareView, name: String): ShareView {
        val theirs = search.theirs(name)
        val lines = SongLine.of(theirs)
        val most = if (SearchQuery.short(name)) ARTIST_PAGE else SONGS
        val songs = lines.filter { it.count > 0 }.sortedByDescending { it.count }.take(most)
        val yours = lines.filter { it.songId != null }
        val sites = (theirs["sites"] as? JsonArray).orEmpty().mapNotNull { (it as? JsonPrimitive)?.content }
        val held = (theirs["songs"] as? JsonPrimitive)?.longOrNull ?: 0
        return view.copy(artist = SharedArtist(name, songs, held, Site.entries.filter { it.source in sites },
                                               yours.filter { it !in songs }.sortedByDescending { it.held }.take(SONGS), yours.size),
                         note = noted(theirs), fromVideo = null)
    }

    /** The picture at the head of [view]: the video's thumbnail, its title over it (what was shared, else what YouTube
     * said of it once); the cover or the photo its link's service named. None for any other share, or one whose names
     * were typed over the app's. */
    private fun hero(view: ShareView, ask: Boolean): Hero? {
        val video = view.video
        if (video != null) {
            val said = (view.read as? ShareLinks.Read.Named)?.title ?: view.said?.takeIf { !view.typed }
                ?: (ShareLinks.of(video)?.let { links.read(it, ask = false) } as? ShareLinks.Read.Named)?.title
            return Hero(Hero.Kind.VIDEO, pictures?.src(video, ask), said.orEmpty(), video)
        }
        val kind = when (val read = view.read) {
            is ShareLinks.Read.Named -> Hero.Kind.COVER.takeIf { read.picture != null }
            is ShareLinks.Read.Artist -> Hero.Kind.PHOTO.takeIf { read.picture != null }
            else -> null
        } ?: return null
        val src = pictures?.src(view.link!!, ask)
        return if (src == null && ask) null else Hero(kind, src)  // turned off: none ever comes
    }

    /** A field of the address, stripped and cut at [LIMIT] code points; "" for none. */
    private fun field(asked: Map<String, String>, name: String): String = Py.slice(Py.strip(asked[name].orEmpty()), 0, LIMIT)

    companion object {
        /** Whether a GET of the share's page may ask a link's service by itself: the browser says no other site sent
         * it (`Sec-Fetch-Site` `none`, the app's own loadUrl, or `same-origin`, a link of caracole's pages). */
        fun asks(request: Request): Boolean = request.headers["sec-fetch-site"] in ASKING

        private val ASKING = setOf("none", "same-origin")

        /** The fields of a share as the app sends them (SharedLink.page), which Read the link posts again. */
        private val SHARED = listOf("text", "subject", "extra_title", "from")

        /** The other songs the page offers beside the best, and the songs of an artist's it shows. */
        private const val OTHERS = 3
        private const val SONGS = 5

        private const val PICTURE_CSP = "default-src 'none'; frame-ancestors 'none'"

        /** The code points of a field read (a share's text is a line or two). */
        private const val LIMIT = 2000

        /** The search's answer with no Ultimate Guitar index (Looked.UG_EMPTY, the computer's words), the phone's. */
        private const val NO_INDEX = io.github.danielhp95.caracole.server.PhoneWords.NO_INDEX
    }
}
