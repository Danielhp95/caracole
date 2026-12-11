package io.github.danielhp95.caracole.viewer.sheet

import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.testing.TestDb
import org.junit.After
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.nio.file.Files
import java.nio.file.StandardCopyOption
import java.nio.file.attribute.FileTime
import java.util.concurrent.TimeUnit
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNotEquals
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** KeyMemo: a sheet's key kept by what it is read from (its version's word, the version ids, its file's identity),
 * the same answer as a fresh estimate, and kept across the app's starts in `stateDir/cache/page/keys.json`. */
class KeyMemoTest {
    @get:Rule val folder = TemporaryFolder()

    @Before fun fresh() = KeyMemo.clear()
    @After fun after() = KeyMemo.clear()

    private fun library(block: (Db, File) -> Unit) {
        val dir = folder.newFolder()
        val lib = File(dir, "library")
        TestDb.fresh(dir).use { database: Database -> database.writeBlocking { db -> block(db, lib) } }
    }

    private var songs = 0

    /** A song with a human sheet: its version (UG's raw), sheet.json beside it of [content] and sheet.txt. */
    private fun keepSheet(db: Db, lib: File, raw: String, content: String?): Song {
        val n = ++songs
        val id = LibraryStore(lib).add(db, "A", "T$n", now = "2026-11-04T00:00:00Z").id
        val version = version(db, id, raw)
        File(lib, "A/T$n").mkdirs()
        if (content != null) File(lib, "A/T$n/sheet.json").writeText(doc(content))
        File(lib, "A/T$n/sheet.txt").writeText("Am F C G\n")
        for (name in listOf("sheet.json", "sheet.txt")) {
            db.execute("INSERT INTO files (version_id, song_id, name, path, sha256, kept_rank, created_at) " +
                       "VALUES (?, ?, ?, ?, '0', 1, '2026-11-04T00:00:00Z')", version, id, name, "A/T$n/$name")
        }
        return Song(id, File(lib, "A/T$n/sheet.json"))
    }

    /** A song with an auto sheet alone, its version's raw [raw] and its text [text]. */
    private fun keepAuto(db: Db, lib: File, text: String, raw: String = "{}"): Song {
        val n = ++songs
        val id = LibraryStore(lib).add(db, "A", "T$n", now = "2026-11-04T00:00:00Z").id
        val version = version(db, id, raw, provider = "auto")
        File(lib, "A/T$n").mkdirs()
        val file = File(lib, "A/T$n/${MusicKeys.AUTO_SHEET}")
        file.writeText(text)
        db.execute("INSERT INTO files (version_id, song_id, name, path, sha256, kept_rank, created_at) " +
                   "VALUES (?, ?, ?, ?, '0', 1, '2026-11-04T00:00:00Z')", version, id, MusicKeys.AUTO_SHEET,
                   "A/T$n/${MusicKeys.AUTO_SHEET}")
        return Song(id, file)
    }

    private var tabs = 0

    private fun version(db: Db, song: Long, raw: String, provider: String = "ug"): Long {
        db.execute("INSERT INTO versions (provider, tab_id, song_id, slot, kind, rating, votes, version, url, raw, fetched_at) " +
                   "VALUES (?, ?, ?, 'sheet', 'chords', 4.5, 10, 1, 'https://example.invalid/1', ?, '2026-11-04T00:00:00Z')",
                   provider, "${++tabs}", song, raw)
        return db.lastRowid()
    }

    private class Song(val id: Long, val file: File)

    private fun doc(content: String) = "{\"content\": \"" + content.replace("\n", "\\n") + "\"}"

