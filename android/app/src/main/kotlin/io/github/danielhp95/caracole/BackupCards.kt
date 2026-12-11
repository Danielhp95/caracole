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

    /** A backup's schema where it is not the phone's: an [Kind.OLDER] caracole's, brought through the migrations as
     * it is restored; a [Kind.NEWER] one's, or [Kind.NONE] (no backup of caracole's: schema 0), which can't be. */
    data class Schema(val version: Int, val kind: Kind) {
        enum class Kind { OLDER, NEWER, NONE }
    }

    /** The schema a backup's line names: its own where it differs from this caracole's; null where it is the same or
     * can't be read. */
    fun schemaSaid(backup: Backup): Schema? {
        val version = backup.schema?.takeIf { it != Database.SCHEMA_VERSION } ?: return null
        val kind = when {
            version > Database.SCHEMA_VERSION -> Schema.Kind.NEWER
            Backups.restorable(version.toLong()) -> Schema.Kind.OLDER
            else -> Schema.Kind.NONE
        }
        return Schema(version, kind)
    }

    /** Restore is offered unless a restore would refuse the backup by its schema (Backups.restorable); one whose schema
     * can't be read is offered, and its restore says why. */
    fun canRestore(backup: Backup): Boolean = backup.schema?.let { Backups.restorable(it.toLong()) } ?: true

    /** Save a copy needs every file the backup keeps (Backups.exportTo refuses one that lacks any). */
    fun canSaveCopy(backup: Backup): Boolean = backup.missing == 0
}
