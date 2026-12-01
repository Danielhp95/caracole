package io.github.danielhp95.caracole.server.routes

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.health.Alerts
import io.github.danielhp95.caracole.core.library.AudioStore
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.library.Versions
import io.github.danielhp95.caracole.core.lookup.Clients
import io.github.danielhp95.caracole.core.lookup.Pacing
import io.github.danielhp95.caracole.core.lookup.SongPages
import io.github.danielhp95.caracole.core.lookup.SongbookPages
import io.github.danielhp95.caracole.core.testing.RefusingTransport
import io.github.danielhp95.caracole.server.PhoneParts
import io.github.danielhp95.caracole.server.http.Body
import io.github.danielhp95.caracole.server.http.Response
import io.github.danielhp95.caracole.server.jobs.JobQueue
import io.github.danielhp95.caracole.server.page.MirrorPageData
import io.github.danielhp95.caracole.server.page.PhonePageData
import io.github.danielhp95.caracole.server.testing.TestApp
import io.github.danielhp95.caracole.server.testing.header
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import org.junit.After
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/** GET /audio/song on the phone (web/audio_routes.py's `song_audio`; tests/test_web_audio_play.py the computer's): a
 * song's own audio, found by its record alone, whole or a range of it, for its card's drawer to play; nothing else. */
class AudioSongRouteTest {
    @get:Rule val tmp = TemporaryFolder()
    private lateinit var app: TestApp
    private val queue = JobQueue(CoroutineScope(Job().apply { cancel() }))

    private fun phone(): TestApp {
        val dir = tmp.newFolder()
        val state = File(dir, "state")
        app = TestApp(dir, modules = { database ->
            val store = LibraryStore(File(dir, "library"), File(state, AudioStore.FOLDER))
            val config = { database.read { PhoneConfig.read(it) } }
            val parts = PhoneParts(database, store, state, config, queue, PhonePageData(MirrorPageData(null), store),
                                   { Clients(config(), File(state, "cache"), { RefusingTransport }, Pacing.REAL) },
                                   SongPages.NONE, SongbookPages.NONE, Alerts.NONE, Pacing.REAL, searchesLacuerda = false)
            listOf(AudioRoutes(parts, AudioStore(state, AudioStore.Examiner { _, _ -> throw IllegalStateException("nothing read") }), { null }))
        })
        return app
    }

    @After fun down() {
        if (::app.isInitialized) app.close()
    }

    private fun song(audio: String?): Long = app.database.writeBlocking { db ->
        val store = LibraryStore(app.libraryDir, File(tmp.root, "audio"))
        val song = store.add(db, "Traditional", "Greensleeves", now = "2026-12-01T00:00:00Z")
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