    /** Chords that centre on A minor, read with a tab's "A" as A minor; and on A major, as A. */
    private val inAMinor = "[ch]Am[/ch] [ch]G[/ch] [ch]F[/ch] [ch]E[/ch]\n".repeat(4)
    private val inAMajor = "[ch]A[/ch] [ch]D[/ch] [ch]E[/ch] [ch]A[/ch]\n".repeat(4)
    private val inC = "[ch]C[/ch] [ch]F[/ch] [ch]G[/ch] [ch]C[/ch]\n".repeat(4)
    private val inG = "[ch]G[/ch] [ch]C[/ch] [ch]D[/ch] [ch]G[/ch]\n".repeat(4)

    private fun key(db: Db, lib: File, song: Song) = MusicKeys.songKey(db, lib, song.id)

    private fun mtime(file: File): FileTime = Files.getLastModifiedTime(file.toPath())

    /** [file] written again where it is (the same inode), its time put back to [time]. */
    private fun writeInPlace(file: File, text: String, time: FileTime) {
        Files.newOutputStream(file.toPath()).use { it.write(text.toByteArray()) } // truncated and written: one inode
        Files.setLastModifiedTime(file.toPath(), time)
    }

    /** [file] replaced by a new file of [text] renamed over it, as a sync or the fetch writes one; its time [time]. */
    private fun replace(file: File, text: String, time: FileTime? = null) {
        val next = File(file.parentFile, ".next")
        next.writeText(text)
        if (time != null) Files.setLastModifiedTime(next.toPath(), time)
        Files.move(next.toPath(), file.toPath(), StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE)
    }

    private fun inode(file: File): Any? =
        Files.readAttributes(file.toPath(), java.nio.file.attribute.BasicFileAttributes::class.java).fileKey()

    @Test fun aSheetsKeyIsEstimatedOnceUntilItsFileChanges() = library { db, lib ->
        val song = keepSheet(db, lib, "{\"tonality_name\": \"A\"}", inAMinor)
        val before = KeyMemo.computed()
        assertEquals(SongKey("A minor", "tab"), key(db, lib, song))
        assertEquals(SongKey("A minor", "tab"), key(db, lib, song))
        assertEquals(1, KeyMemo.computed() - before, "estimated once")
        replace(song.file, doc(inAMajor)) // the tab's "A" read with chords that say A major
        assertEquals(SongKey("A", "tab"), key(db, lib, song))
        assertEquals(2, KeyMemo.computed() - before)
        assertEquals(SongKey("A", "tab"), key(db, lib, song))
        assertEquals(2, KeyMemo.computed() - before)
    }

    @Test fun eachPartOfTheFilesIdentityCountsAlone() = library { db, lib ->
        val song = keepSheet(db, lib, "{}", inC)
        assertEquals(SongKey("C", "chords"), key(db, lib, song))
        val time = mtime(song.file)
        val inode = inode(song.file)

        // The size alone: written in place (one inode), its time put back.
        writeInPlace(song.file, doc(inG + "\n"), time)
        assertEquals(inode, inode(song.file))
        assertEquals(time, mtime(song.file))
        assertEquals(SongKey("G", "chords"), key(db, lib, song))

        // The time alone: the same size and inode, another time.
        val size = song.file.length()
        val later = FileTime.from(TimeUnit.NANOSECONDS.toSeconds(time.to(TimeUnit.NANOSECONDS)) + 60, TimeUnit.SECONDS)
        writeInPlace(song.file, doc(inC + "\n"), later)
        assertEquals(size, song.file.length())
        assertEquals(inode, inode(song.file))
        assertEquals(SongKey("C", "chords"), key(db, lib, song))

        // The file alone: another file of the same size and time renamed over it.
        replace(song.file, doc(inG + "\n"), later)
        assertNotEquals(inode, inode(song.file))
        assertEquals(size, song.file.length())
        assertEquals(later, mtime(song.file))
        assertEquals(SongKey("G", "chords"), key(db, lib, song))
    }

