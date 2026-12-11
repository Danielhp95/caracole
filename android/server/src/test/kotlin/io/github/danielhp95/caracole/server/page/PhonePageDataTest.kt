package io.github.danielhp95.caracole.server.page

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.keys.SafeName
import io.github.danielhp95.caracole.core.library.Kept
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.library.Versions
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Fixtures
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.core.sync.Units
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.server.files.LibraryFiles
import io.github.danielhp95.caracole.server.files.PhoneGate
import io.github.danielhp95.caracole.server.testing.replays.CardsReplay
import io.github.danielhp95.caracole.viewer.harmony.Colours
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import org.junit.After
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.time.Instant
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/** The library page's cards from the phone's own library (PhonePageData): library_page.song_cards' over the same
 * library, and the computer's pages of a song the phone holds as it did, from the mirror. */
class PhonePageDataTest {
    @get:Rule val tmp = TemporaryFolder()

    private val dir: File by lazy { tmp.newFolder("phone") }
    private val database: Database by lazy { TestDb.fresh(dir) }
    private val library: File by lazy { File(dir, "library").apply { mkdirs() } }

    @After fun close() = database.close()

    private val now = "2026-11-03T12:00:00Z"

    /** The corpus's full library, in the phone's database and folder. */
    private fun loadFull() {
        val fixture = Corpus.lines(CardsReplay.VECTOR).first { it["library"] == JsonPrimitive("full") && "fixture" in it }
        database.writeBlocking { db -> Fixtures.loadRecords(db, fixture.getValue("fixture").jsonArray.map { it.jsonObject }, library) }
    }

    private fun data(mirror: MirrorPageData = MirrorPageData(null), caracole: String = "0.9.9") =
        PhonePageData(mirror, LibraryStore(library), { PhoneConfig.DEFAULTS }, { Instant.parse(now) }, caracole)

    @Test
    fun `every card is library_page's of the same library`() {
        val misses = Misses(CardsReplay.VECTOR)
        CardsReplay.replay(misses)
        assertTrue(misses.checked >= 10, "${misses.checked} records checked")
        misses.assertNone()
    }

    @Test
    fun `a card's members are in _song's order, then what is added to it`() {
        loadFull()
        val cards = database.read { db -> data().data(db, now) }.getValue("songs").jsonArray.map { it.jsonObject }
        val hotel = cards.first { it.getValue("title").jsonPrimitive.content == "Hotel California" }
        assertEquals(SONG + listOf("initials", "sites", "progressions", "colours", "colourParts", "partCount"), hotel.keys.toList())
        val review = cards.first { it.getValue("artist").jsonPrimitive.content == "Soda Stereo" }
        assertEquals(SONG + listOf("initials", "candidates", "sites", "progressions", "colours"), review.keys.toList())
        val zebra = cards.first { it.getValue("artist").jsonPrimitive.content == "宋冬野" }
        assertEquals(SONG + listOf("initials", "sites", "progressions", "colours", "colourParts", "partCount", "hanzi"),
                     zebra.keys.toList())
        val file = hotel.getValue("files").jsonArray.map { it.jsonObject }.first { it.getValue("name").jsonPrimitive.content == "guitar-1.gp5" }
        assertEquals(listOf("name", "label", "href", "primary", "source", "guitarPage", "download"), file.keys.toList())
    }

    @Test
    fun `the page's data is the mirror's but its songs, every song's card the phone's`() {
        loadFull()
        val made = database.read { db -> data().data(db, now) }
        assertEquals(listOf("generated", "caracole", "fold", "songs", "icons", "catalogue", "colours", "noChip", "songbooks",
                            "sites"), made.keys.toList())
        val ids = made.getValue("songs").jsonArray.map { it.jsonObject.getValue("id").jsonPrimitive.long }
        assertEquals(database.read { db -> Songs.list(db).map { it.id } }, ids, "Songs.list's order")
    }

