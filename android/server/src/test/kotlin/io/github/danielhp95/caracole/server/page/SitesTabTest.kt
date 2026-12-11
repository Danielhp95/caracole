package io.github.danielhp95.caracole.server.page

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.health.Health
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.server.testing.replays.SitesReplay
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.time.Duration
import java.time.Instant
import java.time.ZoneId
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/**
 * The Sites tab on the phone: sites.py's document as the computer makes it of the same records
 * (vectors/web/sites_tab.jsonl, SitesReplay), and what is the phone's own: no run, the requests the phone sent in its
 * place, each catalogue's freshness, the computer's switches said as the computer's, a lookup's pace.
 */
class SitesTabTest {
    @get:Rule val tmp = TemporaryFolder()

    private val now = Instant.parse("2026-12-06T09:30:00Z")
    private val utc = ZoneId.of("UTC")

    @Test fun everyRecordIsAnsweredAsSitesPyAnswersIt() {
        val misses = Misses(SitesReplay.VECTOR)
        SitesReplay.replay(misses)
        misses.assertNone()
    }

    private fun <T> fresh(body: (Database) -> T): T = TestDb.fresh(tmp.newFolder()).use(body)

    private fun data(database: Database, cfg: PhoneConfig = PhoneConfig.DEFAULTS, problem: String? = null): JsonObject =
        database.read { db -> SitesTab(SitesTab.Side.PHONE, utc).data(db, cfg, emptyList(), now, problem) }

    private fun line(data: JsonObject, key: String): JsonObject =
        data.getValue("list").jsonArray.map { it.jsonObject }.first { it.getValue("key").jsonPrimitive.content == key }

    private fun event(database: Database, run: String, at: Instant, provider: String, decision: String = "ok") =
        database.writeBlocking { db ->
            db.execute("INSERT INTO events (run, at, provider, url, status, decision) VALUES (?, ?, ?, '', 200, ?)",
                       run, at.toString(), provider, decision)
        }

    /** A site's counts are kept by its records' stamp, until [SitesTab.forget] (Phone.forgetPages: a start's first
     * page counts afresh). */
    @Test fun theCountsAreKeptByTheirStampUntilForgotten() {
        fresh { database ->
            val tab = SitesTab(SitesTab.Side.PHONE, utc)
            fun songs() = database.read { db -> tab.indexFigures(db).getValue("ug").first!!.songs }
            fun row(id: Int, song: String) = database.writeBlocking { db ->
                db.execute("INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen, path) " +
                           "VALUES (?, 'radiohead', ?, 'Chords', 's', '2026-12-01', ?)", id, song, "tab/radiohead/$song-chords-$id")
            }
            row(1, "creep")
            assertEquals(1L, songs())
            row(2, "karma-police")
            assertEquals(1L, songs(), "no record moved: the count kept")
            tab.forget()
            assertEquals(2L, songs())
        }
    }

    @Test fun aPhoneHasNoRunAndSaysTheRequestsItSentEachSiteTodayAndInTheLastHour() {
        fresh { database ->
            event(database, "lookup:a", now.minus(Duration.ofMinutes(10)), "ug")
            event(database, "lookup:a", now.minus(Duration.ofMinutes(9)), "ug", "redirect")
            event(database, "lookup:b", now.minus(Duration.ofHours(3)), "ug")
            event(database, "youtube-auto:c", now.minus(Duration.ofMinutes(5)), "lrclib")  // a job's, not a lookup's
            event(database, "lookup:d", now.minus(Duration.ofHours(12)), "lrclib")  // yesterday, UTC
            event(database, "lookup:e", now.minus(Duration.ofMinutes(1)), "ug", "not_found")  // nothing sent
            event(database, "youtube:f", now.minus(Duration.ofMinutes(30)), "youtube")
            val made = data(database)
            assertEquals(JsonNull, made["run"])
            assertTrue(made.getValue("list").jsonArray.all { it.jsonObject["night"] == JsonNull })
            assertEquals(mapOf("today" to 3L, "hour" to 2L, "perHour" to 60L),
                         line(made, "ug").getValue("lookups").jsonObject.filterKeys { it != "unit" }
                             .mapValues { it.value.jsonPrimitive.long })
            assertEquals("requests", line(made, "ug").getValue("lookups").jsonObject.getValue("unit").jsonPrimitive.content)
            assertEquals(1L, line(made, "lrclib").getValue("lookups").jsonObject.getValue("today").jsonPrimitive.long)
            assertEquals(0L, line(made, "lrclib").getValue("lookups").jsonObject.getValue("hour").jsonPrimitive.long)
            val youtube = line(made, "youtube").getValue("lookups").jsonObject
            assertEquals(1L, youtube.getValue("today").jsonPrimitive.long)
            assertEquals(JsonNull, youtube["hour"])  // no lookup runs yt-dlp: its runs are a day's
            assertEquals("yt-dlp run", youtube.getValue("unit").jsonPrimitive.content)
            // The head's: every site's but YouTube's, as sites.py's run counts its requests.
            assertEquals(mapOf("today" to 4L, "hour" to 2L),
                         made.getValue("lookups").jsonObject.mapValues { it.value.jsonPrimitive.long })
        }
    }

    @Test fun aSiteOffIsOffByTheComputersSettingTakenAtASync() {
        fresh { database ->
            val cfg = PhoneConfig.DEFAULTS.copy(providers = PhoneConfig.DEFAULTS.providers.mapValues { (name, p) ->
                if (name == "gtptabs") p.copy(enabled = false) else p
            })
            val status = line(data(database, cfg), "gtptabs").getValue("status").jsonObject
            assertEquals("off", status.getValue("state").jsonPrimitive.content)
            assertEquals("Off in the computer's settings, taken at the last sync ([providers.gtptabs] enabled = false there)",
                         status.getValue("detail").jsonPrimitive.content)
        }
    }

