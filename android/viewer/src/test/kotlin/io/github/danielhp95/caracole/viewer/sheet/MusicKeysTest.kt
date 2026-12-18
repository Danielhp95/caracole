package io.github.danielhp95.caracole.viewer.sheet

import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.viewer.testing.replays.SheetReplay
import org.junit.After
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.nio.file.Files
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNull

/** viewer.sheet.MusicKeys gives keys.py's key and source: every record of vectors/viewer/musickeys.jsonl
 * (SheetReplay); here, on a library on disk, that a link in place of sheet.json is never read and that a BOM or
 * nesting too deep is no markup, and that its data nothing can change. */
class MusicKeysTest {
    @get:Rule val folder = TemporaryFolder()

    // The sheets' keys are kept in a memo every test of the process shares (KeyMemo): each test starts and ends with none.
    @Before fun fresh() = KeyMemo.clear()
    @After fun after() = KeyMemo.clear()

    @Test fun everyRecordIsKeysPys() = SheetReplay.musicKeys()

    private fun library(block: (Db, File) -> Unit) {
        val dir = folder.newFolder()
        val lib = File(dir, "library")
        TestDb.fresh(dir).use { database: Database -> database.writeBlocking { db -> block(db, lib) } }
    }

    /** A song with a human sheet: its version (UG's raw), sheet.json beside it and sheet.txt, as the fetch keeps them. */
    private fun keepSheet(db: Db, lib: File, raw: String, doc: String): Long {
        val song = LibraryStore(lib).add(db, "A", "T", now = "2026-11-04T00:00:00Z").id
        db.execute("INSERT INTO versions (provider, tab_id, song_id, slot, kind, rating, votes, version, url, raw, fetched_at) " +
                   "VALUES ('ug', '1', ?, 'sheet', 'chords', 4.5, 10, 1, 'https://example.invalid/1', ?, '2026-11-04T00:00:00Z')", song, raw)
        val version = db.lastRowid()
        File(lib, "A/T").mkdirs()
        File(lib, "A/T/sheet.json").writeText(doc)
        File(lib, "A/T/sheet.txt").writeText("Am F C G\n")
        for (name in listOf("sheet.json", "sheet.txt")) {
            db.execute("INSERT INTO files (version_id, song_id, name, path, sha256, kept_rank, created_at) " +
                       "VALUES (?, ?, ?, ?, '0', 1, '2026-11-04T00:00:00Z')", version, song, name, "A/T/$name")
        }
        return song
    }

    @Test fun aLinkInPlaceOfSheetJsonIsNeverRead() = library { db, lib ->
        val song = keepSheet(db, lib, "{}", "{\"content\": \"[ch]Am[/ch] [ch]F[/ch] [ch]C[/ch] [ch]G[/ch]\\n\"}")
        assertEquals(SongKey("A minor", "chords"), MusicKeys.songKey(db, lib, song))
        val elsewhere = folder.newFile("private.json")
        elsewhere.writeText("{\"content\": \"Key: G\\n\\n[ch]G[/ch]\\n\"}")
        val sheetJson = File(lib, "A/T/sheet.json")
        sheetJson.delete()
        Files.createSymbolicLink(sheetJson.toPath(), elsewhere.toPath())
        assertNull(MusicKeys.songKey(db, lib, song))
    }

    /** A sheet.json whose markup states G, which only a read Python's json refuses keeps from the answer. */
    @Test fun aSheetJsonAfterABomOrNestedTooDeepGivesNoMarkupThoughItStatesAKey() = library { db, lib ->
        val states = "{\"content\": \"Key: G\\n\\n[ch]G[/ch] [ch]C[/ch]\\n\""
        val song = keepSheet(db, lib, "{}", "$states}")
        assertEquals(SongKey("G", "tab"), MusicKeys.songKey(db, lib, song)) // read whole, its markup counts
        val sheetJson = File(lib, "A/T/sheet.json")
        sheetJson.writeBytes(byteArrayOf(0xEF.toByte(), 0xBB.toByte(), 0xBF.toByte()) + "$states}".toByteArray())
        assertNull(MusicKeys.songKey(db, lib, song)) // a BOM is json.loads' error, as library.read_json reads it
        assertNull(MusicKeys.letterAlone(db, lib, song))
        sheetJson.writeText("$states, \"x\": ${"[".repeat(100_000)}${"]".repeat(100_000)}}")
        assertNull(MusicKeys.songKey(db, lib, song)) // RecursionError, a ValueError there
    }

    @Test fun theDataIsOneNothingCanChange() {
        assertFailsWith<UnsupportedOperationException> { (MusicKeys.SOURCES as MutableMap<String, String>)["x"] = "y" }
        assertFailsWith<UnsupportedOperationException> { (Sheets.COMMENTS as MutableSet<String>).add("x") }
        assertFailsWith<UnsupportedOperationException> { (SheetView.SOURCES as MutableMap<String, String>).clear() }
    }
}
