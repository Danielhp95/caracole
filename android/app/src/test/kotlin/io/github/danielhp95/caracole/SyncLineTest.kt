package io.github.danielhp95.caracole

import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

/** The library screen's line under its bar, for a sync (the owner's ask of 2026-12-01: no "Syncing with the
 * computer" while it runs, too much text on the screen; only what it came to, for a few seconds). */
class SyncLineTest {
    @Test
    fun `nothing is said while a sync runs or none does`() {
        assertNull(SyncLine.text(SyncState.Idle, now = 0))
        assertNull(SyncLine.text(SyncState.Running(null), now = 0))
        assertNull(SyncLine.text(SyncState.Running("Updating the site catalogues · 120 of 274 MB"), now = 0))
    }

    @Test
    fun `what it came to is said for a few seconds`() {
        val ended = SyncState.Ended(Outcome(1_000, true, "Up to date: 1 taken"))
        assertEquals("Up to date: 1 taken", SyncLine.text(ended, now = 1_000 + SyncLine.SHOW_ENDED_MS - 1))
        assertNull(SyncLine.text(ended, now = 1_000 + SyncLine.SHOW_ENDED_MS + 1))
    }
}
