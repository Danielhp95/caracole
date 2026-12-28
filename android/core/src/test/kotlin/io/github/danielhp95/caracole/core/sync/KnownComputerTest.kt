package io.github.danielhp95.caracole.core.sync

import io.github.danielhp95.caracole.core.backup.OwnRecords
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.testing.TestDb
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import kotlin.test.assertEquals
import kotlin.test.assertNull
import kotlin.test.assertTrue

/**
 * What the phone keeps of the computer it syncs with beside its settings (docs/superpowers/specs/2026-12-04-one-version-
 * shown.md): its name and its caracole's version as a sync's agree stage read them, with the address read at, which
 * Settings says in the computer's card for that address alone.
 */
class KnownComputerTest {
    @get:Rule val tmp = TemporaryFolder()

    private fun <T> db(block: (Db) -> T): T = TestDb.fresh(tmp.newFolder()).use { it.writeBlocking(block) }

    /** A state document as GET /api/peer/state answers it, with [members] laid over it. */
    private fun state(vararg members: Pair<String, JsonElement>): PeerState = PeerState.read(JsonObject(linkedMapOf(
        "format" to JsonPrimitive(Units.FORMAT), "server" to JsonPrimitive("0123456789abcdef"),
        "caracole" to JsonPrimitive("0.9.9"), "name" to JsonPrimitive("Desk"),
        "now" to JsonPrimitive("2026-12-04T10:43:00Z"), "indexes" to JsonObject(emptyMap()),
        "units" to JsonObject(emptyMap()), "base" to JsonNull,
    ) + members + ("token" to JsonPrimitive("computer-token-1"))))

    @Test fun `a sync's take keeps the computer's name and version for the address it was read at`() = db { db ->
        assertNull(KnownComputer.at(db, "http://192.168.1.20:8737"), "nothing before a sync")
        KnownComputer.take(db, "http://192.168.1.20:8737", state())
        val known = KnownComputer.Known("Desk", "0.9.9")
        assertEquals(known, KnownComputer.at(db, "http://192.168.1.20:8737"))
        // The address as typed in Settings reads as peer_address reads it.
        assertEquals(known, KnownComputer.at(db, "192.168.1.20:8737"))
        assertEquals(known, KnownComputer.at(db, " http://192.168.1.20:8737/ "))
        assertEquals("Desk · caracole 0.9.9", known.line())
    }

    @Test fun `another address forgets it, and a blank or unreadable one knows none`() = db { db ->
        KnownComputer.take(db, "http://192.168.1.20:8737", state())
        for (typed in listOf("192.168.1.21:8737", "http://desk.lan:8737", "", "   ", "ftp://x y")) {
            assertNull(KnownComputer.at(db, typed), typed)
        }
        assertEquals(KnownComputer.Known("Desk", "0.9.9"), KnownComputer.last(db), "it is still the one last synced with")
        // The next sync, at another address, replaces it.
        KnownComputer.take(db, "http://desk.lan:8737", state("name" to JsonPrimitive("Studio"),
                                                              "caracole" to JsonPrimitive("1.0.0")))
        assertNull(KnownComputer.at(db, "192.168.1.20:8737"))
        assertEquals(KnownComputer.Known("Studio", "1.0.0"), KnownComputer.at(db, "desk.lan:8737"))
    }

    @Test fun `a computer whose state names no version is an older caracole`() = db { db ->
        KnownComputer.take(db, "http://192.168.1.20:8737", state("caracole" to JsonPrimitive("")))
        val known = KnownComputer.at(db, "192.168.1.20:8737")
        assertEquals(KnownComputer.Known("Desk", null), known)
        assertEquals("Desk · an older caracole", known!!.line())
        // A record that isn't one (written by hand, an older app's) is none.
        db.kvSet(KnownComputer.KV, "[1, 2]")
        assertNull(KnownComputer.at(db, "192.168.1.20:8737"))
        assertNull(KnownComputer.last(db))
    }

    @Test fun `a restore keeps it as it keeps the computer's settings`() {
        assertTrue(OwnRecords.isOwn(KnownComputer.KV))
        assertTrue(OwnRecords.isOwn("phone:settings"))
    }
}
