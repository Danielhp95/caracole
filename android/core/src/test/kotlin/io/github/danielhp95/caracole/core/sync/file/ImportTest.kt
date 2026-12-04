package io.github.danielhp95.caracole.core.sync.file

import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.sync.Compare
import io.github.danielhp95.caracole.core.sync.Comparison
import io.github.danielhp95.caracole.core.sync.Conflicts
import io.github.danielhp95.caracole.core.sync.KeptEntry
import io.github.danielhp95.caracole.core.sync.PeerClient
import io.github.danielhp95.caracole.core.sync.Scope
import io.github.danielhp95.caracole.core.sync.Side
import io.github.danielhp95.caracole.core.sync.SyncEngine
import io.github.danielhp95.caracole.core.sync.SyncFailed
import io.github.danielhp95.caracole.core.sync.SyncOutcome
import io.github.danielhp95.caracole.core.sync.Units
import io.github.danielhp95.caracole.core.index.IndexTransfer
import io.github.danielhp95.caracole.core.index.MergeProgress
import io.github.danielhp95.caracole.core.testing.Fixtures
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.core.testing.replays.SyncReplay
import io.github.danielhp95.caracole.core.web.Dates
import io.github.danielhp95.caracole.mirror.ServerAddress
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import org.junit.After
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.time.Instant
import java.time.ZoneOffset
import java.util.concurrent.CopyOnWriteArrayList
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNull
import kotlin.test.assertTrue

/**
 * An import on the phone (the sync redesign's Task 13): a `.caracole` file compared as a sync with the caracole that
 * made it, and applied in FILE_STAGES, a part it doesn't hold never read as a removal, a file refused before anything
 * changes, a "keep mine" remembered; and vectors/sync/file.jsonl's import records once sync-file's corpus is there.
 */
class ImportTest {
    @get:Rule val tmp = TemporaryFolder()

    private val opened = ArrayList<Database>()
    private val stages = CopyOnWriteArrayList<Triple<String, String, String>>()

    @After fun close() = opened.forEach { it.close() }

    /** A caracole of its own: its database, library and engine. */
    private inner class Caracole(fixture: String? = null) {
        val dir: File = tmp.newFolder()
        val database = TestDb.fresh(dir).also { opened.add(it) }
        val library = File(dir, "library").apply { mkdirs() }
        val store = LibraryStore(library)
        val pagesHanded = CopyOnWriteArrayList<Pair<SyncFile, List<String>>>()
        @Volatile var pagesFail: Exception? = null  // what the pages hook throws, as it ends
        val engine = SyncEngine(database, store, File(dir, "state"), client = { PeerClient(ServerAddress.parse(it)) },
                                mirrorRefresh = null, pagesFromFile = { f, taken, say ->
                                    pagesHanded.add(f to taken)
                                    say("1 of 2 pages kept")
                                    pagesFail?.let { throw it }
                                })
            .also { it.zone = ZoneOffset.UTC }

        init {
            if (fixture != null) database.writeBlocking { Fixtures.load(it, fixture, library) }
        }

        val id: String get() = database.read { Compare.ownId(it) }
        fun state() = database.read { Units.libraryState(it) }
        fun kv() = database.read { db -> db.query("SELECT key, value FROM kv ORDER BY key") { it.text(0) to it.text(1) } }

        fun add(artist: String, title: String, album: String? = null): SongRow =
            database.writeBlocking { store.add(it, artist, title, album = album, now = "2026-11-01T10:00:00Z") }

        fun export(parts: List<String> = listOf(Scope.LIBRARY, Scope.SONGBOOKS), made: String = MADE): File {
            val to = File(tmp.newFolder(), "file.caracole")
            database.writeBlocking { db -> SyncFiles.export(db, library, null, to, parts, made, Compare.ownId(db), "Desk", "0.1.0") }
            return to
        }

        fun apply(c: Comparison, choices: Map<String, Side> = emptyMap(),
                  prefer: Side? = null, parts: List<String> = Scope.PARTS,
                  conflicts: Conflicts = Conflicts.ASK): SyncOutcome = runBlocking {
            engine.apply(c, choices, prefer, parts, conflicts) { name, state, detail -> stages.add(Triple(name, state, detail)) }
        }
    }

    private fun ended(): Map<String, String> = stages.associate { (name, state, _) -> name to state }

