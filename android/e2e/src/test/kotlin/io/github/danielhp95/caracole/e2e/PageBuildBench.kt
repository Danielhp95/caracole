package io.github.danielhp95.caracole.e2e

import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.keys.SafeName
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.mirror.SyncEngine as MirrorSync
import io.github.danielhp95.caracole.server.page.MirrorPageData
import io.github.danielhp95.caracole.server.page.PageRoutes
import io.github.danielhp95.caracole.server.page.PhonePageData
import io.github.danielhp95.caracole.viewer.sheet.MusicKeys
import jdk.jfr.Recording
import jdk.jfr.consumer.RecordingFile
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import org.junit.Assume
import org.junit.Test
import java.io.File
import java.nio.file.Files
import java.time.Duration
import java.time.Instant
import java.time.temporal.ChronoUnit
import kotlin.test.assertEquals

/**
 * Where the phone's library page build goes (the page-transitions spec's D2, its first step): the phone as the app
 * assembles it ([ScenarioPhone], server.Phone over `DIR/phone/`), synced once with a computer of many songs
 * (`python -m tests.helpers.big_library build DIR`, then `python -m tests.helpers.e2e_library serve DIR PORT`), and its
 * library page built again and again, each part timed apart through the public calls the page is made of:
 *
 * - `build_cold_ms`, `build_ms`: `PageRoutes.library()`, its first in a phone opened afresh, then the median of 3,
 *   each built afresh (`PageRoutes.forget()` before it: the kept data dropped, the key memo kept);
 * - `again_ms`: `PageRoutes.library()` asked again with nothing changed, the page's data kept (Task S5's KeptPage),
 *   the median of 3, and `again_builds` the builds those made (0: kept);
 * - `fingerprint_ms`: the Phone's fingerprint of what the page reads (every folder of the library listed), the
 *   median of 3;
 * - `data_ms`: `PhonePageData.data`, the page's data (the cards, the mirror's data, the Sites tab), the median of 3;
 * - `keys_ms`: `MusicKeys.songKey` over every song (what Cards asks for each card), and `keys_share` its part of
 *   `data_ms`, the gate of the key memo (Task S3: built at 0.40 or more);
 * - `mirrored_cold_ms`, `mirrored_ms`: `MirrorPageData.mirrored` of a new MirrorPageData (the mirror's page parsed),
 *   then of the same one (its parse kept);
 * - `folders_ms`: every song's folder listed, as `Cards.folderNames` lists it (internal to :server: its steps here);
 * - `dumps_ms`: `PyJson.dumps` of the data, compact, as the page's JSON block writes it;
 * - `served_ms`: `LibraryPage.withServer` and `served` of the data, with the phone's controls read before;
 * - `top`: the 15 methods most often on top of the stack during one `data` call (a JFR recording of
 *   `jdk.ExecutionSample` every 10 ms, this thread's samples alone), each with its share of them.
 *
 * Each warm number is the median of 3. The line `PageBuildBench: {json}` is printed and written to
 * `DIR/phone/page-build.json`. A home synced before is reused (its `synced` mark), and `sync_s` is then 0. Without
 * `-Pcaracole.e2e.server` and `-Pcaracole.e2e.dir`, skipped. A `*Bench`: `gradle -p android :e2e:bench`.
 */
class PageBuildBench {
    private val server: String? = System.getProperty("caracole.e2e.server")
    private val dir: File? = System.getProperty("caracole.e2e.dir")?.let(::File)

    @Test fun whereThePhonesLibraryPageBuildGoes() {
        Assume.assumeTrue("against a computer: -Pcaracole.e2e.server and -Pcaracole.e2e.dir", server != null && dir != null)
        val home = File(dir, "phone")
        val synced = File(home, "synced")
        val syncSeconds = if (synced.isFile) 0.0 else seconds { sync(home); synced.writeText("${Instant.now()}\n") }

        val result = ScenarioPhone(home, server!!).use { phone -> measure(phone, syncSeconds) }
        val line = result.toString()
        println("PageBuildBench: $line")
        File(home, "page-build.json").writeText(line + "\n")
    }

    /** Phase 1's sync: the computer's index, its pages (the mirror) and its library, every unit taken. */
    private fun sync(home: File) = ScenarioPhone(home, server!!).use { phone ->
        val index = File(phone.stateDir, "cache/index.sqlite").apply { parentFile.mkdirs() }
        phone.peer().index(index)
        phone.await(phone.phone.importIndex(index).id).let { assertEquals("done", it.state, "the index's import: ${it.asJson()}") }
        MirrorSync(phone.mirror).sync(phone.address)
        val compared = phone.answer(phone.post("/sync/compare", "address" to phone.server))
        val applied = phone.post("/sync/apply", "comparison" to compared.text("comparison"), "prefer" to "", "choices" to "")
        phone.await(phone.jobOf(applied)).let { assertEquals("done", it.state, "the sync: ${it.asJson()}") }
    }

