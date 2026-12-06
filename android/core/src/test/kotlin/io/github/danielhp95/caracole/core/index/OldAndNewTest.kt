package io.github.danielhp95.caracole.core.index

import androidx.sqlite.driver.bundled.BundledSQLiteDriver
import androidx.sqlite.execSQL
import io.github.danielhp95.caracole.core.sync.IndexCount
import io.github.danielhp95.caracole.core.sync.SyncEngine
import io.github.danielhp95.caracole.core.testing.Fixtures
import io.github.danielhp95.caracole.core.testing.TestDb
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/**
 * iReal Pro's forum's index crossed in 2026-12, after the app's 1.0.1, so phones and computers of either side meet:
 *
 * - a phone that doesn't know a site merges a file that lists it (a sync's index export, the published catalogues,
 *   a `.caracole` file's indexes) as it merges any: every site it knows, the other's tables left alone. 1.0.1's merge
 *   reads a file's sites so (IndexTransfer's `mergedSites`, unchanged since that release): a file listing a site no
 *   version of it knows stands for one listing iReal Pro's;
 * - this phone merges an older computer's file, which holds no table of iReal Pro's and lists none, as it merges any,
 *   and takes nothing of iReal Pro's;
 * - this phone gives an older computer no page of iReal Pro's (SyncEngine.given): that computer's check_pages
 *   refuses a file of pages holding its tables (tests/test_index_transfer.py holds the computer's side).
 */
class OldAndNewTest {
    @get:Rule val tmp = TemporaryFolder()

    private val now = "2026-11-03T12:00:00Z"

    /** The corpus's whole export of every site, with [sql] run in it. */
    private fun export(vararg sql: String): File {
        val file = File(tmp.newFolder(), "export.sqlite")
        Fixtures.loadRaw(file, "index/fixtures/full-export.jsonl")
        val c = BundledSQLiteDriver().open(file.path)
        try {
            for (statement in sql) c.execSQL(statement)
        } finally {
            c.close()
        }
        return file
    }

    private fun rows(file: File, table: String): Long {
        val c = BundledSQLiteDriver().open(file.path)
        try {
            val s = c.prepare("SELECT COUNT(*) FROM $table")
            try {
                s.step()
                return s.getLong(0)
            } finally {
                s.close()
            }
        } finally {
            c.close()
        }
    }

    @Test fun aFileListingASiteThisVersionDoesntKnowMergesTheOthersAndLeavesItsTables() {
        val file = export(
            "CREATE TABLE newsite_index (path TEXT PRIMARY KEY, key TEXT NOT NULL, sitemap TEXT NOT NULL)",
            "INSERT INTO newsite_index VALUES ('a', 'a', 'sitemap-1')",
            "INSERT INTO kv (key, value) VALUES ('newsite:sitemaps', '{\"sitemap-1\": {\"checked_at\": \"2026-11-01T00:00:00Z\"}}')",
            "UPDATE ${IndexTransfer.META} SET value = '[\"ug\", \"newsite\", \"lacuerda\", \"gtptabs\", \"musescore\", " +
                "\"harptabs\", \"gametabs\", \"ireal\"]' WHERE key = 'sites'",
        )
        assertEquals(1, rows(file, "newsite_index"))
        TestDb.fresh(tmp.newFolder()).use { database ->
            val merged = database.writeBlocking { IndexTransfer.merge(it, file, now) }
            assertTrue(merged.changed)
            assertEquals(IndexTransfer.SITES, merged.sites.keys.toList())  // every site it knows, none other
            assertTrue("newsite" in merged.listed)  // said as a site it doesn't read (CataloguesRunner's sentence)
            database.read { db ->
                assertEquals(null, db.one("SELECT name FROM sqlite_master WHERE name = 'newsite_index'") { it.text(0) })
                assertEquals(null, db.kvGet("newsite:sitemaps"))
                assertTrue(db.one("SELECT COUNT(*) FROM ireal_charts") { it.long(0)!! }!! > 0)
            }
        }
    }

    @Test fun anOlderComputersFileWithNoIrealTablesMergesTheRestAndTakesNothingOfIt() {
        val file = export(
            "DROP TABLE ireal_index", "DROP TABLE ireal_threads", "DROP TABLE ireal_charts",
            "DELETE FROM kv WHERE key LIKE 'ireal:%'",
            "UPDATE ${IndexTransfer.META} SET value = '[\"ug\", \"lacuerda\", \"gtptabs\", \"musescore\", " +
                "\"harptabs\", \"gametabs\"]' WHERE key = 'sites'",
        )
        TestDb.fresh(tmp.newFolder()).use { database ->
            val merged = database.writeBlocking { IndexTransfer.merge(it, file, now) }
            assertTrue(merged.changed)
            assertEquals(IndexTransfer.SITES - "ireal", merged.sites.keys.toList())
            assertFalse("ireal" in merged.newest)
            database.read { db ->
                for (table in listOf("ireal_index", "ireal_threads", "ireal_charts")) {
                    assertEquals(0L, db.one("SELECT COUNT(*) FROM $table") { it.long(0)!! })
                }
                assertFalse("ireal" in IndexTransfer.newest(db))
            }
        }
    }

    @Test fun aComputerIsGivenPagesOfTheSitesItsCountNamesAlone() {
        val pages = mapOf("gametabs" to listOf("tabs/actraiser"), "ireal" to listOf("threads/blue-bossa.77/"))
        val older = listOf("ug", "lacuerda", "gtptabs", "musescore", "harptabs", "gametabs")
            .associateWith { IndexCount(null, 0) }
        assertEquals(mapOf("gametabs" to listOf("tabs/actraiser")), SyncEngine.given(pages, older))
        assertEquals(pages, SyncEngine.given(pages, older + ("ireal" to IndexCount(null, 0))))
        // A computer that can't count its indexes is older than the count, and than iReal Pro's crossing.
        assertEquals(mapOf("gametabs" to listOf("tabs/actraiser")), SyncEngine.given(pages, null))
    }
}
