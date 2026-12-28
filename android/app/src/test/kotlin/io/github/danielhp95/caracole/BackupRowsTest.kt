package io.github.danielhp95.caracole

import io.github.danielhp95.caracole.core.backup.Backup
import io.github.danielhp95.caracole.core.backup.Backups
import io.github.danielhp95.caracole.core.db.Database
import org.junit.Test
import java.io.File
import java.time.Instant
import java.time.ZoneId
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/** What the Backups screen says of each backup, and what each may be done to. */
class BackupRowsTest {
    private fun backup(label: String?, at: String, missing: Int = 0, schema: Int? = Database.SCHEMA_VERSION) =
        Backup(File("$label-$at.sqlite"), Instant.parse(at), label, 1_000, missing, schema)

    @Test
    fun `Delete all deletes every backup but those a restore made first, the way back`() {
        val kept = backup(Backups.BEFORE_RESTORE, "2026-12-03T10:00:00Z")
        val others = listOf(backup(Backups.BY_HAND, "2026-12-02T09:00:00Z"), backup(Backups.DAILY, "2026-12-02T03:00:00Z"),
                            backup(Backups.BEFORE_SYNC, "2026-12-01T21:00:00Z"), backup(Backups.FROM_FILE, "2026-11-30T08:00:00Z"),
                            backup(null, "2026-11-29T08:00:00Z"))
        assertEquals(others, BackupRows.deleteAll(listOf(kept) + others))
        assertEquals(emptyList<Backup>(), BackupRows.deleteAll(listOf(kept)))
    }

    @Test
    fun `the last backup is one the phone made, never a saved copy read in`() {
        val copy = backup(Backups.FROM_FILE, "2026-12-03T10:00:00Z")  // another phone's, made this morning
        val own = backup(Backups.DAILY, "2026-11-20T03:00:00Z")
        assertEquals(own, BackupRows.lastMade(listOf(copy, own)))
        assertEquals(null, BackupRows.lastMade(listOf(copy)))
    }

    @Test
    fun `a copy is saved only of a backup with every file`() {
        assertTrue(BackupRows.canSaveCopy(backup(Backups.DAILY, "2026-12-02T03:00:00Z")))
        assertFalse(BackupRows.canSaveCopy(backup(Backups.DAILY, "2026-12-02T03:00:00Z", missing = 2)))
    }

    @Test
    fun `a backup of today or yesterday is said so, by the phone's own days`() {
        val madrid = ZoneId.of("Europe/Madrid")
        val now = Instant.parse("2026-12-19T22:30:00Z")  // 23:30 there
        fun made(at: String) = BackupRows.made(Instant.parse(at), now, madrid)
        assertEquals(BackupRows.Day.TODAY to "04:10", made("2026-12-19T03:10:00Z"))
        assertEquals(BackupRows.Day.TODAY to "00:05", made("2026-12-18T23:05:00Z"))
        assertEquals(BackupRows.Day.YESTERDAY to "23:55", made("2026-12-18T22:55:00Z"))
        assertEquals(BackupRows.Day.OTHER to "2 Dec, 19:05", made("2026-12-02T18:05:00Z"))
        assertEquals(BackupRows.Day.OTHER to "31 Dec 2025, 12:00", made("2025-12-31T11:00:00Z"))
    }

    @Test
    fun `Restore is offered only for a backup a restore would take`() {
        val at = "2026-12-02T03:00:00Z"
        assertTrue(BackupRows.canRestore(backup(Backups.DAILY, at)))
        assertTrue(BackupRows.canRestore(backup(Backups.DAILY, at, schema = Database.SCHEMA_VERSION - 1)))
        assertTrue(BackupRows.canRestore(backup(Backups.DAILY, at, schema = null)))  // its restore says why
        assertFalse(BackupRows.canRestore(backup(Backups.DAILY, at, schema = Database.SCHEMA_VERSION + 1)))
        assertFalse(BackupRows.canRestore(backup(Backups.DAILY, at, schema = 0)))
    }
}