    @Test
    fun `a song's card links the computer's pages of it while the phone holds it as the computer did`() {
        loadFull()
        val song = database.read { db -> Songs.list(db).first { it.title == "Over the Rainbow" } }
        val folder = "Israel Kamakawiwo'ole/Over the Rainbow"
        val unit = "song/${song.key}"
        // The phone's folder holds the kept sheet alone; the mirror the computer's viewer and PDF of it.
        for (name in listOf("sheet.html", "sheet.pdf", "sheet.cho")) File(library, "$folder/$name").delete()
        val now = database.read { db -> Units.digestOf(db, unit) }!!
        val page = "<!doctype html><title>x</title>".toByteArray()
        fun card(digest: String?): Pair<JsonObject, LibraryFiles> {
            val mirror = mirrorWith(tmp.newFolder(), listOf(MirroredFile("$folder/sheet.html", page, unit, digest),
                                                            MirroredFile("$folder/sheet.pdf", PDF, unit, digest, PDF_TYPE)))
            val files = LibraryFiles(library, mirror, PhoneGate(database), database)
            return database.read { db -> data(MirrorPageData(mirror)).cards(db, listOf(song)).getValue(song.id) } to files
        }
        fun primary(card: JsonObject) = names(card).first { (_, primary) -> primary }.first

        val (listed, files) = card(now)
        assertEquals("sheet.html", primary(listed), "the mirror's page, at the digest the phone holds")
        assertEquals(setOf("sheet.html", "sheet.pdf", "sheet.txt"), names(listed).map { it.first }.toSet())
        for (name in listOf("sheet.html", "sheet.pdf")) {
            assertEquals(200, files.serve("/$folder/$name")?.status, "$name, which the card links, is served")
        }
        val (changed, gated) = card("2".repeat(64))
        assertEquals("sheet.txt", primary(changed), "changed on the phone since: its own sheet")
        assertEquals(listOf("sheet.txt"), names(changed).map { it.first }, "no page of the computer's it won't serve")
        assertEquals(409, gated.serve("/$folder/sheet.html")?.status)
        assertEquals("sheet.txt", primary(card(null).first), "a page of no digest is no page of the unit now")
    }

    @Test
    fun `a page a file's layer keeps of the song is linked as the mirror serves it`() {
        loadFull()
        val song = database.read { db -> Songs.list(db).first { it.title == "Over the Rainbow" } }
        val folder = "Israel Kamakawiwo'ole/Over the Rainbow"
        val unit = "song/${song.key}"
        for (name in listOf("sheet.html", "sheet.pdf", "sheet.cho")) File(library, "$folder/$name").delete()
        val now = database.read { db -> Units.digestOf(db, unit) }!!
        val mirror = mirrorWith(tmp.newFolder(), emptyList())
        val page = "<!doctype html><title>the file's</title>".toByteArray()
        val start = "<!doctype html><title>its library</title>".toByteArray()
        val pages = listOf(MirroredFile("index.html", start, null, null), MirroredFile("$folder/sheet.html", page, unit, now))
        val blobs = pages.associate { sha256(it.bytes) to it.bytes }
        mirror.takeLayer("0123456789abcdef", manifest(pages).toByteArray(), setOf(unit)) { sha ->
            blobs[sha]?.inputStream()
        }
        val card = database.read { db -> data(MirrorPageData(mirror)).cards(db, listOf(song)).getValue(song.id) }
        assertEquals("sheet.html", names(card).first { it.second }.first)
        assertEquals(200, LibraryFiles(library, mirror, PhoneGate(database), database).serve("/$folder/sheet.html")?.status)
    }

