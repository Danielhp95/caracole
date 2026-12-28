package io.github.danielhp95.caracole.server.routes

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.health.Alerts
import io.github.danielhp95.caracole.core.library.AudioStore
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.lookup.Clients
import io.github.danielhp95.caracole.core.lookup.Pacing
import io.github.danielhp95.caracole.core.lookup.SongPages
import io.github.danielhp95.caracole.core.lookup.SongbookPages
import io.github.danielhp95.caracole.core.testing.RefusingTransport
import io.github.danielhp95.caracole.server.PhoneParts
import io.github.danielhp95.caracole.server.http.LibraryName
import io.github.danielhp95.caracole.server.http.MessagePage
import io.github.danielhp95.caracole.server.http.Refused
import io.github.danielhp95.caracole.server.http.Response
import io.github.danielhp95.caracole.server.jobs.JobCommands
import io.github.danielhp95.caracole.server.jobs.JobQueue
import io.github.danielhp95.caracole.server.page.MirrorPageData
import io.github.danielhp95.caracole.server.page.PhonePageData
import io.github.danielhp95.caracole.server.routes.share.AudioSharePage
import io.github.danielhp95.caracole.server.routes.share.AudioShareView
import io.github.danielhp95.caracole.server.routes.share.SharePage
import io.github.danielhp95.caracole.server.testing.TestApp
import io.github.danielhp95.caracole.server.testing.header
import io.github.danielhp95.caracole.server.testing.text
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import org.junit.After
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertNotNull
import kotlin.test.assertTrue

/**
 * An audio file shared to the app (the chords-on-the-phone design's §8.2), as ShareActivity hands it to the server:
 * staged through AudioRoutes.stageShared (a stream read once, never held whole), then ShareRoutes' `GET /share/audio`:
 * Make sheet (the library page's `POST /audio`, which queues `caracole audio --upload=ID`) and Cancel
 * (`POST /share/audio/cancel`: the upload dropped, the share left); where the phone makes no sheet, nothing staged;
 * another site's page writes nothing.
 */
class AudioSharePageTest {
    @get:Rule val tmp = TemporaryFolder()

    private val queue = JobQueue(CoroutineScope(Job().apply { cancel() }))
    private var problem: String? = null
    private lateinit var app: TestApp
    private lateinit var audio: AudioRoutes

    /** Every file read as an MP3 of 3:18 tagged Calla Lake - River Road (the app's examiner reads Android's tags). */
    private val examiner = AudioStore.Examiner { _, format ->
        AudioStore.Audio(format, 198.4, mapOf("artist" to listOf("Calla Lake"), "title" to listOf("River Road"),
                                              "album" to listOf("Shores")))
    }

    private fun phone(): TestApp {
        val dir = tmp.newFolder()
        val state = File(dir, "state")
        app = TestApp(dir, modules = { database ->
            val store = LibraryStore(File(dir, "library"), File(state, AudioStore.FOLDER))
            val config = { database.read { PhoneConfig.read(it) } }
            val cards = PhonePageData(MirrorPageData(null), store)
            val parts = PhoneParts(database, store, state, config, queue, cards,
                                   { Clients(config(), File(state, "cache"), { RefusingTransport }, Pacing.REAL) },
                                   SongPages.NONE, SongbookPages.NONE, Alerts.NONE, Pacing.REAL, searchesLacuerda = false)
            audio = AudioRoutes(parts, AudioStore(state, examiner), { problem })
            listOf(audio, ShareRoutes(database, SearchRoutes(database, cards), TestApp.CSRF, audio = audio))
        })
        return app
    }

    @After fun down() {
        if (::app.isInitialized) app.close()
    }

    private val mp3 = "ID3".toByteArray() + ByteArray(4096)

    private fun shared(name: String = "River Road.mp3"): AudioStore.Staged = audio.stageShared(mp3.inputStream(), name)

    private fun staged(): List<String> =
        File(File(app.libraryDir.parentFile, "state"), AudioStore.FOLDER).list().orEmpty().filter { it.startsWith(".upload-") }
            .filter { !it.endsWith(".json") }

