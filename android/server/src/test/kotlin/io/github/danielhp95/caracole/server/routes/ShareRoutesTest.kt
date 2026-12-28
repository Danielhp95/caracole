package io.github.danielhp95.caracole.server.routes

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.http.HttpAnswer
import io.github.danielhp95.caracole.core.http.Transport
import io.github.danielhp95.caracole.core.http.TransportError
import io.github.danielhp95.caracole.core.models.From
import io.github.danielhp95.caracole.core.models.ModelFiles
import io.github.danielhp95.caracole.core.models.ModelsSource
import io.github.danielhp95.caracole.core.models.Pin
import io.github.danielhp95.caracole.core.models.Pins
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Fixtures
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.core.youtube.YouTubeEngine
import io.github.danielhp95.caracole.viewer.autochords.ChordModels
import io.github.danielhp95.caracole.viewer.autochords.Heard
import io.github.danielhp95.caracole.server.Phone
import io.github.danielhp95.caracole.server.PhoneDeps
import io.github.danielhp95.caracole.server.http.MessagePage
import io.github.danielhp95.caracole.server.http.Response
import io.github.danielhp95.caracole.server.jobs.JobCommands
import io.github.danielhp95.caracole.server.testing.TestApp
import io.github.danielhp95.caracole.server.testing.bytes
import io.github.danielhp95.caracole.server.testing.header
import io.github.danielhp95.caracole.server.testing.text
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import org.junit.After
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.net.URLEncoder
import java.util.Base64
import java.util.concurrent.atomic.AtomicInteger
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNotNull
import kotlin.test.assertTrue

/**
 * The page of a song or an artist shared to the app (`GET /share`), over the phone as the app assembles it and the
 * search corpus's `ug` fixture: Fetch as the library page's `POST /lookup`, no tab site asked for any of it; what the
 * catalogues have of a song, a tile a kind, and an artist's most tabbed songs; a link alone of Spotify's or Apple
 * Music's read by asking its service once (the answers each gave caracole, tests/fixtures/spotify/, itunes/, youtube/),
 * and only when the app's own page asked; its picture asked once, by the page alone; a service off asked nothing; a
 * failure no miss; what the app sent escaped; a YouTube video's Make it from this video queued.
 */
class ShareRoutesTest {
    @get:Rule val tmp = TemporaryFolder()

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    private val asked = AtomicInteger()
    private var phone: Phone? = null

    private object NoAddress : SyncSettings {
        override val address: String? = null
        override fun remember(address: String) = Unit
    }

    /** The phone over [fixture] (none: an empty database), every request to a site counted, and refused but those
     * [sites] answers ("GET url" to its answer). */
    private fun phone(fixture: String? = "ug", sites: Map<String, HttpAnswer> = emptyMap(), youtube: Boolean = false,
                      more: (Db) -> Unit = {}): Phone {
        val database = TestDb.fresh(tmp.newFolder())
        if (fixture != null) database.writeBlocking { Fixtures.load(it, "search/fixtures/$fixture.jsonl") }
        database.writeBlocking { more(it) }
        val counting = Transport { request ->
            asked.incrementAndGet()
            sites["${request.method} ${request.url}"]
                ?: throw TransportError("refused", "no site in a test: ${request.url}")
        }
        val state = tmp.newFolder()
        val deps = PhoneDeps(database, tmp.newFolder(), state, null, scope, NoAddress, TestApp.SECRET, TestApp.CSRF,
                             transport = { counting }, searchesLacuerda = false)
        return Phone(if (youtube) ready(deps, state) else deps).also { phone = it }
    }

    /** [deps] of a phone that makes a sheet from a video (Phone.youtubeProblem null): a yt-dlp that runs nothing
     * here, chords whose models are installed (a folder of this test's pins, its manifest as a download writes it). */
    private fun ready(deps: PhoneDeps, state: java.io.File): PhoneDeps {
        val data = ByteArray(3) { it.toByte() }
        val pins = Pins(1, "models", listOf(Pin("model.onnx", data.size.toLong(), "0".repeat(64), From.App)))
        val folder = pins.folder(state).apply { mkdirs() }
        val file = java.io.File(folder, "model.onnx").apply { writeBytes(data) }
        java.io.File(folder, ModelFiles.MANIFEST).writeText(
            """{"contract": 1, "files": [{"name": "model.onnx", "bytes": 3, "sha256": "${"0".repeat(64)}", """ +
                """"modified": ${file.lastModified()}}]}""" + "\n")
        val engine = object : YouTubeEngine {
            override fun ready(): String? = null
            override fun process() = error("no yt-dlp run in a test")
            override fun gate() = error("no gate in a test")
            override val qjs = java.io.File("/qjs")
            override val cacheDir = java.io.File(state, "cache/youtube")
        }
        val chords = object : ChordModels {
            override fun ready(): String? = null
            override fun hear(audio: java.io.File, onStep: (String) -> Unit, waiting: () -> Unit): Heard = error("not heard")
        }
        return deps.copy(youtube = engine, chords = chords, models = ModelsSource(pins = { pins }))
    }

    @After fun down() {
        scope.cancel()
        phone?.parts?.database?.close()
    }

    private fun Phone.get(target: String): Response =
        app.handle(TestApp.request("GET", target, mapOf("sec-fetch-site" to "none"), ByteArray(0), TestApp.SECRET))

    private fun Phone.post(target: String, fields: List<Pair<String, String>>): Response = app.handle(TestApp.request(
        "POST", target,
        mapOf("sec-fetch-site" to "same-origin", "origin" to "http://${TestApp.HOST}",
              "content-type" to "application/x-www-form-urlencoded"),
        TestApp.form(fields), TestApp.SECRET,
    ))

    private fun share(vararg fields: Pair<String, String>): String =
        "/share?" + fields.joinToString("&") { (k, v) -> k + "=" + URLEncoder.encode(v, Charsets.UTF_8) }

    /** The page's text, its HTML entities read back where the test compares words. */
    private fun page(response: Response): String {
        assertEquals(200, response.status, response.text)
        assertEquals(MessagePage.HTML, response.header("Content-Type"))
        assertEquals(MessagePage.csp.replace("img-src data:", "img-src 'self' data:"), response.header("Content-Security-Policy"),
                     "no script, the style by its hash, a picture of the phone's own")
        return response.text
    }

    // What the page draws, read back: its heading, its wide buttons, its tiles, the rows of its drawers.

    private val wides = Regex("""<(?:a|button) class="(wide[^"]*)"[^>]*>(?:<svg.*?</svg>)?([^<]*)<""")

