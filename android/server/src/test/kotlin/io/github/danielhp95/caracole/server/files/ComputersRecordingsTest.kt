package io.github.danielhp95.caracole.server.files

import com.sun.net.httpserver.HttpExchange
import com.sun.net.httpserver.HttpServer
import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.library.AudioStore
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.library.Versions
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.mirror.Http
import io.github.danielhp95.caracole.server.testing.replays.RecordingReplay
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.After
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.net.InetSocketAddress
import java.util.concurrent.CopyOnWriteArrayList
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFails
import kotlin.test.assertFalse
import kotlin.test.assertNotEquals
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** A recording only the computer has, on the phone ([ComputersRecordings], and [Recordings], which gives it to the song's
 * sheet): what the page is told, the first Play, which gets it, and every one after, with the computer gone. The song is
 * one the computer heard, of vectors/web/recording.jsonl, as a sync leaves it here: all but its audio. */
class ComputersRecordingsTest {
    @get:Rule val tmp = TemporaryFolder()
    private lateinit var database: Database
    private lateinit var computers: ComputersRecordings
    private lateinit var recordings: Recordings
    private lateinit var page: String
    private lateinit var sound: ByteArray
    private lateinit var sha16: String

    /** The computer's cards, as its library page's copy says them now. */
    private var cards = emptyMap<String, JsonObject>()
    private val desk = Desk()

    /** The computer: its one route, GET /audio/song, answered by [answer]; what it was [asked]. */
    private class Desk {
        val asked = CopyOnWriteArrayList<String>()
        var answer: (HttpExchange) -> Unit = {}
        private var server: HttpServer? = null
        private var port = 0

        fun on() {
            server = HttpServer.create(InetSocketAddress("127.0.0.1", port), 0).apply {
                executor = Executors.newCachedThreadPool { Thread(it).apply { isDaemon = true } }
                createContext("/") { http ->
                    asked += http.requestURI.toString()
                    http.use(answer)
                }
                start()
                port = address.port
            }
        }

        fun off() {
            server?.stop(0)
            server = null
        }

        val address get() = "127.0.0.1:$port"
    }

    private fun HttpExchange.send(status: Int, type: String, body: ByteArray, length: Long = body.size.toLong()) {
        responseHeaders.add("Content-Type", type)
        sendResponseHeaders(status, length)
        responseBody.write(body)
        if (length != body.size.toLong()) throw java.io.IOException("the line cut")
    }

    @Before fun aSyncedPhone() {
        val scene = Corpus.records("web/recording.jsonl")
            .first { it.extra.getValue("scene").jsonPrimitive.content == "heard by another caracole in the same file" }
        val dir = tmp.newFolder()
        database = TestDb.fresh(dir)
        val file = RecordingReplay.load(scene, dir, database)!!
        sound = file.readBytes()
        sha16 = AudioStore.givenSha16(file.path)!!
        page = scene.extra.getValue("page").jsonArray[1].jsonPrimitive.content
        file.delete()
        change("audio_path" to null, "audio_mtime" to null, "autochords_mtime" to null)
        desk.on()
        desk.answer = { it.send(200, "audio/mp4", sound) }
        cards = mapOf(song().key to card())
        computers = ComputersRecordings(File(dir, "recordings"), { cards }, { ComputersRecordings.Computer(desk.address, "Desk") },
                                        Http(1_000, 5_000))
        recordings = Recordings(database, AudioStore(File(dir, "state"), { _, format -> AudioStore.Audio(format, 8.0, emptyMap()) }),
                                makes = { true }, computers = computers)
    }

    @After fun down() {
        desk.off()
        database.close()
    }

    private fun song(): SongRow = database.read { Songs.list(it).single() }

    private fun change(vararg fields: Pair<String, Any?>) {
        val id = song().id
        database.writeBlocking { db -> Versions.updateSong(db, id, mapOf(*fields)) }
    }

    /** The song's card on the computer, its recording's mark [mark], its beats heard in the audio [heard]. */
    private fun card(mark: String = "00112233aabbccdd", heard: String? = sha16, vararg other: Pair<String, JsonElement>) =
        JsonObject(mapOf("recording" to JsonObject(mapOf(
            "kind" to JsonPrimitive("bought"), "name" to JsonPrimitive("Nobody.m4a"), "seconds" to JsonPrimitive(213),
            "video" to JsonNull, "here" to JsonPrimitive(true), "type" to JsonPrimitive("audio/mp4"),
            "src" to JsonPrimitive("audio/song?song=12&v=$mark"), "heard" to JsonPrimitive(heard), *other))))

