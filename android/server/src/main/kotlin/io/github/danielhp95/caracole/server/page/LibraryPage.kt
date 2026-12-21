package io.github.danielhp95.caracole.server.page

import io.github.danielhp95.caracole.core.library.AudioStore
import io.github.danielhp95.caracole.core.py.PyText
import io.github.danielhp95.caracole.core.sync.Behind
import io.github.danielhp95.caracole.core.web.Inline
import io.github.danielhp95.caracole.server.http.LibraryName
import io.github.danielhp95.caracole.server.http.MessagePage
import io.github.danielhp95.caracole.server.http.PageIcon
import io.github.danielhp95.caracole.viewer.render.PagesDesign
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.longOrNull

/** library_page.WebControls on the phone: what its server adds to the page; its badge the one every page the phone
 * writes itself shows (MessagePage.PHONE_BADGE). [sync] true is WebControls.sync's "sheet": the sync's sheet alone
 * (sync-sheet.html), which the app's sync button opens; the phone's page never has the Sync tab (Python's "tab").
 * [youtube]: why the phone makes no sheet from a YouTube video (Phone.youtubeProblem, the design's §5.6), null where it
 * does: `server.youtube` and the request form's YouTube field; [youtubeOff]: YouTube turned off in the computer's
 * settings (`server.youtube.off`). [audio]: why the phone makes no sheet from an audio file (Phone.audioProblem), null
 * where it does: `server.audio`. [start]: the Getting started card (`server.start`, [StartCard]), none where null.
 * [redraw]: the sheets' design question (PagesDesign.question: `server.redraw`, library.js asks Redraw or Not now at
 * the page's foot, PagesRoutes answers), none where null. [behind]: the phone's version and the computer's differ
 * (core.sync.Behind): `server.behind`, its sentence (`said`, the Sync sheet's top) and the Sync button's dot's name
 * (`named`), none where null. [page]: the page's token (KeptPage.token: `server.page`, written right after
 * `lyricsSearch`), which PageRoutes sets for the page it serves; none where null. [check]: `server.check`, true right
 * after the token, absent when false: the page asks its token once drawn (PageRoutes: its data read from the file of a
 * start before, or the phone's start going on); the phone's alone, never caracole serve's. */
data class ServerControls(
    val csrf: String, val busy: Set<Long> = emptySet(), val active: Int = 0, val held: Set<Long> = emptySet(),
    val removing: Set<Long> = emptySet(), val jobs: List<JsonObject> = emptyList(),
    val timers: Map<String, Int>? = null, val badge: String? = MessagePage.PHONE_BADGE, val sync: Boolean = false,
    val guitar: Boolean = false, val inApp: Boolean = false, val youtube: String? = LibraryPage.YOUTUBE_PROBLEM,
    val youtubeOff: Boolean = true, val audio: String? = LibraryPage.AUDIO_PROBLEM, val start: JsonObject? = null,
    val redraw: PagesDesign.Question? = null, val behind: Behind? = null, val page: String? = null,
    val check: Boolean = false,
)

/**
 * The library page the phone serves: library_page.assemble_page's served branch, the templates of library_assets/
 * filled in, its one stylesheet and one script inlined ([LibraryAssets]), its data as its JSON block, its Requests
 * tab and panel ([RequestsTab]), the tab counting the requests that wait or run ([ServerControls.active]), and, with
 * [ServerControls.sync], the sync's sheet (sync-sheet.html; no Sync tab, which only caracole serve's page has). A
 * pure function of its arguments and the assets, so the phone's page for some data is caracole serve's for the same
 * data, byte for byte (tests/conformance/vectors/web/library_page.json).
 *
 * Each blank is replaced in assemble_page's order, every occurrence, in the text the replacements before it made, so
 * that what Python's chain of `str.replace` makes this makes too.
 */
class LibraryPage(val assets: LibraryAssets, val requests: RequestsTab = RequestsTab.load()) {
    /** The page's policy, its meta tag's: as caracole serve's page, which may ask its server how its requests go
     * (connect-src), show a thumbnail it serves (img-src 'self') and play a song's own audio (media-src 'self',
     * AudioRoutes' GET /audio/song); forms post to the server alone. */
    val csp: String by lazy {
        "default-src 'none'; script-src ${assets.scriptHash}; style-src ${assets.styleHash}; img-src data: 'self'; " +
            "media-src 'self'; base-uri 'none'; form-action 'self'; connect-src 'self'"
    }

