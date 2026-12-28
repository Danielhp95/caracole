package io.github.danielhp95.caracole.core.youtube

import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.index.Stamps
import io.github.danielhp95.caracole.core.library.AudioStore
import io.github.danielhp95.caracole.core.library.Kept
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.library.Versions
import io.github.danielhp95.caracole.core.testing.TestDb
import kotlinx.serialization.json.JsonObject
import org.junit.After
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.time.Duration
import java.time.Instant
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** The audio the phone takes from YouTube: its song's recording while the song has a sheet, else kept
 * [YouTubeAudio.KEPT_FOR] after its download, then swept; deleted once a file given took its place, and with its song at
 * a removal; a stopped job's own folder and a file nobody names swept; nothing outside the folder. */
class YouTubeAudioTest {
    @get:Rule val tmp = TemporaryFolder()
    private val opened = mutableListOf<Database>()

    @After fun close() = opened.forEach { it.close() }

    private val now = Instant.parse("2026-11-27T12:00:00Z")

    private class World(val database: Database, val store: LibraryStore, val folder: File)

    private fun world(): World {
        val dir = tmp.newFolder()
        val state = File(dir, "state")
        val folder = YouTubeAudio.folder(File(state, "cache")).apply { mkdirs() }
        return World(TestDb.fresh(dir).also { opened += it },
                     LibraryStore(File(dir, "library"), File(state, AudioStore.FOLDER), folder), folder)
    }

    /** A song whose audio is a video's, downloaded [ago] before [now]. */
    private fun downloaded(w: World, title: String, ago: Duration): File = w.database.writeBlocking { db ->
        val song = w.store.add(db, "Calla Lake", title, now = Stamps.now())
        val file = File(w.folder, YouTubeAudio.name(song.id, "RiverRoad0${song.id}", ".m4a")).apply { writeText("audio") }
        Versions.updateSong(db, song.id, mapOf("audio_path" to file.path, "audio_mtime" to 1.0))
        Records.save(db, song.id, Record(video = Video("RiverRoad0${song.id}"), source = "pasted", audio = file.path,
                                         downloadedAt = Stamps.of(now.minus(ago))))
        file
    }

    /** The song keeps a sheet named [name]. */
    private fun sheeted(w: World, title: String, name: String) = w.database.writeBlocking { db ->
        val song = Songs.byKey(db, "calla-lake/$title")!!
        val version = Versions.upsert(db, "auto", "${song.id}", song.id, "sheet", "auto", 0.0, 0, 1, null, "", JsonObject(emptyMap()),
                                      Stamps.now())
        Kept.keepFile(db, w.store, song, version, name, "a sheet".toByteArray(), 1, Stamps.now())
    }

    @Test fun aSongsSheetKeepsItsSoundHoweverOldAndAFileGivenTakesItsPlaceAtOnce() {
        val w = world()
        val auto = downloaded(w, "River Road", Duration.ofDays(90)).also { sheeted(w, "river-road", "sheet (auto).txt") }
        val human = downloaded(w, "Lanterns", Duration.ofDays(90)).also { sheeted(w, "lanterns", "sheet.txt") }
        val replaced = downloaded(w, "Paper Boats", Duration.ofHours(1)).also { sheeted(w, "paper-boats", "sheet.txt") }
        val given = File(tmp.newFolder(), "mine.mp3").apply { writeText("mine") }
        val lost = downloaded(w, "Harbour", Duration.ofHours(1)).also { sheeted(w, "harbour", "sheet.txt"); it.delete() }
        w.database.writeBlocking { db ->
            Versions.updateSong(db, Songs.byKey(db, "calla-lake/paper-boats")!!.id, mapOf("audio_path" to given.path))
            YouTubeAudio.sweep(db, w.folder, now, Stamps.of(now))
        }
        assertEquals(listOf(true, true, false, true), listOf(auto, human, replaced, given).map { it.exists() })
        w.database.read { db ->
            fun of(title: String) = Songs.byKey(db, "calla-lake/$title")!!
            assertEquals(listOf(auto.path, human.path, given.path, null),
                         listOf("river-road", "lanterns", "paper-boats", "harbour").map { of(it).audioPath })
            assertEquals(listOf(auto.path, human.path, null, null),
                         listOf("river-road", "lanterns", "paper-boats", "harbour").map { Records.load(db, of(it).id).audio })
        }
        assertFalse(lost.exists())
    }

