package io.github.danielhp95.caracole.core.backup

import androidx.sqlite.SQLiteConnection
import androidx.sqlite.driver.bundled.BundledSQLiteDriver
import androidx.sqlite.execSQL
import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.db.PhoneSchema
import io.github.danielhp95.caracole.core.health.Health
import io.github.danielhp95.caracole.core.index.Sites
import io.github.danielhp95.caracole.core.json.Canonical
import io.github.danielhp95.caracole.core.library.Kept
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.library.internal.SongKv
import io.github.danielhp95.caracole.core.sync.Take
import io.github.danielhp95.caracole.core.testing.Fixtures
import io.github.danielhp95.caracole.core.testing.TestDb
import org.junit.After
import org.junit.Assume.assumeTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.ByteArrayOutputStream
import java.io.File
import java.time.Instant
import java.util.zip.ZipInputStream
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue

/**
 * The phone's backups (core.backup): the library's tables and its kept files by SHA-256, labelled, three of each
 * label; a copy checked before it takes an old one's place and none made without twice the room; a backup exported
 * as one file; a restore that puts the tables and the files back and keeps this side's own records (its cooldowns,
 * pace, gating records, settings and sync records) as they are now.
 */
class BackupsTest {
    @get:Rule val tmp = TemporaryFolder()

    private val opened = mutableListOf<Database>()

    @After fun close() = opened.forEach { it.close() }

    private class Phone(val database: Database, val library: File, val state: File) {
        val store = LibraryStore(library)
        fun <T> write(block: (Db) -> T): T = database.writeBlocking(block)
        fun <T> read(block: (Db) -> T): T = database.read(block)
    }

    /** A phone of the rich fixture: four songs, five kept files on disk, songbooks and overrides. */
    private fun phone(fixture: String = "sync/fixtures/rich.jsonl"): Phone {
        val dir = tmp.newFolder()
        val phone = Phone(TestDb.fresh(dir).also { opened += it }, File(dir, "library"), File(dir, "state"))
        phone.write { Fixtures.load(it, fixture, phone.library) }
        return phone
    }

    private fun at(day: Int, hour: Int = 8) = Instant.parse("2026-11-%02dT%02d:00:00Z".format(day, hour))

    private fun make(phone: Phone, at: Instant, label: String = Backups.BY_HAND): File =
        assertNotNull(phone.write { db -> Backups.make(db, phone.store, phone.state, at, label) })

    private fun backups(phone: Phone) = File(phone.state, Backups.FOLDER)

    private fun blobs(phone: Phone): Set<String> =
        File(backups(phone), Backups.BLOBS).list()?.toSet() ?: emptySet()

    /** Every row of the library's tables, sorted, as SQLite quotes them; kv's without the records this side keeps as
     * they are (OwnRecords: its own, and each song's that gate a request). */
    private fun library(db: Db): Map<String, List<String>> = TABLES.associateWith { table ->
        val columns = db.query("SELECT name FROM pragma_table_info(?)", table) { it.text(0)!! }
        val row = columns.joinToString(" || ',' || ") { "quote(\"$it\")" }
        val key = if (table == "kv") "key" else "NULL"
        db.query("SELECT $key, $row FROM $table") { it.text(0) to it.text(1)!! }
            .filter { (k, _) -> k == null || !(OwnRecords.isOwn(k) || OwnRecords.isSongsOwn(k)) }
            .map { it.second }.sorted()
    }

    private fun kv(db: Db, key: String): String? = db.kvGet(key)

    /** The kept files whose row names bytes other than their file holds. */
    private fun filesNotHoldingTheirRows(phone: Phone): List<String> = phone.read { db ->
        db.query("SELECT path, sha256 FROM files") { it.text(0)!! to it.text(1)!! }
    }.filter { (path, sha) -> !Kept.holds(File(phone.library, path).toPath(), sha) }.map { it.first }

    // --- make, the labels, the room ---------------------------------------------------------------------------------

    @Test fun aBackupIsNamedByItsLabelAndTimeAndListedNewestFirst() {
        val phone = phone()
        val first = make(phone, at(1), Backups.DAILY)
        val second = make(phone, at(2), Backups.BY_HAND)
        assertEquals(File(backups(phone), "daily-2026-11-01T080000Z.sqlite"), first)
        assertEquals(File(backups(phone), "by-hand-2026-11-02T080000Z.sqlite"), second)
        val listed = Backups.list(phone.state)
        assertEquals(listOf(second, first), listed.map { it.file })
        assertEquals(listOf(Backups.BY_HAND, Backups.DAILY), listed.map { it.label })
        assertEquals(listOf(at(2), at(1)), listed.map { it.at })
        // Its size is the copy's and the bytes it keeps of the library's files.
        val kept = phone.read { db -> db.query("SELECT DISTINCT sha256 FROM files") { it.text(0)!! } }
        val bytes = kept.sumOf { File(File(backups(phone), Backups.BLOBS), it).length() }
        assertEquals(second.length() + bytes, listed.first().size)
        assertFailsWith<IllegalArgumentException> { make(phone, at(3), "weekly") }
    }

    @Test fun eachLabelKeepsItsNewestThreeTheBeforeSyncBackupTheTakesOwn() {
        val phone = phone()
        val hand = (1..5).map { make(phone, at(it), Backups.BY_HAND) }
        val daily = (1..4).map { make(phone, at(it, 3), Backups.DAILY) }
        val sync = (1..2).map { day ->
            assertNotNull(phone.write { db -> Take.backupBeforeSync(db, phone.state, "2026-11-0${day}T09:00:00Z", phone.store) })
        }
        assertEquals((hand.takeLast(3) + daily.takeLast(3) + sync).map { it.name }.sorted(),
                     backups(phone).list()!!.filter { it.endsWith(".sqlite") }.sorted())
        assertEquals(sync.reversed(), Backups.list(phone.state).filter { it.label == Backups.BEFORE_SYNC }.map { it.file })
    }

    @Test fun noBackupIsMadeWithoutTwiceTheRoomItNeeds() {
        val phone = phone()
        val made = make(phone, at(1))
        val room = Backups.freeSpace
        try {
            Backups.freeSpace = { 1024L }
            assertNull(phone.write { db -> Backups.make(db, phone.store, phone.state, at(2), Backups.BY_HAND) })
        } finally {
            Backups.freeSpace = room
        }
        assertEquals(listOf(made.name), backups(phone).list()!!.filter { it.endsWith(".sqlite") })
        assertTrue(backups(phone).list()!!.none { it.endsWith(".part") })
    }

    @Test fun aCopyThatFailsItsCheckTakesNoOldOnesPlace() {
        val phone = phone()
        val made = (1..3).map { make(phone, at(it)) }
        val check = Backups.check
        try {
            Backups.check = { throw IllegalStateException("the copy failed its check: page 3 is never used") }
            assertFailsWith<IllegalStateException> { make(phone, at(4)) }
        } finally {
            Backups.check = check
        }
        assertEquals(made.map { it.name }, backups(phone).list()!!.filter { it.endsWith(".sqlite") }.sorted())
        assertTrue(backups(phone).list()!!.none { it.endsWith(".part") })
    }

    // --- the kept files ---------------------------------------------------------------------------------------------

    @Test fun theKeptFilesAreKeptOnceBySha256SharedBetweenBackupsAndGoWithTheirLast() {
        val phone = phone()
        val shas = phone.read { db -> db.query("SELECT sha256 FROM files") { it.text(0)!! } }.toSet()
        make(phone, at(1))
        make(phone, at(2))
        assertEquals(shas, blobs(phone))
        for (sha in shas) assertEquals(sha, Canonical.sha256Hex(File(File(backups(phone), Backups.BLOBS), sha).readBytes()))
        // A sheet kept again with other bytes: the next backups keep those; once the last backup of the old bytes
        // goes, so does its blob.
        val creep = phone.read { db -> Songs.byKey(db, "radiohead/creep")!! }
        val old = phone.read { db -> Kept.keptFiles(db, creep.id).first { it.name == "sheet.txt" } }
        phone.write { db -> Kept.keepFile(db, phone.store, creep, old.versionId, "sheet.txt", "[G]new".toByteArray(), 0, "2026-11-02T10:00:00Z") }
        val new = Canonical.sha256Hex("[G]new".toByteArray())
        make(phone, at(3))
        assertEquals(shas + new, blobs(phone))
        make(phone, at(4))
        make(phone, at(5))
        assertEquals(shas - old.sha256 + new, blobs(phone))
    }

