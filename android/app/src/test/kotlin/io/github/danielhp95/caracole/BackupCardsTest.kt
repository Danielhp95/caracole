package io.github.danielhp95.caracole

import io.github.danielhp95.caracole.core.backup.Backup
import io.github.danielhp95.caracole.core.backup.Backups
import io.github.danielhp95.caracole.core.db.Database
import org.junit.Test
import java.io.File
import java.time.Instant
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/** Backups in a card for each kind: By hand, Daily, Before a sync, and one more for a backup of another label. */
class BackupCardsTest {
    private fun backup(label: String?, at: String, missing: Int = 0, schema: Int? = Database.SCHEMA_VERSION) =
        Backup(File("$label-$at.sqlite"), Instant.parse(at), label, 1_000, missing, schema)

    @Test
    fun `a copy is saved only of a backup with every file`() {
        assertTrue(BackupCards.canSaveCopy(backup(Backups.DAILY, "2026-12-02T03:00:00Z")))
        assertFalse(BackupCards.canSaveCopy(backup(Backups.DAILY, "2026-12-02T03:00:00Z", missing = 2)))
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
}