    /** The page for [data] (the page's data, which its script reads: [PageData]'s, with the server's part), served
     * with [controls], for the library [libraryName] (AppConfig's: the computer's, else none), named as every page
     * the phone writes names it (library_name.py's LibraryName, server.http's). */
    fun served(data: JsonObject, controls: ServerControls, libraryName: String): String =
        served(Inline.jsonText(data), controls, libraryName)

    /** [served] of the page's data written already ([payload]: Inline.jsonText's, or KeptPage.payload's, the kept
     * data with this request's `server`). */
    fun served(payload: String, controls: ServerControls, libraryName: String): String {
        val shown = LibraryName(libraryName, controls.badge)
        val sync = controls.sync
        return assets.template("head.html").replace("__CSP__", csp).replace("__ICON__", shown.icon())
            .replace("__STYLE__", assets.styles).replace("__TITLE__", PyText.escape(shown.title())) +
            assets.template("body.html").replace("__MARK__", PageIcon.mark).replace("__LIBRARY__", if (controls.inApp) "" else shown.markup("p"))
                .replace("__APPTOOLS__", if (controls.inApp) assets.template("app-tools.html") else "")
                .replace("__TABSYNC__", "")
                .replace("__TABREQUESTS__", requests.tab(controls.active))
                .replace("__SYNC__", if (sync) assets.template("sync-sheet.html") else "")
                .replace("__REQUESTS__", requests.panel)
                .replace("__REQUEST__", requestForm(controls)).replace("__REQUESTED__", assets.template("requested.html")) +
            Inline.jsonTextBlock("songs", payload) +
            "<script>${assets.scripts}</script>\n</body>\n</html>\n"
    }

    /**
     * build_library_page's part of the served page: [data] with the server's own member (`server`, where caracole
     * serve puts it: before the songbooks), the form token, the songs a request waits or runs for, the requests, no
     * Guitar Pro page, a sheet from YouTube where [ServerControls.youtube] says so, no lyrics transcribed
     * ([TRANSCRIBE_PROBLEM]: where they are), a sheet from an audio file where [ServerControls.audio] says so
     * (library_page.audio_member's shape: `ok`, `why`, `limit`, `too_big`, the "+" and a card's entry drawn by
     * library.js where `ok`), lyrics looked up under another name (`lyricsSearch` true: LyricsRoutes), the
     * tests' timers if any, and the Getting started card ([ServerControls.start]); and each song's
     * `fetchable`, false for a song a review must come first for ([ServerControls.held]) and for a card of a song the
     * phone hasn't got (a negative id, [MirrorPageData]).
     */
    fun withServer(data: JsonObject, controls: ServerControls): JsonObject =
        withMember(withFetchable(data, controls.held), serverMember(controls))

    /** [data] with each song's `fetchable` ([withServer]'s): false for a song a review must come first for ([held])
     * and for a card of a song the phone hasn't got (a negative id). A function of the data and [held] alone, so the
     * kept page (KeptPage) holds it. */
    fun withFetchable(data: JsonObject, held: Set<Long>): JsonObject {
        if ("songs" !in data) return data
        return JsonObject(data.mapValues { (name, value) ->
            if (name == "songs") JsonArray((value as? JsonArray).orEmpty().map { song -> fetchable(song, held) }) else value
        })
    }