    @Test(timeout = 120_000)
    fun `a page built inside a read reads nothing more through the database, one reader enough`() {
        val one = Database(File(dir, "one.sqlite"), readers = 1)
        try {
            val fixture = Corpus.lines(CardsReplay.VECTOR).first { it["library"] == JsonPrimitive("full") && "fixture" in it }
            one.writeBlocking { db -> Fixtures.loadRecords(db, fixture.getValue("fixture").jsonArray.map { it.jsonObject }, library) }
            val song = one.read { db -> Songs.list(db).first { it.title == "Over the Rainbow" } }
            val unit = "song/${song.key}"
            val digest = one.read { db -> Units.digestOf(db, unit) }
            val folder = "Israel Kamakawiwo'ole/Over the Rainbow"
            val mirror = mirrorWith(tmp.newFolder(), listOf(MirroredFile("$folder/sheet.html", PDF, unit, digest)))
            val cards = PhonePageData(MirrorPageData(mirror), LibraryStore(library))  // its settings PhoneConfig.read's
            val made = one.read { db -> cards.data(db, now) }
            assertTrue(made.getValue("songs").jsonArray.isNotEmpty())
            one.read { db -> cards.cards(db, listOf(song)) }
            one.read { db -> cards.results(db, listOf(song)) }
        } finally {
            one.close()
        }
    }

    @Test
    fun `a song the computer listed as the phone holds it says what no sync carries as the computer's card does`() {
        loadFull()
        val computer = Corpus.lines(CardsReplay.VECTOR).first {
            it["fn"] == JsonPrimitive(CardsReplay.SONG_CARDS) && it["library"] == JsonPrimitive("full") &&
                it["now"] == JsonPrimitive(now) && it["songs"] == JsonNull &&
                it.getValue("config").jsonObject.getValue("off").jsonArray.isEmpty()
        }.getValue("out").jsonArray.map { it.jsonObject }
        // A sync carries none of these: the phone that took the songs has none of them.
        database.writeBlocking { db ->
            db.execute("DELETE FROM kv WHERE key GLOB 'render:export:*' OR key GLOB 'render:[0-9]*' AND key NOT GLOB " +
                           "'render:*:*' OR key GLOB '*tabs:checked:*' OR key GLOB 'ug:artist_page_checked:*' OR " +
                           "key GLOB 'ug:blocked:*'")
            db.execute("UPDATE songs SET audio_path = NULL")
        }
        val songs = database.read { db -> Songs.list(db) }
        fun made(cards: List<JsonObject> = computer, digests: (String) -> String?): Map<Long, JsonObject> {
            val listed = cards.flatMap { card ->
                val song = songs.first { it.key == card.getValue("identity").jsonPrimitive.content }
                val unit = "song/${song.key}"
                val (artist, title) = SafeName.songFolder(song.artist, song.title)
                card.getValue("files").jsonArray.map { file ->
                    val name = file.jsonObject.getValue("name").jsonPrimitive.content
                    val bytes = File(library, "$artist/$title/$name").takeIf { it.isFile }?.readBytes() ?: PDF
                    MirroredFile("$artist/$title/$name", bytes, unit, digests(unit), if (name.endsWith(".pdf")) PDF_TYPE else HTML)
                }
            }
            val mirror = mirrorWith(tmp.newFolder(), listed, libraryPage(mirroredData(cards)))
            return database.read { db -> data(MirrorPageData(mirror)).cards(db, songs) }
        }
        val held = made { unit -> database.read { db -> Units.digestOf(db, unit) } }
        val withFiles = computer.filter { it.getValue("files").jsonArray.isNotEmpty() }
        assertTrue(withFiles.size >= 6)
        for (card in withFiles) {
            assertEquals(card, held.getValue(card.getValue("id").jsonPrimitive.long), "${card["title"]}: the computer's")
        }
        // What came of the computer's card: Queen's PDF moved 5 up, Hotel California's PDF exports.
        val queen = computer.first { it.getValue("artist").jsonPrimitive.content == "Queen" }
        assertEquals(JsonPrimitive(5), queen.getValue("transpose"))
        assertTrue(withFiles.any { c -> c.getValue("files").jsonArray.any { "version" in it.jsonObject } })
        // Changed on the phone since the computer listed it: the phone's own card, its PDF moved by nothing it knows.
        val moved = made { "f".repeat(64) }
        assertEquals(JsonPrimitive(0), moved.getValue(queen.getValue("id").jsonPrimitive.long).getValue("transpose"))
        // A song the phone holds with no record of what it plays: its card's progressions, colours and parts are the
        // computer's card's, and a card the computer gave none of them has none.
        assertTrue(withFiles.any { "colourParts" in it && "partCount" in it })
        assertTrue(withFiles.any { "colourParts" !in it && "partCount" !in it })
        val records = database.read { db ->
            db.query("SELECT key, value FROM kv WHERE key GLOB 'render:progressions:*'") { it.text(0)!! to it.text(1)!! }
        }
        database.writeBlocking { db -> db.execute("DELETE FROM kv WHERE key GLOB 'render:progressions:*'") }
        val unread = made { unit -> database.read { db -> Units.digestOf(db, unit) } }
        for (card in withFiles) {
            assertEquals(card, unread.getValue(card.getValue("id").jsonPrimitive.long), "${card["title"]}: the computer's")
        }
        // The computer's count of parts is taken as an integer alone: a string, a fraction, a boolean or null is none.
        val counted = withFiles.first { "partCount" in it }
        val countedId = counted.getValue("id").jsonPrimitive.long
        for (odd in listOf(JsonPrimitive("2"), JsonPrimitive(2.5), JsonPrimitive(true), JsonNull)) {
            val cards = computer.map { if (it == counted) JsonObject(it + ("partCount" to odd)) else it }
            val phone = made(cards) { unit -> database.read { db -> Units.digestOf(db, unit) } }.getValue(countedId)
            assertTrue("partCount" !in phone, "$odd: $phone")
            assertEquals(counted.getValue("colourParts"), phone.getValue("colourParts"), "$odd")
        }
        // A record of the phone's an older caracole wrote (no part in it): its progressions are the phone's, their parts
        // none, and so none of the computer's parts beside them.
        database.writeBlocking { db ->
            for ((key, value) in records) db.kvSet(key, value.replace(Regex("\"at\": [0-9]+, \"part\": \"[^\"]*\", "), ""))
        }
        val older = made { unit -> database.read { db -> Units.digestOf(db, unit) } }
        val coloured = withFiles.filter { "colourParts" in it }
        assertTrue(coloured.isNotEmpty())
        for (card in coloured) {
            val phone = older.getValue(card.getValue("id").jsonPrimitive.long)
            assertTrue(phone.getValue("progressions").jsonArray.all { it.jsonObject["parts"] == JsonArray(emptyList()) }, "$phone")
            assertTrue("colourParts" !in phone && "partCount" !in phone, "${card["title"]}: $phone")
        }
    }