    @Test fun aSiteBlockingThePhoneIsThePhonesOwnCooldownAndItsWayOffIsTheComputers() {
        fresh { database ->
            // No catalogue read whole yet: cataloguing, until the blocks.
            assertEquals("indexing", line(data(database), "gtptabs").getValue("status").jsonObject.getValue("state").jsonPrimitive.content)
            database.writeBlocking { db ->
                for (days in listOf(40L, 20L, 0L)) Health.recordBlock(db, "gtptabs", now.minus(Duration.ofDays(days).plusHours(1)), "HTTP 403")
            }
            val status = line(data(database), "gtptabs").getValue("status").jsonObject
            assertEquals("cooling", status.getValue("state").jsonPrimitive.content)
            val detail = status.getValue("detail").jsonPrimitive.content
            assertTrue(detail.startsWith("Until 10 Dec, 10:30: turned back 3 times in a row · HTTP 403 · "), detail)
            assertTrue(detail.endsWith("gtptabs.com has blocked caracole 3 times in a row: the phone asks it again after " +
                                       "each wait; to stop asking it, turn it off in your computer's settings " +
                                       "([providers.gtptabs] enabled = false), which the phone takes at a sync"), detail)
            assertFalse("set [providers.gtptabs] enabled = false in caracole.toml" in detail)
        }
    }

    @Test fun aCatalogueThePhoneHoldsNoneOrPartOfIsSaidSoNeverCataloguing() {
        fresh { database ->
            val none = line(data(database), "gtptabs").getValue("status").jsonObject
            assertEquals("indexing", none.getValue("state").jsonPrimitive.content)
            assertEquals("No catalogue", none.getValue("label").jsonPrimitive.content)
            assertEquals("No catalogue of it on the phone yet: Settings › Download the site catalogues, or a sync.",
                         none.getValue("detail").jsonPrimitive.content)
            database.writeBlocking { db ->
                db.execute("INSERT INTO gtptabs_index (path, artist_path, artist_key, title_key, base_key, sitemap) " +
                           "VALUES ('/tabs/1.html', '/a', 'a', 't', 't', 's')")
            }
            val part = line(data(database), "gtptabs").getValue("status").jsonObject
            assertEquals("indexing", part.getValue("state").jsonPrimitive.content)
            assertEquals("In part", part.getValue("label").jsonPrimitive.content)
            assertEquals("The phone holds part of its catalogue: a sync or newer catalogues bring the rest.",
                         part.getValue("detail").jsonPrimitive.content)
        }
    }

    @Test fun thePaceIsALookupsAndYouTubesItsRuns() {
        fresh { database ->
            val made = data(database)
            assertEquals("0.125–0.375 s between requests", line(made, "ug").getValue("pace").jsonPrimitive.content)
            assertEquals("3.75–7.5 s between runs", line(made, "youtube").getValue("pace").jsonPrimitive.content)
            val megalobiz = PhoneConfig.DEFAULTS.provider("megalobiz").lookupDelay
            assertEquals(megalobiz, 0.5 to 0.75)
            assertTrue("we wait 0.5–0.75 s, by your choice" in
                           line(made, "megalobiz").getValue("robots").jsonObject.getValue("text").jsonPrimitive.content)
        }
    }

    @Test fun eachCatalogueSaysWhenItsNewestListingWasRead() {
        fresh { database ->
            assertTrue(data(database).getValue("list").jsonArray.all { it.jsonObject["fresh"] == JsonNull })
            database.writeBlocking { db ->
                db.kvSet("ug:index:built_at", "2026-12-01T03:00:00Z")
                db.kvSet("ireal:index:complete_at", "2026-11-04T05:00:00Z")
            }
            val made = data(database)
            assertEquals("1 Dec, 03:00", line(made, "ug").getValue("fresh").jsonPrimitive.content)
            assertEquals("4 Nov, 05:00", line(made, "ireal").getValue("fresh").jsonPrimitive.content)
            assertEquals(JsonNull, line(made, "lrclib")["fresh"])
        }
    }

    @Test fun youtubesRouteIsThePhonesOwn() {
        fresh { database ->
            assertEquals("ok", line(data(database), "youtube").getValue("status").jsonObject.getValue("state").jsonPrimitive.content)
            val off = line(data(database, problem = "the chord models aren't downloaded"), "youtube").getValue("status").jsonObject
            assertEquals("the chord models aren't downloaded", off.getValue("detail").jsonPrimitive.content)
        }
    }

    @Test fun thePhonesPageGivesItsOwnSitesWithOrWithoutAMirror() {
        fresh { database ->
            event(database, "lookup:a", now.minus(Duration.ofMinutes(10)), "ug")
            val store = LibraryStore(File(tmp.root, "library"))
            val page = PhonePageData(MirrorPageData(null), store, { PhoneConfig.DEFAULTS }, { now })
            val sites = database.read { db -> page.data(db, now.toString()) }.getValue("sites").jsonObject
            assertEquals(10, sites.getValue("list").jsonArray.size)
            assertEquals(1L, sites.getValue("lookups").jsonObject.getValue("today").jsonPrimitive.long)
            assertEquals(JsonNull, sites["run"])
            assertEquals(JsonPrimitive(0), sites.getValue("songs"))
        }
    }
}