    /** The page's `server` member for [controls] ([withServer]'s): the requests of now, the form token, the routes
     * this phone offers. */
    fun serverMember(controls: ServerControls): JsonObject =
        JsonObject(buildMap {
            put("csrf", JsonPrimitive(controls.csrf))
            put("busy", JsonArray(controls.busy.sorted().map { JsonPrimitive(it) }))
            put("active", JsonPrimitive(controls.active))
            put("removing", JsonArray(controls.removing.sorted().map { JsonPrimitive(it) }))
            put("jobs", JsonArray(controls.jobs))
            put("guitar", JsonPrimitive(controls.guitar))
            // A sheet from a YouTube video (YouTubeRoutes): whether this phone makes one, why not, and whether the
            // computer's settings turned YouTube off (library_page.py's member).
            put("youtube", JsonObject(linkedMapOf("ok" to JsonPrimitive(controls.youtube == null),
                                                  "why" to (controls.youtube?.let(::JsonPrimitive) ?: JsonNull),
                                                  "off" to JsonPrimitive(controls.youtubeOff))))
            // No lyrics transcribed on the phone: the computer hears them.
            put("transcribe", JsonObject(mapOf("ok" to JsonPrimitive(false), "why" to JsonPrimitive(TRANSCRIBE_PROBLEM),
                                               "songs" to JsonArray(emptyList()), "nothing" to JsonArray(emptyList()),
                                               "unsung" to JsonArray(emptyList()),
                                               "transcribed" to JsonArray(emptyList()), "time" to JsonPrimitive(""),
                                               "hears" to JsonPrimitive(false))))
            put("audio", audioMember(controls.audio))
            put("lyricsSearch", JsonPrimitive(true))  // lyrics looked up under another name (LyricsRoutes)
            controls.page?.let { put("page", JsonPrimitive(it)) }  // the page's token (KeptPage.token, PageRoutes)
            // the page asks its token once drawn: its data from the file of a start before, or the start goes on
            if (controls.check) put("check", JsonPrimitive(true))
            controls.timers?.let { timers -> put("timers", JsonObject(timers.mapValues { JsonPrimitive(it.value) })) }
            controls.start?.let { put("start", it) }  // the Getting started card's steps (StartCard), the phone's
            controls.redraw?.let {  // Redraw your N sheets? (library_page.py's member, PagesRoutes)
                put("redraw", JsonObject(linkedMapOf("sheets" to JsonPrimitive(it.sheets),
                                                     "version" to JsonPrimitive(it.version),
                                                     "here" to JsonPrimitive("phone"))))
            }
            controls.behind?.let {  // one side behind (library_page.py's member): the sheet's top, Sync's dot
                put("behind", JsonObject(linkedMapOf("said" to JsonPrimitive(it.said), "named" to JsonPrimitive(it.named))))
            }
        })

    /** [data] with [server] where the page has it: in place of the data's own, else before the songbooks, else last. */
    private fun withMember(data: JsonObject, server: JsonObject): JsonObject {
        val out = LinkedHashMap<String, JsonElement>()
        for (name in serverOrder(data.keys)) out[name] = if (name == SERVER) server else data.getValue(name)
        return JsonObject(out)
    }

    /** library_page.audio_member: whether the phone makes a song's sheet from an audio file, why not ([why]), the
     * most an upload takes and the upload route's words for a file past it, and a video's. */
    private fun audioMember(why: String?): JsonObject = if (why != null) {
        JsonObject(linkedMapOf("ok" to JsonPrimitive(false), "why" to JsonPrimitive(why), "limit" to JsonPrimitive(0),
                               "too_big" to JsonPrimitive(""), "video_limit" to JsonPrimitive(0),
                               "video_too_big" to JsonPrimitive("")))
    } else {
        JsonObject(linkedMapOf("ok" to JsonPrimitive(true), "why" to JsonNull,
                               "limit" to JsonPrimitive(AudioStore.AUDIO_MAX),
                               "too_big" to JsonPrimitive(AudioStore.WORDS.getValue("too_big")),
                               "video_limit" to JsonPrimitive(AudioStore.VIDEO_MAX),
                               "video_too_big" to JsonPrimitive(AudioStore.WORDS.getValue("video_too_big"))))
    }

    private fun fetchable(song: JsonElement, held: Set<Long>): JsonElement {
        if (song !is JsonObject) return song
        val id = (song["id"] as? JsonPrimitive)?.longOrNull
        return JsonObject(LinkedHashMap(song).apply { put("fetchable", JsonPrimitive(id != null && id > 0 && id !in held)) })
    }