    /** The page's wide buttons in order, "+" before the filled one: "+Fetch its sheet", "Make it from this video". */
    private fun wides(html: String): List<String> = wides.findAll(html.substringBefore("<details class=\"card-rows"))
        .map { (if (it.groupValues[1] == "wide") "+" else "") + it.groupValues[2] }.toList()

    /** Whose song it is and its title, "Eagles – Hotel California"; an artist, "Artist – Eagles". */
    private fun heading(html: String): String? =
        Regex("""<div class="who"><p class="who-[a-z]+">([^<]*)</p><h2>([^<]*)</h2>""").find(html)
            ?.let { "${it.groupValues[1]} – ${it.groupValues[2]}" }

    /** A section's tiles, each "name · its line · its sites' marks", under its heading's end ("6 on 3 sites"). */
    private fun tiles(html: String, section: String): Pair<String, List<String>> {
        val part = html.substringAfter("<p class=\"card-label\">$section</p>", "").substringBefore("</section>")
        val held = Regex("""<span class="versions-held">([^<]*)</span>""").find(part)?.groupValues?.get(1).orEmpty()
        val tile = Regex("""<span class="tile-name">([^<]*)</span>(?:<span class="tile-from">([^<]*)</span>)?</span></[a-z]+>""" +
                             """((?:<span class="tile-source">.*?</span></span>)?)""")
        return held to tile.findAll(part).map { t ->
            val marks = Regex("""letters">([A-Z]+)<""").findAll(t.groupValues[3]).map { it.groupValues[1] }.joinToString(" ")
            listOf(t.groupValues[1], t.groupValues[2], marks).filter { it.isNotEmpty() }.joinToString(" · ")
        }.toList()
    }

    /** Eagles' songs on more sites than the fixture's one: "Hotel California" on Ultimate Guitar (its two chords, one of
     * them acoustic, its tab), LaCuerda (three versions) and harptabs (its two tabs), "Desperado" on Ultimate Guitar and
     * LaCuerda, "Take It Easy" on LaCuerda alone. */
    private fun eagles(db: Db) {
        for ((id, path, type) in listOf(Triple(9801L, "eagles/hotel-california-acoustic-chords-9801", "chords"),
                                        Triple(9802L, "eagles/hotel-california-tabs-9802", "tabs"))) {
            db.execute("INSERT INTO ug_index (tab_id, artist_key, song_key, type, path, sitemap, first_seen) " +
                           "VALUES (?, 'eagles', ?, ?, ?, '1', 'x')", id,
                       path.substringAfter('/').removeSuffix("-$type-$id"), type, path)
        }
        val lacuerda = "INSERT INTO lacuerda_index (path, artist_slug, artist, artist_key, title, title_key, songs, " +
            "versions, acordes, popular, page) VALUES (?, 'eagles', 'Eagles', 'eagles', ?, ?, ?, ?, ?, ?, ?)"
        db.execute(lacuerda, "eagles/", "", "", 40, "", 0, null, "tabs/e/index0.html")
        db.execute(lacuerda, "eagles/hotel_california", "Hotel California", "hotel-california", 0, "RRT", 2, 0, "eagles/")
        db.execute(lacuerda, "eagles/desperado", "Desperado", "desperado", 0, "R", 1, 1, "eagles/")
        db.execute(lacuerda, "eagles/take_it_easy", "Take It Easy", "take-it-easy", 0, "R", 1, 2, "eagles/")
        db.kvSet("lacuerda:index:keys", "2")
        db.execute("INSERT INTO harptabs_index (path, kind, page_id, key, sitemap) VALUES " +
                       "('artist/7/eagles', 'artist', 7, 'eagles', 'sitemap')")
        db.execute("INSERT INTO harptabs_artists (path, page_id, key, name, tabs, read_at) VALUES " +
                       "('artist/7/eagles', 7, 'eagles', 'Eagles', 2, '2026-10-27T00:00:00Z')")
        for ((id, title, views) in listOf(Triple(71L, "Hotel California", 900L), Triple(72L, "Hotel California (solo)", 20L))) {
            db.execute("INSERT INTO harptabs_artist_tabs (artist, tab_id, path, title, song_key, harp_key, views, place) " +
                           "VALUES ('artist/7/eagles', ?, ?, ?, 'hotel-california', 'C', ?, ?)", id,
                       "tab/$id/hotel-california", title, views, id - 71)
        }
        db.kvSet("harptabs:artists:keys", "2")
    }

    /** The page under its header, as a failure says it. */
    private fun shown(html: String): String = html.substringAfter("</header>")

    /** The hidden fields of each form posting to [action], in order. */
    private fun forms(html: String, action: String): List<List<Pair<String, String>>> =
        Regex("""<form[^>]*action="$action"[^>]*>(.*?)</form>""", RegexOption.DOT_MATCHES_ALL).findAll(html).map { form ->
            Regex("""<input type="hidden" name="([^"]*)" value="([^"]*)">""").findAll(form.groupValues[1])
                .map { it.groupValues[1] to unescape(it.groupValues[2]) }.toList()
        }.toList()

    private fun unescape(s: String) = s.replace("&quot;", "\"").replace("&#x27;", "'").replace("&lt;", "<")
        .replace("&gt;", ">").replace("&amp;", "&")

    @Test fun `a text naming an index's song shows it the best match, and Get it queues the library page's lookup`() {
        val phone = phone()
        val html = page(phone.get(share("text" to "Eagles - Hotel California https://example.com/x?si=1")))
        val getIt = forms(html, "/lookup").first()
        assertEquals(listOf("csrf" to TestApp.CSRF, "artist" to "Eagles", "title" to "Hotel California",
                            "ug" to "eagles/hotel-california"), getIt)
        assertEquals(0, asked.get(), "the page asks no site")

        // Get it, as the WebView posts the form: the library page's lookup, its line in the Requests tab.
        val answer = phone.post("/lookup", getIt)
        assertEquals(303, answer.status, answer.text)
        val location = assertNotNull(answer.header("Location"))
        assertTrue(location.startsWith("/#tab=requests&job="), location)
        val job = assertNotNull(phone.queue.job(location.substringAfterLast('=').toInt()))
        assertEquals(JobCommands.lookupSteps("Eagles", "Hotel California", ug = "eagles/hotel-california").map { it.args },
                     job.steps.map { it.args })
    }

