package io.github.danielhp95.caracole.server.routes

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.health.Alerts
import io.github.danielhp95.caracole.core.library.AudioStore
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.library.Versions
import io.github.danielhp95.caracole.core.lookup.Clients
import io.github.danielhp95.caracole.core.lookup.Pacing
import io.github.danielhp95.caracole.core.lookup.SongPages
import io.github.danielhp95.caracole.core.lookup.SongbookPages
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.RefusingTransport
import io.github.danielhp95.caracole.server.PhoneParts
import io.github.danielhp95.caracole.server.files.Recordings
import io.github.danielhp95.caracole.server.http.Body
import io.github.danielhp95.caracole.server.http.Response
import io.github.danielhp95.caracole.server.jobs.JobQueue
import io.github.danielhp95.caracole.server.page.MirrorPageData
import io.github.danielhp95.caracole.server.page.PhonePageData
import io.github.danielhp95.caracole.server.testing.TestApp
import io.github.danielhp95.caracole.server.testing.header
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonPrimitive
import org.junit.After
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertTrue
import java.io.File
import java.util.Base64

/** GET /audio/song on the phone (web/audio_routes.py's `song_audio`; tests/test_web_audio_play.py the computer's): a
 * song's recording, found by its record alone, whole or a range of it, for its card to play; nothing else. */
class AudioSongRouteTest {
    @get:Rule val tmp = TemporaryFolder()
    private lateinit var app: TestApp
    private lateinit var recordings: Recordings
    private val queue = JobQueue(CoroutineScope(Job().apply { cancel() }))

    /** How the route measures a file found (AudioRoutes' `measure`): a test shrinks or deletes it there. */
    private var measure: (File) -> Long = { it.length() }

    private fun phone(): TestApp {
        val dir = tmp.newFolder()
        val state = File(dir, "state")
        app = TestApp(dir, modules = { database ->
            val store = LibraryStore(File(dir, "library"), File(state, AudioStore.FOLDER))
            val config = { database.read { PhoneConfig.read(it) } }
            val parts = PhoneParts(database, store, state, config, queue, PhonePageData(MirrorPageData(null), store),
                                   { Clients(config(), File(state, "cache"), { RefusingTransport }, Pacing.REAL) },
                                   SongPages.NONE, SongbookPages.NONE, Alerts.NONE, Pacing.REAL, searchesLacuerda = false)
            val audio = AudioStore(state, AudioStore.Examiner { _, _ -> throw IllegalStateException("nothing read") })
            listOf(AudioRoutes(parts, audio, { null }, measure = { measure(it) },
                               recordings = Recordings(database, audio).also { recordings = it }))
        })
        return app
    }

    @After fun down() {
        if (::app.isInitialized) app.close()
    }

    private fun song(audio: String?, title: String = "Greensleeves"): Long = app.database.writeBlocking { db ->
        val store = LibraryStore(app.libraryDir, File(tmp.root, "audio"))
        val song = store.add(db, "Traditional", title, now = "2026-12-01T00:00:00Z")
        if (audio != null) Versions.updateSong(db, song.id, mapOf("audio_path" to audio))
        song.id
    }

    private fun bytes(response: Response): ByteArray = when (val body = response.body) {
        is Body.Bytes -> body.bytes
        is Body.FromFile -> body.open().use { it.readBytes() }
        else -> ByteArray(0)
    }

    @Test fun `the songs audio is served whole with its type and ranges`() {
        phone()
        val file = tmp.newFile("Greensleeves.mp3").apply { writeBytes(ByteArray(64) { it.toByte() }) }
        val id = song(file.path)
        val whole = app.get("/audio/song?song=$id")
        assertEquals(200, whole.status)
        assertContentEquals(file.readBytes(), bytes(whole))
        assertEquals("audio/mpeg", whole.header("Content-Type"))
        assertEquals("bytes", whole.header("Accept-Ranges"))
        assertEquals("no-store", whole.header("Cache-Control"))
        val part = app.get("/audio/song?song=$id", "range" to "bytes=2-9")
        assertEquals(206, part.status)
        assertContentEquals(file.readBytes().copyOfRange(2, 10), bytes(part))
        assertEquals("bytes 2-9/64", part.header("Content-Range"))
        val last = app.get("/audio/song?song=$id", "range" to "bytes=-4")
        assertEquals("bytes 60-63/64", last.header("Content-Range"))
        val past = app.get("/audio/song?song=$id", "range" to "bytes=64-")
        assertEquals(416, past.status)
        assertEquals("bytes */64", past.header("Content-Range"))
    }