    @Test fun aFileThatNoLongerHoldsItsRowsBytesIsNeverKeptAsThemAndItsBackupIsNeverRestoredWithout() {
        val phone = phone()
        val creep = phone.read { db -> Songs.byKey(db, "radiohead/creep")!! }
        val tab = phone.read { db -> Kept.keptFiles(db, creep.id).first { it.name == "tab.txt" } }
        val tabBytes = File(phone.library, tab.path).readBytes()
        File(phone.library, tab.path).writeText("changed by hand")
        val made = make(phone, at(1))
        assertFalse(tab.sha256 in blobs(phone))
        assertEquals(1, Backups.of(made)!!.missing, "the backup says it doesn't hold that file")
        // Restored with the file holding other bytes, or gone: refused, nothing changed, never written as other bytes.
        val before = phone.read { db -> library(db) }
        for (gone in listOf(false, true)) {
            if (gone) File(phone.library, tab.path).delete()
            val refused = assertFailsWith<NotRestorable> { Backups.restore(phone.database, phone.store, made) }
            assertEquals(listOf(tab.path), refused.paths)
            assertEquals("the backup doesn't hold 1 of its files, and the library no longer does: ${tab.path}", refused.message)
            assertEquals(before, phone.read { db -> library(db) })
            assertEquals(gone, !File(phone.library, tab.path).exists())
        }
        // Its bytes back where they were: the backup is whole again.
        File(phone.library, tab.path).writeBytes(tabBytes)
        Backups.restore(phone.database, phone.store, made)
        assertEquals(emptyList(), filesNotHoldingTheirRows(phone))
    }

    @Test fun aBackupOfTheTablesAloneIsRestoredOnlyWhileTheLibrarysFilesStillHoldItsBytes() {
        // A copy of the tables alone, as M1–3's take made before a sync: no blob of any kept file.
        val phone = phone()
        val made = make(phone, at(1), Backups.BEFORE_SYNC)
        File(backups(phone), Backups.BLOBS).deleteRecursively()
        val shas = phone.read { db -> db.query("SELECT DISTINCT sha256 FROM files") { it.text(0)!! } }
        assertEquals(shas.size, Backups.of(made)!!.missing)
        val out = ByteArrayOutputStream()
        val notExported = assertFailsWith<java.io.IOException> { Backups.exportTo(made, out) }
        assertTrue(notExported.message!!.startsWith("the backup doesn't hold ${shas.size} of its files: "), notExported.message)
        assertEquals(0, out.size(), "nothing written")
        // Every file still its bytes: restored.
        val before = phone.read { db -> library(db) }
        phone.write { db -> db.execute("UPDATE versions SET label = 'since'") }
        Backups.restore(phone.database, phone.store, made)
        assertEquals(before, phone.read { db -> library(db) })
        // A sheet kept again since with other bytes: refused, the tables and the sheet as they are.
        val creep = phone.read { db -> Songs.byKey(db, "radiohead/creep")!! }
        val sheet = phone.read { db -> Kept.keptFiles(db, creep.id).first { it.name == "sheet.txt" } }
        phone.write { db -> Kept.keepFile(db, phone.store, creep, sheet.versionId, "sheet.txt", "[G]since".toByteArray(), 0, "2026-11-05T08:00:00Z") }
        val since = phone.read { db -> library(db) }
        val refused = assertFailsWith<NotRestorable> { Backups.restore(phone.database, phone.store, made) }
        assertEquals(listOf(sheet.path), refused.paths)
        assertEquals(since, phone.read { db -> library(db) })
        assertEquals("[G]since", File(phone.library, sheet.path).readText())
    }

    @Test fun aRestoreWhoseBlobIsGoneOrNoLongerItsBytesChangesNothing() {
        val phone = phone()
        val made = make(phone, at(1))
        val creep = phone.read { db -> Songs.byKey(db, "radiohead/creep")!! }
        val sheet = phone.read { db -> Kept.keptFiles(db, creep.id).first { it.name == "sheet.txt" } }
        phone.write { db ->
            Kept.keepFile(db, phone.store, creep, sheet.versionId, "sheet.txt", "[G]since".toByteArray(), 0, "2026-11-05T08:00:00Z")
            Health.recordBlock(db, "ug", at(5), "403")
            db.kvDelete("provider:lrclib")
        }
        val since = phone.read { db -> library(db) }
        val own = phone.read { db -> OwnRecords.document(db) }
        val blob = File(File(backups(phone), Backups.BLOBS), sheet.sha256)
        for (broken in listOf({ blob.writeText("other bytes") }, { blob.delete() })) {
            broken()
            assertFailsWith<NotRestorable> { Backups.restore(phone.database, phone.store, made) }
            assertEquals(since, phone.read { db -> library(db) })
            assertEquals(own, phone.read { db -> OwnRecords.document(db) })
            assertEquals("[G]since", File(phone.library, sheet.path).readText())
        }
    }

    @Test fun aRestoreWhoseFilesFailAfterItsTablesCameBackSaysSoAndAgainFinishesIt() {
        val phone = phone()
        val made = make(phone, at(1))
        val creep = phone.read { db -> Songs.byKey(db, "radiohead/creep")!! }
        val sheet = phone.read { db -> Kept.keptFiles(db, creep.id).first { it.name == "sheet.txt" } }
        val before = phone.read { db -> library(db) }
        phone.write { db -> Kept.keepFile(db, phone.store, creep, sheet.versionId, "sheet.txt", "[G]since".toByteArray(), 0, "2026-11-05T08:00:00Z") }
        val folder = File(phone.library, sheet.path).parentFile
        assumeTrue("a folder this process can't write to (not root)", folder.setWritable(false) && !folder.canWrite())
        try {
            val partly = assertFailsWith<PartlyRestored> { Backups.restore(phone.database, phone.store, made) }
            assertTrue(partly.message!!.startsWith("its tables came back but not all its files ("), partly.message)
            assertTrue(partly.message!!.endsWith("): restore it again"), partly.message)
            assertEquals(before, phone.read { db -> library(db) }, "the tables came back")
        } finally {
            folder.setWritable(true)
        }
        assertTrue(Backups.restore(phone.database, phone.store, made).written >= 1, "the sheet written at last")
        assertEquals(emptyList(), filesNotHoldingTheirRows(phone))
    }

    /** The files kept since the backup are no rows once its tables came back: the restore run again deletes them all
     * the same, as the first would have. */
    @Test fun aRestoreRunAgainAfterItsFilesFailedDeletesTheFilesKeptSinceTheBackup() {
        val phone = phone()
        val made = make(phone, at(1))
        val creep = phone.read { db -> Songs.byKey(db, "radiohead/creep")!! }
        val sheet = phone.read { db -> Kept.keptFiles(db, creep.id).first { it.name == "sheet.txt" } }
        phone.write { db ->
            Kept.keepFile(db, phone.store, creep, sheet.versionId, "sheet.txt", "[G]since".toByteArray(), 0, "2026-11-05T08:00:00Z")
            Kept.keepFile(db, phone.store, creep, sheet.versionId, "notes.txt", "added since".toByteArray(), 1, "2026-11-05T08:00:00Z")
        }
        val notes = File(File(phone.library, sheet.path).parentFile, "notes.txt")
        assertTrue(notes.isFile)
        val folder = notes.parentFile
        assumeTrue("a folder this process can't write to (not root)", folder.setWritable(false) && !folder.canWrite())
        try {
            assertFailsWith<PartlyRestored> { Backups.restore(phone.database, phone.store, made) }
        } finally {
            folder.setWritable(true)
        }
        assertTrue(notes.isFile, "the first restore stopped before it")
        assertTrue(Backups.restore(phone.database, phone.store, made).removed >= 1)
        assertTrue(!notes.exists(), "a file kept since the backup, which no row names, is gone")
        assertEquals(emptyList(), filesNotHoldingTheirRows(phone))
        assertTrue(!File(backups(phone), "restoring.json").exists(), "nothing is left owed")
    }