    @Test fun aSheetJsonThatAppearsAfterBeingMissingIsRead() = library { db, lib ->
        val song = keepSheet(db, lib, "{\"tonality_name\": \"A\"}", null)
        assertEquals(SongKey("A", "tab"), key(db, lib, song)) // no chords to tell: A as named
        song.file.writeText(doc(inAMinor))
        assertEquals(SongKey("A minor", "tab"), key(db, lib, song))
        song.file.delete()
        assertEquals(SongKey("A", "tab"), key(db, lib, song))
    }

    /** A file with no identity when its key is asked for (missing, or landing between the identity and the read, as
     * a sync's rows come before its file) gives a key that is never kept: the next asking reads it again. */
    @Test fun aKeyOfAFileWithNoIdentityIsNeverKept() = library { db, lib ->
        val sheet = keepSheet(db, lib, "{\"tonality_name\": \"A\"}", null)
        val auto = keepAuto(db, lib, "auto-generated\n\n$inG")
        auto.file.delete()
        val before = KeyMemo.computed()
        repeat(2) {
            assertEquals(SongKey("A", "tab"), key(db, lib, sheet))
            assertNull(key(db, lib, auto))
        }
        assertEquals(4, KeyMemo.computed() - before, "each asking read again")
        assertEquals(0, KeyMemo.size())
        assertFalse(KeyMemo.save(File(folder.root, "keys.json"), "v"), "nothing to save")
    }

    /** A file whose identity was read but whose bytes couldn't be (unreadable here; an I/O error) gives a key that is
     * never kept, so that a read that failed once isn't the answer until the file or the app changes. */
    @Test fun aKeyOfAFileThatCouldntBeReadIsNeverKept() = library { db, lib ->
        val sheet = keepSheet(db, lib, "{\"tonality_name\": \"A\"}", inAMinor)
        val auto = keepAuto(db, lib, "auto-generated\n\n$inG")
        val files = listOf(sheet.file, auto.file)
        try {
            for (file in files) assertTrue(file.setReadable(false, false))
            assertTrue(files.all { KeyMemo.identity(it) != null })
            assertEquals(SongKey("A", "tab"), key(db, lib, sheet)) // no markup read: A as named
            assertNull(key(db, lib, auto))
            assertEquals(0, KeyMemo.size(), "neither kept")
        } finally {
            for (file in files) file.setReadable(true, false)
        }
        assertEquals(SongKey("A minor", "tab"), key(db, lib, sheet))
        assertEquals(SongKey("G", "audio"), key(db, lib, auto))
        assertEquals(2, KeyMemo.size())
    }

    /** What a file read whole holds is kept, whatever it is: not JSON, a link in its place (never followed). */
    @Test fun aFileReadWholeIsKeptWhatItHolds() = library { db, lib ->
        val sheet = keepSheet(db, lib, "{\"tonality_name\": \"A\"}", inAMinor)
        sheet.file.writeText("{not json")
        assertEquals(SongKey("A", "tab"), key(db, lib, sheet))
        assertEquals(1, KeyMemo.size())
        sheet.file.delete()
        Files.createSymbolicLink(sheet.file.toPath(), File(folder.root, "elsewhere.json").also { it.writeText(doc(inAMinor)) }.toPath())
        assertEquals(SongKey("A", "tab"), key(db, lib, sheet))
        assertEquals(2, KeyMemo.size())
    }

    /** The song's key read afresh, the memo emptied first. */
    private fun fresh(db: Db, lib: File, song: Song): SongKey? {
        KeyMemo.clear()
        return key(db, lib, song)
    }