    @Test fun `another sites page gets nothing and a mark of other audio neither`() {
        phone()
        val own = song(tmp.newFile("own.mp3").apply { writeBytes(ByteArray(64)) }.path)
        val refused = app.get("/audio/song?song=$own", "sec-fetch-site" to "cross-site")
        assertEquals(403, refused.status)
        assertEquals(null, refused.header("Content-Range"))
        assertEquals(200, app.get("/audio/song?song=$own", "sec-fetch-site" to "same-origin").status)
        val mark = app.database.read { AudioStore.markOf(Songs.byId(it, own)!!) }
        assertEquals(200, app.get("/audio/song?song=$own&v=$mark").status)
        app.database.writeBlocking { db -> Versions.updateSong(db, own, mapOf("audio_mtime" to 12.5)) }
        assertEquals(404, app.get("/audio/song?song=$own&v=$mark").status)
    }

    /** A sheet's page runs in a sandbox: its request has no cookie of the launch's and is another site's. It is let in
     * by the key its page was given, to that song's recording as it was then. */
    @Test fun `a sheet hears its recording by its key alone`() {
        phone()
        fun sheets(target: String, vararg headers: Pair<String, String?>) = app.handle(
            TestApp.request("GET", target, mapOf("sec-fetch-site" to "cross-site", *headers), ByteArray(0), null))
        val file = tmp.newFile("own.mp3").apply { writeBytes(ByteArray(64) { it.toByte() }) }
        val id = song(file.path)
        val other = song(tmp.newFile("other.mp3").apply { writeBytes(ByteArray(64)) }.path, "Scarborough Fair")
        fun key(of: Long) = app.database.read { db -> Songs.byId(db, of)!! }.let { recordings.keyOf(it, recordings.playable(it)!!) }
        val asked = "/audio/song?song=$id&key=${key(id)}"
        val part = sheets(asked, "range" to "bytes=2-9")
        assertEquals(206, part.status)
        assertContentEquals(file.readBytes().copyOfRange(2, 10), bytes(part))
        assertEquals("cross-origin", part.header("Cross-Origin-Resource-Policy"))
        assertEquals("same-origin", app.get("/audio/song?song=$id").header("Cross-Origin-Resource-Policy"))
        for (wrong in listOf("/audio/song?song=$id", "/audio/song?song=$id&key=", "/audio/song?song=$id&key=${key(other)}",
                             "/audio/song?song=$other&key=${key(id)}", "/audio/song?key=${key(id)}")) {
            assertEquals(403, sheets(wrong).status, wrong)
        }
        file.setLastModified(1_700_000_000_000)  // another recording since, for all the page knows
        assertEquals(403, sheets(asked).status)
        assertEquals(404, app.get(asked).status)
        file.delete()
        assertEquals(403, sheets(asked).status)
    }