    @Test fun `a song's page says what the sites have of it, a tile a kind, and each version's own Fetch keeps that one`() {
        val phone = phone(more = ::eagles)
        val html = unescape(page(phone.get(share("text" to "Hotel California - Eagles (1976)", "from" to "com.mrsep.musicrecognizer"))))
        assertTrue("<h1>Shared from Audile</h1>" in html, shown(html))
        assertEquals("Eagles – Hotel California", heading(html))
        assertEquals(listOf("+Fetch its sheet"), wides(html))
        assertEquals("8 on 3 sites" to listOf("Chords · 5 versions · UG LC", "Tabs · 1 version · UG", "Harmonica · 2 tabs · HT"),
                     tiles(html, "What the sites have"))

        val drawer = html.substringAfter(">Chords<").substringBefore("</details>")
        assertEquals(listOf("Version 1" to "", "Version 2" to "acoustic", "LaCuerda" to "3 versions"),
                     Regex("""<span class="ver">([^<]*)</span>(?:<span class="note">([^<]*)</span>)?""").findAll(drawer)
                         .map { it.groupValues[1] to it.groupValues[2] }.toList())
        assertEquals(listOf("https://tabs.ultimate-guitar.com/tab/eagles/hotel-california-chords-1",
                            "https://tabs.ultimate-guitar.com/tab/eagles/hotel-california-acoustic-chords-9801",
                            "https://acordes.lacuerda.net/eagles/hotel_california"),
                     Regex("""<a class="away" href="([^"]*)" target="_blank" rel="noopener noreferrer"""").findAll(drawer)
                         .map { it.groupValues[1] }.toList())
        val names = listOf("csrf" to TestApp.CSRF, "artist" to "Eagles", "title" to "Hotel California")
        val ug = names + ("ug" to "eagles/hotel-california")
        assertEquals(listOf(ug + ("tab" to "https://tabs.ultimate-guitar.com/tab/eagles/hotel-california-chords-1"),
                            ug + ("tab" to "https://tabs.ultimate-guitar.com/tab/eagles/hotel-california-acoustic-chords-9801"),
                            names + ("lacuerda" to "https://acordes.lacuerda.net/eagles/hotel_california")),
                     forms(drawer, "/lookup"))
        // A kind of one version has its page and its Fetch at its tile's end, no drawer.
        val one = html.substringAfter(">Tabs<").substringBefore(">Harmonica<")
        assertFalse("<details" in one.substringBefore("</form>"), one)
        assertEquals(ug + ("tab" to "https://tabs.ultimate-guitar.com/tab/eagles/hotel-california-tabs-9802"),
                     forms(one, "/lookup").single())
        assertEquals(0, asked.get(), "the page asks no site")

        val answer = phone.post("/lookup", forms(drawer, "/lookup").last())
        assertEquals(303, answer.status, answer.text)
        val job = assertNotNull(phone.queue.job(answer.header("Location")!!.substringAfterLast('=').toInt()))
        assertEquals(JobCommands.lookupSteps("Eagles", "Hotel California",
                                             lacuerda = "https://acordes.lacuerda.net/eagles/hotel_california").map { it.args },
                     job.steps.map { it.args })
    }

    @Test fun `a song of yours opens first, and one no catalogue has is still fetched by its names`() {
        val phone = phone()
        // the fixture's own song, its sheet found
        val yours = unescape(page(phone.get(share("text" to "Radiohead - Creep"))))
        assertEquals("Radiohead – Creep", heading(yours))
        assertEquals(listOf("+Open its sheet", "Fetch it again"), wides(yours), shown(yours))
        assertEquals(listOf("csrf" to TestApp.CSRF, "song" to "1", "identity" to "radiohead/creep", "ug" to "radiohead/creep"),
                     forms(yours, "/lookup").first())
        // one of yours with no sheet yet
        val wanted = unescape(page(phone.get(share("text" to "Metallica - Creeping Death"))))
        assertEquals(listOf("+Fetch its sheet"), wides(wanted), shown(wanted))
        assertTrue("<p class=\"lead\">In your library, with no sheet yet.</p>" in wanted, shown(wanted))
        // none of the phone's catalogues has it
        val none = unescape(page(phone.get(share("text" to "Montez - Auf & Ab", "from" to "deezer.android.app"))))
        assertEquals("Montez – Auf & Ab", heading(none))
        assertEquals(listOf("+Fetch its sheet"), wides(none))
        assertEquals(listOf("csrf" to TestApp.CSRF, "artist" to "Montez", "title" to "Auf & Ab"), forms(none, "/lookup").first())
        assertTrue("<p class=\"lead\">Not in the phone's catalogues. Fetch looks it up on the sites.</p>" in none, shown(none))
        assertEquals(0, asked.get())
    }

    @Test fun `the other songs a text may name, the names to change and what the app sent wait behind Not this song`() {
        val phone = phone()
        val html = unescape(page(phone.get(share("text" to "Oasis - Wonderwall", "from" to "com.mrsep.musicrecognizer"))))
        assertEquals("Oasis – Wonderwall", heading(html))
        val fold = html.substringAfter(">Not this song?<")
        assertEquals("" to listOf("Wonderwall · Ryan Adams · 1 version · UG"), tiles(fold, "Other matches").let { it.first to it.second.take(1) })
        assertTrue("<a class=\"tile-open\" href=\"/share?artist=Ryan%20Adams&title=Wonderwall&app=Audile\">" in fold, shown(fold))
        for (field in listOf("""name="artist" value="Oasis"""", """name="title" value="Wonderwall"""",
                             """<input type="hidden" name="app" value="Audile">""")) assertTrue(field in fold, field)
        assertTrue(">Audile sent “Oasis - Wonderwall”.<" in fold, shown(fold))
        // A name typed again is searched again, the app still named.
        val other = unescape(page(phone.get("/share?artist=Ryan%20Adams&title=Wonderwall&app=Audile")))
        assertEquals("Ryan Adams – Wonderwall", heading(other))
        assertTrue("<h1>Shared from Audile</h1>" in other)
    }

    @Test fun `a text whose artist can't be told asks for them, with the songs it may be`() {
        val phone = phone()
        val html = unescape(page(phone.get(share("text" to "my favourite tune ever"))))
        assertEquals(emptyList(), forms(html, "/lookup"), "no Fetch without names")
        assertTrue("<h2>my favourite tune ever</h2>" in html, shown(html))
        assertFalse(">Not this song?<" in html, "the names are asked for at once")
        assertTrue("""name="title" value="my favourite tune ever"""" in html, shown(html))
        assertEquals(listOf("+Search"), wides(html))
    }

    // --- an artist shared --------------------------------------------------------------------------------------------

    private val queenArtist = "https://open.spotify.com/artist/1dfeR4HaWDbWqFHLkxsg1d"

    @Test fun `an artist's link shows their most tabbed songs, each with its Fetch, and all of them a tap away`() {
        val eaglesPage = Corpus.fixture("spotify/artist.html").toString(Charsets.UTF_8).replace("Queen", "Eagles")
        val phone = phone(sites = mapOf("GET $queenArtist" to HttpAnswer(200, emptyList(), eaglesPage.toByteArray())), more = ::eagles)
        val html = unescape(page(phone.get(share("text" to "$queenArtist?si=Zx12", "from" to "com.spotify.music"))))
        assertEquals("Artist – Eagles", heading(html))
        assertEquals(listOf("+See all their songs"), wides(html))
        assertTrue("""<a class="wide" href="/#q=Eagles&all=1">""" in html, shown(html))
        assertEquals("3 on 3 sites" to listOf("Hotel California · 8 versions · UG LC HT", "Desperado · 2 versions · UG LC",
                                              "Take It Easy · 1 version · LC"), tiles(html, "Their most tabbed"))
        assertEquals(listOf(
            listOf("csrf" to TestApp.CSRF, "artist" to "Eagles", "title" to "Hotel California", "ug" to "eagles/hotel-california"),
            listOf("csrf" to TestApp.CSRF, "artist" to "Eagles", "title" to "Desperado", "ug" to "eagles/desperado"),
            listOf("csrf" to TestApp.CSRF, "artist" to "Eagles", "title" to "Take It Easy",
                   "lacuerda" to "https://acordes.lacuerda.net/eagles/take_it_easy"),
        ), forms(html, "/lookup"))
        assertTrue("""<a class="tile-open" href="/share?artist=Eagles&title=Desperado&app=Spotify">""" in html, shown(html))
        assertTrue(">Not this artist?<" in html)
        assertEquals(1, asked.get(), "one request: the artist's page")
    }

    @Test fun `a song of yours among an artist's opens, with no Fetch`() {
        val phone = phone()
        val html = unescape(page(phone.get(share("artist" to "Radiohead", "title" to "", "app" to "Audile"))))
        assertEquals("Artist – Radiohead", heading(html))
        val (held, songs) = tiles(html, "Their most tabbed")
        assertEquals("2 on UG", held)
        assertEquals(listOf("Creep · In your library", "Karma Police · 1 version · UG"), songs)
        assertEquals(listOf("Karma Police"), forms(html, "/lookup").map { it.toMap()["title"] })
        assertTrue(Regex("""<a class="tile-open" href="/[^"]*"><span class="tile-ico">.*?Creep""").containsMatchIn(html), shown(html))
    }