    @Test fun theVersionsWordAndIdsCountToo() = library { db, lib ->
        val song = keepSheet(db, lib, "{\"tonality_name\": \"A\"}", inAMinor)
        assertEquals(SongKey("A minor", "tab"), key(db, lib, song))
        // No word of the tab's, the files as they were: the key is estimated from the chords.
        db.execute("UPDATE versions SET raw = ? WHERE song_id = ?", "{}", song.id)
        val estimated = key(db, lib, song)
        assertEquals("chords", estimated?.source)
        assertEquals(fresh(db, lib, song), estimated)
        db.execute("UPDATE versions SET raw = ? WHERE song_id = ?", "{\"tonality_name\": \"A\"}", song.id)
        assertEquals(SongKey("A minor", "tab"), key(db, lib, song))
        // sheet.json of another version than the sheet's: its markup isn't the sheet's, and A is as named.
        val other = version(db, song.id, "{}")
        db.execute("UPDATE files SET version_id = ? WHERE song_id = ? AND name = 'sheet.json'", other, song.id)
        assertEquals(SongKey("A", "tab"), key(db, lib, song))
        // Both moved to a new version of the same word: read again, though it answers as the first did.
        val third = version(db, song.id, "{\"tonality_name\": \"A\"}")
        db.execute("UPDATE files SET version_id = ? WHERE song_id = ?", third, song.id)
        val before = KeyMemo.computed()
        assertEquals(SongKey("A minor", "tab"), key(db, lib, song))
        assertEquals(1, KeyMemo.computed() - before)
    }

    @Test fun anAutoSheetsEstimateIsKeptByItsFileAndVersion() = library { db, lib ->
        val song = keepAuto(db, lib, "auto-generated, unverified\n\n| $inG|\n")
        val before = KeyMemo.computed()
        assertEquals(SongKey("G", "audio"), key(db, lib, song))
        assertEquals(SongKey("G", "audio"), key(db, lib, song))
        assertEquals(1, KeyMemo.computed() - before)
        replace(song.file, "auto-generated, unverified\n\n| $inC|\n")
        assertEquals(SongKey("C", "audio"), key(db, lib, song))
        assertEquals(2, KeyMemo.computed() - before)
        val other = version(db, song.id, "{}", provider = "auto")
        db.execute("UPDATE files SET version_id = ? WHERE song_id = ?", other, song.id)
        assertEquals(SongKey("C", "audio"), key(db, lib, song))
        assertEquals(3, KeyMemo.computed() - before)
    }

    /** Over many sheets: the memo's answers are a fresh reading's, and stay so after some of their files change. */
    @Test fun theMemoAnswersAsAFreshReading() = library { db, lib ->
        val bodies = listOf(inAMinor, inAMajor, inC, inG, "no chords here\n")
        val raws = listOf("{}", "{\"tonality_name\": \"A\"}", "{\"tonality_name\": \"C\"}", "{\"tonality_name\": \"\"}")
        val all = ArrayList<Song>()
        for ((i, body) in bodies.withIndex()) for ((j, raw) in raws.withIndex()) {
            all += if ((i + j) % 3 == 0) keepAuto(db, lib, "auto-generated\n\n$body") else keepSheet(db, lib, raw, body)
        }
        fun fresh() = all.map { KeyMemo.clear(); key(db, lib, it) }
        fun kept() = all.map { key(db, lib, it) }

        val first = fresh()
        KeyMemo.clear()
        assertEquals(first, kept())
        assertEquals(first, kept())
        // Half the files written again with other chords, one version's word changed.
        for ((n, song) in all.withIndex()) if (n % 2 == 0) replace(song.file, if (song.file.name.endsWith(".json")) doc(inG) else inG)
        db.execute("UPDATE versions SET raw = ? WHERE song_id = ?", "{\"tonality_name\": \"D\"}", all[1].id)
        val memo = kept()
        val second = fresh()
        assertNotEquals(first, second, "the change moved some keys")
        assertEquals(second, memo)
    }