    /** A library partly restored (its tables back, not all its files: [Backups.RESTORING] beside the backups) needs its
     * backup and the kept files it names to finish: a delete asked meanwhile leaves every backup, as held, and sweeps
     * nothing; the restore run again finishes it. */
    @Test fun aDeleteWhileALibraryIsPartlyRestoredLeavesTheBackupsAndTheirKeptFiles() {
        val phone = phone()
        val made = make(phone, at(1))
        val creep = phone.read { db -> Songs.byKey(db, "radiohead/creep")!! }
        val sheet = phone.read { db -> Kept.keptFiles(db, creep.id).first { it.name == "sheet.txt" } }
        phone.write { db -> Kept.keepFile(db, phone.store, creep, sheet.versionId, "sheet.txt", "[G]since".toByteArray(), 0, "2026-11-05T08:00:00Z") }
        val folder = File(phone.library, sheet.path).parentFile
        assumeTrue("a folder this process can't write to (not root)", folder.setWritable(false) && !folder.canWrite())
        try {
            assertFailsWith<PartlyRestored> { Backups.restore(phone.database, phone.store, made) }
        } finally {
            folder.setWritable(true)
        }
        assertTrue(File(backups(phone), Backups.RESTORING).isFile)
        val blobs = File(backups(phone), Backups.BLOBS).list()!!.sorted()
        val everyBackup = Backups.list(phone.state).map { it.file.name }
        val said = Backups.delete(phone.state, everyBackup)
        assertEquals(emptyList(), said.deleted)
        assertEquals(everyBackup.sorted(), said.held.map { it.name }.sorted())
        assertEquals(0L, said.bytes)
        assertTrue(made.isFile, "the backup being restored stays")
        assertEquals(blobs, File(backups(phone), Backups.BLOBS).list()!!.sorted(), "no kept file swept")
        assertTrue(Backups.restore(phone.database, phone.store, made).written >= 1, "the restore finished at last")
        assertEquals(emptyList(), filesNotHoldingTheirRows(phone))
    }

    @Test fun aBlobThatCantBeWrittenMakesNoBackup() {
        val phone = phone()
        backups(phone).mkdirs()
        File(backups(phone), Backups.BLOBS).writeText("a file where the blobs' folder goes")
        assertFailsWith<java.io.IOException> { phone.write { db -> Backups.make(db, phone.store, phone.state, at(1), Backups.BY_HAND) } }
        assertEquals(emptyList(), Backups.list(phone.state))
        assertTrue(backups(phone).list()!!.none { it.endsWith(".part") })
    }

    // --- export -----------------------------------------------------------------------------------------------------

    @Test fun aBackupBeingExportedIsNeverRotatedOutNorItsBlobsSwept() {
        val phone = phone()
        val exported = make(phone, at(1))
        val creep = phone.read { db -> Songs.byKey(db, "radiohead/creep")!! }
        val sheet = phone.read { db -> Kept.keptFiles(db, creep.id).first { it.name == "sheet.txt" } }
        // While its zip is written, the sheet changes and three more backups of its label are made (the queue's, say).
        var made = false
        fun meanwhile() {
            if (made) return
            made = true
            phone.write { db -> Kept.keepFile(db, phone.store, creep, sheet.versionId, "sheet.txt", "[G]since".toByteArray(), 0, "2026-11-05T08:00:00Z") }
            for (day in 2..4) make(phone, at(day))
        }
        val out = object : ByteArrayOutputStream() {
            override fun write(b: ByteArray, off: Int, len: Int) {
                meanwhile()
                super.write(b, off, len)
            }

            override fun write(b: Int) {
                meanwhile()
                super.write(b)
            }
        }
        Backups.exportTo(exported, out)
        assertTrue(exported.isFile, "kept while it was exported")
        val entries = LinkedHashMap<String, ByteArray>()
        ZipInputStream(out.toByteArray().inputStream()).use { zip ->
            while (true) {
                val entry = zip.nextEntry ?: break
                entries[entry.name] = zip.readBytes()
            }
        }
        assertTrue("blobs/${sheet.sha256}" in entries, entries.keys.toString())
        assertEquals(sheet.sha256, Canonical.sha256Hex(entries.getValue("blobs/${sheet.sha256}")))
        // Once the export is over, the next backup rotates it out, and its old sheet's blob with it.
        make(phone, at(5))
        assertFalse(exported.exists())
        assertFalse(sheet.sha256 in blobs(phone))
    }

    @Test fun aBackupIsExportedAsOneZipOfItsCopyAndTheFilesItKeeps() {
        val phone = phone()
        val made = make(phone, at(1))
        val out = ByteArrayOutputStream()
        Backups.exportTo(made, out)
        val entries = LinkedHashMap<String, ByteArray>()
        ZipInputStream(out.toByteArray().inputStream()).use { zip ->
            while (true) {
                val entry = zip.nextEntry ?: break
                entries[entry.name] = zip.readBytes()
            }
        }
        val shas = phone.read { db -> db.query("SELECT DISTINCT sha256 FROM files ORDER BY sha256") { it.text(0)!! } }
        assertEquals(listOf(made.name) + shas.map { "blobs/$it" }, entries.keys.toList())
        assertTrue(entries.getValue(made.name).contentEquals(made.readBytes()))
        for (sha in shas) assertEquals(sha, Canonical.sha256Hex(entries.getValue("blobs/$sha")))
        assertEquals("caracole-by-hand-2026-11-01T080000Z.zip", Backups.exportName(Backups.of(made)!!))
    }

    // --- delete ----------------------------------------------------------------------------------------------------

    @Test fun aBackupDeletedGoesWithTheKeptFilesNoOtherBackupNames() {
        val phone = phone()
        val first = make(phone, at(1))
        val creep = phone.read { db -> Songs.byKey(db, "radiohead/creep")!! }
        val old = phone.read { db -> Kept.keptFiles(db, creep.id).first { it.name == "sheet.txt" } }
        phone.write { db -> Kept.keepFile(db, phone.store, creep, old.versionId, "sheet.txt", "[G]new".toByteArray(), 0, "2026-11-02T10:00:00Z") }
        val second = make(phone, at(2), Backups.DAILY)
        val oldBlob = File(File(backups(phone), Backups.BLOBS), old.sha256)
        val freed = first.length() + oldBlob.length()
        val shared = blobs(phone) - old.sha256

        val deleted = Backups.delete(phone.state, listOf(first.name))

        assertEquals(listOf(first), deleted.deleted)
        assertEquals(emptyList(), deleted.held)
        assertEquals(freed, deleted.bytes)
        assertFalse(first.exists())
        assertEquals(listOf(second), Backups.list(phone.state).map { it.file })
        assertEquals(shared, blobs(phone), "the blobs the backup left still names stay")
        assertEquals(emptyList(), filesNotHoldingTheirRows(phone), "the library's own files are never touched")
    }

    /** What the Backups screen says they take, beside its list's head: a kept file is there once, however many of them
     * hold it. */
    @Test fun whatTheBackupsTakeCountsAKeptFileOnce() {
        val phone = phone()
        for ((day, label) in listOf(1 to Backups.BY_HAND, 2 to Backups.BY_HAND, 3 to Backups.DAILY)) make(phone, at(day), label)
        val listed = Backups.list(phone.state)
        assertTrue(blobs(phone).isNotEmpty())
        assertEquals(backups(phone).walk().filter { it.isFile }.sumOf { it.length() }, Backups.takes(listed))
        assertEquals(listed.first().size, Backups.takes(listed.take(1)), "one alone, its own size")
        // what Delete all asks about, and then says it freed: not the files a backup it leaves holds too
        val gone = listed.drop(1)
        assertEquals(Backups.takes(gone, beside = listed.take(1)), Backups.delete(phone.state, gone.map { it.file.name }).bytes)
    }

