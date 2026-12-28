package io.github.danielhp95.caracole

import android.content.Intent
import android.webkit.WebView
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.runner.lifecycle.ActivityLifecycleMonitorRegistry
import androidx.test.runner.lifecycle.Stage
import io.github.danielhp95.caracole.Pages.waitUntil
import io.github.danielhp95.caracole.core.http.HttpAnswer
import io.github.danielhp95.caracole.core.http.Transport
import io.github.danielhp95.caracole.core.http.TransportError
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Fixtures
import io.github.danielhp95.caracole.server.jobs.JobCommands
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.json.JSONArray
import org.json.JSONObject
import org.json.JSONTokener
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.io.BufferedReader
import java.io.InputStreamReader
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/**
 * A song's or an artist's link shared to caracole as text, in the app (no computer; CaracoleTestRunner: every site refused):
 *
 *     android/scripts/device-test.sh ShareLinkTest
 *
 * The phone's database holds the search corpus's `ug` fixture (an index with Eagles - Hotel California). A share, as
 * Android's share sheet sends it to ShareLinkActivity (ACTION_SEND, text/plain), is logged under `caracole-share` as
 * it came, and opens on the library screen, already open (a single-task activity: its new intent), the page of what
 * it names: whose song it is, what to do, what the sites have. Fetch its sheet posts the library page's own lookup, which
 * lands on the Requests tab and queues `caracole get` with the index's song; its × takes the screen back to the library
 * page and behind the app that shared; a link alone of Spotify's is read from its track page, asked once (a fake site's
 * answer: tests/fixtures/spotify/track.html) by the page itself, its cover asked once by the page's `<img>`, as is one a
 * link of caracole's own page leads to (the WebView's `Sec-Fetch-Site` none and same-origin: ShareRoutes.asks), and one
 * Spotify won't answer (every site refused) says so in one line and has the names to type, searched again; an artist's
 * shows their photo and songs; a YouTube video offers Make it from this video, or the one hint of why not.
 *
 * The library screen is reached through the lifecycle monitor, never ActivityScenario, which loses track of a
 * single-task activity that gets a new intent.
 */