    @Test fun theFileRoundTripsUnderItsVersion() = library { db, lib ->
        val tab = keepSheet(db, lib, "{\"tonality_name\": \"A\"}", inAMinor)
        val none = keepSheet(db, lib, "{}", "no chords\n")
        val auto = keepAuto(db, lib, "auto-generated\n\n$inG")
        val answers = listOf(tab, none, auto).map { key(db, lib, it) }
        assertEquals(listOf(SongKey("A minor", "tab"), null, SongKey("G", "audio")), answers)
        val file = File(folder.root, "state/cache/page/keys.json")
        assertTrue(KeyMemo.save(file, "1.0.5"))
        assertEquals(listOf("keys.json"), file.parentFile.list()!!.toList(), "no temporary file left")

        KeyMemo.clear()
        assertEquals(0, KeyMemo.size())
        KeyMemo.load(file, "1.0.5")
        assertEquals(3, KeyMemo.size())
        val before = KeyMemo.computed()
        assertEquals(answers, listOf(tab, none, auto).map { key(db, lib, it) })
        assertEquals(0, KeyMemo.computed() - before, "every key read from the file, none estimated")
    }

    @Test fun anotherVersionOrAFileThatCantBeReadLoadsEmpty() = library { db, lib ->
        val song = keepSheet(db, lib, "{\"tonality_name\": \"A\"}", inAMinor)
        key(db, lib, song)
        val file = File(folder.root, "keys.json")
        assertTrue(KeyMemo.save(file, "1.0.5"))
        val good = file.readBytes()
        val text = good.toString(Charsets.UTF_8)

        fun loadsEmpty(why: String) {
            KeyMemo.clear()
            key(db, lib, song) // something in the memo, which a load replaces
            KeyMemo.load(file, "1.0.5")
            assertEquals(0, KeyMemo.size(), why)
            val before = KeyMemo.computed()
            assertEquals(SongKey("A minor", "tab"), key(db, lib, song), why)
            assertEquals(1, KeyMemo.computed() - before, why)
        }

        KeyMemo.clear()
        KeyMemo.load(file, "1.0.6")
        assertEquals(0, KeyMemo.size(), "another version's")
        for (cut in listOf(1, good.size / 2, good.size - 1)) {
            file.writeBytes(good.copyOf(cut))
            loadsEmpty("cut short at $cut")
        }
        for ((why, bytes) in listOf(
            "not JSON" to "{not json".toByteArray(),
            "not UTF-8" to byteArrayOf(0xFF.toByte(), 0xFE.toByte()) + good,
            "another format" to "[1, 2]".toByteArray(),
            "no version" to "{\"keys\": {}}".toByteArray(),
            "keys not an object" to "{\"version\": \"1.0.5\", \"keys\": []}".toByteArray(),
            "a source no key has" to text.replace("\"tab\"", "\"guess\"").toByteArray(),
            "a key not a string" to text.replace("\"A minor\"", "7").toByteArray(),
            "an entry not an object" to text.replace("{\"key\":\"A minor\",\"source\":\"tab\"}", "\"A minor\"").toByteArray(),
            "an entry with more" to text.replace("\"source\":\"tab\"", "\"source\":\"tab\",\"x\":1").toByteArray(),
            "nested too deep" to ("[".repeat(100_000) + "]".repeat(100_000)).toByteArray(),
        )) {
            file.writeBytes(bytes)
            loadsEmpty(why)
        }
        file.delete()
        loadsEmpty("missing")
        file.mkdirs()
        loadsEmpty("a folder")
        file.delete()
        Files.createSymbolicLink(file.toPath(), File(folder.root, "elsewhere.json").also { it.writeBytes(good) }.toPath())
        loadsEmpty("a link, never followed")
    }

    @Test fun aLoadSweepsTheTemporaryFilesAKilledSaveLeft() {
        val file = File(folder.root, "page/keys.json")
        file.parentFile.mkdirs()
        val left = File(file.parentFile, ".keys.json.0123abcd.tmp").apply { writeText("{\"version\": \"1.0") }
        val other = File(file.parentFile, ".other.json.0123abcd.tmp").apply { writeText("{}") }
        KeyMemo.load(file, "1.0.5")
        assertFalse(left.exists())
        assertTrue(other.exists(), "another file's alone")
    }