    @Test fun theSweepLetsADownloadNoSheetWasMadeOfGoAtThreeDaysAndKeepsAYoungerOne() {
        val w = world()
        val old = downloaded(w, "River Road", Duration.ofDays(3))
        val young = downloaded(w, "Lanterns", Duration.ofDays(2))
        val part = File(w.folder, YouTubeAudio.partPrefix(1) + "abc").apply { mkdirs(); File(this, "audio.m4a").writeText("x") }
        val stray = File(w.folder, "9-Nobody00000.m4a").apply { writeText("x") }
        val ytdlpCache = File(w.folder, "yt-dlp").apply { mkdirs() }
        val gone = w.database.writeBlocking { db -> YouTubeAudio.sweep(db, w.folder, now, Stamps.of(now)) }
        assertEquals(2, gone)
        assertFalse(old.exists())
        assertTrue(young.exists())
        assertFalse(part.exists())
        assertFalse(stray.exists())
        assertTrue(ytdlpCache.isDirectory)  // a folder of yt-dlp's own is never the sweep's
        w.database.read { db ->
            val first = Songs.byKey(db, "calla-lake/river-road")!!
            assertNull(first.audioPath)
            assertNull(first.audioMtime)
            assertNull(Records.load(db, first.id).audio)
            assertEquals("RiverRoad01", Records.load(db, first.id).video?.id)
            assertEquals(young.path, Songs.byKey(db, "calla-lake/lanterns")!!.audioPath)
        }
    }

    /** A file of the folder a song links that its record doesn't name (a record lost or rewritten) is no file kept
     * for ever: aged by its own time, it goes at three days, the song unlinked; a younger one stays. */
    @Test fun aFileTheSongLinksButItsRecordDoesntNameStillAgesOut() {
        val w = world()
        val old = downloaded(w, "River Road", Duration.ofHours(1))
        val young = downloaded(w, "Lanterns", Duration.ofHours(1))
        old.setLastModified(now.minus(Duration.ofDays(4)).toEpochMilli())
        young.setLastModified(now.minus(Duration.ofDays(1)).toEpochMilli())
        w.database.writeBlocking { db ->
            for (song in Songs.list(db)) Records.save(db, song.id, Record(video = Video("RiverRoad0${song.id}")))
        }
        val gone = w.database.writeBlocking { db -> YouTubeAudio.sweep(db, w.folder, now, Stamps.of(now)) }
        assertEquals(1, gone)
        assertFalse(old.exists())
        assertTrue(young.exists())
        w.database.read { db ->
            val first = Songs.byKey(db, "calla-lake/river-road")!!
            assertNull(first.audioPath)
            assertNull(first.audioMtime)
            assertEquals(young.path, Songs.byKey(db, "calla-lake/lanterns")!!.audioPath)
        }
    }

    @Test fun aRemovalDeletesTheSongsYouTubeAudioAndNothingOutsideItsFolder() {
        val w = world()
        val file = downloaded(w, "River Road", Duration.ofHours(1))
        val outside = File(tmp.newFolder(), "elsewhere.m4a").apply { writeText("keep") }
        w.database.writeBlocking { db ->
            val other = w.store.add(db, "Calla Lake", "Lanterns", now = Stamps.now())
            Records.save(db, other.id, Record(audio = outside.path))
        }
        w.database.writeBlocking { db -> w.store.remove(db, "calla-lake/river-road", Stamps.now()) }
        assertFalse(file.exists())
        w.database.writeBlocking { db -> w.store.remove(db, "calla-lake/lanterns", Stamps.now()) }
        assertTrue(outside.exists())
    }
}
