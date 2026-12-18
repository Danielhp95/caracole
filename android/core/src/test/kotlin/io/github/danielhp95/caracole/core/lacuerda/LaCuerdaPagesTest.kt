package io.github.danielhp95.caracole.core.lacuerda

import io.github.danielhp95.caracole.core.index.Reads
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.core.testing.replays.LaCuerdaReplay
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.math.BigInteger
import kotlin.test.assertEquals

/** lacuerda.py's pages and lacuerda_index.py's store writers against Python's answers (vectors/sites/
 * lacuerda_pages.jsonl and lacuerda_store.jsonl), and the read a store notes, which no record holds. */
class LaCuerdaPagesTest {
    @get:Rule val folder = TemporaryFolder()

    @Test fun everyPageAndBatchAnswersAsPythonDid() = Misses("sites/lacuerda_pages.jsonl").also { LaCuerdaReplay.pages(it) }.assertNone()

    @Test fun everyStoreWritesThePythonRows() = Misses("sites/lacuerda_store.jsonl").also { LaCuerdaReplay.store(it) }.assertNone()

    @Test fun aStoreNotesThePageItWroteAtItsTime() {
        TestDb.fresh(folder.root).use { database ->
            database.writeBlocking { db ->
                LaCuerda.storeSongs(db, "estopa", "Estopa", listOf(LaCuerdaSong("como_camaron", "Como Camarón", "RT", listOf(1, 2))),
                                    at = "2026-11-03T12:00:00Z")
                LaCuerda.storeSearch(db, LaCuerdaSearchAnswer(), "2026-11-03T12:01:00Z")
                assertEquals(mapOf("lacuerda" to listOf("estopa/")), Reads.since(db, "computer"))
                LaCuerda.storeSearch(db, LaCuerdaSearchAnswer(artists = listOf(LaCuerdaArtist("gaviota", "Gaviota", 3)),
                                                              stated = BigInteger.ONE), "2026-11-03T12:02:00Z")
                assertEquals(mapOf("lacuerda" to listOf("busca.php", "estopa/")), Reads.since(db, "computer"))
                assertEquals("2026-11-03T12:02:00Z", db.kvGet("${Reads.READ}lacuerda:busca.php"))
                val row = db.one("SELECT artist, artist_key, title_key, versions, CAST(acordes AS TEXT), page FROM lacuerda_index " +
                                     "WHERE path = 'estopa/como_camaron'") { r -> (0..5).map { r.text(it) } }
                assertEquals(listOf("Estopa", "estopa", "como-camaron", "RT", "1", "estopa/"), row)
            }
        }
    }
}
