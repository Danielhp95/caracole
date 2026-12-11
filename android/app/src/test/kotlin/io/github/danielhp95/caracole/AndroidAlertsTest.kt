package io.github.danielhp95.caracole

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotEquals
import kotlin.test.assertTrue

/**
 * The failures' notification ids (AndroidAlerts.failedId, firstFailure): a process's first failure is seeded from the
 * clock, as Notifications' shares are, so that one posted by an earlier process and still unread isn't replaced by
 * the next process's first; and no failure's id is ever the yt-dlp alert's, which comes back never once replaced.
 */
class AndroidAlertsTest {
    @Test fun twoProcessesStartedApartGiveTheirFirstFailuresDifferentIds() {
        val first = AndroidAlerts.failedId(AndroidAlerts.firstFailure(1_765_000_000_000L))
        val later = AndroidAlerts.failedId(AndroidAlerts.firstFailure(1_765_000_000_000L + 3 * 60 * 60 * 1000L))
        assertNotEquals(first, later)
    }

    @Test fun noFailuresIdIsTheOutdatedAlerts() {
        val ids = (0 until 5000).map { AndroidAlerts.failedId(it) } +
            listOf(Int.MAX_VALUE, Int.MIN_VALUE, -1).map { AndroidAlerts.failedId(it) }
        assertTrue(ids.none { it == AndroidAlerts.OUTDATED_ID }, "${ids.filter { it == AndroidAlerts.OUTDATED_ID }}")
        assertTrue(ids.all { it in 2000 until AndroidAlerts.OUTDATED_ID }, "${ids.filter { it !in 2000 until 3000 }}")
        assertEquals(1000, ids.toSet().size, "a thousand failures each their own before the first comes back")
    }
}