    private fun page(response: Response): String {
        assertEquals(200, response.status, response.text)
        assertEquals(MessagePage.HTML, response.header("Content-Type"))
        assertEquals(MessagePage.csp, response.header("Content-Security-Policy"), "no script, the style by its hash")
        return response.text.substringAfter("</header>")
    }

    /** The fields of the form posting to [action], hidden or typed, in order. */
    private fun form(html: String, action: String): List<Pair<String, String>> {
        val form = Regex("""<form[^>]*action="$action"[^>]*>(.*?)</form>""", RegexOption.DOT_MATCHES_ALL).find(html)
            ?: throw AssertionError("no form to $action: $html")
        return Regex("""<input (?:type="hidden" )?name="([^"]*)" value="([^"]*)"""").findAll(form.groupValues[1])
            .map { it.groupValues[1] to it.groupValues[2].replace("&amp;", "&") }.toList()
    }

    /** The page's wide buttons, in order, the filled one marked "+". */
    private fun wides(html: String): List<String> =
        Regex("""class="wide( second)?"[^>]*>(?:<svg.*?</svg>)?([^<]*)<""", RegexOption.DOT_MATCHES_ALL).findAll(html)
            .map { (if (it.groupValues[1].isEmpty()) "+" else "") + it.groupValues[2] }.toList()

    private fun leads(html: String): List<String> =
        Regex("""<p class="lead">(.*?)</p>""", RegexOption.DOT_MATCHES_ALL).findAll(html).map { it.groupValues[1] }.toList()

    /** The page of [view], drawn without a server. */
    private fun drawn(view: AudioShareView): String = page(AudioSharePage.page(view, TestApp.CSRF, LibraryName.phone("")))

    @Test fun `the page has the share page's look, the file in a box, what to do as wide as the page`() {
        val app = phone()
        val up = shared()
        val whole = app.get("/share/audio?upload=${up.id}").text
        assertTrue("<header class=\"head\"><a class=\"close\" href=\"/share/cancel\"" in whole, "its × leaves the share")
        val html = whole.substringAfter("</header>")
        assertTrue("<span class=\"row-name\">River Road.mp3<small>MP3 · 3:18</small></span>" in html, html)
        assertEquals(listOf("+Make sheet", "Cancel"), wides(html))
        assertEquals(emptyList(), leads(html), "a song new to the library: nothing to say of it")

        val yours = AudioShareView("u1", "a.mp3", "MP3", "3:18", "Calla Lake", "River Road", song = "Calla Lake - River Road")
        val row = { v: AudioShareView -> Regex("""row-name">Calla Lake - River Road<small>([^<]*)<""").find(drawn(v))?.groupValues?.get(1) }
        assertEquals("In your library, with no sheet yet.", row(yours))
        val beside = yours.copy(sheet = AudioShareView.SHEET_SITES, replaces = "youtube")
        assertEquals("In your library. Its auto chords are made beside the sheet it has.", row(beside))
        assertEquals(listOf("+Make auto chords", "Cancel"), wides(drawn(beside)))
        assertEquals(listOf(AudioSharePage.REPLACES["youtube"]), leads(drawn(beside)))
        val again = yours.copy(sheet = AudioShareView.SHEET_AUTO, heard = true)
        assertEquals("In your library. Its auto sheet is made again from this file.", row(again))
        assertEquals(listOf("+Make sheet", "Cancel"), wides(drawn(again)))
        assertEquals(listOf(AudioSharePage.HEARD), leads(drawn(again)))

        val kept = drawn(AudioShareView("u1", "Calla Lake - River Road", kept = "Calla Lake - River Road", journal = "/#tab=requests&job=3"))
        assertEquals(listOf("+Open the Journal", "Done"), wides(kept))
        assertTrue("href=\"/#tab=requests&amp;job=3\"" in kept, kept)
        assertEquals(listOf(AudioSharePage.KEPT.replace("{song}", "Calla Lake - River Road")), leads(kept))
        for (stopped in listOf(AudioShareView(null, "a.mp3", why = "No sheets from audio files here: no models."),
                               AudioShareView("u1", "a.mp3", gone = "Its upload is gone."))) {
            val said = drawn(stopped)
            assertEquals(listOf("Close"), wides(said))
            assertTrue("href=\"${SharePage.CANCEL}\"" in said, said)
            assertEquals(listOf(stopped.why ?: stopped.gone), leads(said))
        }
    }

    @Test fun `a shared MP3 gives the page with its guess, and Make sheet queues the audio job`() {
        val app = phone()
        val up = shared()
        val html = page(app.get("/share/audio?upload=${up.id}"))
        val make = form(html, "/audio")
        assertEquals(listOf("csrf" to TestApp.CSRF, "upload" to up.id, "artist" to "Calla Lake", "title" to "River Road"),
                     make)
        assertEquals(listOf("csrf" to TestApp.CSRF, "upload" to up.id), form(html, AudioSharePage.CANCEL))

        // Make sheet, as the WebView posts the form: the job queued, its line on the Journal.
        val answer = app.post("/audio", make.drop(1))
        assertEquals(303, answer.status, answer.text)
        val location = assertNotNull(answer.header("Location"))
        assertTrue(location.startsWith("/#tab=requests&job="), location)
        val job = assertNotNull(queue.job(location.substringAfterLast('=').toInt()))
        assertEquals(listOf("audio", "--progress", "--upload=${up.id}", "--song=Calla Lake - River Road"),
                     job.steps.single().args)
        assertEquals(setOf(up.id), JobCommands.uploadsNamed(queue.snapshot()))
    }

    @Test fun `Cancel drops the file and leaves the share, but never a file its sheet is queued from`() {
        val app = phone()
        val up = shared()
        val answer = app.post(AudioSharePage.CANCEL, listOf("upload" to up.id))
        assertEquals(303, answer.status, answer.text)
        assertEquals("/share/cancel", answer.header("Location"))
        assertEquals(emptyList<String>(), staged())
        // Cancel again (a page reloaded): the share is left all the same.
        assertEquals(303, app.post(AudioSharePage.CANCEL, listOf("upload" to up.id)).status)

        val queued = shared()
        assertEquals(303, app.post("/audio", listOf("upload" to queued.id, "artist" to "Calla Lake",
                                                    "title" to "River Road")).status)
        val refused = app.post(AudioSharePage.CANCEL, listOf("upload" to queued.id))
        assertEquals(409, refused.status, refused.text)
        assertTrue(AudioRoutes.WAITS in refused.text, refused.text)
        assertEquals(1, staged().size)
        assertEquals(403, app.post(AudioSharePage.CANCEL, listOf("upload" to queued.id), token = "forged").status)
    }

    @Test fun `where the phone makes no sheet, nothing is staged and no Make sheet offered`() {
        val app = phone()
        problem = "the chord models aren't downloaded (Settings › Chords from audio)"
        val refused = assertFailsWith<Refused> { shared() }
        assertEquals(409, refused.status)
        assertEquals(emptyList<String>(), staged())
        val html = page(app.get("/share/audio?name=River%20Road.mp3"))
        assertFalse("action=\"/audio\"" in html, "no Make sheet")
    }

    @Test fun `a page another site sends the phone to writes nothing`() {
        val app = phone()
        val up = shared()
        val before = staged()
        val response = app.get("/share/audio?upload=${up.id}", "sec-fetch-site" to "cross-site")
        assertTrue(response.status == 200 || response.status == 403, response.text)
        assertEquals(before, staged(), "nothing staged or dropped")
        assertTrue(queue.snapshot().isEmpty(), "nothing queued")
        // Its forms post with the form token: another site's can't (403), and nothing is dropped or queued.
        val forged = app.post(AudioSharePage.CANCEL, listOf("upload" to up.id), "sec-fetch-site" to "cross-site",
                              "origin" to "https://evil.example", token = null)
        assertEquals(403, forged.status, forged.text)
        assertEquals(before, staged())
    }
}
