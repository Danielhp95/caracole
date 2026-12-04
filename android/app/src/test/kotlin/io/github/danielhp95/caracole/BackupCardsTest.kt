package io.github.danielhp95.caracole

import io.github.danielhp95.caracole.core.backup.Backup
import io.github.danielhp95.caracole.core.backup.Backups
import org.junit.Test
import java.io.File
import java.time.Instant
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/** Backups in a card for each kind: By hand, Daily, Before a sync, and one more for a backup of another label. */
class BackupCardsTest {
    private fun backup(label: String?, at: String, missing: Int = 0) =
        Backup(File("$label-$at.sqlite"), Instant.parse(at), label, 1_000, missing)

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
}