    @Test fun `an artist is one whatever names them, a channel's handle, a name alone, a name typed alone`() {
        val phone = phone(more = ::eagles)
        for (target in listOf(share("text" to "https://www.youtube.com/@EaglesVEVO", "from" to "com.google.android.youtube"),
                              share("text" to "Eagles", "from" to "com.mrsep.musicrecognizer"),
                              share("artist" to "Eagles", "title" to ""))) {
            val html = unescape(page(phone.get(target)))
            assertEquals("Artist – Eagles", heading(html), target)
            assertEquals("Hotel California · 8 versions · UG LC HT", tiles(html, "Their most tabbed").second.first(), target)
        }
        // one no catalogue has
        val none = unescape(page(phone.get(share("artist" to "Nobody Known", "title" to ""))))
        assertEquals("Artist – Nobody Known", heading(none))
        assertTrue("<p class=\"lead\">None of their songs are in the phone's catalogues.</p>" in none, shown(none))
        assertEquals(listOf("+Search for them"), wides(none))
        assertEquals(0, asked.get(), "nothing asked: a handle names them, and a name is searched for in the phone")
    }

    @Test fun `an artist's link another site's page sends is read once the owner asks`() {
        val phone = phone(sites = mapOf("GET $queenArtist" to HttpAnswer(200, emptyList(), Corpus.fixture("spotify/artist.html"))))
        val html = unescape(page(phone.getFrom("cross-site", share("text" to queenArtist))))
        assertEquals(listOf("+Read the link"), wides(html))
        assertEquals(0, asked.get())
        val read = unescape(page(phone.post("/share", forms(html, "/share").first())))
        assertEquals("Artist – Queen", heading(read))
        assertEquals(1, asked.get())
    }

    // --- its picture -------------------------------------------------------------------------------------------------

    private val jpeg: ByteArray = Base64.getDecoder().decode(Corpus.lines("youtube/video_cmd.jsonl").first { "case" in it }
        .getValue("kw").jsonObject.getValue("thumb").jsonObject.getValue("base64").let { (it as JsonPrimitive).content })
    private val picture = HttpAnswer(200, listOf("content-type" to "image/jpeg"), jpeg)

