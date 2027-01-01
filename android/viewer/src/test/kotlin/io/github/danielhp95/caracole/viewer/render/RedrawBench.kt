package io.github.danielhp95.caracole.viewer.render

import io.github.danielhp95.caracole.core.db.Database
import jdk.jfr.Recording
import jdk.jfr.consumer.RecordingFile
import org.junit.Assume
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.nio.file.Files
import java.time.Duration
import kotlin.time.measureTime

/**
 * A redraw of a whole library timed on the JVM, as the phone's render job makes it, every page written anew: with one
 * song after another, then with its next songs worked out on threads; and where the job's own thread spends its time.
 *
 * `gradle -p android :viewer:bench --tests '*RedrawBench' -Pcaracole.redraw.dir=DIR`, DIR a computer's folder as
 * tests/helpers/e2e_library.py makes one (`library/`, `state/caracole.sqlite`): it is copied first.
 */
class RedrawBench {
    @get:Rule val tmp = TemporaryFolder()

    @Test
    fun aRedrawOfTheWholeLibrary() {
        val dir = System.getProperty("caracole.redraw.dir")?.let(::File)
        Assume.assumeTrue("a library: -Pcaracole.redraw.dir", dir != null)
        val library = File(tmp.newFolder(), "library")
        File(dir, "library").copyRecursively(library)
        val path = File(tmp.newFolder(), "caracole.sqlite")
        File(dir, "state/caracole.sqlite").copyTo(path)
        Database(path).use { database ->
            fun redraw(threads: Int): String {
                val render = object : PhoneRender(database, library, null, "bench") {
                    override fun threads(): Int = threads
                }
                database.writeBlocking { db -> render.redraw(db) }
                library.walkTopDown().filter { it.extension == "html" }.forEach { it.appendText("old") }
                val stats: Any
                val took = measureTime { stats = render.renderStale({}) }
                return "$threads threads: ${took.inWholeMilliseconds} ms, $stats"
            }
            say("the first, ${redraw(THREADS)}")
            for (threads in listOf(0, 0, 1, 2, 3, 4, 6, 4, 0)) say(redraw(threads))
            for (threads in listOf(0, THREADS)) profile { redraw(threads) }
        }
    }

    private fun say(text: String) = println("RedrawBench: $text")

    /** The methods the job's own thread was in while [run] ran, by the share of its samples. */
    private fun profile(run: () -> String) {
        val file = Files.createTempFile("redraw", ".jfr")
        val said = Recording().use { recording ->
            recording.enable("jdk.ExecutionSample").withPeriod(Duration.ofMillis(10))
            recording.start()
            run().also {
                recording.stop()
                recording.dump(file)
            }
        }
        val samples = RecordingFile.readAllEvents(file).mapNotNull { event ->
            event.stackTrace?.frames?.map { it.method.type.name.substringAfterLast('.') + "." + it.method.name to it.method.type.name }
                ?.filter { (_, type) -> ".caracole." in type || ".serialization." in type }?.map { it.first }
        }.filter { frames -> frames.any { it == "RedrawBench.profile" } }
        say("$said; its own thread's ${samples.size} samples:")
        val seen = samples.flatMap { it.toSet() }.groupingBy { it }.eachCount()
        for ((name, count) in seen.entries.sortedByDescending { it.value }.take(45)) say("  ${100 * count / samples.size}% $name")
    }

    private companion object {
        const val THREADS = 4
    }
}