    @Test fun everyImportRecordOfFileJsonlGivesTheSameDifferencesTakesAndBasesAsPythons() {
        val misses = Misses("${SyncReplay.FILE} import")
        SyncReplay.file(misses, only = "import")
        misses.assertNone()
    }

    @Test fun aFirstImportTakesTheFilesLibraryInFileStagesAndGivesNothing() {
        val there = Caracole("sync/fixtures/rich.jsonl")
        val here = Caracole()
        val c = here.engine.compareFile(there.export())
        assertEquals(SyncEngine.FILE, c.kind)
        assertEquals(listOf("library", "songbooks"), c.holds)
        assertNull(c.syncedBefore)
        val outcome = here.apply(c)
        assertEquals(there.state(), here.state())
        assertEquals(emptyList(), outcome.given, "a file takes nothing back")
        assertEquals(SyncEngine.FILE_STAGES.map { it.first }, stages.map { it.first }.distinct())
        assertEquals(mapOf("check" to "done", "take" to "done", "mirror" to "done", "agree" to "done", "index" to "skipped"),
                     ended())
        assertEquals(listOf(outcome.taken), here.pagesHanded.map { it.second })
        assertTrue(Triple("mirror", "running", "1 of 2 pages kept") in stages, "the hook's words are the stage's")
        val report = outcome.report!!
        assertEquals(JsonObject(mapOf("name" to JsonPrimitive("Desk"), "kind" to JsonPrimitive("file"),
                                      "address" to JsonPrimitive(null as String?))), report["with"])
        assertEquals(JsonArray(listOf(JsonPrimitive("library"), JsonPrimitive("songbooks"))), report["parts"])
        // The agreement is the file's caracole's, at its made: on every unit the two now hold alike.
        val base = here.database.read { Compare.baseOf(it, there.id) }!!
        assertEquals(there.state().mapValues { it.value.digest to MADE }, base)
    }

    @Test fun aSongbooksOnlyFileRemovesNoSongItDoesntHold() {
        val there = Caracole("sync/fixtures/rich.jsonl")
        val here = Caracole()
        val own = here.add("Muse", "Hysteria")
        val file = there.export(parts = listOf(Scope.SONGBOOKS))
        val c = here.engine.compareFile(file)
        assertEquals(listOf("songbooks"), c.holds)
        assertTrue(c.differences.none { it.id == "song/${own.key}" }, "a song the file doesn't speak for: no difference")
        val outcome = here.apply(c, prefer = Side.THERE)
        assertTrue("songbook/campfire" in outcome.taken)
        assertTrue("song/${own.key}" in here.state(), "Hysteria stays")
        // The base of a unit the file says nothing of is never written.
        val base = here.database.read { Compare.baseOf(it, there.id) }!!
        assertTrue("song/${own.key}" !in base, "$base")
    }

    @Test fun aFilesUnitItDoesntHoldShowsNoDocumentThereNeverAnError() {
        val there = Caracole("sync/fixtures/rich.jsonl")
        val here = Caracole()
        val own = here.add("Muse", "Hysteria")
        val c = here.engine.compareFile(there.export(parts = listOf(Scope.SONGBOOKS)))
        val (mine, theirs) = here.engine.documents(c, "song/${own.key}")
        assertTrue(mine != null && theirs == null, "the file holds no library: nothing of it there")
        assertTrue(here.engine.documents(c, "songbook/campfire").second != null, "a songbook it holds is shown")
        assertEquals(null to null, here.engine.documents(c, "songbook/not-here"))
    }

    @Test fun theSameFileTwiceThePhonesOwnExportOrAnOlderFileIsRefusedAndChangesNothing() {
        val there = Caracole("sync/fixtures/rich.jsonl")
        val here = Caracole()
        val file = there.export()
        here.apply(here.engine.compareFile(file))
        val (state, kv) = here.state() to here.kv()

        val twice = assertFailsWith<FileError> { here.engine.compareFile(file) }
        assertEquals(FileError.older("Desk", NOV_3), twice.message)
        val older = there.export(made = "2026-11-02T08:00:00Z")
        assertEquals(FileError.older("Desk", NOV_3), assertFailsWith<FileError> { here.engine.compareFile(older) }.message)
        val own = here.export()
        assertEquals(FileError.OWN_EXPORT, assertFailsWith<FileError> { here.engine.compareFile(own) }.message)
        assertEquals(FileError.NOT_A_FILE,
                     assertFailsWith<FileError> { here.engine.compareFile(tmp.newFile().apply { writeText("hello") }) }.message)
        assertEquals(state, here.state())
        assertEquals(kv, here.kv())
        // A newer file of theirs is taken.
        here.engine.compareFile(there.export(made = "2026-11-04T08:00:00Z"))
    }

