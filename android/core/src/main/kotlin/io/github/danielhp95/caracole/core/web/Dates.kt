package io.github.danielhp95.caracole.core.web

import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId

/**
 * A time as a person reads it, the pages' one form (stamps.said, stamps.said_day; library_assets/rows.js
 * caracoleSaid): "3 Dec, 14:05" in the phone's own zone, "3 Dec 2025, 14:05" when its year isn't [now]'s there, and a
 * day alone "3 Dec". The months are its own table, never a formatter's or a locale's names. Held to Python's by
 * vectors/web/dates.jsonl (DatesTest).
 */
object Dates {
    val MONTHS = listOf("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

    /** stamps.said: the day, then ", HH:MM", in [zone]. */
    fun said(at: Instant, now: Instant, zone: ZoneId = ZoneId.systemDefault()): String {
        val local = at.atZone(zone)
        return "${day(local.toLocalDate(), now, zone)}, ${two(local.hour)}:${two(local.minute)}"
    }

    /** stamps.said_soon: a time near now (a cooldown's end, the end of an hour's wait), [said] with its own year for
     * now's, so with none: "4 Dec, 13:00", and no clock needed. */
    fun saidSoon(at: Instant, zone: ZoneId = ZoneId.systemDefault()): String = said(at, at, zone)

    /** stamps.said_day of a time: its day in [zone]. */
    fun day(at: Instant, now: Instant, zone: ZoneId = ZoneId.systemDefault()): String =
        day(at.atZone(zone).toLocalDate(), now, zone)

    /** stamps.said_day of a date: the day as it is, its year when it isn't [now]'s in [zone]. */
    fun day(at: LocalDate, now: Instant, zone: ZoneId = ZoneId.systemDefault()): String {
        val year = if (at.year == now.atZone(zone).year) "" else " ${at.year}"
        return "${at.dayOfMonth} ${MONTHS[at.monthValue - 1]}$year"
    }

    private fun two(n: Int): String = n.toString().padStart(2, '0')
}