    /** A browser that jumps in an MP3 guesses where it landed, and the light is wrong from there on (files/Mp3.kt). */
    @Test fun `a sheets MP3 names every frames place and the cards is the file`() {
        phone()
        val mp3 = Corpus.records("web/mp3.jsonl").first { it.extra["file"] == JsonPrimitive("as LAME writes it, tagged") }
        fun decoded(text: JsonElement) = Base64.getDecoder().decode(text.jsonPrimitive.content)
        val data = decoded(mp3.extra.getValue("base64"))
        val (head, begins) = mp3.out!!.jsonArray
        val want = decoded(head) + data.copyOfRange(begins.jsonPrimitive.int, data.size)
        val id = song(tmp.newFile("own.mp3").apply { writeBytes(data) }.path)
        val song = app.database.read { db -> Songs.byId(db, id)!! }
        val asked = "/audio/song?song=$id&key=${recordings.keyOf(song, recordings.playable(song)!!)}"
        val whole = app.get(asked)
        assertEquals(listOf(200, "audio/mp4"), listOf(whole.status, whole.header("Content-Type")))
        assertContentEquals(want, bytes(whole))
        val parts = want.indices.step(1000).map { app.get(asked, "range" to "bytes=$it-${it + 999}") }
        assertEquals("bytes 1000-1999/${want.size}", parts[1].header("Content-Range"))
        assertContentEquals(want, parts.fold(ByteArray(0)) { all, part -> all + bytes(part) })
        assertEquals(416, app.get(asked, "range" to "bytes=${want.size}-").status)
        val card = app.get("/audio/song?song=$id", "range" to "bytes=0-")
        assertEquals("audio/mpeg", card.header("Content-Type"))
        assertContentEquals(data, bytes(card))
    }

    @Test fun `a long file a multi range a number past a long and a 416 with no audio type`() {
        phone()
        val data = ByteArray((AudioRoutes.RANGE_MOST + 10_000).toInt()) { it.toByte() }
        val id = song(tmp.newFile("long.mp3").apply { writeBytes(data) }.path)
        val capped = app.get("/audio/song?song=$id", "range" to "bytes=0-")
        assertEquals(206, capped.status)
        assertContentEquals(data.copyOf(AudioRoutes.RANGE_MOST.toInt()), bytes(capped))
        assertEquals("bytes 0-${AudioRoutes.RANGE_MOST - 1}/${data.size}", capped.header("Content-Range"))
        val several = app.get("/audio/song?song=$id", "range" to "bytes=0-1,4-5")
        assertEquals(200, several.status)
        assertContentEquals(data, bytes(several))
        val huge = app.get("/audio/song?song=$id", "range" to "bytes=" + "9".repeat(25) + "-")
        assertEquals(416, huge.status)
        assertEquals(null, huge.header("Content-Type"))
        val suffix = app.get("/audio/song?song=$id", "range" to "bytes=-" + "9".repeat(25))
        assertEquals(206, suffix.status)
        assertEquals("bytes 0-${AudioRoutes.RANGE_MOST - 1}/${data.size}", suffix.header("Content-Range"))
    }

    @Test fun `a file shrunk after it was found is read as it is now and one gone is not found`() {
        phone()
        val file = tmp.newFile("shrunk.mp3").apply { writeBytes(ByteArray(100) { 7 }) }
        val id = song(file.path)
        measure = { 1000L }  // it was longer when found
        val part = app.get("/audio/song?song=$id", "range" to "bytes=90-")
        assertEquals(206, part.status)
        assertContentEquals(ByteArray(10) { 7 }, bytes(part))
        assertEquals("bytes 90-99/1000", part.header("Content-Range"))
        assertEquals(416, app.get("/audio/song?song=$id", "range" to "bytes=200-").status)
        measure = { f -> f.length().also { f.delete() } }  // gone right after it was found
        assertEquals(404, app.get("/audio/song?song=$id", "range" to "bytes=0-").status)
    }

    @Test fun `no song no audio or its file gone is not found and no path is read`() {
        phone()
        val secret = tmp.newFile("secret.mp3").apply { writeBytes(ByteArray(8)) }
        assertEquals(404, app.get("/audio/song?song=9999").status)
        val none = song(null)
        assertEquals(404, app.get("/audio/song?song=$none").status)
        val gone = song(File(tmp.root, "gone.mp3").path)
        assertEquals(404, app.get("/audio/song?song=$gone").status)
        for (target in listOf("/audio/song?song=${secret.path}", "/audio/song?song=../../secret.mp3", "/audio/song",
                              "/audio/song?song=$none&path=${secret.path}")) {
            val answer = app.get(target)
            assertTrue(answer.status == 400 || answer.status == 404, target)
        }
    }
}
