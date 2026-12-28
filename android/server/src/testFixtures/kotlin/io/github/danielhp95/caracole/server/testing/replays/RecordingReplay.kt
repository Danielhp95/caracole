package io.github.danielhp95.caracole.server.testing.replays

import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.library.AudioStore
import io.github.danielhp95.caracole.core.testing.AreaReplay
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Fixtures
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.core.testing.Record
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.server.files.Mp3
import io.github.danielhp95.caracole.server.files.Recordings
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.boolean
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.double
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import java.io.File
import java.nio.file.Files
import java.nio.file.attribute.FileTime
import java.util.Base64
import java.util.concurrent.TimeUnit

/** web/recording.py's `filled` (vectors/web/recording.jsonl; tests/test_conformance_recording.py's docstring says a
 * scene's shape): each scene's page filled by the phone's [Recordings] as the computer fills it; and web/mp3.py's
 * `head_of` (vectors/web/mp3.jsonl): each MP3 given the head the computer gives it. */
object RecordingReplay : AreaReplay {
    override val area = "recording"

    override fun replay(misses: Misses) {
        for (scene in Corpus.records("web/recording.jsonl")) {
            val dir = Files.createTempDirectory("recording").toFile()
            try {
                TestDb.fresh(dir).use { database -> scene(misses, dir, database, scene) }
            } finally {
                dir.deleteRecursively()
            }
        }
        for (mp3 in Corpus.records("web/mp3.jsonl")) mp3(misses, mp3)
    }

    private fun mp3(misses: Misses, record: Record) {
        val file = Files.createTempFile("song", ".mp3").toFile()
        try {
            file.writeBytes(Base64.getDecoder().decode(record.extra.getValue("base64").jsonPrimitive.content))
            val got = Mp3.headOf(file)?.let { listOf(Base64.getEncoder().encodeToString(it.head), it.begins.toString()) }
            val want = record.out?.takeIf { it !is JsonNull }?.jsonArray?.map { it.jsonPrimitive.content }
            misses.check(got == want) { "${record.extra.getValue("file")}:\n   $got\n   Python's $want" }
        } finally {
            file.delete()
        }
    }

    private fun scene(misses: Misses, dir: File, database: Database, scene: Record) {
        fun member(name: String) = scene.extra.getValue(name)
        load(scene, dir, database)
        val length = (member("audio") as? JsonObject)?.get("length")?.takeIf { it !is JsonNull }?.jsonPrimitive?.double
        val store = AudioStore(File(dir, "state"), { _, format -> AudioStore.Audio(format, length ?: error("no audio"), emptyMap()) })
        val recordings = Recordings(database, store, makes = { member("makes").jsonPrimitive.boolean })
        val (name, written) = member("page").jsonArray.map { it.jsonPrimitive.content }
        val key = database.read { db -> db.one("SELECT key FROM songs") { it.text(0) } }
        for (page in listOf(written, whole(written))) {
            val sent = String(recordings.filled("song/$key", name, page.toByteArray()))
            val want = scene.out?.jsonPrimitive?.contentOrNull?.let { page.replace(PLACE, it) } ?: page
            val got = KEY.replace(sent, "key=KEY")
            misses.check(got == want) { "${member("scene")}:\n   $got\n   Python's $want" }
        }
    }

    /** A page the vector cut to its data, its sections and its place, in the order caracole writes them: the sections, the
     * data, the place, among the styles and the scripts. */
    private fun whole(cut: String): String {
        val data = cut.indexOf(END) + END.length
        val sections = cut.lastIndexOf(SECTIONS_END) + SECTIONS_END.length
        return "<style>p{}</style>" + cut.substring(data, sections) + cut.substring(0, data) + cut.substring(sections) + "<script>0</script>"
    }

    /** The scene [scene] of the vector put in [database] and in `state` under [dir]: its rows and its audio, the file
     * returned (null for none). */
    fun load(scene: Record, dir: File, database: Database): File? {
        fun member(name: String) = scene.extra.getValue(name)
        val state = File(dir, "state")
        fun here(text: String) = text.replace("{state}", state.path).replace("{cache}", File(state, "cache").path)
        database.writeBlocking { db ->
            Fixtures.loadRecords(db, Json.parseToJsonElement(here(member("records").toString())).jsonArray.map { it.jsonObject },
                                 File(dir, "library"))
        }
        val audio = member("audio") as? JsonObject ?: return null
        val file = File(here(audio.getValue("path").jsonPrimitive.content))
        val bytes = audio["base64"]
        (if (bytes == null) file else file.parentFile).mkdirs()
        if (bytes != null) {
            file.writeBytes(Base64.getDecoder().decode(bytes.jsonPrimitive.content))
            Files.setLastModifiedTime(file.toPath(), FileTime.from(audio.getValue("mtime_ns").jsonPrimitive.long, TimeUnit.NANOSECONDS))
        }
        return file
    }

    private const val PLACE = "<script type=\"application/json\" id=\"recording\">null</script>\n"
    private const val END = "</script>"
    private const val SECTIONS_END = "</section>"
    private val KEY = Regex("key=[0-9a-f]{64}")
}