    private fun measure(phone: ScenarioPhone, syncSeconds: Double): JsonObject {
        val routes = phone.phone.modules.filterIsInstance<PageRoutes>().single()
        val data = routes.data as PhonePageData
        val now = Instant.now().truncatedTo(ChronoUnit.SECONDS).toString()
        val database = phone.database

        val buildCold = millis { routes.library() }
        val build = median { routes.forget(); routes.library() }
        routes.library()
        val builtBefore = routes.kept.builds
        val again = median { routes.library() }
        val againBuilds = routes.kept.builds - builtBefore
        val fingerprint = median { routes.keeping!!.fingerprint() }
        val songs = database.read { db -> Songs.list(db) }
        val dataMs = median { database.read { db -> data.data(db, now) } }
        val keys = median { database.read { db -> songs.forEach { MusicKeys.songKey(db, phone.libraryDir, it.id) } } }
        val fresh = MirrorPageData(phone.mirror)
        val mirroredCold = millis { database.read { db -> fresh.mirrored(db, now) } }
        val mirrored = median { database.read { db -> fresh.mirrored(db, now) } }
        val folders = median { songs.forEach { song -> folderNames(phone.libraryDir, song.artist, song.title) } }
        val built = database.read { db -> data.data(db, now) }
        val dumps = median { PyJson.dumps(built, compact = true) }
        val controls = routes.controls()
        val name = routes.libraryName()
        val served = median { routes.page.served(routes.page.withServer(built, controls), controls, name) }
        val top = sampled { database.read { db -> data.data(db, now) } }

        return buildJsonObject {
            put("songs", songs.size)
            put("cards", (built["songs"] as? JsonArray)?.size ?: 0)
            put("sync_s", round(syncSeconds))
            put("build_cold_ms", round(buildCold))
            put("build_ms", round(build))
            put("again_ms", round(again))
            put("again_builds", againBuilds)
            put("fingerprint_ms", round(fingerprint))
            put("data_ms", round(dataMs))
            put("keys_ms", round(keys))
            put("keys_share", round(keys / dataMs, 3))
            put("mirrored_cold_ms", round(mirroredCold))
            put("mirrored_ms", round(mirrored))
            put("folders_ms", round(folders))
            put("dumps_ms", round(dumps))
            put("served_ms", round(served))
            put("top", top)
        }
    }

    /** The names of the files in a song's folder, as Cards.folderNames reads them (regular files, no dot files). */
    private fun folderNames(libraryDir: File, artist: String, title: String): Set<String> {
        val (a, t) = SafeName.songFolder(artist, title)
        val folder = File(File(libraryDir, a), t).toPath()
        return try {
            Files.newDirectoryStream(folder).use { entries ->
                entries.filter { !it.fileName.toString().startsWith(".") && Files.isRegularFile(it) }
                    .mapTo(HashSet()) { it.fileName.toString() }
            }
        } catch (_: java.io.IOException) {
            emptySet()
        } catch (_: java.nio.file.DirectoryIteratorException) {
            emptySet()
        }
    }

    /** The [TOP] methods most often on top of this thread's stack while [block] runs, sampled every 10 ms by JFR. */
    private fun sampled(block: () -> Unit): JsonArray {
        val file = Files.createTempFile("page-build", ".jfr")
        try {
            Recording().use { recording ->
                recording.enable("jdk.ExecutionSample").withPeriod(Duration.ofMillis(10))
                recording.start()
                block()
                recording.stop()
                recording.dump(file)
            }
            val me = @Suppress("DEPRECATION") Thread.currentThread().id
            val counts = HashMap<String, Int>()
            var total = 0
            for (event in RecordingFile.readAllEvents(file)) {
                if (event.eventType.name != "jdk.ExecutionSample") continue
                if (event.getThread("sampledThread")?.javaThreadId != me) continue
                val frame = event.stackTrace?.frames?.firstOrNull() ?: continue
                val method = "${frame.method.type.name}.${frame.method.name}"
                counts[method] = (counts[method] ?: 0) + 1
                total++
            }
            return JsonArray(counts.entries.sortedByDescending { it.value }.take(TOP).map { (method, n) ->
                buildJsonObject {
                    put("method", method)
                    put("samples", n)
                    put("share", round(n.toDouble() / total, 3))
                }
            })
        } finally {
            Files.deleteIfExists(file)
        }
    }

    private fun millis(block: () -> Unit): Double {
        val start = System.nanoTime()
        block()
        return (System.nanoTime() - start) / 1e6
    }

    private fun seconds(block: () -> Unit): Double = millis(block) / 1000

    /** The median of [RUNS] runs of [block], in ms. */
    private fun median(block: () -> Unit): Double = List(RUNS) { millis(block) }.sorted()[RUNS / 2]

    private fun round(value: Double, places: Int = 1): Double {
        val scale = Math.pow(10.0, places.toDouble())
        return Math.round(value * scale) / scale
    }

    private companion object {
        const val RUNS = 3
        const val TOP = 15
    }
}