    @Test fun everyBackupDeletedLeavesNoCopyNorKeptFileAndTheLibraryAsItWas() {
        val phone = phone()
        make(phone, at(1), Backups.BY_HAND)
        make(phone, at(2), Backups.DAILY)
        assertNotNull(phone.write { db -> Take.backupBeforeSync(db, phone.state, "2026-11-03T09:00:00Z", phone.store) })
        val folderBytes = backups(phone).walkTopDown().filter { it.isFile }.sumOf { it.length() }
        val libraryBefore = tree(phone.library)

        val deleted = Backups.delete(phone.state, Backups.list(phone.state).map { it.file.name })

        assertEquals(3, deleted.deleted.size)
        assertEquals(folderBytes, deleted.bytes)
        assertEquals(emptyList(), Backups.list(phone.state))
        assertEquals(emptySet(), blobs(phone))
        assertEquals(libraryBefore, tree(phone.library))
        assertEquals(emptyList(), filesNotHoldingTheirRows(phone))
    }

    @Test fun aBackupBeingExportedIsLeftAndANameThatIsNoBackupOfTheFolderDeletesNothing() {
        val phone = phone()
        val exported = make(phone, at(1))
        val other = make(phone, at(2))
        val folder = backups(phone)
        // Not caracole's backups: a file of another name, a name that climbs out, a link named as a backup is.
        val notes = File(folder, "notes.txt").apply { writeText("mine") }
        val outside = File(phone.state, "by-hand-2026-11-05T080000Z.sqlite").apply { writeText("not in the folder") }
        val target = File(phone.library, "Radiohead/Creep/sheet.txt")
        assertTrue(target.isFile)
        val link = File(folder, "by-hand-2026-11-09T080000Z.sqlite")
        val linked = runCatching { java.nio.file.Files.createSymbolicLink(link.toPath(), target.toPath()) }.isSuccess
        var during: Deleted? = null
        val out = object : ByteArrayOutputStream() {
            override fun write(b: ByteArray, off: Int, len: Int) {
                if (during == null) during = Backups.delete(phone.state, listOf(exported.name))
                super.write(b, off, len)
            }
        }
        Backups.exportTo(exported, out)
        assertEquals(Deleted(emptyList(), listOf(exported), 0), during)
        assertTrue(exported.isFile, "left while it was exported")

        val none = Backups.delete(phone.state, listOf("notes.txt", "../${outside.name}", "${folder.name}/${other.name}",
                                                      link.name, Backups.BLOBS, ""))
        assertEquals(Deleted(emptyList(), emptyList(), 0), none)
        assertTrue(notes.isFile && outside.isFile && other.isFile && target.isFile)
        if (linked) assertTrue(java.nio.file.Files.isSymbolicLink(link.toPath()), "a link is no backup caracole made")
        // Once the export is over, it is deleted as any.
        assertEquals(listOf(exported), Backups.delete(phone.state, listOf(exported.name)).deleted)
    }

    // --- a saved copy taken in -------------------------------------------------------------------------------------

    /** A phone of nothing yet: a new phone the owner moves to. */
    private fun newPhone(): Phone {
        val dir = tmp.newFolder()
        return Phone(TestDb.fresh(dir).also { opened += it }, File(dir, "library"), File(dir, "state"))
    }

    /** [made] saved as Save a copy writes it. */
    private fun saved(made: File): ByteArray = ByteArrayOutputStream().also { Backups.exportTo(made, it) }.toByteArray()

    /** The entries of the zip [bytes], in order. */
    private fun entries(bytes: ByteArray): LinkedHashMap<String, ByteArray> {
        val entries = LinkedHashMap<String, ByteArray>()
        ZipInputStream(bytes.inputStream()).use { zip ->
            while (true) {
                val entry = zip.nextEntry ?: break
                entries[entry.name] = zip.readBytes()
            }
        }
        return entries
    }

    /** A zip of [entries], in order. */
    private fun zipOf(entries: Map<String, ByteArray>): ByteArray = ByteArrayOutputStream().also { out ->
        java.util.zip.ZipOutputStream(out).use { zip ->
            for ((name, data) in entries) {
                zip.putNextEntry(java.util.zip.ZipEntry(name))
                zip.write(data)
                zip.closeEntry()
            }
        }
    }.toByteArray()

    /** Every name under [dir], relative, sorted. */
    private fun tree(dir: File): List<String> =
        dir.walkTopDown().filter { it != dir }.map { it.relativeTo(dir).path }.sorted().toList()

    @Test fun aSavedCopyTakenInOnANewPhoneIsListedAndRestoresTheSameLibrary() {
        val old = phone()
        val made = make(old, at(1))
        val library = old.read { db -> library(db) }
        val fresh = newPhone()
        val bytes = saved(made)

        val taken = Backups.takeIn(bytes.inputStream(), fresh.state, bytes.size.toLong())

        assertEquals(File(backups(fresh), "from-a-file-2026-11-01T080000Z.sqlite"), taken)
        val listed = Backups.list(fresh.state).single()
        assertEquals(Backups.FROM_FILE, listed.label)
        assertEquals(at(1), listed.at)
        assertEquals(0, listed.missing)
        assertEquals(Database.SCHEMA_VERSION, listed.schema)
        assertEquals(blobs(old), blobs(fresh))
        assertEquals(listOf(Backups.BLOBS) + blobs(old).map { "${Backups.BLOBS}/$it" }.sorted() + taken.name,
                     tree(backups(fresh)).sorted(), "nothing staged is left")

        Backups.restore(fresh.database, fresh.store, taken)

        assertEquals(library, fresh.read { db -> library(db) })
        assertEquals(emptyList(), filesNotHoldingTheirRows(fresh))
        // Taken in again: the same one, listed once.
        Backups.takeIn(bytes.inputStream(), fresh.state, null)
        assertEquals(listOf(taken), Backups.list(fresh.state).map { it.file })
    }

    @Test fun theNewestThreeTakenInAreKeptAndNoneIsABackupMadeOnThePhone() {
        val old = phone()
        val copies = (1..4).map { saved(make(old, at(it))) }
        val fresh = newPhone()
        for (bytes in copies) Backups.takeIn(bytes.inputStream(), fresh.state, null)
        assertEquals((4 downTo 2).map { "from-a-file-2026-11-%02dT080000Z.sqlite".format(it) },
                     Backups.list(fresh.state).map { it.file.name })
        assertFailsWith<IllegalArgumentException> {
            fresh.write { db -> Backups.make(db, fresh.store, fresh.state, at(5), Backups.FROM_FILE) }
        }
    }