    /** library_page._request_form: request.html with the form's token and its YouTube video field where the phone
     * makes a sheet from one ([ServerControls.youtube] null), else the line that says why not. */
    private fun requestForm(controls: ServerControls): String {
        val why = controls.youtube
        val field = if (why == null) YOUTUBE_FIELD else ""
        val hint = if (why == null) YOUTUBE_HINT else "<p class=\"hint\">No sheets from YouTube here: ${PyText.escape(why)}.</p>"
        return assets.template("request.html").replace("__CSRF__", PyText.escape(controls.csrf))
            .replace("__KEEPS__", if (controls.inApp) KEEPS_PHONE else KEEPS).replace("__YOUTUBE__", field).replace("__YOUTUBEHINT__", hint)
    }

    companion object {
        /** The page's own member, which the server writes for each request. */
        const val SERVER = "server"

        /** The names of a page's data of these members ([names], in their order) with [SERVER] where [withServer]
         * puts it: where the data has it, else just before `songbooks`, else last. */
        fun serverOrder(names: Collection<String>): List<String> {
            val out = ArrayList<String>(names.size + 1)
            for (name in names) {
                if (name == "songbooks" && SERVER !in names) out.add(SERVER)
                out.add(name)
            }
            if (SERVER !in out) out.add(SERVER)
            return out
        }

        /** Why the phone makes no sheet from a YouTube video, as youtube_fetch.route_reason says why a caracole makes
         * none: the request form's line, and the server member's `youtube.why`. */
        const val YOUTUBE_PROBLEM = "YouTube isn't on the phone"

        /** library_page._YOUTUBE_FIELD and _YOUTUBE_HINT_SITES: the request form's YouTube video field and its line,
         * where the phone makes a sheet from a video: its lyrics from the lyrics sites alone, as the phone hears no
         * words (vectors/web/library_page.json's cases hold the page byte for byte). */
        const val YOUTUBE_FIELD = "<label class=\"name-row youtube-field\"><span>YouTube</span>" +
            "<input name=\"youtube\" maxlength=\"600\" autocomplete=\"off\" inputmode=\"url\" spellcheck=\"false\" " +
            "placeholder=\"video link, optional\"></label>"
        const val YOUTUBE_HINT = "<p class=\"hint\">Sheet made from the video, its lyrics from the lyrics sites</p>"

        /** library_page._KEEPS and _KEEPS_PHONE: what becomes of a song asked for by name, under the form's name. */
        const val KEEPS = "caracole keeps looking each night"
        const val KEEPS_PHONE = "Not here? Look it up by its artist and title"

        /** Where the words of a song no lyrics site has are heard, the phone hearing none: the server member's
         * `transcribe.why`, which library.js says on the card of a song with a chords-only auto sheet. */
        const val TRANSCRIBE_PROBLEM =
            "No lyrics site has its words. The computer hears them from its own audio of this song."

        /** Why a phone with nothing to hear with makes no sheet from an audio file (a build without `:ml`, the
         * default shell's; AudioRunner.problemOf with no chords): the server member's `audio.why`, its page then with
         * no "+". */
        const val AUDIO_PROBLEM = "auto-chords isn't on the phone"
    }
}

/**
 * The Requests tab and its panel, as caracole serve's library page has them (library_page.py's `_requests_tab` and
 * `_requests_panel`), from caracole's runtime data `caracole/page/requests.json`, which tests/test_conformance_requests.py
 * exports from the two functions: the tab, its count left as [count]; the panel, which requests.js draws from
 * `/requests.json`.
 */
class RequestsTab(val markup: String, val count: String, val panel: String) {
    /** The masthead's last tab, counting [active] requests that wait or run (an empty count for none). */
    fun tab(active: Int): String = markup.replace(count, if (active != 0) active.toString() else "")

    companion object {
        const val DATA = "caracole/page/requests.json"

        private val loaded: RequestsTab by lazy {
            val stream = RequestsTab::class.java.classLoader?.getResourceAsStream(DATA)
                ?: throw IllegalStateException("$DATA isn't on the classpath")
            val data = Json.parseToJsonElement(stream.use { it.readBytes().toString(Charsets.UTF_8) }).jsonObject
            fun text(name: String) = data[name]?.jsonPrimitive?.content ?: throw IllegalStateException("$DATA has no $name")
            RequestsTab(text("tab"), text("count"), text("panel"))
        }

        /** The tab and its panel on the classpath; IllegalStateException when they are missing. */
        fun load(): RequestsTab = loaded
    }
}
