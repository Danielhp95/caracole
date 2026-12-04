package io.github.danielhp95.caracole.core.sync

import io.github.danielhp95.caracole.core.backup.OwnRecords
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.testing.TestDb
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import kotlin.test.assertEquals
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** When one side is behind (docs/superpowers/specs/2026-12-04-behind-and-starting.md, part 1): the two versions
 * compared, the words of each place that says it, and the sentence said once for each pair of versions. */
class BehindTest {
    @get:Rule val tmp = TemporaryFolder()

    private fun <T> db(block: (Db) -> T): T = TestDb.fresh(tmp.newFolder()).use { it.writeBlocking(block) }

    private fun known(version: String?) = KnownComputer.Known("Desk", version)

    @Test fun `versions are read as their leading dotted numbers and compared number by number`() {
        assertEquals(listOf(0L, 9L, 9L), Behind.numbers("0.9.9"))
        assertEquals(listOf(0L, 9L, 9L), Behind.numbers("0.9.9-debug+abc1234"))
        assertEquals(listOf(1L, 0L), Behind.numbers("1.0rc1"))
        assertNull(Behind.numbers("?"))
        assertNull(Behind.numbers("v1.0"))
        assertNull(Behind.numbers(""))
        assertNull(Behind.of("0.9.9", known("0.9.9")), "equal: nothing")
        assertNull(Behind.of("0.9.9-debug+abc", known("0.9.9")), "a debug build's suffix left out")
        assertNull(Behind.of("1.0", known("1.0.0")), "a missing number is 0")
        assertNull(Behind.of("0.9.9", known("nonsense")), "unreadable: nothing")
        assertNull(Behind.of("debug", known("0.9.9")), "unreadable: nothing")
        assertNull(Behind.of("0.9.9", null), "never synced: nothing")
        assertEquals(Behind.Side.COMPUTER, Behind.of("1.0.0", known("0.9.10"))?.side)
        assertEquals(Behind.Side.PHONE, Behind.of("0.9.9", known("0.9.10"))?.side, "numbers, not text")
        assertEquals(Behind.Side.COMPUTER, Behind.of("0.9.9", known(null))?.side, "one that names none is older")
    }

    @Test fun `each place says it in its own short words`() {
        val computer = Behind.of("1.0.0-debug+abc", known("0.9.0"))!!
        assertEquals("Desk's caracole is older (0.9.0). Update it.", computer.said)
        assertEquals("Older than this phone's (1.0.0). Update it.", computer.line)
        assertEquals("The computer's caracole is older", computer.named)
        val phone = Behind.of("0.9.9", known("1.0.0"))!!
        assertEquals("This app is older than Desk's caracole (1.0.0). Update the app.", phone.said)
        assertEquals("Newer than this app (0.9.9). Update the app.", phone.line)
        assertEquals("This app is older than the computer's caracole", phone.named)
        assertEquals("Desk's caracole is older. Update it.", Behind.of("0.9.9", known(null))!!.said)
    }

    @Test fun `a sync says it once for each pair of versions`() = db { db ->
        val address = "http://192.168.1.20:8737"
        fun learned(version: String?) = db.kvSetJson(KnownComputer.KV, JsonObject(linkedMapOf(
            "address" to JsonPrimitive(address), "name" to JsonPrimitive("Desk"),
            "caracole" to (version?.let(::JsonPrimitive) ?: JsonNull))))
        assertNull(Behind.once(db, "1.0.0", address), "nothing learned yet")
        learned("0.9.0")
        assertEquals("Desk's caracole is older (0.9.0). Update it.", Behind.once(db, "1.0.0", address))
        assertNull(Behind.once(db, "1.0.0", address), "said once")
        assertNull(Behind.once(db, "1.0.0-debug+abc", address), "the same pair")
        learned("0.9.1")
        assertEquals("Desk's caracole is older (0.9.1). Update it.", Behind.once(db, "1.0.0", address), "a version changed")
        assertEquals("This app is older than Desk's caracole (0.9.1). Update the app.", Behind.once(db, "0.9.0", address))
        learned("0.9.0")
        assertNull(Behind.once(db, "0.9.0", address), "equal: nothing")
        assertNull(Behind.once(db, "1.0.0", "http://desk.lan:8737"), "another address knows none")
    }

    @Test fun `a restore keeps the pair said`() {
        assertTrue(OwnRecords.isOwn(Behind.SAID_KV))
    }
}
