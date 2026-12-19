package io.github.danielhp95.caracole

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** When a sound taken out of a video is called cut short, and the times its samples are written at: what Android's
 * extractor says of a file, given here (PhoneSoundsTest reads real ones, on a device). */
class PhoneSoundsTimesTest {
    private fun s(seconds: Double) = (seconds * 1e6).toLong()

    private fun short(first: Double, last: Double, stated: Double?, ends: Boolean) =
        PhoneSounds.cutShort(s(first), s(last), stated?.let(::s), ends)

    @Test fun anMp4StatesItsTracksOwnLengthWhereverItStarts() {
        assertFalse(short(0.0, 9.98, 10.0, ends = false))
        assertFalse(short(5.0, 9.98, 10.0, ends = false))
        assertTrue(short(0.0, 5.0, 10.0, ends = false))
    }

    @Test fun matroskaStatesWhenItEnds() {
        assertFalse("a sound that starts late", short(5.0, 9.98, 15.0, ends = true))
        assertFalse("a clock that starts late", short(1000.0, 9.98, 1010.0, ends = true))
        assertTrue("and cut", short(1000.0, 5.0, 1010.0, ends = true))
        assertTrue(short(5.0, 5.0, 15.0, ends = true))
        assertFalse("a length of its own, its clock late", short(1000.0, 9.98, 10.0, ends = true))
    }

    @Test fun aLengthNotStatedIsNoDamage() = assertFalse(short(0.0, 5.0, null, ends = true))

    @Test fun samplesAreTimedFromTheFirstThoughItsOwnTimeIsBelowZero() {
        val times = PhoneSounds.Times()
        assertEquals(listOf(0L, 20_000L, 40_000L, 40_000L, 80_000L),
                     listOf(-7_000L, 13_000L, 33_000L, 30_000L, 73_000L).map(times::at))
        assertEquals(-7_000L, times.first)
        assertEquals(80_000L, times.last)
    }
}