    @Test fun aFileThatIsNoWholeSavedCopyIsRefusedInWordsAndChangesNothing() {
        val old = phone()
        val made = make(old, at(1))
        val good = entries(saved(made))
        val copyName = made.name
        val sha = good.keys.first { it.startsWith("blobs/") }
        val fresh = newPhone()
        // A backup already there, and its blobs: none of it is touched by a refusal.
        val other = phone()
        val mine = make(other, at(9))
        File(fresh.state, Backups.FOLDER).mkdirs()
        mine.copyTo(File(backups(fresh), mine.name))
        File(backups(other), Backups.BLOBS).copyRecursively(File(backups(fresh), Backups.BLOBS))
        val before = tree(backups(fresh))
        val newer = made.copyTo(tmp.newFile("newer.sqlite"), overwrite = true).also {
            BundledSQLiteDriver().open(it.path).use { c -> c.execSQL("PRAGMA user_version = ${Database.SCHEMA_VERSION + 1}") }
        }
        val broken = good.getValue(copyName).copyOf().also { it.fill(0x5a, 4096, minOf(it.size, 8192)) }

        val cases: Map<String, ByteArray> = mapOf(
            "a blob that isn't its bytes" to zipOf(good + (sha to "other bytes".toByteArray())),
            "a blob missing" to zipOf(good - sha),
            "a blob its copy doesn't name" to zipOf(good + ("blobs/" + Canonical.sha256Hex("extra".toByteArray()) to "extra".toByteArray())),
            "a path out of the folder" to zipOf(good + ("../../evil" to "x".toByteArray())),
            "a blob in a path" to zipOf(good + ("blobs/../$copyName" to "x".toByteArray())),
            "another file" to zipOf(good + ("notes.txt" to "x".toByteArray())),
            "two copies" to zipOf(good + ("daily-2026-11-02T080000Z.sqlite" to good.getValue(copyName))),
            "no copy" to zipOf(good - copyName),
            "a copy of a newer caracole" to zipOf(mapOf(copyName to newer.readBytes()) + (good - copyName)),
            "a copy that is no database" to zipOf(mapOf(copyName to "not a database".toByteArray()) + (good - copyName)),
            "a copy that fails its check" to zipOf(mapOf(copyName to broken) + (good - copyName)),
            "no zip at all" to "just some text, no zip".toByteArray(),
            "a zip cut short" to saved(made).let { it.copyOf(it.size / 2) },
        )
        for ((case, bytes) in cases) {
            val refused = assertFailsWith<NotABackupFile>(case) { Backups.takeIn(bytes.inputStream(), fresh.state, null) }
            assertTrue(refused.message!!.isNotBlank(), case)
            assertEquals(before, tree(backups(fresh)), case)
        }
        // More than twice the room it needs is not free: refused before anything is read.
        Backups.freeSpace = { 10L }
        try {
            val bytes = saved(made)
            assertFailsWith<NotABackupFile> { Backups.takeIn(bytes.inputStream(), fresh.state, bytes.size.toLong()) }
            assertEquals(before, tree(backups(fresh)))
        } finally {
            Backups.freeSpace = { it.usableSpace }
        }
        assertEquals(emptyList(), fresh.read { db -> db.query("SELECT path FROM files") { it.text(0)!! } })
    }

    @Test fun whatATakeInKilledMidwayLeftIsSweptByTheNextBackupOrTakeIn() {
        val phone = phone()
        make(phone, at(1))
        val left = File(backups(phone), ".take-0123456789ab.part").also { File(it, Backups.BLOBS).mkdirs() }
        File(left, "copy.sqlite").writeText("cut short")
        make(phone, at(2))
        assertFalse(left.exists())
        left.mkdirs()
        val bytes = saved(make(phone, at(3)))
        Backups.takeIn(bytes.inputStream(), phone.state, null)
        assertFalse(left.exists())
    }

    @Test fun aFileTakenInIsReadAtMostToItsBound() {
        val old = phone()
        val bytes = saved(make(old, at(1)))
        val fresh = newPhone()
        val bound = Backups.takeInMax
        Backups.takeInMax = 1024
        try {
            val refused = assertFailsWith<NotABackupFile> { Backups.takeIn(bytes.inputStream(), fresh.state, null) }
            assertTrue(refused.message!!.isNotBlank())
            assertEquals(emptyList(), Backups.list(fresh.state))
            assertEquals(emptyList(), backups(fresh).list()?.filter { it != Backups.BLOBS } ?: emptyList<String>())
        } finally {
            Backups.takeInMax = bound
        }
    }

    // --- restore ----------------------------------------------------------------------------------------------------

    @Test fun aRestorePutsTheTablesAndFilesBackAndKeepsThisSidesOwnRecords() {
        val phone = phone()
        val now = at(1)
        phone.write { db ->
            Health.recordBlock(db, "lrclib", now, "429")
            db.kvSet("http:last_request:lrclib", "1793520000.250")
            db.kvSet("youtube-search:musica-ligera", "{\"at\": \"2026-11-01T08:00:00Z\"}")
            db.kvSet("sync:id", "phone-one")
            db.kvSet("sync:base:computer", "{\"format\": 2, \"units\": {}}")
            db.kvSet("phone:settings", "{\"name\": \"Before\"}")
            db.kvSet("megalobiz:checked:2", "2026-11-01T08:00:00Z")
        }
        val backup = make(phone, now)
        val before = phone.read { db -> library(db) }
        val yours = phone.read { db -> assertNotNull(kv(db, "sheet_versions:yours:1")) }
        val creep = phone.read { db -> Songs.byKey(db, "radiohead/creep")!! }
        val sheet = phone.read { db -> Kept.keptFiles(db, creep.id).first { it.name == "sheet.txt" } }

        // Since: the library changed (a sheet kept again, a file added, a version renamed, a song removed and asked
        // for again under a new id), and so did this side's own records.
        val later = at(5)
        phone.write { db ->
            Kept.keepFile(db, phone.store, creep, sheet.versionId, "sheet.txt", "[G]since".toByteArray(), 0, "2026-11-05T08:00:00Z")
            Kept.keepFile(db, phone.store, creep, sheet.versionId, "notes.txt", "added since".toByteArray(), 1, "2026-11-05T08:00:00Z")
            db.execute("UPDATE versions SET label = 'renamed since'")
            db.kvDelete("sheet_versions:yours:1")
            Health.recordBlock(db, "ug", later, "403")
            db.kvSet("http:last_request:lrclib", "1793866000.500")
            db.kvDelete("youtube-search:musica-ligera")
            db.kvSet("youtube-search:de-musica-ligera", "{\"at\": \"2026-11-05T08:00:00Z\"}")
            db.kvSet("sync:base:computer", "{\"format\": 2, \"units\": {\"song/x\": null}}")
            db.kvSet("phone:settings", "{\"name\": \"Since\"}")
            db.kvDelete("megalobiz:checked:2")
        }
        val karma = phone.read { db -> Songs.byKey(db, "radiohead/karma-police")!! }
        phone.write { db -> phone.store.remove(db, karma.key, "2026-11-05T08:00:00Z") }
        val again = phone.write { db -> phone.store.add(db, "Radiohead", "Karma Police", now = "2026-11-05T09:00:00Z") }
        assertTrue(again.id != karma.id)
        phone.write { db -> db.kvSet("azlyrics:checked:${again.id}", "2026-11-05T09:00:00Z") }
        val own = phone.read { db -> OwnRecords.document(db) }

        val restored = Backups.restore(phone.database, phone.store, backup)

        assertEquals(before, phone.read { db -> library(db) }, "the library's tables as backed up")
        assertEquals(emptyList(), filesNotHoldingTheirRows(phone), "every kept file holds its row's bytes")
        assertEquals(sheet.sha256, Canonical.sha256Hex(File(phone.library, sheet.path).readBytes()), "the sheet as it was")
        assertFalse(File(phone.library, "Radiohead/Creep/notes.txt").exists(), "a file kept since is gone")
        assertTrue(restored.written >= 1 && restored.removed >= 1, restored.toString())
        phone.read { db ->
            assertEquals(own, OwnRecords.document(db), "this side's own records as they were before the restore")
            assertTrue(Health.isCooling(db, "ug", later), "a cooldown met since is never forgotten")
            assertTrue(Health.isCooling(db, "lrclib", now))
            assertEquals("1793866000.500", kv(db, "http:last_request:lrclib"))
            assertNull(kv(db, "youtube-search:musica-ligera"))
            assertEquals("{\"at\": \"2026-11-05T08:00:00Z\"}", kv(db, "youtube-search:de-musica-ligera"))
            assertEquals("phone-one", kv(db, "sync:id"))
            assertEquals("{\"format\": 2, \"units\": {\"song/x\": null}}", kv(db, "sync:base:computer"))
            assertEquals("{\"name\": \"Since\"}", kv(db, "phone:settings"))
            assertEquals(yours, kv(db, "sheet_versions:yours:1"), "the library's own records come back")
            // A song's records that gate a request follow it by its identity key: Karma Police is song 2 again.
            assertEquals(karma.id, Songs.byKey(db, karma.key)!!.id)
            assertNull(kv(db, "megalobiz:checked:${karma.id}"))
            assertEquals("2026-11-05T09:00:00Z", kv(db, "azlyrics:checked:${karma.id}"))
            assertNull(kv(db, "azlyrics:checked:${again.id}"))
        }
    }

