package io.github.danielhp95.caracole.core.ug.fetch

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.library.Overrides
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.lookup.LookupWords
import io.github.danielhp95.caracole.core.lookup.StageContext
import io.github.danielhp95.caracole.core.lookup.StageEnd
import io.github.danielhp95.caracole.core.lookup.sites.UgSheetStage
import io.github.danielhp95.caracole.core.lookup.sites.UgStage
import io.github.danielhp95.caracole.core.testing.FakeAsking
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.core.testing.Scenarios
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.core.testing.replays.UgFetchReplay
import io.github.danielhp95.caracole.core.ug.ArtistRoute
import io.github.danielhp95.caracole.core.ug.UgVersion
import io.github.danielhp95.caracole.core.ug.internal.fetch.ArtistPages
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

/**
 * The artist-page route replays vectors/lookup/ug_artist.jsonl (a song the index can't place found on its artist's
 * page, learned (LEARN_TRIES tabs at most) or pasted; a pasted tab page that leads nowhere; the lists, their pages and
 * the cache's 30 days; a 404 and a page gone; titles and `[reject]`; a matched song with no chords in the index; a
 * block, an error and a page that won't parse raised, never a miss; a list moved where robots.txt closes; an artist
 * whose page can't be found; an artist's page only UG's directory names, or only their listed tabs; a picked song read
 * as its listed tabs count, chords, a text tab, ukulele chords; an artist's page read from a pasted link; nothing
 * naming the page, nothing asked and nothing checked; the owner's songs of 2026-12-05), and reads titles, keys and a
 * pasted page's problem as ug/fetch.py reads them.
 */
class ArtistRouteTest {
    @get:Rule val tmp = TemporaryFolder()

    @Test fun everyRecordOfTheArtistRouteReplays() {
        val misses = Misses(UgFetchReplay.ARTIST)
        UgFetchReplay.artist(misses)
        misses.assertNone()
    }

    /** A record's song through the lookup's two UG stages (UgSheetStage, UgStage), in the words the Journal shows:
     * what was asked of UG and how each stage ended. */
    private fun stages(case: String): Pair<List<String>, List<StageEnd>> {
        val record = UgFetchReplay.records(UgFetchReplay.ARTIST).single {
            it.getValue("case").jsonPrimitive.content.startsWith(case)
        }
        val song = record.getValue("kw").jsonObject.getValue("song").jsonPrimitive.long
        val ends = ArrayList<StageEnd>()
        var asked = emptyList<String>()
        Scenarios.replay(record, Misses("the stages' own answers, below")) { world ->
            val asking = FakeAsking(world.clients)
            for (stage in listOf(UgSheetStage, UgStage)) {
                ends += stage.run(StageContext(world.db, Songs.byId(world.db, song)!!, Overrides.read(world.db),
                                               PhoneConfig.DEFAULTS, LibraryStore(world.library), asking, world.now))
            }
            asked = world.transport.said
            null
        }
        return asked to ends
    }

    /** The owner's report of 2026-12-05 (Daði Freyr, "found by the search, not fetched"): a song a search's row picked,
     * its tabs bare ids only its artist's page lists, that page's address only UG's artist directory names. */
    @Test fun theLookupOfASongOnlyItsArtistsPageListsSaysItsSheetCameFromUg() {
        assertEquals(listOf("GET https://www.ultimate-guitar.com/artist/530789?filter=chords",
                            "GET https://tabs.ultimate-guitar.com/tab/3756575") to
                         listOf(StageEnd("done", "tab 3756575 from UG"), StageEnd("done", "sheet 3756575")),
                     stages("a matched song with no tab in the index, its artist's page named by $DIRECTORY_ALONE"))
    }

    /** Its songs in the owner's library, marked checked by the pass that asked nothing: the next Fetch asks UG. */
    @Test fun theOwnersSongMarkedCheckedWithNothingAskedIsFetchedAtTheNextLookup() {
        assertEquals(listOf("GET https://www.ultimate-guitar.com/artist/530789?filter=chords",
                            "GET https://tabs.ultimate-guitar.com/tab/5160763") to
                         listOf(StageEnd("done", "tab 5160763 from UG"), StageEnd("done", "sheet 5160763")),
                     stages("the owner's song of 2026-12-05"))
    }

