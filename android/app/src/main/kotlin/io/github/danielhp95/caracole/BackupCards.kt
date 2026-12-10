package io.github.danielhp95.caracole

import io.github.danielhp95.caracole.core.backup.Backup
import io.github.danielhp95.caracole.core.backup.Backups
import io.github.danielhp95.caracole.core.db.Database

/**
 * The Backups screen's cards (the clean design's 5.3): one for each kind, By hand, Daily and Before a sync, always and
 * in that order, each newest first; a fourth, "Backup", only for backups of another label (or none).
 */
object BackupCards {
    /** A card: its kind's label ([Backups.BY_HAND], ...; null for the others) and its backups, newest first. */
    data class Card(val label: String?, val backups: List<Backup>)

    private val KINDS = listOf(Backups.BY_HAND, Backups.DAILY, Backups.BEFORE_SYNC)

    fun of(backups: List<Backup>): List<Card> {
        val newest = backups.sortedByDescending { it.at }
        val kinds = KINDS.map { kind -> Card(kind, newest.filter { it.label == kind }) }
        val others = newest.filter { it.label !in KINDS }
        return if (others.isEmpty()) kinds else kinds + Card(null, others)
    }

    /** A backup's schema where it is not the phone's: [newer] a later caracole's, which can't be restored here; else
     * an older one's, brought through the migrations as it is restored. */
    data class Schema(val version: Int, val newer: Boolean)

    /** The schema a backup's line names: its own where it differs from this caracole's; null where it is the same or
     * can't be read. */
    fun schemaSaid(backup: Backup): Schema? =
        backup.schema?.takeIf { it != Database.SCHEMA_VERSION }?.let { Schema(it, newer = it > Database.SCHEMA_VERSION) }

    /** Save a copy needs every file the backup keeps (Backups.exportTo refuses one that lacks any). */
    fun canSaveCopy(backup: Backup): Boolean = backup.missing == 0
}