    @Test fun aRestoreKeepsYouTubesRecordsAsTheyAreNow() {
        // What gates a YouTube run on the phone: its searches and their failures, the version yt-dlp read out of date,
        // and whether the automatic pass is on. Each as it is now, never as the backup has it, or none.
        val phone = phone()
        phone.write { db ->
            db.kvSet("youtube-search:creep-radiohead", "{\"at\": \"2026-11-01T08:00:00Z\", \"video\": null}")
            db.kvSet("youtube-search:failed", "{}")
            db.kvSet("youtube-outdated", "{\"version\": \"2026.11.23\", \"at\": \"2026-11-01T08:00:00Z\"}")
            db.kvSet("phone:youtube-auto", "true")
        }
        val backup = make(phone, at(1))
        phone.write { db ->
            db.kvDelete("youtube-search:creep-radiohead")
            db.kvSet("youtube-search:failed", "{\"x\": {\"at\": \"2026-11-05T08:00:00Z\", \"error\": \"boom\"}}")
            db.kvDelete("youtube-outdated")
            db.kvSet("phone:youtube-auto", "false")
        }
        Backups.restore(phone.database, phone.store, backup)
        phone.read { db ->
            assertNull(kv(db, "youtube-search:creep-radiohead"))
            assertEquals("{\"x\": {\"at\": \"2026-11-05T08:00:00Z\", \"error\": \"boom\"}}", kv(db, "youtube-search:failed"))
            assertNull(kv(db, "youtube-outdated"), "an out of date record gone since stays gone")
            assertEquals("false", kv(db, "phone:youtube-auto"))
        }
        for (key in listOf("youtube-outdated", "phone:youtube-auto", "youtube-search:failed", "youtube-search:video:x")) {
            assertTrue(OwnRecords.isOwn(key), key)
        }
        for (key in listOf("youtube:1", "youtube-wanted:1")) assertFalse(OwnRecords.isOwn(key), key)
    }

    @Test fun aRestoreAskedToBacksUpTheLibraryFirstAndTheOldestOfThoseIsRestoredToo() {
        val phone = phone()
        val made = make(phone, at(1))
        val before = phone.read { db -> library(db) }
        phone.write { db -> db.execute("UPDATE versions SET label = 'since'") }
        val since = phone.read { db -> library(db) }
        Backups.restore(phone.database, phone.store, made, backupFirst = at(2))
        assertEquals(before, phone.read { db -> library(db) })
        val first = Backups.list(phone.state).single { it.label == Backups.BEFORE_RESTORE }
        assertEquals(at(2), first.at)
        // Three of them already, the oldest the one restored: it is never rotated out by the one made first.
        Backups.restore(phone.database, phone.store, made, backupFirst = at(3))
        Backups.restore(phone.database, phone.store, made, backupFirst = at(4))
        Backups.restore(phone.database, phone.store, first.file, backupFirst = at(5))
        assertEquals(since, phone.read { db -> library(db) }, "undone")
        assertEquals(3, Backups.list(phone.state).count { it.label == Backups.BEFORE_RESTORE })
        // No room for the backup first: restored all the same, with no way back.
        val listed = Backups.list(phone.state).map { it.file }
        Backups.freeSpace = { 10L }
        val restored = try {
            Backups.restore(phone.database, phone.store, made, backupFirst = at(6))
        } finally {
            Backups.freeSpace = { it.usableSpace }
        }
        assertFalse(restored.undoable)
        assertNull(restored.first)
        assertEquals(before, phone.read { db -> library(db) })
        assertEquals(listed, Backups.list(phone.state).map { it.file })
    }

    @Test fun aRestoreTwiceIsTheSameAndANonBackupIsRefusedChangingNothing() {
        val phone = phone()
        val backup = make(phone, at(1))
        val before = phone.read { db -> library(db) }
        Backups.restore(phone.database, phone.store, backup)
        val again = Backups.restore(phone.database, phone.store, backup)
        assertEquals(0, again.written)
        assertEquals(0, again.removed)
        assertEquals(before, phone.read { db -> library(db) })
        val junk = tmp.newFile("junk.sqlite").also { it.writeText("not a database at all, at all, at all......") }
        assertFailsWith<Exception> { Backups.restore(phone.database, phone.store, junk) }
        assertFailsWith<IllegalArgumentException> { Backups.restore(phone.database, phone.store, File(tmp.root, "none")) }
        assertEquals(before, phone.read { db -> library(db) })
    }

    // --- a backup of another schema --------------------------------------------------------------------------------

    /** What an older caracole's backup is: a new database its migrations took to [version] alone, with the phone's
     * tables, holding [made]'s library rows (none for [rows] false), named as a daily backup of [day]. */
    private fun olderBackup(phone: Phone, made: File, version: Int, day: Int, rows: Boolean = true,
                            then: (SQLiteConnection) -> Unit = {}): File {
        val old = File(backups(phone), "daily-2026-10-%02dT080000Z.sqlite".format(day))
        BundledSQLiteDriver().open(old.path).use { c ->
            for ((v, statements) in Database.migrations.filterKeys { it <= version }) {
                c.execSQL("BEGIN IMMEDIATE")
                for (statement in statements) c.prepare(statement).use { while (it.step()) Unit }
                c.execSQL("PRAGMA user_version = $v")
                c.execSQL("COMMIT")
            }
            PhoneSchema.migrate(Db(c))
            if (rows) {
                c.prepare("ATTACH DATABASE ? AS made").use { it.bindText(1, made.path); it.step() }
                for (table in TABLES) {
                    val columns = c.prepare("SELECT name FROM pragma_table_info('$table', 'main')").use { st ->
                        buildList { while (st.step()) add("\"${st.getText(0)}\"") }
                    }.joinToString(", ")
                    c.execSQL("INSERT OR REPLACE INTO main.$table ($columns) SELECT $columns FROM made.$table")
                }
                c.execSQL("DETACH DATABASE made")
            }
            then(c)
        }
        return old
    }

    private fun userVersion(file: File): Long =
        BundledSQLiteDriver().open(file.path).use { c -> c.prepare("PRAGMA user_version").use { it.step(); it.getLong(0) } }

    private fun parts(phone: Phone): List<String> = backups(phone).list()!!.filter { it.endsWith(".part") }

    @Test fun aBackupOfAnOlderSchemaIsBroughtThroughTheMigrationsAndRestored() {
        val phone = phone()
        val made = make(phone, at(1))
        val before = phone.read { db -> library(db) }
        // What 1.0.4 left: schema 17, MuseScore's index table and its records, which migration 18 drops.
        val old = olderBackup(phone, made, Database.SCHEMA_VERSION - 1, day = 1) { c ->
            c.execSQL("INSERT INTO kv (key, value) VALUES ('musescore:sitemaps', '[]')")
        }
        made.delete()
        assertEquals(listOf(Database.SCHEMA_VERSION - 1), Backups.list(phone.state).map { it.schema })
        phone.write { db ->
            db.execute("UPDATE versions SET label = 'renamed since'")
            // This side's own records since: kept as they are now, as a same-schema restore keeps them.
            Health.recordBlock(db, "ug", at(5), "403")
            db.kvSet("http:last_request:lrclib", "1793866000.500")
            db.kvSet("sync:id", "phone-one")
            db.kvSet("phone:settings", "{\"name\": \"Since\"}")
            db.kvSet("catalogues:not-before", "2026-11-06T08:00:00Z")
        }
        val own = phone.read { db -> OwnRecords.document(db) }

        Backups.restore(phone.database, phone.store, old)

        phone.read { db ->
            assertEquals(own, OwnRecords.document(db), "this side's own records as they were before the restore")
            assertTrue(Health.isCooling(db, "ug", at(5)))
            assertEquals("phone-one", kv(db, "sync:id"))
            assertEquals("2026-11-06T08:00:00Z", kv(db, "catalogues:not-before"))
        }

        assertEquals(before, phone.read { db -> library(db) }, "the library's tables as backed up")
        assertEquals(emptyList(), filesNotHoldingTheirRows(phone))
        phone.read { db ->
            assertNull(kv(db, "musescore:sitemaps"))
            assertNull(db.one("SELECT 1 FROM sqlite_master WHERE name = 'musescore_index'") { true })
        }
        // The backup itself is left as it was, and the migrated copy is gone.
        assertEquals((Database.SCHEMA_VERSION - 1).toLong(), userVersion(old))
        assertEquals(emptyList(), parts(phone))
    }

