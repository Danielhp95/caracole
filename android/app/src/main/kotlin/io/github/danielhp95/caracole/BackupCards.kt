package io.github.danielhp95.caracole

import io.github.danielhp95.caracole.core.backup.Backup
import io.github.danielhp95.caracole.core.backup.Backups
import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.web.Dates
import java.time.Instant
import java.time.ZoneId
import java.time.temporal.ChronoUnit

/**
 * The Backups screen's boxes: one for each kind, By hand, Daily and Before a sync, always and
 * in that order, each newest first; then Before a restore (the backup each restore makes first,
 * [Backups.BEFORE_RESTORE]) and From a file (saved copies taken in, [Backups.FROM_FILE]), each only once there is one, and
 * "Backup", only for backups of another label (or none).
 */
object BackupCards {
    /** A card: its kind's label ([Backups.BY_HAND], ...; null for the others) and its backups, newest first. */
    data class Card(val label: String?, val backups: List<Backup>)

    private val KINDS = listOf(Backups.BY_HAND, Backups.DAILY, Backups.BEFORE_SYNC)

    /** The kinds whose box is shown only once there is a backup of theirs: Before a restore, From a file. */
    private val SOMETIMES = listOf(Backups.BEFORE_RESTORE, Backups.FROM_FILE)

    fun of(backups: List<Backup>): List<Card> {
        val newest = backups.sortedByDescending { it.at }
        val kinds = KINDS.map { kind -> Card(kind, newest.filter { it.label == kind }) }
        val shown = newest.groupBy { it.label }
        val others = newest.filter { it.label !in KINDS && it.label !in SOMETIMES }
        return kinds + SOMETIMES.mapNotNull { kind -> shown[kind]?.let { Card(kind, it) } } +
            listOfNotNull(Card(null, others).takeIf { others.isNotEmpty() })
    }

    /** When a backup was made: [TODAY] or [YESTERDAY] with its time ("04:10"), else its day and time ("18 Dec, 21:40"). */
    enum class Day { TODAY, YESTERDAY, OTHER }

    /** [at] as a row says it, its words of [Day]'s string (or whole, for [Day.OTHER]). */
    fun made(at: Instant, now: Instant = Instant.now(), zone: ZoneId = ZoneId.systemDefault()): Pair<Day, String> {
        val said = Dates.said(at, now, zone)
        val ago = ChronoUnit.DAYS.between(at.atZone(zone).toLocalDate(), now.atZone(zone).toLocalDate())
        return when (ago) {
            0L -> Day.TODAY to said.substringAfterLast(", ")
            1L -> Day.YESTERDAY to said.substringAfterLast(", ")
            else -> Day.OTHER to said
        }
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

    /** What Delete all backups deletes: every backup but those a restore made first ([Backups.BEFORE_RESTORE]), the
     * way back from a restore, kept (the owner's choice of 2026-12-22); a row's own Delete deletes one of those too. */
    fun deleteAll(backups: List<Backup>): List<Backup> = backups.filter { it.label != Backups.BEFORE_RESTORE }

    /** Save a copy needs every file the backup keeps (Backups.exportTo refuses one that lacks any). */
    fun canSaveCopy(backup: Backup): Boolean = backup.missing == 0
}