    @Test fun atMostSizeEntries() {
        assertEquals(8192, KeyMemo.SIZE)
        val before = KeyMemo.computed()
        for (n in 0..KeyMemo.SIZE) KeyMemo.get("song $n") { SongKey("C", "chords") }
        assertEquals(KeyMemo.SIZE, KeyMemo.size())
        assertEquals(KeyMemo.SIZE + 1L, KeyMemo.computed() - before)
        KeyMemo.get("song ${KeyMemo.SIZE}") { SongKey("D", "chords") } // the newest, kept
        assertEquals(KeyMemo.SIZE + 1L, KeyMemo.computed() - before)
        assertEquals(SongKey("D", "chords"), KeyMemo.get("song 0") { SongKey("D", "chords") }) // the oldest, dropped
        assertEquals(KeyMemo.SIZE + 2L, KeyMemo.computed() - before)

        val file = File(folder.root, "keys.json")
        assertTrue(KeyMemo.save(file, "v"))
        KeyMemo.clear()
        KeyMemo.load(file, "v")
        assertEquals(KeyMemo.SIZE, KeyMemo.size())
    }

    @Test fun saveWritesOnlyWhatIsNew() {
        val file = File(folder.root, "page/keys.json")
        assertFalse(KeyMemo.save(file, "v"), "nothing kept")
        assertFalse(file.exists())
        KeyMemo.get("one") { SongKey("C", "chords") }
        assertTrue(KeyMemo.save(file, "v"))
        assertFalse(KeyMemo.save(file, "v"), "nothing new since")
        KeyMemo.get("one") { error("kept") }
        assertFalse(KeyMemo.save(file, "v"), "a hit adds nothing")
        KeyMemo.clear()
        KeyMemo.load(file, "v")
        assertFalse(KeyMemo.save(file, "v"), "what a load read is no new entry")
        KeyMemo.get("two") { null }
        assertTrue(KeyMemo.save(file, "v"))
        KeyMemo.clear()
        KeyMemo.load(file, "v")
        assertEquals(2, KeyMemo.size())
        assertNull(KeyMemo.get("two") { error("kept") })
    }

    @Test fun aSaveThatCantWriteSaysSoAndWritesLater() {
        val blocked = File(folder.root, "page")
        blocked.writeText("a file where the folder goes")
        val file = File(blocked, "keys.json")
        KeyMemo.get("one") { SongKey("C", "chords") }
        assertFalse(KeyMemo.save(file, "v"))
        blocked.delete()
        assertTrue(KeyMemo.save(file, "v"), "what it couldn't write is still new")
    }

    /** A tab's word of "" is no missing word, nor a missing sheet.json's version one of no identity: each list of parts
     * one name. */
    @Test fun aNameTellsAMissingPartFromAnEmptyOne() {
        val names = listOf(
            KeyMemo.name("human", "1", "2", null, "i"), KeyMemo.name("human", "1", "2", "", "i"),
            KeyMemo.name("human", "1", null, "A", "i"), KeyMemo.name("human", "1", "2", "A", null),
            KeyMemo.name("human", "1", "2", "A", ""), KeyMemo.name("auto", "1", null), KeyMemo.name("auto", "1", ""),
        )
        assertEquals(names.size, names.toSet().size, names.toString())
    }

    @Test fun anIdentityIsTheFilesOwnNeverALinks() {
        val target = folder.newFile("target.json").apply { writeText("{}") }
        val link = File(folder.root, "link.json")
        Files.createSymbolicLink(link.toPath(), target.toPath())
        val mine = KeyMemo.identity(target)
        assertNotNull(mine)
        assertNotEquals(mine, KeyMemo.identity(link))
        assertNull(KeyMemo.identity(File(folder.root, "missing.json")))
        val nanos = mtime(target).to(TimeUnit.NANOSECONDS)
        assertTrue(mine.endsWith(":${target.length()}:$nanos"), mine)
    }
}