    @Test fun aBackupOfANewerSchemaIsRefusedInTheSameWordsChangingNothing() {
        val phone = phone()
        val made = make(phone, at(1))
        BundledSQLiteDriver().open(made.path).use { it.execSQL("PRAGMA user_version = ${Database.SCHEMA_VERSION + 1}") }
        val before = phone.read { db -> library(db) }
        phone.write { db -> db.execute("UPDATE versions SET label = 'renamed since'") }
        val since = phone.read { db -> library(db) }
        val error = assertFailsWith<IllegalArgumentException> { Backups.restore(phone.database, phone.store, made) }
        assertTrue("is no backup of this caracole's (schema ${Database.SCHEMA_VERSION + 1}, not ${Database.SCHEMA_VERSION})"
                   in error.message!!, error.message)
        assertTrue(before != since)
        assertEquals(since, phone.read { db -> library(db) })
        assertEquals(listOf(Database.SCHEMA_VERSION + 1), Backups.list(phone.state).map { it.schema })
        // A database of schema 0 is no backup either: nothing to migrate from.
        val empty = File(backups(phone), "daily-2026-10-02T080000Z.sqlite")
        BundledSQLiteDriver().open(empty.path).use { it.execSQL("CREATE TABLE t (x)") }
        val none = assertFailsWith<IllegalArgumentException> { Backups.restore(phone.database, phone.store, empty) }
        assertTrue("(schema 0, not ${Database.SCHEMA_VERSION})" in none.message!!, none.message)
        assertEquals(since, phone.read { db -> library(db) })
    }

    @Test fun anOlderBackupWhoseMigrationFailsChangesNothing() {
        val phone = phone()
        val made = make(phone, at(1))
        // Migration 14 drops a trigger this copy lacks: it fails, and the restore with it.
        val old = olderBackup(phone, made, 13, day = 1, rows = false) { it.execSQL("DROP TRIGGER ug_keys_words") }
        val before = phone.read { db -> library(db) }
        assertFailsWith<Exception> { Backups.restore(phone.database, phone.store, old) }
        assertEquals(before, phone.read { db -> library(db) })
        assertEquals(13L, userVersion(old))
        assertEquals(emptyList(), parts(phone))
        assertFalse(File(backups(phone), Backups.RESTORING).exists())
    }

    @Test fun whatARestoreOrABackupKilledMidwayLeftIsSweptByTheNextBackupAndNothingElse() {
        val phone = phone()
        make(phone, at(1))
        val folder = backups(phone)
        val left = listOf("daily-2026-10-01T080000Z.sqlite.0123456789ab.part",
                          "daily-2026-10-01T080000Z.sqlite.0123456789ab.part-journal",
                          "daily-2026-10-01T080000Z.sqlite.0123456789ab.part-wal",
                          "daily-2026-10-01T080000Z.sqlite.0123456789ab.part-shm")
        for (name in left) File(folder, name).writeText("cut short")
        val kept = listOf("notes.part-journalx", "notes.part-journal.txt", "notes.journal")
        for (name in kept) File(folder, name).writeText("not caracole's")
        File(folder, "folder.part-journal").mkdir()
        make(phone, at(2))
        for (name in left) assertFalse(File(folder, name).exists(), name)
        for (name in kept) assertTrue(File(folder, name).isFile, name)
        assertTrue(File(folder, "folder.part-journal").isDirectory)
    }

    @Test fun aBackupOfThisSchemaSaysSo() {
        val phone = phone()
        make(phone, at(1))
        assertEquals(listOf(Database.SCHEMA_VERSION), Backups.list(phone.state).map { it.schema })
    }

    @Test fun theRecordsThisSideKeepsAreItsPolitenessItsIdentityAndItsIndexesProgress() {
        for (key in listOf("provider:ug", "http:last_request:ug", "sync:id", "sync:base:abc", "phone:settings",
                           "youtube-search:x", "gtptabs:unusable:12", "ug:artist_url:x",
                           "ug:pasted_tab:1", "ug:unreadable:1", "ug:index:built_at", "ug:sitemaps",
                           "lacuerda:index:pages", "harptabs:artists:keys", "phone:read:ug", "phone:pushed:ug",
                           "ug:directory:letters", "ug:directory:keys",
                           // The site catalogues': the file the index tables hold, when GitHub may be asked again, the
                           // download waiting for a go-ahead, the offer made: of the index tables and this phone alone.
                           "catalogues:imported", "catalogues:not-before", "catalogues:asking", "catalogues:offered",
                           // The chord models': what was installed beside the files no backup holds, GitHub's time.
                           "models:installed", "models:not-before",
                           // What the whole exports it merged read, which the index tables hold: a sync asks by it.
                           "index:merged",
                           // iReal Pro's forum's index: its sitemaps, how far it got, its keys, its forums' reads.
                           "ireal:sitemaps", "ireal:index:complete_at", "ireal:charts:keys", "ireal:forums",
                           // The debug bench's yt-dlp runs, which the day's budget counts with the product's.
                           "ytbench:runs")) {
            assertTrue(OwnRecords.isOwn(key), key)
        }
        for (key in listOf("songs:key_version", "wanted:first_seen:x", "render:1:phone", "render:files:1",
                           "sheet_versions:yours:1", "keys:own_versions", "lookup:songs", "megalobiz:checked:1",
                           "phone:render-build", "songbook:Book")) {
            assertFalse(OwnRecords.isOwn(key), key)
        }
        for (key in listOf("megalobiz:checked:1", "azlyrics:checked:2", "gtptabs:checked:3", "harptabs:checked:4",
                           "harptabs:checked:4:pick", "gametabs:checked:5", "ug:artist_page_checked:6",
                           "ireal:checked:7", "ireal:checked:7:pick", "youtube-unheard:8")) {
            assertTrue(OwnRecords.isSongsOwn(key), key)
        }
        for (key in listOf("megalobiz:checked:", "lyrics:failed:1", "ug:blocked:1", "render:1", "megalobiz:checked:x")) {
            assertFalse(OwnRecords.isSongsOwn(key), key)
        }
    }

    @Test fun everyIndexsProgressRecordAndEverySongsRecordHasADecision() {
        // Each site's index progress (index_transfer.SITES' kv): the index tables are no backup's, so their records
        // are this side's own. A new site's records fail here until OwnRecords keeps them.
        for (site in Sites.ALL) for (key in site.kv) assertTrue(OwnRecords.isOwn(key), "${site.name}: $key")
        // Each per-song record (songs._PER_SONG_KV) is either one that gates a request, kept as it is now, or the
        // library's, which comes back from the backup: a new one fails here until it is put in one or the other.
        val library = setOf(
            "render:", "render:files:", "render:export:", "render:progressions:",  // the pages written
            "lyrics:failed:",  // the song's lyrics' state (pending, never missing), which its lyrics files go with
            "autochords:failed:", "transcript:", "transcribe:none:", "transcribe:unreadable:", "transcribe:failed:",
            "ug:blocked:",  // what the fetch left out for overrides' [block]
            "youtube:",  // the video picked or pasted and its audio, beside its search's misses: one record
            "youtube-wanted:",  // a lookup's note that queues the song for the automatic pass
            "sheet_versions:same:", "sheet_versions:yours:", "sheet_versions:unkeepable:",  // a sync carries them
            "lyrics-search:",  // a search's rows, to pick from
            "audio:name:",
        )
        for (prefix in SongKv.PER_SONG) {
            assertTrue((prefix in OwnRecords.SONGS) != (prefix in library), "no decision, or two, for $prefix")
        }
        for (prefix in OwnRecords.SONGS) assertTrue(prefix in SongKv.PER_SONG, "$prefix is no per-song record")
    }