@RunWith(AndroidJUnit4::class)
class ShareLinkTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context get() = instrumentation.targetContext

    @Before fun anIndexAndTheLibraryScreen() {
        Corpus.open = { name -> runCatching { instrumentation.context.assets.open("conformance/$name") }.getOrNull() }
        Corpus.openFixture = { name -> runCatching { instrumentation.context.assets.open("fixtures/$name") }.getOrNull() }
        val phone = Caracole.phone(context)
        // Once a process: the tests of a class share the app's database.
        phone.parts.database.writeBlocking { db ->
            if (db.one("SELECT COUNT(*) FROM ug_index") { it.long(0) } == 0L) Fixtures.load(db, "search/fixtures/ug.jsonl")
        }
        phone.search.invalidate()
        context.startActivity(Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        // A first start with no address opens Settings over it; a share brings the screen back in front.
        waitUntil("the library page") { found() != null && library() }
    }

    @After fun leave() {
        Caracole.sitesForTests = CaracoleTestRunner.REFUSING
        instrumentation.runOnMainSync { (at(Stage.RESUMED) ?: at(Stage.STOPPED) ?: at(Stage.PAUSED))?.finish() }
        waitUntil("the library screen gone") { listOf(Stage.RESUMED, Stage.PAUSED, Stage.STOPPED).all { at(it) == null } }
    }

    /** The library screen in [stage], else null. */
    private fun at(stage: Stage): MainActivity? {
        var found: MainActivity? = null
        val look = { found = ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(stage)
            .filterIsInstance<MainActivity>().firstOrNull() }
        if (android.os.Looper.myLooper() == android.os.Looper.getMainLooper()) look() else instrumentation.runOnMainSync(look)
        return found
    }

    private fun found(): MainActivity? = at(Stage.RESUMED) ?: at(Stage.PAUSED) ?: at(Stage.STOPPED)

    private fun screen(): MainActivity = found() ?: throw AssertionError("no library screen")

    /** A finger's tap on the page's first [selector], as the owner taps it (a gesture the WebView hears as one). */
    private fun tap(selector: String) {
        val where = evaluate("""(() => { const e = document.querySelector(${JSONObject.quote(selector)});
            if (!e) return null; e.scrollIntoView({block: 'center'}); const r = e.getBoundingClientRect();
            return JSON.stringify({x: r.left + r.width / 2, y: r.top + r.height / 2, w: window.innerWidth}); })()""")
            ?: throw AssertionError("nothing to tap: $selector")
        val at = JSONObject(where as String)
        val origin = IntArray(2)
        var scale = 1f
        instrumentation.runOnMainSync {
            val web = screen().findViewById<WebView>(R.id.web)
            web.getLocationOnScreen(origin)
            scale = web.width / at.getDouble("w").toFloat()
        }
        val x = origin[0] + at.getDouble("x") * scale
        val y = origin[1] + at.getDouble("y") * scale
        instrumentation.uiAutomation.executeShellCommand("input tap ${x.toInt()} ${y.toInt()}").close()
    }

    /** [script]'s value in the screen's page. */
    private fun evaluate(script: String): Any? {
        var raw: String? = null
        val latch = CountDownLatch(1)
        instrumentation.runOnMainSync {
            screen().findViewById<WebView>(R.id.web).evaluateJavascript(script) { raw = it; latch.countDown() }
        }
        check(latch.await(10, TimeUnit.SECONDS)) { "no answer from the page to: $script" }
        val value = (JSONTokener("[${raw ?: "null"}]").nextValue() as JSONArray).get(0)
        return if (value == JSONObject.NULL) null else value
    }

    /** The address of the document the page shows, once it has loaded whole; null before. The WebView's own url is
     * the next page's as soon as it is asked for, while the document is still the last one. */
    private fun loaded(): String? = evaluate("document.readyState === 'complete' ? location.href : null") as String?

    private fun library(): Boolean = loaded()?.substringBefore('#')?.removeSuffix("/") == Pages.origin()

    private fun shownAt(what: String, part: String) = waitUntil(what) { loaded()?.contains(part) == true }

    private fun text(selector: String): String =
        evaluate("(document.querySelector('$selector') || {}).textContent || ''") as String

    /** Whose song (or whom) the page says it is: "Artist – Title", "Artist – Name" for an artist. */
    private fun who(): String = text(".who p") + " – " + text(".who h2")

    /** The sites' answers, by address, what was asked of them written to [asked]; any other address refused. */
    private fun sites(asked: MutableList<String>, vararg answers: Pair<String, HttpAnswer>) {
        val of = answers.toMap()
        Caracole.sitesForTests = Transport { request ->
            synchronized(asked) { asked += request.url }
            of[request.url] ?: throw TransportError("refused", request.url)
        }
    }

    private fun page(fixture: String, type: String = "text/html") =
        HttpAnswer(200, listOf("content-type" to type), Corpus.fixture(fixture))

    /** A small JPEG, as an image host answers one. */
    private fun jpeg(): HttpAnswer {
        val bytes = java.io.ByteArrayOutputStream()
        android.graphics.Bitmap.createBitmap(64, 64, android.graphics.Bitmap.Config.ARGB_8888)
            .compress(android.graphics.Bitmap.CompressFormat.JPEG, 80, bytes)
        return HttpAnswer(200, listOf("content-type" to "image/jpeg"), bytes.toByteArray())
    }

    /** Once the page's picture is there: its bytes shown, its × over it, the finger's. */
    private fun pictured() {
        waitUntil("the picture") { evaluate("Array.from(document.querySelectorAll('.hero img')).some(i => i.naturalWidth > 0)") == true }
        assertEquals("the × is over the picture", true, evaluate("""(() => {
            const close = document.querySelector('.hero .close'), r = close.getBoundingClientRect();
            return close.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)); })()"""))
    }

    /** What a music app's share sends caracole: ACTION_SEND of text/plain to the share target. */
    private fun share(text: String, subject: String? = null) = context.startActivity(
        Intent(Intent.ACTION_SEND).setClass(context, ShareLinkActivity::class.java).setType("text/plain")
            .putExtra(Intent.EXTRA_TEXT, text)
            .apply { if (subject != null) putExtra(Intent.EXTRA_SUBJECT, subject) }
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
    )

    @Test fun aSongSharedFromAMusicAppShowsItsBestMatchAndGetItLooksItUp() {
        share("Eagles - Hotel California https://link.example/s/30x", subject = "Hotel California")
        shownAt("the share's page", "/share?")
        assertEquals("Eagles – Hotel California", who())
        assertEquals("Chords", text(".tile-name"))
        assertEquals("UG", text(".tile-source"))

        val queue = Caracole.phone(context).queue
        val before = queue.snapshot().map { it.id }.toSet()
        evaluate("document.querySelector('form[action=\"/lookup\"] button.wide').click(); true")
        waitUntil("the lookup queued") { queue.snapshot().any { it.id !in before } }
        val id = queue.snapshot().first { it.id !in before }.id
        shownAt("the Requests tab", "#tab=requests")
        val job = runBlocking { withTimeout(120_000) { queue.await(id) } }
        assertEquals(JobCommands.lookupSteps("Eagles", "Hotel California", ug = "eagles/hotel-california").map { it.args },
                     job.steps.map { it.args })
    }

    @Test fun closingTakesTheScreenBackToTheLibraryAndTheAppThatSharedInFront() {
        share("Eagles - Hotel California")
        shownAt("the share's page", "/share?")
        waitUntil("the screen in front") { at(Stage.RESUMED) != null }
        tap("a[href=\"/share/cancel\"]")
        waitUntil("the library page again, the share left") { library() }
        // The screen went behind the app that shared (here, the launcher): stopped, never finished.
        waitUntil("the screen behind, now ${listOf(Stage.RESUMED, Stage.PAUSED, Stage.STOPPED).firstOrNull { at(it) != null }}") {
            at(Stage.STOPPED) != null
        }
    }

    @Test fun aSpotifyLinkAloneIsReadFromItsPageAskedOnce() {
        val track = "https://open.spotify.com/track/4u7EnebtmKWzUH433cf5Qv"
        val asked = mutableListOf<String>()
        sites(asked, track to page("spotify/track.html"), COVER to jpeg())
        share("$track?si=0f3c1c4d5e6f4a7b")
        shownAt("the share's page", "/share?")
        assertEquals("Queen – Bohemian Rhapsody", who())
        // Asked by itself: the share's loadUrl comes with Sec-Fetch-Site none, so no Read the link is offered.
        assertEquals(false, evaluate("document.querySelector('form[method=post][action=\"/share\"]') !== null"))
        pictured()
        assertEquals("its page once, its cover once", listOf(track, COVER), synchronized(asked) { asked.toList() })
        assertEquals(true, evaluate("document.querySelector('form[action=\"/lookup\"] input[name=title][value=\"Bohemian Rhapsody\"]') !== null"))
    }

    @Test fun anArtistSharedFromSpotifyShowsTheirPhotoAndTheirSongs() {
        val link = "https://open.spotify.com/artist/1dfeR4HaWDbWqFHLkxsg1d"
        val asked = mutableListOf<String>()
        val eagles = Corpus.fixture("spotify/artist.html").toString(Charsets.UTF_8).replace("Queen", "Eagles")
        sites(asked, link to HttpAnswer(200, listOf("content-type" to "text/html"), eagles.toByteArray()), PHOTO to jpeg())
        share("$link?si=Zx12")
        shownAt("the share's page", "/share?")
        assertEquals("Artist – Eagles", who())
        assertEquals("/#q=Eagles&all=1", evaluate("document.querySelector('a.wide').getAttribute('href')"))
        assertEquals(true, evaluate("Array.from(document.querySelectorAll('.tile-name')).some(e => e.textContent === 'Hotel California')"))
        pictured()
        assertEquals("their page once, their photo once", listOf(link, PHOTO), synchronized(asked) { asked.toList() })
    }

    /** The share page asks a link's service by itself only for a page the WebView says no other site sent
     * (`Sec-Fetch-Site` none or same-origin: ShareRoutes.asks): the share intent's loadUrl is one
     * ([aSpotifyLinkAloneIsReadFromItsPageAskedOnce]), and so is a link of caracole's own page, tapped. */
    @Test fun aLinkToTheSharePageTappedOnCaracolesPageAsksTheServiceByItself() {
        val track = "https://open.spotify.com/track/7tFiyTwD0nx5a1eklYtX2J"
        val asked = mutableListOf<String>()
        val cover = COVER.dropLast(1) + "1"  // a picture of its own: another test's is kept already
        val read = Corpus.fixture("spotify/track.html").toString(Charsets.UTF_8).replace(COVER, cover)
        sites(asked, track to HttpAnswer(200, listOf("content-type" to "text/html"), read.toByteArray()), cover to jpeg())
        // A link on the library page, as a page of caracole's own would carry one.
        evaluate("""(() => { const a = document.createElement('a'); a.id = 'to-share';
            a.href = '/share?text=' + encodeURIComponent(${JSONObject.quote(track)});
            a.textContent = 'the share page'; a.style.cssText = 'position:fixed;top:40%;left:10px;z-index:99999;' +
            'padding:24px;background:#fff'; document.body.appendChild(a); return true; })()""")
        evaluate("document.getElementById('to-share').click(); true")
        shownAt("the share's page", "/share?")
        assertEquals("Queen – Bohemian Rhapsody", who())
        assertEquals(false, evaluate("document.querySelector('form[method=post][action=\"/share\"]') !== null"))
        assertEquals("asked once", 1, synchronized(asked) { asked.count { it == track } })
    }

    @Test fun aLinkItCantReadSaysSoAndTheNamesTypedAreSearched() {
        share("https://open.spotify.com/track/40riOy7x9W7GXjyGp4pjAv?si=1")
        shownAt("the share's page", "/share?")
        assertEquals("Couldn't read the link", text(".who h2"))
        assertTrue(text(".lead"), text(".lead").startsWith("Asking Spotify failed (refused"))
        evaluate("(() => { const f = document.querySelector('form[action=\"/share\"]'); " +
            "f.artist.value = 'Eagles'; f.title.value = 'Hotel California'; f.submit(); return true; })()")
        shownAt("the names searched", "artist=Eagles")
        assertEquals("Eagles – Hotel California", who())
        assertEquals("Chords", text(".tile-name"))
    }

    /** A YouTube video shared from YouTube's app (the phone-youtube design's §5.2): its names read by YouTube's oEmbed,
     * asked once (a fake answer: tests/fixtures/youtube/oembed.json), its thumbnail once, and Make it from this video
     * where this phone makes one (Phone.youtubeOffered), posting the library page's request with `youtube` and the form
     * token, else no button and the one hint that says why; nothing of yt-dlp run by the page. The names typed again carry
     * the video. */
    @Test fun aYouTubeVideoSharedOffersItsSheetFromTheVideoOrSaysWhyNot() {
        val oembed = "https://www.youtube.com/oembed?url=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3DfJ9rUzIMcZQ&format=json"
        val thumb = "https://i.ytimg.com/vi/fJ9rUzIMcZQ/hqdefault.jpg"
        val asked = mutableListOf<String>()
        sites(asked, oembed to page("youtube/oembed.json", "application/json"), thumb to jpeg())
        val phone = Caracole.phone(context)
        val queue = phone.queue
        val before = queue.snapshot().map { it.id }.toSet()
        share("https://youtu.be/fJ9rUzIMcZQ?si=Qx1")
        shownAt("the share's page", "/share?")
        assertEquals("Queen – Bohemian Rhapsody", who())
        pictured()
        assertEquals("its names once, its thumbnail once", listOf(oembed, thumb), synchronized(asked) { asked.toList() })
        val why = phone.youtubeOffered()
        val button = "form[method=post][action=\"/request\"] button"
        if (why == null) {
            assertEquals("Make it from this video", evaluate("document.querySelector('$button').textContent"))
            assertEquals("https://www.youtube.com/watch?v=fJ9rUzIMcZQ",
                         evaluate("document.querySelector('form[action=\"/request\"] input[name=youtube]').value"))
            assertEquals(true, evaluate("document.querySelector('form[action=\"/request\"] input[name=csrf]').value.length > 0"))
        } else {
            assertEquals(false, evaluate("document.querySelector('$button') !== null"))
            val hint = "No sheets from YouTube here: $why."
            assertEquals(1, (evaluate("Array.from(document.querySelectorAll('p.lead')).filter(p => p.textContent === " +
                                          "${JSONObject.quote(hint)}).length") as Number).toInt())
        }
        assertEquals(true, evaluate("document.querySelector('details.fold form[action=\"/share\"] input[name=youtube]')" +
                                        ".value === 'https://www.youtube.com/watch?v=fJ9rUzIMcZQ'"))
        assertEquals("nothing queued by the page", before, queue.snapshot().map { it.id }.toSet())
        assertEquals("nothing more asked", 2, synchronized(asked) { asked.size })
    }

    @Test fun eachShareIsLoggedAsItCame() {
        share("Listen to “Hotel California” https://x.example/1", subject = "Eagles")
        shownAt("the share's page", "/share?")
        val log = Runtime.getRuntime().exec(arrayOf("logcat", "-d", "-s", "${SharedLink.TAG}:I")).inputStream.use {
            BufferedReader(InputStreamReader(it)).readText()
        }
        assertTrue(log, "text=\"Listen to “Hotel California” https://x.example/1\" subject=\"Eagles\" title=null" in log)
    }

    private companion object {
        /** The pictures the fixtures' pages name (their `og:image`). */
        const val COVER = "https://i.scdn.co/image/ab67616d0000b273e319baafd16e84f0408af2a0"
        const val PHOTO = "https://i.scdn.co/image/ab6761610000e5eb73e4d22612ac8d944b5789b4"
    }
}