    /** The page's own pictures' addresses, in order. */
    private fun pictures(html: String): List<String> =
        Regex("""<img [^>]*src="([^"]*)"""").findAll(html.substringBefore("</header>")).map { it.groupValues[1] }.distinct().toList()

    @Test fun `a song's cover is asked for once, by its page alone, and kept`() {
        val cover = "https://i.scdn.co/image/ab67616d0000b273e319baafd16e84f0408af2a0"
        val phone = phone(sites = mapOf("GET $spotifyTrack" to spotifyPage, "GET $cover" to picture))
        val target = share("text" to "$spotifyTrack?si=0f3c1c4d5e6f4a7b")
        // Another site's page of a song read before asks for nothing: no picture on it.
        page(phone.get(target))
        assertEquals(1, asked.get())
        val sent = unescape(page(phone.getFrom("cross-site", target)))
        assertEquals(emptyList(), pictures(sent))

        val html = unescape(page(phone.get(target)))
        val at = pictures(html).single()
        assertTrue(at.startsWith("/share/picture?link="), at)
        assertEquals(1, asked.get(), "the page itself asks nothing more")
        assertEquals(404, phone.getFrom("cross-site", at).status, "another site's page asks for none")
        assertEquals(1, asked.get())
        for (again in 1..2) {
            val got = phone.getFrom("same-origin", at)
            assertEquals(200, got.status)
            assertEquals("image/jpeg", got.header("Content-Type"))
            assertEquals("default-src 'none'; frame-ancestors 'none'", got.header("Content-Security-Policy"))
            assertContentEquals(jpeg, got.bytes)
            assertEquals(2, asked.get(), "asked once, then kept")
        }
        assertEquals(listOf(at), pictures(unescape(page(phone.getFrom("cross-site", target)))), "one kept is shown on any page")
        val events = phone.parts.database.read { db ->
            db.query("SELECT provider, decision, run FROM events ORDER BY id") { r -> Triple(r.text(0), r.text(1), r.text(2)) }
        }
        assertEquals(listOf("spotify" to "ok", "covers" to "ok"), events.map { it.first to it.second })
        assertTrue(events.last().third!!.startsWith("lookup:share:"), "a lookup's, as its page's")
    }

    @Test fun `an artist's photo and a video's thumbnail come the same way, each from its own host`() {
        val photo = "https://i.scdn.co/image/ab6761610000e5eb73e4d22612ac8d944b5789b4"
        val phone = phone(sites = queen + mapOf(
            "GET $queenArtist" to HttpAnswer(200, emptyList(), Corpus.fixture("spotify/artist.html")), "GET $photo" to picture,
            "GET https://i.ytimg.com/vi/fJ9rUzIMcZQ/hqdefault.jpg" to picture))
        val artist = pictures(unescape(page(phone.get(share("text" to queenArtist))))).single()
        assertContentEquals(jpeg, phone.getFrom("same-origin", artist).bytes)
        val html = unescape(page(phone.get(share("text" to "https://youtu.be/fJ9rUzIMcZQ?si=Qx1"))))
        assertTrue(">Queen – Bohemian Rhapsody (Official Video Remastered)<" in html.substringBefore("</header>"), html.substringAfter("<body>").take(900))
        assertTrue("""href="$queenVideo" target="_blank"""" in html.substringBefore("</header>"), "the video, a tap away")
        assertContentEquals(jpeg, phone.getFrom("same-origin", pictures(html).single()).bytes)
        val providers = phone.parts.database.read { db -> db.query("SELECT provider FROM events ORDER BY id") { it.text(0) } }
        assertEquals(listOf("spotify", "covers", "youtube-oembed", "ytimg"), providers)
        // Its names changed, it is that video still.
        val typed = unescape(page(phone.get(share("artist" to "Queen", "title" to "Love of My Life", "youtube" to queenVideo))))
        assertEquals(pictures(html).single(), pictures(typed).single())
        assertTrue(">Queen – Bohemian Rhapsody (Official Video Remastered)<" in typed.substringBefore("</header>"))
    }

    @Test fun `a picture that can't be had is none, asked for once, and never a link of no share`() {
        val phone = phone(sites = mapOf("GET $spotifyTrack" to spotifyPage))
        val html = unescape(page(phone.get(share("text" to spotifyTrack))))
        val at = pictures(html).single()
        assertEquals(404, phone.getFrom("same-origin", at).status, "its host doesn't answer")
        for (link in listOf("https://evil.example/x.jpg", "https://i.scdn.co/image/ab67616d0000b273e319baafd16e84f0408af2a0",
                            "https://open.spotify.com/track/1aBcDeFgHiJkLmNoPqRsTu", "", "%zz")) {
            val before = asked.get()
            assertEquals(404, phone.getFrom("same-origin", "/share/picture?link=" + URLEncoder.encode(link, Charsets.UTF_8)).status, link)
            assertEquals(before, asked.get(), "$link: nothing asked")
        }
        // turned off, none is drawn and none asked for
        phone.parts.database.writeBlocking { db ->
            db.kvSet(PhoneConfig.SETTINGS_KV, """{"providers": {"covers": {"enabled": false}}}""")
        }
        val before = asked.get()
        assertEquals(emptyList(), pictures(unescape(page(phone.get(share("text" to spotifyTrack))))))
        assertEquals(404, phone.getFrom("same-origin", at).status)
        assertEquals(before, asked.get())
    }

    @Test fun `a link alone of a service caracole doesn't ask names no song, and nothing is searched or asked`() {
        val phone = phone()
        val html = page(phone.get(share("text" to "https://link.deezer.com/s/34URX4HSZ3LKo4ZRnW3Sm", "from" to "deezer.android.app")))
        assertEquals(listOf("+Search"), wides(html), "its names, typed")
        assertEquals(emptyList(), forms(html, "/lookup"), "no Get it without names")
        assertEquals(0, asked.get())
    }

    private val spotifyTrack = "https://open.spotify.com/track/4u7EnebtmKWzUH433cf5Qv"
    private val spotifyPage = HttpAnswer(200, listOf("content-type" to "text/html; charset=utf-8"),
                                         Corpus.fixture("spotify/track.html"))

    @Test fun `a Spotify link alone is read from its page, asked once, and Get it looks up its names`() {
        val phone = phone(sites = mapOf("GET $spotifyTrack" to spotifyPage))
        val target = share("text" to "$spotifyTrack?si=0f3c1c4d5e6f4a7b", "from" to "com.spotify.music")
        val html = unescape(page(phone.get(target)))
        assertEquals(listOf(listOf("csrf" to TestApp.CSRF, "artist" to "Queen", "title" to "Bohemian Rhapsody")),
                     forms(html, "/lookup"), "Get it by the names the page gave")
        assertEquals(1, asked.get(), "one request: the track's page")
        val events = phone.parts.database.read { db ->
            db.query("SELECT run, provider, decision FROM events") { r -> Triple(r.text(0), r.text(1), r.text(2)) }
        }
        assertEquals(listOf("spotify" to "ok"), events.map { it.second to it.third })
        assertTrue(events.single().first!!.startsWith("lookup:share:"), "a lookup's run: the hour's lookup_per_hour counts it")
        // The page loaded again, or the link shared again: the cache's answer, no request.
        assertEquals(html, unescape(page(phone.get(target))))
        assertEquals(1, asked.get())
    }

    /** A GET of [target] whose `Sec-Fetch-Site` is [site] (null: none sent, as an older browser or another client). */
    private fun Phone.getFrom(site: String?, target: String): Response = app.handle(TestApp.request(
        "GET", target, if (site == null) emptyMap() else mapOf("sec-fetch-site" to site), ByteArray(0), TestApp.SECRET))

    @Test fun `a page another site sent, or one whose browser doesn't say, asks no service and offers Read the link`() {
        val phone = phone(sites = mapOf("GET $spotifyTrack" to spotifyPage))
        val target = share("text" to "$spotifyTrack?si=0f3c1c4d5e6f4a7b", "from" to "com.spotify.music")
        for (site in listOf("cross-site", "same-site", null)) {
            val html = unescape(page(phone.getFrom(site, target)))
            assertEquals(listOf(listOf("csrf" to TestApp.CSRF, "text" to "$spotifyTrack?si=0f3c1c4d5e6f4a7b",
                                       "from" to "com.spotify.music")), forms(html, "/share").take(1), "Read the link, $site: first, before Edit")
            assertEquals(listOf("+Read the link"), wides(html), site)
            assertEquals(0, asked.get(), "$site: nothing asked")
            assertEquals(0L, phone.parts.database.read { db -> db.one("SELECT COUNT(*) FROM events") { it.long(0) } },
                         "$site: nothing written")
        }
        // Read the link without the form token is refused, asking nothing.
        val refused = phone.post("/share", listOf("csrf" to "another", "text" to spotifyTrack))
        assertEquals(403, refused.status, refused.text)
        assertEquals(0, asked.get())
        // With it, the service is asked once and the page reads its names.
        val read = unescape(page(phone.post("/share", forms(unescape(page(phone.getFrom(null, target))), "/share").first())))
        assertEquals("Queen – Bohemian Rhapsody", heading(read), shown(read))
        assertTrue(">Read from Spotify's page: Queen – Bohemian Rhapsody - Remastered 2011.<" in read, shown(read))
        assertFalse("Read the link" in read)
        assertEquals(1, asked.get(), "one request: the track's page")
        // From then on the cache answers, with no request, whoever sent the page.
        val again = unescape(page(phone.getFrom("cross-site", target)))
        assertEquals("Queen – Bohemian Rhapsody", heading(again), shown(again))
        assertEquals(1, asked.get())
    }

    @Test fun `the app's own share page and a link of caracole's pages ask the service by themselves`() {
        val apple = "https://itunes.apple.com/lookup?id=1440833334&country=us"
        val phone = phone(sites = mapOf("GET $spotifyTrack" to spotifyPage,
                                        "GET $apple" to HttpAnswer(200, emptyList(), Corpus.fixture("itunes/lookup-song.json"))))
        for ((site, text, said) in listOf(
            Triple("none", spotifyTrack, ">Read from Spotify's page: Queen – Bohemian Rhapsody - Remastered 2011.<"),
            Triple("same-origin", "https://music.apple.com/us/album/love-me-do/1440833098?i=1440833334",
                   ">Read from Apple Music's catalogue: The Beatles – Love Me Do.<"),
        )) {
            val html = unescape(page(phone.getFrom(site, share("text" to text))))
            assertTrue(said in html, "$site: ${shown(html)}")
            assertFalse("Read the link" in html, site)
        }
        assertEquals(2, asked.get(), "each asked once")
    }

    @Test fun `a service that fails is asked once, and nothing read as a miss`() {
        val phone = phone()
        val html = page(phone.get(share("text" to "$spotifyTrack?si=0f3", "from" to "com.spotify.music")))
        assertEquals(emptyList(), forms(html, "/lookup"))
        assertEquals(1, asked.get())
        assertFalse("names no song" in html, "an error is no answer")
    }

    @Test fun `a service turned off on the computer is asked nothing`() {
        val phone = phone(sites = mapOf("GET $spotifyTrack" to spotifyPage))
        phone.parts.database.writeBlocking { db ->
            db.kvSet(PhoneConfig.SETTINGS_KV, """{"providers": {"spotify": {"enabled": false}}}""")
        }
        page(phone.get(share("text" to spotifyTrack)))
        assertEquals(0, asked.get())
    }

    @Test fun `what the app sent is shown as it came, escaped`() {
        val phone = phone()
        val html = page(phone.get(share("text" to "<script>alert(1)</script> - \"x\"", "subject" to "a & b")))
        assertFalse("<script>" in html, "escaped")
        assertTrue(">The app sent “&lt;script&gt;alert(1)&lt;/script&gt; - &quot;x&quot;”.<" in html, shown(html))
        assertTrue(">Its subject: “a &amp; b”.<" in html, shown(html))
    }

    // --- what strangers' words and links become ----------------------------------------------------------------------

    /** [title] by [artist] in Ultimate Guitar's catalogue, [tabs] chord tabs of it, from [id] on. */
    private fun onUg(db: Db, id: Long, artist: String, title: String, tabs: Int = 1) {
        for (n in 0 until tabs) {
            db.execute("INSERT INTO ug_index (tab_id, artist_key, song_key, type, path, sitemap, first_seen) " +
                           "VALUES (?, ?, ?, 'chords', ?, '1', 'x')", id + n, artist, title, "$artist/$title-chords-${id + n}")
        }
    }

    /** Spotify's page of a track, [title] by [artist]. */
    private fun spotifyPage(title: String, artist: String) = HttpAnswer(200, listOf("content-type" to "text/html; charset=utf-8"),
        Corpus.fixture("spotify/track.html").toString(Charsets.UTF_8).replace("Bohemian Rhapsody - Remastered 2011", title)
            .replace("content=\"Queen\"", "content=\"$artist\"").replace("by Queen |", "by $artist |").toByteArray())

    /** The title waiting in the page's field, to be sent with the artist typed over it. */
    private fun typedTitle(html: String): String? = Regex("""name="title" value="([^"]*)"""").find(html)?.groupValues?.get(1)

    @Test fun `a title alone offers the song it matches best, the first of those it may be`() {
        val phone = phone()
        for ((text, best) in listOf("Hotel California" to "Hotel California · Eagles · 1 version · UG",
                                    "Wonderwall" to "Wonderwall · Oasis · 3 versions · UG")) {
            val html = unescape(page(phone.get(share("text" to text, "from" to "com.mrsep.musicrecognizer"))))
            assertEquals(best, tiles(html, "Maybe one of these").second.firstOrNull(), shown(html))
        }
    }

    @Test fun `a title alone waits for its artist without the words a video adds to it`() {
        val phone = phone()
        val html = unescape(page(phone.get(share("text" to "Hotel California (Official Video) [4K]"))))
        assertEquals("Hotel California", typedTitle(html), shown(html))
        val typed = unescape(page(phone.get(share("artist" to "Eagles", "title" to typedTitle(html)!!))))
        assertEquals("eagles/hotel-california", forms(typed, "/lookup").first().toMap()["ug"], shown(typed))
    }

    @Test fun `words beside a link that name no song leave it to the link's service`() {
        val oembed = Corpus.fixture("youtube/oembed.json").toString(Charsets.UTF_8)
            .replace(Regex(""""title":"[^"]*""""), """"title":"Hotel California (2013 Remaster)"""").replace("Queen Official", "Eagles - Topic")
        val phone = phone(sites = mapOf("GET $queenOembed" to HttpAnswer(200, emptyList(), oembed.toByteArray()),
                                        "GET $spotifyTrack" to spotifyPage))
        val video = unescape(page(phone.get(share("text" to "https://youtu.be/fJ9rUzIMcZQ?si=Qx1",
                                                   "subject" to "Watch \"Hotel California (2013 Remaster)\" on YouTube",
                                                   "from" to "com.google.android.youtube"))))
        assertEquals("Eagles – Hotel California", heading(video), shown(video))
        val chat = unescape(page(phone.get(share("text" to "you have to hear this one $spotifyTrack?si=0f3"))))
        assertEquals("Queen – Bohemian Rhapsody", heading(chat), shown(chat))
        assertEquals(2, asked.get(), "one request a link")
        // Words that name a song still ask nothing, and another site's page asks nothing whatever they say.
        page(phone.get(share("text" to "Eagles - Desperado https://open.spotify.com/track/1aBcDeFgHiJkLmNoPqRsTu")))
        page(phone.getFrom("cross-site", share("text" to "hear this https://open.spotify.com/track/1aBcDeFgHiJkLmNoPqRsTu")))
        assertEquals(2, asked.get())
    }

    @Test fun `a link's service that fails leaves the words shared with it`() {
        val html = unescape(page(phone().get(share("text" to "Wonderwall $spotifyTrack"))))
        assertEquals("Wonderwall", typedTitle(html), shown(html))
        assertEquals("Wonderwall · Oasis · 3 versions · UG", tiles(html, "Maybe one of these").second.firstOrNull())
        assertEquals(1, asked.get())
    }

    @Test fun `an artist a service names stays the artist, a title that is another one's name the title`() {
        val phone = phone(sites = mapOf("GET $spotifyTrack" to spotifyPage("Soda Stereo", "Los Nadie")))
        val html = unescape(page(phone.get(share("text" to spotifyTrack))))
        assertEquals("Los Nadie – Soda Stereo", heading(html), shown(html))
        assertEquals(listOf("csrf" to TestApp.CSRF, "artist" to "Los Nadie", "title" to "Soda Stereo"), forms(html, "/lookup").first())
    }

    @Test fun `a song of YouTube Music's is its channel's, whatever artist its title begins with`() {
        val oembed = Corpus.fixture("youtube/oembed.json").toString(Charsets.UTF_8)
            .replace(Regex(""""title":"[^"]*""""), """"title":"Queen of My Heart"""").replace("Queen Official", "Westlife - Topic")
        val phone = phone(sites = mapOf("GET $queenOembed" to HttpAnswer(200, emptyList(), oembed.toByteArray())),
                          more = { db -> for (n in 1..6) onUg(db, 40_000L + n, "queen", "song-$n") })
        val html = unescape(page(phone.get(share("text" to "https://music.youtube.com/watch?v=fJ9rUzIMcZQ&si=Qx1",
                                                  "from" to "com.google.android.apps.youtube.music"))))
        assertEquals("Westlife – Queen of My Heart", heading(html), shown(html))
    }

    @Test fun `an artist of two letters has their songs`() {
        val phone = phone(more = { db -> for (n in 1..6) onUg(db, 50_000L + 10 * n, "u2", "song-$n", tabs = n) })
        for (target in listOf(share("artist" to "U2", "title" to ""), share("text" to "https://www.youtube.com/@U2"))) {
            val html = unescape(page(phone.get(target)))
            assertEquals("Artist – U2", heading(html))
            val (held, songs) = tiles(html, "Their most tabbed")
            assertEquals("6 on UG", held, shown(html))
            // all of them, as the library's search, where See all their songs leads, takes three letters or more
            assertEquals((6 downTo 1).map { "Song $it" }, songs.map { it.substringBefore(" · ") })
            assertFalse("See all their songs" in html, shown(html))
        }
    }

    @Test fun `an artist's page has your songs of theirs, those no catalogue holds too`() {
        val html = unescape(page(phone().get(share("artist" to "Shakira", "title" to ""))))
        assertEquals("Artist – Shakira", heading(html))
        assertEquals(listOf("La Tortura"), tiles(html, "In your library").second.map { it.substringBefore(" · ") }, shown(html))
        assertFalse("None of their songs" in html, shown(html))
    }

    @Test fun `an artist's page says it when the phone has no catalogue to look in`() {
        val phone = phone(fixture = null)
        val said = io.github.danielhp95.caracole.server.PhoneWords.NO_INDEX
        assertTrue(said in unescape(page(phone.get(share("text" to "Eagles - Hotel California")))), "a song's page")
        val html = unescape(page(phone.get(share("artist" to "Eagles", "title" to ""))))
        assertTrue(said in html, shown(html))
    }

    @Test fun `a song by several artists, or with a guest in its title, is the catalogue's and yours`() {
        val phone = phone(more = { db ->
            onUg(db, 60_000L, "luis-fonsi", "despacito", tabs = 3)
            onUg(db, 60_010L, "queen", "under-pressure", tabs = 2)
        })
        for ((text, song) in listOf("Luis Fonsi - Despacito ft. Daddy Yankee" to "luis-fonsi/despacito",
                                    "Luis Fonsi, Daddy Yankee - Despacito" to "luis-fonsi/despacito",
                                    "Queen & David Bowie - Under Pressure" to "queen/under-pressure")) {
            val html = unescape(page(phone.get(share("text" to text))))
            assertEquals(song, forms(html, "/lookup").first().toMap()["ug"], "$text: ${shown(html)}")
        }
        // one of yours: its Fetch is that song's, never a second one's
        for (text in listOf("Shakira - La Tortura ft. Alejandro Sanz", "Shakira, Alejandro Sanz - La Tortura")) {
            val html = unescape(page(phone.get(share("text" to text))))
            assertEquals("5", forms(html, "/lookup").first().toMap()["song"], "$text: ${shown(html)}")
        }
        // two artists' song is no song of one of them by another title
        val other = unescape(page(phone.get(share("text" to "Queen & David Bowie - Heroes"))))
        assertEquals(listOf("csrf" to TestApp.CSRF, "artist" to "Queen & David Bowie", "title" to "Heroes"), forms(other, "/lookup").first())
    }

    @Test fun `Audile's words are read with the album it adds when ticked where that is a song the phone knows`() {
        val phone = phone()
        for ((text, names) in listOf("Hotel California - Eagles - Hell Freezes Over (1994)" to "Eagles – Hotel California",
                                     "Hotel California - Eagles" to "Eagles – Hotel California",
                                     "Jupiter - The Bringer of Jollity - Gustav Holst" to "Gustav Holst – Jupiter - The Bringer of Jollity")) {
            val html = unescape(page(phone.get(share("text" to text, "from" to "com.mrsep.musicrecognizer"))))
            assertEquals(names, heading(html), shown(html))
        }
    }

    @Test fun `a short link that leads to no address leaves the names to type`() {
        for (to in listOf("spotify:track:4u7EnebtmKWzUH433cf5Qv", "javascript:alert(1)", "http://[::1", "")) {
            val phone = phone(sites = mapOf("GET https://spotify.link/aBcD" to HttpAnswer(302, listOf("location" to to), ByteArray(0))))
            val response = phone.get(share("text" to "https://spotify.link/aBcD", "from" to "com.spotify.music"))
            assertEquals(200, response.status, "$to: ${response.text}")
            assertEquals(listOf("+Search"), wides(page(response)), to)
            phone.parts.database.close()
        }
    }

    // --- a YouTube video shared: Make it from this video (the phone-youtube design's §5.2) ----------------------------

    private val queenVideo = "https://www.youtube.com/watch?v=fJ9rUzIMcZQ"
    private val queenOembed = "https://www.youtube.com/oembed?url=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3DfJ9rUzIMcZQ&format=json"
    private val queen = mapOf("GET $queenOembed" to HttpAnswer(200, emptyList(), Corpus.fixture("youtube/oembed.json")))
    private val make = "Make it from this video"

    @Test fun `a video shared whose song no site has a sheet of offers to make it first, and it queues the sheet`() {
        val phone = phone(sites = queen, youtube = true)
        assertEquals(null, phone.youtubeProblem(), "this test's phone makes a sheet from a video")
        val html = unescape(page(phone.get(share("text" to "https://youtu.be/fJ9rUzIMcZQ?si=Qx1",
                                                  "from" to "com.google.android.youtube"))))
        val made = forms(html, "/request")
        assertEquals(listOf(listOf("csrf" to TestApp.CSRF, "artist" to "Queen", "title" to "Bohemian Rhapsody",
                                   "youtube" to queenVideo)), made)
        assertEquals(listOf("+Make it from this video", "Fetch its sheet"), wides(html), "first, before Fetch: no site has its sheet")
        assertEquals(1, asked.get(), "oEmbed, the page's one request")

        // Pressed, as the WebView posts it: the library page's own request, its sheet made from that video.
        val answer = phone.post("/request", made.single())
        assertEquals(303, answer.status, answer.text)
        val location = assertNotNull(answer.header("Location"))
        assertTrue(location.startsWith("/#tab=requests&job="), location)
        val job = assertNotNull(phone.queue.job(location.substringAfterLast('=').toInt()))
        assertEquals(JobCommands.youtubeSheetSteps("Queen - Bohemian Rhapsody", queenVideo).map { it.args },
                     job.steps.map { it.args })
        assertEquals(1, asked.get(), "nothing downloaded or asked before the job runs")
    }

    @Test fun `a video of a song the sites have a sheet of offers to make it second, and says why where it can't`() {
        val named = share("text" to "https://youtu.be/fJ9rUzIMcZQ", "subject" to "Watch \"Eagles - Hotel California\" on YouTube")
        val html = unescape(page(phone(youtube = true).get(named)))
        assertEquals(listOf("+Fetch its sheet", make), wides(html), shown(html))
        phone?.parts?.database?.close()
        val without = unescape(page(phone().get(named)))
        assertEquals(listOf("+Fetch its sheet"), wides(without))
        assertTrue(Regex("""<p class="lead">No sheets from YouTube here: [^<]+</p>""").containsMatchIn(without), shown(without))
        assertEquals(0, asked.get(), "its subject names it")
    }

    /** A page another site sent, of a YouTube link the cache doesn't answer: Read the link, no button and no hint, and
     * nothing asked (oEmbed waits for the owner's press, as any service's). */
    @Test fun `a page another site sent of a video not read yet offers Read the link and no button`() {
        val phone = phone(sites = queen, youtube = true)
        val html = unescape(page(phone.getFrom("cross-site", share("text" to "https://youtu.be/fJ9rUzIMcZQ"))))
        assertEquals(listOf("+Read the link"), wides(html), shown(html))
        assertFalse(make in html)
        assertFalse("No sheets from YouTube here" in html || YouTubeRoutes.NO_NAMES in html, shown(html))
        assertEquals(emptyList(), forms(html, "/request"))
        assertEquals(0, asked.get())
    }

    @Test fun `a video of a song of yours under other letters makes that song's sheet, never a second song's`() {
        val phone = phone(youtube = true)
        val html = unescape(page(phone.get(share("text" to "https://youtu.be/fJ9rUzIMcZQ",
                                                  "subject" to "Watch \"Soda Estéreo - De Musica Ligera (Video Oficial)\" on YouTube"))))
        assertTrue("Best match: Soda Stereo – De Música Ligera." in html, shown(html))
        val fetched = forms(html, "/lookup").first().toMap()
        assertEquals("3", fetched["song"])
        val made = forms(html, "/request").single()
        assertEquals(listOf("csrf" to TestApp.CSRF, "song" to "3", "identity" to fetched["identity"], "youtube" to queenVideo), made)
        val answer = phone.post("/request", made)
        assertEquals(303, answer.status, answer.text)
        val job = assertNotNull(phone.queue.job(answer.header("Location")!!.substringAfterLast('=').toInt()))
        assertEquals(JobCommands.youtubeSheetSteps("Soda Stereo - De Música Ligera", queenVideo).map { it.args }, job.steps.map { it.args })
    }

    @Test fun `names typed keep the video, so its sheet is made under them, with no request`() {
        val phone = phone(sites = queen, youtube = true)
        val html = unescape(page(phone.get(share("text" to "https://youtu.be/fJ9rUzIMcZQ"))))
        assertTrue("<input type=\"hidden\" name=\"youtube\" value=\"$queenVideo\">" in
                       html.substringAfter(">Not this song?<"), shown(html))
        val typed = unescape(page(phone.get(share("artist" to "Queen", "title" to "Bohemian Rhapsody (Live Aid)",
                                                  "youtube" to queenVideo))))
        assertEquals(listOf(listOf("csrf" to TestApp.CSRF, "artist" to "Queen", "title" to "Bohemian Rhapsody (Live Aid)",
                                   "youtube" to queenVideo)), forms(typed, "/request"))
        // a `youtube` that names no video's is no video
        val bad = unescape(page(phone.get(share("artist" to "Queen", "title" to "X", "youtube" to "https://evil.example/v"))))
        assertEquals(emptyList(), forms(bad, "/request"))
        assertEquals(1, asked.get(), "the share's oEmbed alone")
    }
}