    /** Nothing names the artist's page: UG asked nothing, and both stages say so, never that UG has no sheet. */
    @Test fun aLookupThatCanAskUgNothingSaysWhy() {
        val skipped = StageEnd("skipped", LookupWords.UG_PAGE_UNKNOWN)
        assertEquals(emptyList<String>() to listOf(skipped, skipped),
                     stages("a picked song whose artist's page nothing names"))
    }

    @Test fun theVectorHoldsEveryWayTheArtistsPageAnswers() {
        val cases = UgFetchReplay.records(UgFetchReplay.ARTIST).map { it.getValue("case").jsonPrimitive.content }
        for (words in listOf("learned from another of their tabs", "the fourth never read",
                             "pasted under [artist_url] read once", "answers 404 for", "robots.txt closes",
                             "links no artist page", "won't parse",
                             "straddling two pages", "cut short", "within 30 days", "past 30 days",
                             "the unfiltered page", "an artist page gone", "leading the next by 8",
                             "closer than 8", "you rejected", "doesn't list", "no chords in the index",
                             "UG blocks", "fails (500)", "won't parse: an error", "moves where robots.txt closes",
                             "as it would teach", "led nowhere", "nothing names a page", DIRECTORY_ALONE,
                             "listed tabs alone", "a text tab alone", "ukulele chords alone", "from a pasted link",
                             "page nothing names", "the owner's song")) {
            assertTrue("no record of $words", cases.any { words in it })
        }
        for (record in UgFetchReplay.records(UgFetchReplay.ARTIST)) assertTrue(record["noted"] is JsonObject)
    }

    private fun tab(title: String) = UgVersion(
        tabId = 1, songId = null, songName = title, artistName = "Soda Stereo", type = "Chords", part = "", version = 1,
        rating = 4.5, votes = 10, access = "public", url = "https://tabs.ultimate-guitar.com/tab/1", description = null,
        isAcoustic = false, raw = JsonObject(emptyMap()),
    )

    @Test fun aTitleIsTheSongsSameInEitherScriptOnceHyphensGoElseItsRatio() {
        assertEquals(100.0, ArtistPages.titleScore(listOf("te-para-tres"), listOf("te-para-tres")), 0.0)
        assertEquals(100.0, ArtistPages.titleScore(listOf("banma-banma"), listOf("banmabanma")), 0.0)
        assertEquals(95.65217391304348, ArtistPages.titleScore(listOf("te-para-tres"), listOf("te-para-tre")), 1e-9)
        assertEquals(null, ArtistPages.titleHit(tab("Te Para Dos"), listOf("te-para-tres"), fresh = true))
        val hit = ArtistPages.titleHit(tab("Té Para Tres (Live)"), listOf("te-para-tres"), fresh = false)!!
        assertEquals("te-para-tres" to 100.0, hit.key to hit.score)
    }

    @Test fun theBestTitleIsEveryExactOneElseAFuzzyOneThatLeadsByTheMargin() {
        fun hit(key: String, score: Double) = ArtistPages.Hit(tab(key), key, score, fresh = true)
        val exact = listOf(hit("a", 100.0), hit("b", 96.0), hit("a", 100.0))
        assertEquals(listOf("a", "a"), ArtistPages.bestTitle(exact).map { it.key })
        // a key's best score leads: b's 99 is 8 ahead of c's 91, and b 95 alone isn't
        assertEquals(listOf("b", "b"),
                     ArtistPages.bestTitle(listOf(hit("b", 95.0), hit("c", 91.0), hit("b", 99.0))).map { it.key })
        assertEquals(emptyList<String>(), ArtistPages.bestTitle(listOf(hit("b", 95.0), hit("c", 91.0))).map { it.key })
        assertEquals(listOf("b"), ArtistPages.bestTitle(listOf(hit("b", 99.0), hit("c", 91.0))).map { it.key })
        assertEquals(listOf("c"), ArtistPages.bestTitle(listOf(hit("c", 93.0))).map { it.key })
        assertEquals(emptyList<String>(), ArtistPages.bestTitle(emptyList()).map { it.key })
    }

