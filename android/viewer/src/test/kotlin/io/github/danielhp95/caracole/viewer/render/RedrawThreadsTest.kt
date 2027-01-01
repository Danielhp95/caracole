package io.github.danielhp95.caracole.viewer.render

import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.json.Canonical
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.lookup.RenderStats
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Fixtures
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.viewer.testing.replays.RenderReplay
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

/** The render job's songs worked out ahead on threads (PhoneRender.renderStale): what it leaves is what one song after
 * another leaves, whatever happens to a song before its turn. */
class RedrawThreadsTest {
    @get:Rule val tmp = TemporaryFolder()

    /** Each library of vectors/viewer/render.jsonl, by its name. */
    private val cases = Corpus.records(RenderReplay.VECTOR).filter { it.fn == "phone_render" }
        .associate { it.extra.getValue("case").jsonPrimitive.content to it.args[0].jsonArray.map { row -> row.jsonObject } }

    private class Render(database: Database, library: File, private val threads: Int) :
        PhoneRender(database, library, null, "corpus") {
        val late = LinkedHashMap<Long, Int>()

        override fun build(): String = RenderReplay.BUILD
        override fun threads(): Int = threads
        override fun turned(song: SongRow, late: Int) {
            this.late[song.id] = late
        }
    }

    /** What a pass left: every file of the library and every record, and what it said of itself. */
    private class Left(val files: Map<String, String>, val records: Map<String, String>, val stats: RenderStats)

    private fun assertSame(case: String, want: Left, got: Left) {
        for ((one, other) in listOf(want.files to got.files, want.records to got.records)) {
            for (name in one.keys + other.keys) assertEquals("$case: $name", one[name], other[name])
        }
        assertEquals(case, want.stats, got.stats)
    }

    private fun <T> library(case: String, block: (Database, File) -> T): T {
        val library = tmp.newFolder()
        return TestDb.fresh(tmp.newFolder()).use { database ->
            database.writeBlocking { db -> Fixtures.loadRecords(db, cases.getValue(case), library) }
            block(database, library)
        }
    }

    private fun left(database: Database, library: File, stats: RenderStats) = Left(
        library.walkTopDown().filter { it.isFile }
            .associate { it.relativeTo(library).invariantSeparatorsPath to Canonical.sha256Hex(it.readBytes()) },
        database.read { db -> db.query("SELECT key, value FROM kv") { it.text(0)!! to it.text(1)!! } }.toMap() - "sync:id",
        stats.copy(failed = stats.failed.mapValues { (_, why) -> why.replace(library.path, "library") }))

    @Test
    fun aRedrawOnThreadsLeavesWhatOneSongAfterAnotherLeaves() {
        for (case in cases.keys) {
            val (alone, ahead) = listOf(0, 3).map { threads ->
                library(case) { database, library ->
                    left(database, library, Render(database, library, threads).renderStale({}))
                }
            }
            assertSame(case, alone, ahead)
        }
    }

    @Test
    fun aSongsTurnWorksNothingOutThatWasWorkedOutAhead() {
        for (case in cases.keys) library(case) { database, library ->
            val render = Render(database, library, threads = 2)
            render.renderStale({})
            assertTrue(case, render.late.isNotEmpty())
            assertEquals(case, emptyMap<Long, Int>(), render.late.filterValues { it != 0 })
        }
    }

    @Test
    fun aSongChangedBeforeItsTurnIsDrawnAsItIsThen() {
        // the last song named otherwise (the same song by its key), which its page says
        fun rename(database: Database) = database.writeBlocking { db ->
            db.execute("UPDATE songs SET title = upper(title) WHERE id = ?", Songs.list(db).last().id)
        }
        val before = library("own_versions") { database, library ->
            rename(database)
            left(database, library, Render(database, library, 0).renderStale({}))
        }
        library("own_versions") { database, library ->
            var turns = 0
            val render = Render(database, library, threads = 3)
            val stats = render.renderStale(between = { if (++turns == 1) rename(database) })
            assertSame("changed", before, left(database, library, stats))
            assertNotEquals("worked out again in its turn", 0, render.late.values.last())
        }
    }

    @Test
    fun aPassThatEndsLeavesNoThreadOfItsOwn() {
        fun threads() = Thread.getAllStackTraces().keys.filter { it.name.startsWith(PhoneRender.THREAD) }
        library("own_versions") { database, library ->
            Render(database, library, threads = 3).renderStale({})
            assertEquals(emptyList<Thread>(), threads())
        }
        library("own_versions") { database, library ->
            val stopped = runCatching {
                Render(database, library, threads = 3).renderStale(between = { throw IllegalStateException("stopped") })
            }
            assertEquals("stopped", stopped.exceptionOrNull()?.message)
            assertEquals(emptyList<Thread>(), threads())
        }
    }
}