    /** What the song's sheet is told of its recording as the phone sends it, or null. */
    private fun told(): JsonObject? {
        val sent = String(recordings.filled("song/${song().key}", "sheet.html", page.toByteArray()))
        return Json.parseToJsonElement(BLOCK.find(sent)!!.groupValues[1]) as? JsonObject
    }

    /** The file the page's address plays, as its key opens it. */
    private fun played(of: JsonObject): File? {
        val src = of.getValue("src").jsonPrimitive.content
        assertTrue(recordings.knows(src), src)
        return recordings.file(song(), src.substringAfter("&key="), null)
    }

    private fun shown(): JsonObject = database.read { db -> computers.card(song(), computers.now(db)(song())!!) }
    private fun kept(): List<String> = computers.folder.list().orEmpty().toList()

    @Test fun itIsGotAtTheFirstPlayAndPlaysWithTheComputerGoneFromThenOn() {
        val first = told()!!
        assertEquals(listOf("Desk", "Nobody.m4a", "audio/mp4"), listOf("from", "name", "type").map { first.getValue(it).jsonPrimitive.content })
        assertEquals(17, first.getValue("beats").jsonArray.size)
        assertEquals(4, first.getValue("lines").jsonArray.size)
        assertEquals(listOf("false", "Desk"), listOf("here", "on").map { shown().getValue(it).jsonPrimitive.content })
        assertEquals(emptyList(), desk.asked.toList(), "a page sent asks nothing of the computer")

        assertContentEquals(sound, played(first)!!.readBytes())
        assertEquals(listOf("/audio/song?song=12&v=00112233aabbccdd"), desk.asked.toList())
        desk.off()
        assertEquals(JsonObject(first - "from"), told(), "its page as before, its address too")
        assertContentEquals(sound, played(first)!!.readBytes())
        val mark = shown().getValue("src").jsonPrimitive.content.substringAfter("&v=")
        assertEquals("true", shown().getValue("here").jsonPrimitive.content)
        assertContentEquals(sound, recordings.file(song(), null, mark)!!.readBytes(), "from its card too")
    }

    @Test fun whatDoesntComeWholeIsNotKeptAndTheNextPlayAsksAgain() {
        val page = told()!!
        val answers = listOf<(HttpExchange) -> Unit>(
            { it.send(404, "audio/mp4", sound) }, { it.send(200, "text/html", sound) },
            { it.send(200, "audio/mp4", sound.copyOf(100), sound.size.toLong()) }, { it.send(200, "audio/mp4", ByteArray(0), -1) })
        for ((n, answer) in answers.withIndex()) {
            desk.answer = answer
            assertFails("answer $n") { played(page) }
        }
        desk.off()
        assertFails("no answer") { played(page) }
        assertEquals(emptyList(), kept())
        desk.on()
        desk.answer = { it.send(200, "audio/mp4", sound) }
        assertContentEquals(sound, played(page)!!.readBytes())
    }

    @Test fun askedForTwiceAtOnceItIsGotOnce() {
        val page = told()!!
        val held = CountDownLatch(1)
        desk.answer = { held.await(10, TimeUnit.SECONDS); it.send(200, "audio/mp4", sound) }
        val got = CopyOnWriteArrayList<File>()
        val asking = List(3) { thread { got += played(page)!! } }
        while (desk.asked.isEmpty()) Thread.sleep(5)
        held.countDown()
        asking.forEach { it.join(10_000) }
        assertEquals(1, desk.asked.size)
        assertEquals(1, got.toSet().size)
        assertEquals(3, got.size)
    }

    @Test fun ofTwoTheOneItsBeatsWereHeardInIsPlayedElseThePhonesOwn() {
        val own = tmp.newFile("own.m4a").apply { writeBytes(ByteArray(64)) }
        change("audio_path" to own.path)
        assertEquals("Nobody.m4a", told()!!.getValue("name").jsonPrimitive.content)
        cards = mapOf(song().key to card(heard = "ffff000011112222"))  // other audio than the phone's sheet was made of
        told()!!.let {
            assertEquals(listOf("own.m4a", null), listOf(it["name"], it["beats"]).map { said -> said?.jsonPrimitive?.content })
            assertEquals(own, played(it))
        }
        cards = mapOf(song().key to card())
        change("audio_path" to File(own.parentFile, "1-$sha16.m4a").apply { writeBytes(sound) }.path)
        assertEquals("1-$sha16.m4a", told()!!.getValue("name").jsonPrimitive.content, "its beats were heard in both")
        assertEquals(emptyList(), desk.asked.toList())
    }

