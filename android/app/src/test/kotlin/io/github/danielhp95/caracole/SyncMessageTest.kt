package io.github.danielhp95.caracole

import org.junit.Test
import kotlin.test.assertEquals

/** An unattended sync's outcome, said at the foot of the library page with the one action it calls for. */
class SyncMessageTest {
    @Test
    fun `conflicts left are chosen in the sheet`() {
        assertEquals(PageMessage("2 changed on both sides", "Choose", "#sheet=sync", done = "computer"),
                     SyncMessage.of(Outcome(1L, true, "2 changed on both sides", next = "choose")))
    }

    @Test
    fun `a unit not synced, or a failure, is seen in the Journal`() {
        assertEquals(PageMessage("1 taken · 1 not synced", "Journal", "#tab=requests", done = "computer"),
                     SyncMessage.of(Outcome(1L, true, "1 taken · 1 not synced", next = "journal")))
        assertEquals(PageMessage("Copying failed", "Journal", "#tab=requests"),
                     SyncMessage.of(Outcome(1L, false, "Copying failed", next = "journal")))
    }

    @Test
    fun `up to date is said alone, and marks the computer's step done`() {
        assertEquals(PageMessage("Up to date", done = "computer"), SyncMessage.of(Outcome(1L, true, "Up to date")))
    }

    @Test
    fun `a sync that found one side behind opens Settings at the computer's card with Details`() {
        val text = "Up to date. Desk's caracole is older (0.9.0). Update it."
        assertEquals(PageMessage(text, "Details", "/app/settings?card=computer", done = "computer"),
                     SyncMessage.of(Outcome(1L, true, text, next = "details")))
    }

    @Test
    fun `no address is typed in Settings' computer card`() {
        val text = "No computer's address yet. Type it in Settings."
        assertEquals(PageMessage(text, "Settings", "/app/settings?card=computer"),
                     SyncMessage.of(Outcome(1L, false, text, next = "settings")))
    }
}