    @Test fun afterTheSongbooksAloneTheRestOfTheSameFileIsStillTakenThenItIsNoNewer() {
        val there = Caracole("sync/fixtures/rich.jsonl")
        val here = Caracole()
        val file = there.export()
        here.apply(here.engine.compareFile(file), parts = listOf(Scope.SONGBOOKS))
        val songs = there.state().keys.filter { it.startsWith("song/") }
        assertTrue(songs.any { it !in here.state() }, "a song no songbook lists, not asked for")

        val again = here.engine.compareFile(file)
        assertTrue(again.differences.any { it.proposal == Compare.THEIRS && it.id.startsWith("song/") }, "${again.differences}")
        here.apply(again, parts = listOf(Scope.LIBRARY))
        assertTrue(songs.all { it in here.state() }, "${here.state().keys}")
        assertEquals(FileError.older("Desk", NOV_3),
                     assertFailsWith<FileError> { here.engine.compareFile(file) }.message)
    }

    @Test fun aConflictKeptHereIsRememberedWithBothDigestsAtTheFilesMade() {
        val there = Caracole()
        val here = Caracole()
        val theirs = there.add("Oasis", "Wonderwall", "(What's the Story) Morning Glory?")
        here.add("Oasis", "Wonderwall", "Morning Glory")
        val unit = "song/${theirs.key}"
        val c = here.engine.compareFile(there.export())
        assertEquals(listOf(unit to Compare.CONFLICT), c.differences.map { it.id to it.proposal })
        assertFailsWith<SyncFailed> { here.apply(c) }  // asked, not chosen: refused before any change
        stages.clear()
        val outcome = here.apply(c, mapOf(unit to Side.HERE))
        assertEquals(emptyList(), outcome.taken)
        val (mine, file) = here.state().getValue(unit).digest to there.state().getValue(unit).digest
        assertEquals(mapOf(unit to KeptEntry(mine, file, MADE)), here.database.read { Compare.keptOf(it, there.id) })
        assertTrue(stages.last { it.first == "agree" }.third.endsWith(", 1 kept here"), "${stages.last { it.first == "agree" }}")
        // Unattended, a conflict is left and nothing of it remembered.
        val other = Caracole()
        other.add("Oasis", "Wonderwall", "Morning Glory")
        val left = other.apply(other.engine.compareFile(there.export(made = "2026-11-03T22:00:00Z")), conflicts = Conflicts.LEAVE)
        assertEquals(listOf(unit to SyncEngine.UNSETTLED), left.left)
        assertEquals(emptyMap(), other.database.read { Compare.keptOf(it, there.id) })
    }

    /** Here took Wonderwall from Desk's first file, then changed it; Desk removed it since: its next file, at MADE. */
    private fun aFileThatRemovedASongChangedHere(there: Caracole, here: Caracole): Pair<String, File> {
        val song = there.add("Oasis", "Wonderwall")
        here.apply(here.engine.compareFile(there.export(made = "2026-11-02T08:00:00Z")))
        here.database.writeBlocking { it.execute("UPDATE songs SET album = 'Morning Glory' WHERE key = ?", song.key) }
        there.database.writeBlocking { there.store.remove(it, song.key, "2026-11-02T12:00:00Z") }
        stages.clear()
        return song.key to there.export()
    }

