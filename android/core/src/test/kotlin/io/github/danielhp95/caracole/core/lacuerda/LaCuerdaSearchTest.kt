package io.github.danielhp95.caracole.core.lacuerda

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.index.Stamps
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.core.testing.replays.LaCuerdaReplay
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.time.Instant
import kotlin.test.assertEquals
import kotlin.test.assertNull

/** lacuerda_search.py's gate, the page it says a query wants, and its search against Python's answers (vectors/lookup/
 * lacuerda_gate.jsonl and lacuerda_search.jsonl), and the cases a corpus line can't hold. */
class LaCuerdaSearchTest {
    @get:Rule val folder = TemporaryFolder()

    private val now = Instant.parse("2026-11-03T12:00:00Z")

    @Test fun everyGateAnswersAsPythonDid() = Misses("lookup/lacuerda_gate.jsonl").also { LaCuerdaReplay.gate(it) }.assertNone()

    /** The one request, the answer stored with its kv in one savepoint, the cache's copy within 30 days, one that
     * won't parse asked once more, errors that record nothing; those that parse a page wait on html-tree. */
    @Test fun everySearchScenarioReplays() = Misses("lookup/lacuerda_search.jsonl").also { LaCuerdaReplay.search(it) }.assertNone()

    @Test fun aQuerysKeyIsItsWordsInAlphabeticalOrder() {
        assertEquals("corazon-tiza", LaCuerdaSearch.queryKey("Tiza, corazón de"))
        assertEquals("", LaCuerdaSearch.queryKey("sol y luz"))
    }

    @Test fun theGateSaysAutoThenAskedOnceASearchIsRecorded() {
        TestDb.fresh(folder.root).use { database ->
            database.writeBlocking { db ->
                val cfg = PhoneConfig.DEFAULTS
                fun gate(q: String, strong: Boolean = false, page: Boolean = false) =
                    LaCuerdaSearch.gate(cfg, db, q, strong, page, now)
                assertEquals("auto", gate("corazón de tiza")?.state)
                assertNull(gate("corazón de tiza", strong = true))
                val at = JsonObject(mapOf("at" to JsonPrimitive("2026-11-02T12:00:00Z")))
                db.kvSetJson(LaCuerdaSearch.KV_PREFIX + "corazon-tiza", at)
                assertEquals(LaCuerdaSearch.Gate("asked", "corazon-tiza", at), gate("tiza corazón"))
                // a page it wants read is asked for once, beside the search asked already
                assertEquals("auto", gate("tiza corazón", page = true)?.state)
                LaCuerdaSearch.recordPage(db, "corazon-tiza")
                assertEquals("asked", gate("tiza corazón", page = true)?.state)
            }
        }
    }
}
