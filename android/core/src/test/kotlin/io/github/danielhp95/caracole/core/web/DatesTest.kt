package io.github.danielhp95.caracole.core.web

import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Misses
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Test
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import kotlin.test.assertEquals

/** How the phone says a time is how stamps.py says it: vectors/web/dates.jsonl, in each record's zone. */
class DatesTest {
    @Test fun everyRecordIsAnsweredAsStampsSaysIt() {
        val misses = Misses("web/dates.jsonl")
        for (r in Corpus.records("web/dates.jsonl")) {
            val zone = ZoneId.of(r.extra.getValue("tz").jsonPrimitive.content)
            val text = r.args[0].jsonPrimitive.contentOrNull
            val now = Instant.parse(r.args[1].jsonPrimitive.content)
            misses.expect(r) {
                when {
                    text == null -> ""
                    r.fn == "caracole.stamps.said" -> Dates.said(Instant.parse(text), now, zone)
                    text.length == 10 -> Dates.day(LocalDate.parse(text), now, zone)
                    else -> Dates.day(Instant.parse(text), now, zone)
                }
            }
        }
        misses.assertNone()
    }

    @Test fun aDayIsSaidWithItsYearOnlyWhenItIsNotThisOnes() {
        val madrid = ZoneId.of("Europe/Madrid")
        val now = Instant.parse("2026-12-10T00:00:00Z")
        assertEquals("3 Dec, 14:05", Dates.said(Instant.parse("2026-12-03T13:05:00Z"), now, madrid))
        assertEquals("3 Dec 2025, 14:05", Dates.said(Instant.parse("2025-12-03T13:05:00Z"), now, madrid))
        assertEquals("16 Oct 2025", Dates.day(LocalDate.of(2025, 10, 16), now, madrid))
    }
}
