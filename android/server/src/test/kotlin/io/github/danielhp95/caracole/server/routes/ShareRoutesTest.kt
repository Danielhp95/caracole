package io.github.danielhp95.caracole.server.routes

import io.github.danielhp95.caracole.core.config.PhoneConfig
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
import io.github.danielhp95.caracole.server.testing.header
import io.github.danielhp95.caracole.server.testing.text
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import org.junit.After
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.net.URLEncoder
import java.util.concurrent.atomic.AtomicInteger
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNotNull
import kotlin.test.assertTrue

/**
 * The page of a song shared to the app (`GET /share`), over the phone as the app assembles it and the search corpus's
 * `ug` fixture: Get it as the library page's `POST /lookup`, no tab site asked for any of it; a link alone of
 * Spotify's or Apple Music's read by asking its service once (the answers each gave caracole on 2026-11-10,
 * tests/fixtures/spotify/, itunes/, youtube/), and only when the app's own page asked; a service off asked nothing; a
 * failure no miss; what the app sent escaped; a YouTube video's Make its sheet queued.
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
    private fun phone(fixture: String? = "ug", sites: Map<String, HttpAnswer> = emptyMap(), youtube: Boolean = false): Phone {
        val database = TestDb.fresh(tmp.newFolder())
        if (fixture != null) database.writeBlocking { Fixtures.load(it, "search/fixtures/$fixture.jsonl") }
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
        assertEquals(MessagePage.csp, response.header("Content-Security-Policy"), "no script, the style by its hash")
        return response.text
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

    @Test fun `a link alone of a service caracole doesn't ask names no song, and nothing is searched or asked`() {
        val phone = phone()
        val html = page(phone.get(share("text" to "https://link.deezer.com/s/34URX4HSZ3LKo4ZRnW3Sm", "from" to "deezer.android.app")))
        assertFalse("Best match" in html)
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
            assertTrue(">Read the link</button>" in html, site)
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
        assertTrue("Read from Spotify's page: <strong>Queen – Bohemian Rhapsody</strong>." in read, shown(read))
        assertFalse(">Read the link</button>" in read)
        assertEquals(1, asked.get(), "one request: the track's page")
        // From then on the cache answers, with no request, whoever sent the page.
        val again = unescape(page(phone.getFrom("cross-site", target)))
        assertTrue("Read from Spotify's page: <strong>Queen – Bohemian Rhapsody</strong>." in again, shown(again))
        assertEquals(1, asked.get())
    }

    @Test fun `the app's own share page and a link of caracole's pages ask the service by themselves`() {
        val apple = "https://itunes.apple.com/lookup?id=1440833334&country=us"
        val phone = phone(sites = mapOf("GET $spotifyTrack" to spotifyPage,
                                        "GET $apple" to HttpAnswer(200, emptyList(), Corpus.fixture("itunes/lookup-song.json"))))
        for ((site, text, said) in listOf(
            Triple("none", spotifyTrack, "Read from Spotify's page: <strong>Queen – Bohemian Rhapsody</strong>."),
            Triple("same-origin", "https://music.apple.com/us/album/love-me-do/1440833098?i=1440833334",
                   "Read from Apple Music's catalogue: <strong>The Beatles – Love Me Do</strong>."),
        )) {
            val html = unescape(page(phone.getFrom(site, share("text" to text))))
            assertTrue(said in html, "$site: ${shown(html)}")
            assertFalse(">Read the link</button>" in html, site)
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
        assertTrue("<li>Text: <code>&lt;script&gt;alert(1)&lt;/script&gt; - &quot;x&quot;</code></li>" in html, shown(html))
        assertTrue("<li>Subject: <code>a &amp; b</code></li>" in html, shown(html))
    }

    // --- a YouTube video shared: Make its sheet from this video (the phone-youtube design's §5.2) ---------------------

    private val queenVideo = "https://www.youtube.com/watch?v=fJ9rUzIMcZQ"
    private val queenOembed = "https://www.youtube.com/oembed?url=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3DfJ9rUzIMcZQ&format=json"
    private val queen = mapOf("GET $queenOembed" to HttpAnswer(200, emptyList(), Corpus.fixture("youtube/oembed.json")))
    private val make = ">Make its sheet from this video</button>"

    /** Each `<form>`'s action in the page's order, and where Make its sheet's button stands among them. */
    private fun actions(html: String): List<String> =
        Regex("""<form[^>]*action="([^"]*)"""").findAll(html).map { it.groupValues[1] }.toList()

    @Test fun `a video shared whose song no site has a sheet of offers Make its sheet first, and it queues the sheet`() {
        val phone = phone(sites = queen, youtube = true)
        assertEquals(null, phone.youtubeProblem(), "this test's phone makes a sheet from a video")
        val html = unescape(page(phone.get(share("text" to "https://youtu.be/fJ9rUzIMcZQ?si=Qx1",
                                                  "from" to "com.google.android.youtube"))))
        val made = forms(html, "/request")
        assertEquals(listOf(listOf("csrf" to TestApp.CSRF, "artist" to "Queen", "title" to "Bohemian Rhapsody",
                                   "youtube" to queenVideo)), made)
        assertEquals("/request", actions(html).first(), "first, before Fetch: no site has its sheet")
        assertFalse(Regex("""class="btn primary"[^>]*aria-label="Fetch""").containsMatchIn(html), "Fetch comes second")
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

    /** A page another site sent, of a YouTube link the cache doesn't answer: Read the link, no button and no hint, and
     * nothing asked (oEmbed waits for the owner's press, as any service's). */
    @Test fun `a page another site sent of a video not read yet offers Read the link and no button`() {
        val phone = phone(sites = queen, youtube = true)
        val html = unescape(page(phone.getFrom("cross-site", share("text" to "https://youtu.be/fJ9rUzIMcZQ"))))
        assertTrue(">Read the link</button>" in html, shown(html))
        assertFalse(make in html)
        assertFalse("No sheets from YouTube here" in html || YouTubeRoutes.NO_NAMES in html, shown(html))
        assertEquals(emptyList(), forms(html, "/request"))
        assertEquals(0, asked.get())
    }

    @Test fun `Edit keeps the video, so the names typed are the ones its sheet is made under, with no request`() {
        val phone = phone(sites = queen, youtube = true)
        val html = unescape(page(phone.get(share("text" to "https://youtu.be/fJ9rUzIMcZQ"))))
        assertTrue("<input type=\"hidden\" name=\"youtube\" value=\"$queenVideo\">" in
                       html.substringAfter("<summary class=\"btn\">Edit</summary>"), shown(html))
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
