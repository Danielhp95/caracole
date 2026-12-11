package io.github.danielhp95.caracole

import io.github.danielhp95.caracole.core.backup.Backup
import io.github.danielhp95.caracole.core.backup.Backups
import io.github.danielhp95.caracole.core.db.Database
import org.junit.Test
import java.io.File
import java.time.Instant
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** Backups in a card for each kind: By hand, Daily, Before a sync, and one more for a backup of another label. */
class BackupCardsTest {
    private fun backup(label: String?, at: String, missing: Int = 0, schema: Int? = Database.SCHEMA_VERSION) =
        Backup(File("$label-$at.sqlite"), Instant.parse(at), label, 1_000, missing, schema)

    @Test
    fun `three cards in their order, each newest first, whatever the list's order`() {
        val older = backup(Backups.BY_HAND, "2026-12-01T10:00:00Z")
        val newer = backup(Backups.BY_HAND, "2026-12-03T10:00:00Z")
        val daily = backup(Backups.DAILY, "2026-12-02T03:00:00Z")
        val cards = BackupCards.of(listOf(older, daily, newer))
        assertEquals(listOf(Backups.BY_HAND, Backups.DAILY, Backups.BEFORE_SYNC), cards.map { it.label })
        assertEquals(listOf(newer, older), cards[0].backups)
        assertEquals(listOf(daily), cards[1].backups)
        assertEquals(emptyList(), cards[2].backups)
    }

    @Test
    fun `a backup of another label gets a fourth card`() {
        val odd = backup("imported", "2026-12-01T10:00:00Z")
        val none = backup(null, "2026-12-02T10:00:00Z")
        val sync = backup(Backups.BEFORE_SYNC, "2026-12-03T10:00:00Z")
        val cards = BackupCards.of(listOf(odd, sync, none))
        assertEquals(listOf(Backups.BY_HAND, Backups.DAILY, Backups.BEFORE_SYNC, null), cards.map { it.label })
        assertEquals(listOf(sync), cards[2].backups)
        assertEquals(listOf(none, odd), cards[3].backups)
        assertEquals(3, BackupCards.of(emptyList()).size)
    }

    @Test
    fun `a copy is saved only of a backup with every file`() {
        assertTrue(BackupCards.canSaveCopy(backup(Backups.DAILY, "2026-12-02T03:00:00Z")))
        assertFalse(BackupCards.canSaveCopy(backup(Backups.DAILY, "2026-12-02T03:00:00Z", missing = 2)))
    }

    @Test
    fun `a backup's line names its schema only where it differs from the phone's`() {
        val at = "2026-12-02T03:00:00Z"
        assertNull(BackupCards.schemaSaid(backup(Backups.DAILY, at)))
        assertNull(BackupCards.schemaSaid(backup(Backups.DAILY, at, schema = null)))
        assertEquals(BackupCards.Schema(Database.SCHEMA_VERSION - 1, BackupCards.Schema.Kind.OLDER),
                     BackupCards.schemaSaid(backup(Backups.DAILY, at, schema = Database.SCHEMA_VERSION - 1)))
        assertEquals(BackupCards.Schema(Database.SCHEMA_VERSION + 1, BackupCards.Schema.Kind.NEWER),
                     BackupCards.schemaSaid(backup(Backups.DAILY, at, schema = Database.SCHEMA_VERSION + 1)))
        // A database of no schema is no backup of caracole's, never "an older caracole's".
        assertEquals(BackupCards.Schema(0, BackupCards.Schema.Kind.NONE),
                     BackupCards.schemaSaid(backup(Backups.DAILY, at, schema = 0)))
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