    @Test
    fun `a chords-only sheet the phone made has the card and the server member that say where its words are heard`() {
        // As AudioRunner keeps it: the auto version, its sheet (auto).txt, and every lyrics site having missed it.
        val store = LibraryStore(library)
        val id = database.writeBlocking { db ->
            val song = store.add(db, "Calla Lake", "River Road", now = now)
            Versions.updateSong(db, song.id, mapOf("lyrics_status" to "missing"))
            val version = Versions.upsert(db, "auto", song.id.toString(), song.id, "sheet", "auto", 0.0, 0, 1, null,
                                          "file:///audio.m4a", JsonObject(emptyMap()), now)
            Kept.keepFile(db, store, Songs.byId(db, song.id)!!, version, Versions.SHEET_FILE_NAMES[1],
                          "[Am]River [F]road\n".toByteArray(), 1, now)
            song.id
        }
        val made = database.read { db -> data().data(db, now) }
        val card = made.getValue("songs").jsonArray.map { it.jsonObject }.single { it.getValue("id").jsonPrimitive.long == id }
        // library.js's hint: an auto sheet, no lyrics found, and server.transcribe not ok, its why the line it shows.
        assertEquals(JsonPrimitive(true), card.getValue("auto"))
        assertEquals(JsonPrimitive("missing"), card.getValue("lyrics"))
        val transcribe = LibraryPage(LibraryAssets.load()).withServer(made, ServerControls("tok"))
            .getValue("server").jsonObject.getValue("transcribe").jsonObject
        assertEquals(JsonPrimitive(false), transcribe.getValue("ok"))
        assertEquals(JsonPrimitive("No lyrics site has its words. The computer hears them from its own audio of this song."),
                     transcribe.getValue("why"))
        assertEquals(JsonPrimitive(LibraryPage.TRANSCRIBE_PROBLEM), transcribe.getValue("why"))
    }

