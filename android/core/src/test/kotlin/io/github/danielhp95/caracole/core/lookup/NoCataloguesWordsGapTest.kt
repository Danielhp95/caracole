package io.github.danielhp95.caracole.core.lookup

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.config.ProviderPolicy
import io.github.danielhp95.caracole.core.http.PoliteClient
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.library.Overrides
import io.github.danielhp95.caracole.core.lookup.sites.GameTabsStage
import io.github.danielhp95.caracole.core.lookup.sites.GtpTabsStage
import io.github.danielhp95.caracole.core.lookup.sites.HarpTabsStage
import io.github.danielhp95.caracole.core.lookup.sites.MatchStage
import io.github.danielhp95.caracole.core.testing.FakeAsking
import io.github.danielhp95.caracole.core.testing.FakeTransport
import io.github.danielhp95.caracole.core.testing.TestDb
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.time.Instant
import kotlin.test.assertEquals

/**
 * KNOWN GAP, held as it is (the investigation .superpowers/sdd/investigations/phone-site-gaps.md, "a phone with no
 * catalogues"): a lookup on a phone that has neither synced nor downloaded the site catalogues says what the
 * computer says before its first index build, words that are false or lead nowhere on a phone. The match stage tells
 * the owner to run `caracole index build`, which the phone has no way to run (the way on is Settings › Download the
 * site catalogues, or a sync); and the gtptabs.com, harptabs.com and gametabs.net stages say the site doesn't list the
 * artist or the title when the truth is that the phone holds no copy of the site's catalogue, so nothing was asked.
 * The song then ends "Not on the sites" in the Requests tab, iReal Pro's pattern.
 *
 * Each test asserts the words as they are now. Once a fix gives the phone true words, these fail: turn them around.
 */
class NoCataloguesWordsGapTest {
    @get:Rule val tmp = TemporaryFolder()

    private val now = Instant.parse("2026-12-06T10:00:00Z")

    /** [stage] run for a song by an artist on a phone whose site catalogues are empty, its one site's client
     * answering nothing (every request would fail the test's transport): its end, and the requests it sent. */
    private fun onAnEmptyPhone(provider: String, stage: SiteStage): Pair<StageEnd, List<String>> {
        val dir = tmp.newFolder()
        return TestDb.fresh(dir).use { database ->
            database.writeBlocking { db ->
                val lib = LibraryStore(File(dir, "library"))
                val song = lib.add(db, "Elton John", "Crocodile Rock", now = "2026-12-01T00:00:00Z")
                val transport = FakeTransport(emptyMap())
                PoliteClient(provider, ProviderPolicy(budget = 6, delay = 0.0 to 0.0), File(dir, "cache"),
                             PhoneConfig.DEFAULTS.userAgent, transport, sleep = {}, draws = { low, _ -> low },
                             monotonic = { 0.0 }, wallClock = { now }).use { client ->
                    val ctx = StageContext(db, song, Overrides(), PhoneConfig.DEFAULTS, lib,
                                           FakeAsking(mapOf(provider to client)), now)
                    stage.run(ctx) to transport.said
                }
            }
        }
    }

    @Test fun gap_theMatchStageOnAnEmptyCatalogueTellsThePhoneToRunACommandItHasNot() {
        val (end, said) = onAnEmptyPhone("ug", MatchStage)
        assertEquals(StageEnd("done", "not in UG's catalogue (UG's catalogue is empty: run caracole index build once)"),
                     end)
        assertEquals(emptyList(), said)
    }

    @Test fun gap_gtptabsWithNoCatalogueSaysItDoesntListTheArtistHavingAskedNothing() {
        val (end, said) = onAnEmptyPhone("gtptabs", GtpTabsStage)
        assertEquals(StageEnd("skipped", "no file wanted, or gtptabs doesn't list the artist"), end)
        assertEquals(emptyList(), said)
    }

    @Test fun gap_harptabsWithNoCatalogueSaysItListsNoneByTheArtistHavingAskedNothing() {
        val (end, said) = onAnEmptyPhone("harptabs", HarpTabsStage)
        assertEquals(StageEnd("skipped", "no tab wanted, or harptabs lists none of this title by the artist"), end)
        assertEquals(emptyList(), said)
    }

    @Test fun gap_gametabsWithNoCatalogueSaysItListsNoneHavingAskedNothing() {
        val (end, said) = onAnEmptyPhone("gametabs", GameTabsStage)
        assertEquals(StageEnd("skipped", "no tab wanted, or gametabs lists none of this title for its game or composer"),
                     end)
        assertEquals(emptyList(), said)
    }
}