    @Test fun anArtistsKeysAreYourAliasesThenEachArtistsOwnForms() {
        val overrides = Overrides(alias = mapOf("soda-stereo" to listOf("soda-stereo-tribute", "soda")))
        assertEquals(listOf("soda-stereo-tribute", "soda", "soda-stereo", "gustavo-cerati"),
                     ArtistRoute.artistKeys(song(listOf("Soda Stereo", "Gustavo Cerati")), overrides))
        assertEquals(listOf("soda-stereo"), ArtistRoute.artistKeys(song(emptyList()), Overrides()))
    }

    @Test fun aPastedTabPagesProblemIsWhatReadingItFoundOrWhenItIsAskedAgain() {
        val paste = "https://tabs.ultimate-guitar.com/tab/soda-stereo/persiana-americana-chords-101"
        val overrides = Overrides(artistUrl = mapOf("soda-stereo" to paste))
        TestDb.fresh(tmp.newFolder()).use { database ->
            database.writeBlocking { db ->
                val song = song(listOf("Soda Stereo"))
                assertEquals(null, ArtistRoute.pastedPageProblem(db, song, overrides))
                assertTrue(ArtistRoute.artistIsKnown(db, song, overrides))  // a tab page counts until read
                db.kvSet("ug:unreadable:101", """{"until": "2026-11-10T12:00:00Z", "strikes": 1, "error": "x"}""")
                assertEquals(paste to "UG's copy of it can't be read; caracole asks for it again after 2026-11-10",
                             ArtistRoute.pastedPageProblem(db, song, overrides))
                assertTrue(ArtistRoute.artistIsKnown(db, song, overrides))  // not read yet: it may still lead there
                db.kvSetJson("ug:pasted_tab:101", JsonObject(mapOf("artist_url" to JsonPrimitive(null as String?),
                                                                   "problem" to JsonPrimitive(ArtistRoute.PASTE_GONE))))
                assertEquals(paste to ArtistRoute.PASTE_GONE, ArtistRoute.pastedPageProblem(db, song, overrides))
                // A paste that led nowhere no longer counts: nothing learned and no index tab of theirs, no page known.
                assertFalse(ArtistRoute.artistIsKnown(db, song, overrides))
                db.kvSet("ug:artist_url:soda-stereo", "https://www.ultimate-guitar.com/artist/soda_stereo_2946")
                assertTrue(ArtistRoute.artistIsKnown(db, song, overrides))
                db.kvDelete("ug:artist_url:soda-stereo")
                db.execute("INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen, path) " +
                               "VALUES (7, 'soda-stereo', 'a-song', 'chords', 'last', '2026-10-01T00:00:00Z', '')")
                assertTrue(ArtistRoute.artistIsKnown(db, song, overrides))
                assertEquals(null, ArtistRoute.pastedPageProblem(
                    db, song, Overrides(artistUrl = mapOf("soda-stereo" to "https://www.ultimate-guitar.com/artist/soda_stereo_2946"))))
            }
        }
    }

    private companion object {
        /** tests/test_conformance_ug_fetch.py's `DIRECTORY_ALONE`: in the case of each record whose artist's page
         * nothing but UG's artist directory names. */
        const val DIRECTORY_ALONE = "UG's directory alone"
    }

    private fun song(artists: List<String>) = SongRow(
        id = 1, key = "soda-stereo/te-para-tres", artist = "Soda Stereo", title = "Té Para Tres", artists = artists,
        album = null, durationMs = null, isrc = null, sourceIds = "{}", addedAt = "2026-10-01T00:00:00Z", variant = null,
        status = "wanted", review = false, matchDecision = "not_found", matchStep = null, matchScore = null,
        matchArtistKey = null, matchSongKey = null, matchCandidates = "[]", matchedAt = null, ugDirty = false,
        ugCheckedAt = null, lyricsStatus = "found", lyricsJson = null, lyricsAt = null, lacuerdaCheckedAt = null,
        createdAt = "2026-10-01T00:00:00Z",
    )
}