    @Test
    fun `the page names the phone's caracole, never the computer's that wrote the mirror's page`() {
        // The page's foot says which caracole wrote it ("Updated by caracole 0.9.9 · …"): on the phone, the app.
        assertEquals(JsonPrimitive("0.9.9"), database.read { db -> data().data(db, now) }["caracole"])
        val computers = JsonObject(mirroredData(emptyList()) + ("caracole" to JsonPrimitive("0.1.0")))
        for (written in listOf(computers, mirroredData(emptyList()))) {  // a computer's page, and an older one's
            val mirror = MirrorPageData(mirrorOf(tmp.newFolder(), libraryPage(written)))
            val made = database.read { db -> data(mirror, caracole = "1.2.3").data(db, now) }
            assertEquals(JsonPrimitive("1.2.3"), made["caracole"])
            assertEquals(listOf("generated", "caracole"), made.keys.take(2))
        }
    }

    @Test
    fun `the page's colours are the app's own, and an older computer's card shows no chips`() {
        loadFull()
        val own = database.read { db -> data().data(db, now) }
        val chips = own.getValue("colours").jsonObject
        assertEquals(Colours.CHIPS, chips.keys.toList())
        assertEquals(Colours.COLOURS.map { it.id }.filter { it !in Colours.CHIPS }, own.getValue("noChip").jsonObject.keys.toList())
        // An older computer's page (no colours, its card of a song the phone hasn't got none), and a newer one's (its
        // own tables): the page's tables are the app's, as its cards' colours are its own records'.
        val older = mirroredCard(99, "beck/loser", "Beck", "Loser")
        val newer = JsonObject(mirroredData(listOf(older)) + ("colours" to obj("axis" to mapOf("name" to "x", "heard_as" to "y"))) +
                               ("noChip" to obj()))
        for (written in listOf(mirroredData(listOf(older)), newer)) {
            val mirror = MirrorPageData(mirrorOf(tmp.newFolder(), libraryPage(written)))
            val made = database.read { db -> data(mirror).data(db, now) }
            assertEquals(listOf("catalogue", "colours", "noChip"), made.keys.toList().let { it.subList(it.indexOf("catalogue"), it.indexOf("catalogue") + 3) })
            assertEquals(own.getValue("colours"), made.getValue("colours"))
            assertEquals(own.getValue("noChip"), made.getValue("noChip"))
            val theirs = made.getValue("songs").jsonArray.map { it.jsonObject }.last()
            assertEquals("beck/loser" to null, theirs.getValue("identity").jsonPrimitive.content to theirs["colours"])
        }
        // A song of the phone's with no record of what it plays: no colours (the computer's card, none here).
        val song = database.read { db -> Songs.list(db).first { it.title == "Hotel California" } }
        database.writeBlocking { db -> db.kvDelete("render:progressions:${song.id}") }
        val card = database.read { db -> data().cards(db, listOf(song)).getValue(song.id) }
        assertEquals(JsonArray(emptyList()), card.getValue("colours"))
    }