    // --- what runs beside a backup or a restore ---------------------------------------------------------------------

    /** Creep's sheet on [phone] made [text], kept as a new file of its version. */
    private fun sheetMade(phone: Phone, text: String) {
        val creep = phone.read { db -> Songs.byKey(db, "radiohead/creep")!! }
        val sheet = phone.read { db -> Kept.keptFiles(db, creep.id).first { it.name == "sheet.txt" } }
        phone.write { db -> Kept.keepFile(db, phone.store, creep, sheet.versionId, "sheet.txt", text.toByteArray(), 0, "2026-11-05T08:00:00Z") }
    }

    private fun sheetSha(phone: Phone): String = phone.read { db ->
        val creep = Songs.byKey(db, "radiohead/creep")!!
        Kept.keptFiles(db, creep.id).first { it.name == "sheet.txt" }.sha256
    }

    /** Three saved copies of another phone whose sheet is none of [phone]'s: taken in, they rotate out the oldest
     * copy taken in before them, and name none of its sheet's bytes. */
    private fun othersCopies(): List<ByteArray> {
        val other = phone()
        sheetMade(other, "[G]another phone's")
        return (2..4).map { saved(make(other, at(it))) }
    }

    /** [phone] whose backups are one saved copy of its library taken in, the one backup that holds its sheet's bytes:
     * that copy. */
    private fun withOneCopyTakenIn(phone: Phone): File {
        val bytes = saved(make(phone, at(1)))
        backups(phone).deleteRecursively()
        return Backups.takeIn(bytes.inputStream(), phone.state, null)
    }

    @Test fun aBackupBeingRestoredIsNeverRotatedOutByATakeInThatEndsMeanwhile() {
        val phone = phone()
        val restored = withOneCopyTakenIn(phone)
        val library = phone.read { db -> library(db) }
        sheetMade(phone, "[G]since")
        val copies = othersCopies()
        var taken = false
        Backups.restore(phone.database, phone.store, restored, putBack = { db, own ->
            OwnRecords.putBack(db, own)
            if (!taken) {
                taken = true
                for (bytes in copies) Backups.takeIn(bytes.inputStream(), phone.state, null)
            }
        })
        assertTrue(taken)
        assertEquals(library, phone.read { db -> library(db) })
        assertEquals(emptyList(), filesNotHoldingTheirRows(phone))
        // Once the restore is over, the next take-in rotates it out.
        Backups.takeIn(copies.first().inputStream(), phone.state, null)
        assertFalse(restored.exists())
    }

    @Test fun aTakeInThatEndsWhileABackupIsMadeSweepsNoneOfItsFiles() {
        val phone = phone()
        withOneCopyTakenIn(phone)
        val sha = sheetSha(phone)
        val copies = othersCopies()
        val check = Backups.check
        var taken = false
        Backups.check = { copy ->
            if (!taken) {
                taken = true
                for (bytes in copies) Backups.takeIn(bytes.inputStream(), phone.state, null)
            }
            check(copy)
        }
        val made = try {
            make(phone, at(5))
        } finally {
            Backups.check = check
        }
        assertTrue(taken)
        assertEquals(0, Backups.of(made)!!.missing)
        assertTrue(sha in blobs(phone))
    }

    @Test fun aRestoreRefusedOrFailedLeavesTheEarlierWayBackInPlace() {
        val phone = phone()
        val made = make(phone, at(1))
        Backups.restore(phone.database, phone.store, made, backupFirst = at(2))
        val wayBack = Backups.list(phone.state).single { it.label == Backups.BEFORE_RESTORE }.file
        // A backup whose sheet no file or blob holds any more: refused whole.
        sheetMade(phone, "[G]lost")
        val lost = make(phone, at(3), Backups.DAILY)
        val lostSha = sheetSha(phone)
        sheetMade(phone, "[G]now")
        File(File(backups(phone), Backups.BLOBS), lostSha).delete()
        // A newer caracole's, refused; an older one's whose migration fails.
        val newer = made.copyTo(File(backups(phone), "daily-2026-11-04T080000Z.sqlite")).also {
            BundledSQLiteDriver().open(it.path).use { c -> c.execSQL("PRAGMA user_version = ${Database.SCHEMA_VERSION + 1}") }
        }
        val older = olderBackup(phone, made, 13, day = 1, rows = false) { it.execSQL("DROP TRIGGER ug_keys_words") }
        val now = phone.read { db -> library(db) }
        for ((i, refused) in listOf(lost, newer, older, lost, newer, older).withIndex()) {
            assertFailsWith<Exception>(refused.name) {
                Backups.restore(phone.database, phone.store, refused, backupFirst = at(10 + i))
            }
            assertEquals(now, phone.read { db -> library(db) }, refused.name)
        }
        assertEquals(listOf(wayBack), Backups.list(phone.state).filter { it.label == Backups.BEFORE_RESTORE }.map { it.file })
    }

    @Test fun aRestoreRunAgainAfterItsFilesFailedMakesNoSecondBackupFirst() {
        val phone = phone()
        val made = make(phone, at(1))
        val creep = phone.read { db -> Songs.byKey(db, "radiohead/creep")!! }
        val sheet = phone.read { db -> Kept.keptFiles(db, creep.id).first { it.name == "sheet.txt" } }
        sheetMade(phone, "[G]since")
        val folder = File(phone.library, sheet.path).parentFile
        assumeTrue("a folder this process can't write to (not root)", folder.setWritable(false) && !folder.canWrite())
        try {
            assertFailsWith<PartlyRestored> { Backups.restore(phone.database, phone.store, made, backupFirst = at(2)) }
        } finally {
            folder.setWritable(true)
        }
        val wayBack = Backups.list(phone.state).filter { it.label == Backups.BEFORE_RESTORE }.map { it.file }
        assertEquals(1, wayBack.size, "the library before the restore, its way back")
        val again = Backups.restore(phone.database, phone.store, made, backupFirst = at(3))
        assertTrue(again.undoable, "the first one's backup undoes it")
        assertEquals(wayBack, Backups.list(phone.state).filter { it.label == Backups.BEFORE_RESTORE }.map { it.file })
        assertEquals(emptyList(), filesNotHoldingTheirRows(phone))
    }

    @Test fun aFileTakenInStopsBeforeItLeavesThePhoneTooLittleRoomOrHoldsTooManyFiles() {
        val old = phone()
        val bytes = saved(make(old, at(1)))
        val fresh = newPhone()
        // Its size unknown (a provider that says none): the room left is checked as it is read.
        Backups.freeSpace = { Backups.TAKE_IN_ROOM - 1 }
        try {
            val refused = assertFailsWith<NotABackupFile> { Backups.takeIn(bytes.inputStream(), fresh.state, null) }
            assertTrue(refused.message!!.isNotBlank())
        } finally {
            Backups.freeSpace = { it.usableSpace }
        }
        assertEquals(emptyList(), Backups.list(fresh.state))
        val members = Backups.takeInMembers
        Backups.takeInMembers = 2
        try {
            val refused = assertFailsWith<NotABackupFile> { Backups.takeIn(bytes.inputStream(), fresh.state, null) }
            assertTrue(refused.message!!.isNotBlank())
        } finally {
            Backups.takeInMembers = members
        }
        assertEquals(emptyList(), Backups.list(fresh.state))
        assertEquals(emptyList(), backups(fresh).list()?.filter { it != Backups.BLOBS } ?: emptyList<String>())
        Backups.takeIn(bytes.inputStream(), fresh.state, null)
        assertEquals(1, Backups.list(fresh.state).size)
    }

    private companion object {
        /** The library's tables (Take's backup's). */
        val TABLES = listOf("songs", "versions", "files", "removed", "kv", "phone_overrides", "phone_songbooks")
    }
}