    @Test fun beatsAreFollowedOnlyWhereTheyWereHeardInIt() {
        for (heard in listOf(null, "ffff000011112222", "")) {
            cards = mapOf(song().key to card(heard = heard))
            assertNull(told()!!["beats"], "heard in $heard")
            assertEquals(JsonNull, told()!!["makes"], "the phone makes no chords of the computer's")
        }
        // A record too old to name its audio: the computer's, while the phone has heard nothing of the song itself.
        database.writeBlocking { db -> db.execute("UPDATE versions SET raw = json_remove(raw, '$.audio_sha16')") }
        assertNotEquals(null, told()!!["beats"])
        change("autochords_mtime" to 5.0)
        assertNull(told()!!["beats"])
    }

    /** Its card's length is the song's, of whatever recording, but for a video's: no lyrics are laid by it. */
    @Test fun theLyricsAreLaidByTheRecordingsOwnLength() {
        val seconds = JsonPrimitive(8)
        cards = mapOf(song().key to card(heard = null, other = arrayOf("seconds" to seconds)))
        val first = told()!!
        assertEquals(listOf<JsonElement>(seconds, JsonNull), listOf(first["seconds"], first["lines"]))
        played(first)
        assertEquals(4, told()!!.getValue("lines").jsonArray.size, "known once it is here")
        cards = mapOf(song().key to card("ffff2233aabbccdd", null, "seconds" to seconds, "kind" to JsonPrimitive("youtube")))
        assertEquals(4, told()!!.getValue("lines").jsonArray.size)
    }

    @Test fun nothingIsPlayedOfACardThatNamesNoneOrOfAnotherAddress() {
        for (other in listOf("here" to JsonPrimitive(false), "type" to JsonNull, "type" to JsonPrimitive("text/html"), "src" to JsonNull,
                             "src" to JsonPrimitive("//elsewhere/audio/song?song=12&v=00112233aabbccdd"),
                             "src" to JsonPrimitive("audio/song?song=12"))) {
            cards = mapOf(song().key to card(other = arrayOf(other)))
            assertNull(told(), "$other")
        }
        cards = mapOf(song().key to card())
        val key = told()!!.getValue("src").jsonPrimitive.content
        assertFalse(recordings.knows(key.dropLast(1) + "x"))
        assertNull(recordings.file(song(), null, "ffff2233aabbccdd"))
    }

    @Test fun aCopyGoesWithItsRecordingOnTheComputerOrBySayingSo() {
        played(told()!!)
        val copy = kept().single()
        database.read(computers::tidy)
        cards = emptyMap()  // no page of the computer's to read: nothing is known gone
        database.read(computers::tidy)
        assertEquals(listOf(copy), kept())
        cards = mapOf(song().key to card(other = arrayOf("here" to JsonPrimitive(false))))  // its drive not mounted there, say
        database.read(computers::tidy)
        assertEquals(listOf(copy), kept())
        assertContentEquals(sound, played(told()!!)!!.readBytes())
        assertEquals("true", shown().getValue("here").jsonPrimitive.content)
        cards = mapOf(song().key to card(mark = "ffff2233aabbccdd"))
        assertEquals("Desk", told()!!.getValue("from").jsonPrimitive.content)
        database.read(computers::tidy)
        assertEquals(emptyList(), kept())

        played(told()!!)
        assertTrue(recordings.keeps(song()))
        assertEquals("Nobody.m4a", database.read { db -> computers.letGo(db, song()) })
        assertEquals(emptyList(), kept())
        assertFalse(recordings.keeps(song()))
        assertNull(database.read { db -> computers.letGo(db, song()) })
        File(computers.folder, "coming-1.part").writeText("half")
        computers.sweep()
        assertEquals(emptyList(), kept())
    }

    private companion object {
        val BLOCK = Regex("""<script type="application/json" id="recording">(.*?)</script>""")
    }
}