    @Test fun aSongKeptHereAgainstTheFilesRemovalAnswersItsRemovalTooAndTheFileIsThenNoNewer() {
        val there = Caracole()
        val here = Caracole()
        val (key, file) = aFileThatRemovedASongChangedHere(there, here)
        val (song, removal) = "song/$key" to "removed/$key"
        val c = here.engine.compareFile(file)
        assertEquals(listOf(song to Compare.CONFLICT, removal to Compare.THEIRS), c.differences.map { it.id to it.proposal })
        val outcome = here.apply(c, mapOf(song to Side.HERE))
        assertEquals(emptyList(), outcome.taken)
        assertEquals(emptyList(), outcome.left)
        val theirs = there.state().getValue(removal).digest
        assertEquals(mapOf(song to KeptEntry(here.state().getValue(song).digest, null, MADE),
                           removal to KeptEntry(null, theirs, MADE)),
                     here.database.read { Compare.keptOf(it, there.id) })
        assertTrue(song in here.state(), "the song kept here")
        assertEquals(FileError.older("Desk", NOV_3), assertFailsWith<FileError> { here.engine.compareFile(file) }.message)
    }

    @Test fun aSongTakenAsTheFileRemovedItTakesItsRemovalToo() {
        val there = Caracole()
        val here = Caracole()
        val (key, file) = aFileThatRemovedASongChangedHere(there, here)
        val outcome = here.apply(here.engine.compareFile(file), mapOf("song/$key" to Side.THERE))
        assertEquals(setOf("song/$key", "removed/$key"), outcome.taken.toSet())
        assertEquals(emptyList(), outcome.left)
        assertTrue("song/$key" !in here.state() && "removed/$key" in here.state(), "${here.state().keys}")
    }

    @Test fun aRemovalBesideItsSongsConflictLeftUnattendedIsLeftSayingSo() {
        val there = Caracole()
        val here = Caracole()
        val (key, file) = aFileThatRemovedASongChangedHere(there, here)
        val outcome = here.apply(here.engine.compareFile(file), conflicts = Conflicts.LEAVE)
        assertEquals(setOf("song/$key" to SyncEngine.UNSETTLED, "removed/$key" to io.github.danielhp95.caracole.core.sync.Take.SONG_HERE),
                     outcome.left.toSet())
        assertEquals(emptyList(), outcome.taken)
        val kept = here.database.read { Compare.keptOf(it, there.id) }
        assertTrue("removed/$key" !in kept, "nothing kept for the removal: $kept")
    }