    @Test
    fun `the page's version is the app's without the debug build's suffix`() {
        assertEquals("0.9.9", PhonePageData.shownVersion("0.9.9"))
        assertEquals("0.9.9", PhonePageData.shownVersion("0.9.9-debug+abc1234"))
        assertEquals("0.9.9", PhonePageData.shownVersion("0.9.9-debug"))
    }

    @Test
    fun `the mirror's cards of songs the phone hasn't got come after the phone's`() {
        loadFull()
        val theirs = mirroredCard(99, "beck/loser", "Beck", "Loser")
        val mirror = MirrorPageData(mirrorOf(tmp.newFolder(), libraryPage(mirroredData(listOf(theirs)))))
        val songs = database.read { db -> data(mirror).data(db, now) }.getValue("songs").jsonArray.map { it.jsonObject }
        assertEquals(-1L, songs.last().getValue("id").jsonPrimitive.long)
        assertEquals("beck/loser", songs.last().getValue("identity").jsonPrimitive.content)
        assertTrue(songs.dropLast(1).all { it.getValue("id").jsonPrimitive.long > 0 })
        assertEquals(JsonArray(listOf(JsonPrimitive("Beck"))), songs.last().getValue("artists"))
    }

    /** Each file a card lists, by name, with whether its line opens it. */
    private fun names(card: JsonObject): List<Pair<String, Boolean>> = card.getValue("files").jsonArray.map {
        val f = it.jsonObject
        f.getValue("name").jsonPrimitive.content to (f.getValue("primary") == JsonPrimitive(true))
    }

    /** A file the mirror lists, of a unit at a digest (none: a file of no unit's digest), of a type. */
    private class MirroredFile(val path: String, val bytes: ByteArray, val unit: String?, val digest: String?,
                               val type: String = HTML)

    /** A list of pages as `GET /api/offline` gives it, [files] in it, the first its start page. */
    private fun manifest(files: List<MirroredFile>): String = files.withIndex().joinToString(", ",
        """{"format": 1, "start": "${files.first().path}", "files": [""", "]}") { (i, f) ->
        val unit = if (f.unit == null) "" else """, "unit": ${JsonPrimitive(f.unit)}""" +
            (f.digest?.let { """, "digest": "$it"""" } ?: "")
        """{"path": ${JsonPrimitive(f.path)}, "url": "/offline/file-$i", "size": ${f.bytes.size}, """ +
            """"sha256": "${sha256(f.bytes)}", "type": "${f.type}", "headers": {}$unit}"""
    }

    /** A mirror in [dir] holding [files] as a sync leaves them, with [start] its library page. */
    private fun mirrorWith(dir: File, files: List<MirroredFile>,
                           start: ByteArray = "<!doctype html><title>caracole</title>".toByteArray()):
        io.github.danielhp95.caracole.mirror.Mirror {
        val mirror = io.github.danielhp95.caracole.mirror.Mirror(dir)
        mirror.blobs.mkdirs()
        val all = listOf(MirroredFile("index.html", start, null, null)) + files
        for (f in all) File(mirror.blobs, sha256(f.bytes)).writeBytes(f.bytes)
        mirror.manifestFile.writeText(manifest(all))
        mirror.reload()
        return mirror
    }

    private companion object {
        const val HTML = "text/html; charset=utf-8"
        const val PDF_TYPE = "application/pdf"
        val PDF = "%PDF-1.4 x".toByteArray()

        /** library_page._song's members, in its order (initials, for a title of more than one word, last). */
        val SONG = listOf(
            "id", "artist", "artists", "title", "display", "status", "review", "added", "key", "key_source", "transpose",
            "lyrics", "lyricsFrom", "auto", "files", "instruments", "versions", "autoSheet", "autoAudio", "source",
            "museScore",
            "links", "buy", "youtube", "youtubeSheet", "lacuerda", "lacuerdaVersions", "lacuerdaSheet", "identity",
            "sortArtist", "sortTitle", "artistLetter", "titleLetter", "search",
        )
    }
}
