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

/** Backups in a card for each kind: By hand, Daily, Before a sync, and one more for a backup of another label. */
class BackupCardsTest {
    private fun backup(label: String?, at: String, missing: Int = 0, schema: Int? = Database.SCHEMA_VERSION) =
        Backup(File("$label-$at.sqlite"), Instant.parse(at), label, 1_000, missing, schema)

    @Test
    fun `Delete all deletes every backup but those a restore made first, the way back`() {
        val kept = backup(Backups.BEFORE_RESTORE, "2026-12-03T10:00:00Z")
        val others = listOf(backup(Backups.BY_HAND, "2026-12-02T09:00:00Z"), backup(Backups.DAILY, "2026-12-02T03:00:00Z"),
                            backup(Backups.BEFORE_SYNC, "2026-12-01T21:00:00Z"), backup(Backups.FROM_FILE, "2026-11-30T08:00:00Z"),
                            backup(null, "2026-11-29T08:00:00Z"))
        assertEquals(others, BackupCards.deleteAll(listOf(kept) + others))
        assertEquals(emptyList<Backup>(), BackupCards.deleteAll(listOf(kept)))
    }

    @Test
    fun `a copy is saved only of a backup with every file`() {
        assertTrue(BackupCards.canSaveCopy(backup(Backups.DAILY, "2026-12-02T03:00:00Z")))
        assertFalse(BackupCards.canSaveCopy(backup(Backups.DAILY, "2026-12-02T03:00:00Z", missing = 2)))
    }

    @Test
    fun `a backup of today or yesterday is said so, by the phone's own days`() {
        val madrid = ZoneId.of("Europe/Madrid")
        val now = Instant.parse("2026-12-19T22:30:00Z")  // 23:30 there
        fun made(at: String) = BackupCards.made(Instant.parse(at), now, madrid)
        assertEquals(BackupCards.Day.TODAY to "04:10", made("2026-12-19T03:10:00Z"))
        assertEquals(BackupCards.Day.TODAY to "00:05", made("2026-12-18T23:05:00Z"))
        assertEquals(BackupCards.Day.YESTERDAY to "23:55", made("2026-12-18T22:55:00Z"))
        assertEquals(BackupCards.Day.OTHER to "2 Dec, 19:05", made("2026-12-02T18:05:00Z"))
        assertEquals(BackupCards.Day.OTHER to "31 Dec 2025, 12:00", made("2025-12-31T11:00:00Z"))
    }

    @Test
    fun `Restore is offered only for a backup a restore would take`() {
        val at = "2026-12-02T03:00:00Z"
        assertTrue(BackupCards.canRestore(backup(Backups.DAILY, at)))
        assertTrue(BackupCards.canRestore(backup(Backups.DAILY, at, schema = Database.SCHEMA_VERSION - 1)))
        assertTrue(BackupCards.canRestore(backup(Backups.DAILY, at, schema = null)))  // its restore says why
        assertFalse(BackupCards.canRestore(backup(Backups.DAILY, at, schema = Database.SCHEMA_VERSION + 1)))
        assertFalse(BackupCards.canRestore(backup(Backups.DAILY, at, schema = 0)))
    }

    @Test
    fun `a saved copy taken in and a backup before a restore have a box of their own, only once there is one`() {
        val made = backup(Backups.BY_HAND, "2026-12-02T03:00:00Z")
        assertEquals(listOf(Backups.BY_HAND, Backups.DAILY, Backups.BEFORE_SYNC), BackupCards.of(listOf(made)).map { it.label })
        val taken = backup(Backups.FROM_FILE, "2026-11-01T08:00:00Z")
        val first = backup(Backups.BEFORE_RESTORE, "2026-11-03T08:00:00Z")
        val other = backup(null, "2026-11-02T08:00:00Z")
        val cards = BackupCards.of(listOf(made, taken, other, first))
        assertEquals(listOf(Backups.BY_HAND, Backups.DAILY, Backups.BEFORE_SYNC, Backups.BEFORE_RESTORE, Backups.FROM_FILE, null),
                     cards.map { it.label })
        assertEquals(listOf(first), cards.single { it.label == Backups.BEFORE_RESTORE }.backups)
        assertEquals(listOf(taken), cards.single { it.label == Backups.FROM_FILE }.backups)
        assertEquals(listOf(other), cards.last().backups)
    }
}