    @Test fun anImportCancelledInItsMirrorStageKeepsWhatItTookAgreedAndTheFileStillOffersTheRest() {
        val there = Caracole()
        val hysteria = "song/${there.add("Muse", "Hysteria").key}"  // in the file alone: taken
        val wonderwall = "song/${there.add("Oasis", "Wonderwall", "(What's the Story) Morning Glory?").key}"
        val here = Caracole()
        here.add("Oasis", "Wonderwall", "Morning Glory")  // otherwise here: kept here as chosen
        val file = there.export()
        here.pagesFail = kotlinx.coroutines.CancellationException("the sync's job is cancelled")
        assertFailsWith<kotlinx.coroutines.CancellationException> {
            here.apply(here.engine.compareFile(file), mapOf(wonderwall to Side.HERE))
        }
        assertNull(ended()["agree"], "stopped before its agree stage")
        // What it took is agreed at the file's made; the answer "keep mine", remembered at the agree, went with it.
        assertEquals(mapOf(hysteria to (there.state().getValue(hysteria).digest to MADE)),
                     here.database.read { Compare.baseOf(it, there.id) })
        assertEquals(emptyMap(), here.database.read { Compare.keptOf(it, there.id) })
        here.pagesFail = null
        val again = here.engine.compareFile(file)  // never no newer: its Wonderwall is a conflict again
        assertEquals(listOf(wonderwall to Compare.CONFLICT), again.differences.map { it.id to it.proposal })
    }

    @Test fun anIndexFileMergesItsIndexesAndRecordsNoAgreement() {
        val here = Caracole()
        val file = File(tmp.newFolder(), "upload.part").also { it.delete() }
        Fixtures.loadRaw(file, "index/fixtures/full-export.jsonl")
        val c = here.engine.compareFile(file, "indexes.sqlite")
        assertEquals(listOf("indexes"), c.holds)
        assertEquals(emptyList(), c.differences)
        val outcome = here.apply(c)
        assertEquals(mapOf("check" to "done", "take" to "skipped", "mirror" to "skipped", "agree" to "skipped", "index" to "done"),
                     ended())
        assertTrue(outcome.indexed.isNotEmpty())
        assertTrue(here.database.read { db -> db.one("SELECT COUNT(*) FROM gtptabs_index") { it.long(0) } }!! > 0)
        assertEquals(emptyList(), here.kv().filter { it.first!!.startsWith("sync:base:") })
        val entries = (outcome.report!!["indexes"] as JsonArray).map { it as JsonObject }
        assertTrue(entries.isNotEmpty() && entries.all { it["direction"] == JsonPrimitive("taken") }, "$entries")
        assertEquals(File(here.dir, "state/cache").listFiles().orEmpty().toList(), emptyList())
    }

    @Test fun anImportsIndexStageSaysEachStepOfItsMerge() {
        val there = Caracole()
        val full = File(tmp.newFolder(), "export.sqlite").also { Fixtures.loadRaw(it, "index/fixtures/full-export.jsonl") }
        there.database.writeBlocking { db -> IndexTransfer.merge(db, full, "2026-11-01T10:00:00Z") }
        val here = Caracole()
        here.engine.ticks = { 0L }  // the clock stands still: each step's first words alone
        here.apply(here.engine.compareFile(there.export(listOf(Scope.LIBRARY, Scope.INDEXES))))
        val said = stages.filter { it.first == "index" && it.second == "running" }.map { it.third }
        val steps = listOf("", "Copying the file's catalogues out", "Comparing with the phone's catalogues",
                           "Importing · Ultimate Guitar", "Importing · LaCuerda", "Tidying the database")
        var at = 0
        for (line in said) if (at < steps.size && line == steps[at]) at++
        assertEquals(steps.size, at, said.joinToString("\n"))
        assertEquals("done", ended()["index"])
    }

    @Test fun anImportOverASiteThePhoneHoldsSaysWhatIsNewerInTheFileNeverImporting() {
        // A phone that holds UG's index (the catalogues) imports a computer's file with its indexes: the file's
        // sitemaps update it, said so; LaCuerda, which the phone holds none of, is imported.
        val there = Caracole()
        val full = File(tmp.newFolder(), "export.sqlite").also { Fixtures.loadRaw(it, "index/fixtures/full-export.jsonl") }
        there.database.writeBlocking { db -> IndexTransfer.merge(db, full, "2026-11-01T10:00:00Z") }
        val here = Caracole()
        here.database.writeBlocking { db ->
            db.execute("INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen, path) " +
                           "VALUES (999999, 'blur', 'song-2', 'chords', 'old', '2026-10-01T00:00:00Z', " +
                           "'blur/song-2-chords-999999')")
        }
        here.engine.ticks = { 0L }
        here.apply(here.engine.compareFile(there.export(listOf(Scope.LIBRARY, Scope.INDEXES))))
        val said = stages.filter { it.first == "index" && it.second == "running" }.map { it.third }
        assertTrue(said.none { it.startsWith("${MergeProgress.IMPORTING} · Ultimate Guitar") }, said.joinToString("\n"))
        val ug = said.filter { it.startsWith("Ultimate Guitar · ") }
        assertTrue(ug.any { it.endsWith(" newer in the file") }, said.joinToString("\n"))
        assertTrue(ug.any { " newer in the file · " in it && it.endsWith(" tabs checked") }, said.joinToString("\n"))
        assertTrue("${MergeProgress.IMPORTING} · LaCuerda" in said, said.joinToString("\n"))
        assertEquals("done", ended()["index"])
    }

    @Test fun theUnitsTakenFromAFileAreHandedToThePagesHookAndNoneWhenNothingWasTaken() {
        val there = Caracole()
        val song = there.add("Muse", "Hysteria")
        val here = Caracole()
        val outcome = here.apply(here.engine.compareFile(there.export()))
        assertEquals(listOf("song/${song.key}"), outcome.taken)
        assertEquals(listOf(listOf("song/${song.key}")), here.pagesHanded.map { it.second })
        assertEquals(there.id, here.pagesHanded.single().first.id)
        stages.clear()
        val again = here.apply(here.engine.compareFile(there.export(made = "2026-11-05T08:00:00Z")))
        assertEquals(emptyList(), again.taken)
        assertEquals(1, here.pagesHanded.size, "nothing taken: the hook isn't called")
        assertEquals(Triple("mirror", "skipped", "nothing taken"), stages.last { it.first == "mirror" })
    }

    @Test fun anImportComparedAgainOnceTheFileChangedUnderItIsRefusedStale() {
        val there = Caracole()
        there.add("Muse", "Hysteria")
        val here = Caracole()
        val file = there.export()
        val c = here.engine.compareFile(file)
        assertEquals(c.hash, here.engine.compareFile(file).hash, "the same file, the same comparison")
        there.add("Oasis", "Wonderwall")
        there.export(made = "2026-11-04T08:00:00Z").copyTo(file, overwrite = true)
        assertEquals(SyncEngine.STALE, assertFailsWith<SyncFailed> { here.apply(c) }.message)
        assertEquals(emptySet(), here.state().keys, "nothing taken")
        assertTrue(Instant.parse(MADE) < Instant.parse("2026-11-04T08:00:00Z"))
    }

    @Test fun aTakeTheDatabaseStopsSaysTheUnitsItTookBefore() {
        val there = Caracole().apply {
            add("Muse", "Hysteria")
            database.writeBlocking { db ->
                io.github.danielhp95.caracole.core.library.SongbookStore.put(db, "Campfire", JsonArray(emptyList()))
            }
        }
        val file = there.export()
        val here = Caracole()
        // The database's own failure at the songbook, taken after the song (SQLite's "no such table", no refusal).
        here.database.writeBlocking { db ->
            db.execute("CREATE TRIGGER broken AFTER INSERT ON phone_songbooks BEGIN SELECT * FROM nowhere; END")
        }
        val failed = assertFailsWith<SyncFailed> { here.apply(here.engine.compareFile(file)) }
        assertTrue("no such table" in failed.message!!, failed.message)
        assertEquals(listOf("song/muse/hysteria"), failed.outcome!!.taken, "the song it took stays taken, and says so")
        assertTrue(here.state().keys.any { it == "song/muse/hysteria" })
    }

    /** gtptabs.com's one sitemap read at [checkedAt], with [rows] rows of it. */
    private fun Caracole.gtptabs(checkedAt: String, rows: Int) = database.writeBlocking { db ->
        db.kvSet("gtptabs:sitemaps", """{"sitemap-1.xml": {"checked_at": "$checkedAt"}}""")
        for (n in 1..rows) {
            db.execute("INSERT INTO gtptabs_index (path, artist_path, artist_key, title_key, base_key, sitemap) " +
                           "VALUES (?, 'muse', 'muse', ?, ?, 'sitemap-1.xml')", "tabs/muse/song-$n", "song-$n", "song-$n")
        }
    }

    private fun Caracole.gtptabsRows(): Long =
        database.read { db -> db.one("SELECT COUNT(*) FROM gtptabs_index") { it.long(0)!! }!! }

    @Test fun aFilesIndexDatedInTheFutureTakesNoRowsAndALaterHonestOneStillDoes() {
        val here = Caracole().apply { gtptabs("2026-11-01T03:00:00Z", rows = 3) }
        here.engine.clock = { Instant.parse("2026-11-04T10:00:00Z") }
        // Anyone's file: gtptabs.com's sitemap "read" in 2999, no row of it.
        val future = Caracole().apply { add("Muse", "Hysteria"); gtptabs("2999-01-01T00:00:00Z", rows = 0) }
            .export(Scope.PARTS)
        here.apply(here.engine.compareFile(future))
        assertEquals(3, here.gtptabsRows(), "the phone's rows of that sitemap stay")
        assertEquals("""{"sitemap-1.xml": {"checked_at": "2026-11-01T03:00:00Z"}}""",
                     here.database.read { it.kvGet("gtptabs:sitemaps") })
        // The owner's computer, its index read since: taken, a day's lead of its clock allowed.
        here.engine.clock = { Instant.parse("2026-12-01T10:00:00Z") }
        val honest = Caracole().apply { add("Muse", "Hysteria"); gtptabs("2026-12-02T03:00:00Z", rows = 5) }
            .export(Scope.PARTS, made = "2026-12-01T09:00:00Z")
        here.apply(here.engine.compareFile(honest))
        assertEquals(5, here.gtptabsRows())
    }

    private companion object {
        const val MADE = "2026-11-03T21:10:00Z"
        /** The day an older file's refusal names, as the engine's clock says it (its year only when it isn't now's). */
        val NOV_3: String = Dates.day(java.time.LocalDate.of(2026, 11, 3), Instant.now(), ZoneOffset.UTC)
    }
}
