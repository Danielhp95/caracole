package io.github.danielhp95.caracole.server.page

import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.mirror.Gate
import io.github.danielhp95.caracole.mirror.Looked
import io.github.danielhp95.caracole.mirror.Mirror
import io.github.danielhp95.caracole.mirror.pageFor
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.boolean
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import org.junit.After
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import kotlin.test.assertEquals
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** The computer's cards, from the mirror's library page, made the phone's (MirrorPageData). */
class MirrorPageDataTest {
    @get:Rule val tmp = TemporaryFolder()

    private val database: Database by lazy { TestDb.fresh(tmp.newFolder("db")) }

    @After fun close() = database.close()

    private val now = "2026-11-03T12:00:00Z"

    // The computer's library: three songs, its ids its own.
    private val estopa = mirroredCard(10, "estopa/tu-calorro", "Estopa", "Tu Calorro")
    private val oasis = mirroredCard(11, "oasis/wonderwall", "Oasis", "Wonderwall", "review" to true)
    private val creep = mirroredCard(12, "radiohead/creep", "Radiohead", "Creep", "status" to "wanted")

    private fun mirrored(vararg sets: JsonObject, withCreep: Boolean = true) =
        MirrorPageData(mirrorOf(tmp.newFolder(), libraryPage(mirroredData(listOfNotNull(estopa, oasis, creep.takeIf { withCreep }),
                                                                           sets.toList()))))

    private fun songsOf(data: JsonObject) = data.getValue("songs").jsonArray.map { it.jsonObject }

    private fun read(data: MirrorPageData) = database.read { db -> data.data(db, now) }

    @Test
    fun `each card is re-identified to the phone's song of its identity, the others given negative ids`() {
        val wonderwall = addSong(database, "oasis/wonderwall", "Oasis", "Wonderwall", review = true)
        val calorro = addSong(database, "estopa/tu-calorro", "Estopa", "Tu Calorro")
        val songs = songsOf(read(mirrored()))
        assertEquals(listOf("estopa/tu-calorro", "oasis/wonderwall", "radiohead/creep"),
                     songs.map { it.getValue("identity").jsonPrimitive.content }, "the computer's cards, in its order")
        assertEquals(listOf(calorro, wonderwall, -1L), songs.map { it.getValue("id").jsonPrimitive.long })
        for ((made, card) in songs.zip(listOf(estopa, oasis, creep))) {
            assertEquals(card.keys.toList(), made.keys.toList(), "every field in its place")
            assertEquals(JsonObject(card - "id" - "status" - "review"), JsonObject(made - "id" - "status" - "review"))
        }
    }

    @Test
    fun `a card of a song the phone removed is left out until a sync settles it`() {
        addSong(database, "radiohead/creep", "Radiohead", "Creep")
        removeSong(database, "estopa/tu-calorro", "Estopa", "Tu Calorro")
        val songs = songsOf(read(mirrored()))
        assertEquals(listOf("oasis/wonderwall", "radiohead/creep"), songs.map { it.getValue("identity").jsonPrimitive.content })
        assertEquals(-1L, songs[0].getValue("id").jsonPrimitive.long, "the negative ids count the cards kept")
        database.read { db -> assertTrue(Songs.isRemoved(db, "estopa/tu-calorro")) }
    }

    @Test
    fun `a song's status and review are the phone's, ignored where the phone's overrides ignore it`() {
        addSong(database, "estopa/tu-calorro", "Estopa", "Tu Calorro", status = "wanted", review = true)
        addSong(database, "oasis/wonderwall", "Oasis", "Wonderwall", status = "found", review = true)
        database.writeBlocking { db ->
            db.execute("INSERT INTO phone_overrides (tbl, key, written, value) VALUES ('ignore', ?, ?, 'true')",
                       "oasis/wonderwall", "Oasis - Wonderwall")
        }
        val songs = songsOf(read(mirrored())).associateBy { it.getValue("identity").jsonPrimitive.content }
        val calorro = songs.getValue("estopa/tu-calorro")
        assertEquals("wanted" to true, calorro.getValue("status").jsonPrimitive.content to calorro.getValue("review").jsonPrimitive.boolean)
        val wonderwall = songs.getValue("oasis/wonderwall")
        assertEquals("ignored" to false,
                     wonderwall.getValue("status").jsonPrimitive.content to wonderwall.getValue("review").jsonPrimitive.boolean)
        assertEquals(JsonObject(creep - "id"), JsonObject(songs.getValue("radiohead/creep") - "id"),
                     "a card of no phone song keeps the computer's status")
    }

    @Test
    fun `what isn't a song's is taken as the computer's page has it, in its order`() {
        addSong(database, "estopa/tu-calorro", "Estopa", "Tu Calorro")
        val page = mirroredData(listOf(estopa, oasis, creep))
        val data = read(mirrored())
        assertEquals(page.keys.toList(), data.keys.toList())
        for (name in listOf("generated", "fold", "icons", "catalogue", "sites")) assertEquals(page.getValue(name), data.getValue(name), name)
    }

    @Test
    fun `a songbook's set names its songs by the page's ids, none for one left out or never there`() {
        val calorro = addSong(database, "estopa/tu-calorro", "Estopa", "Tu Calorro")
        removeSong(database, "oasis/wonderwall", "Oasis", "Wonderwall")
        val sets = arrayOf(
            obj("n" to 1, "entry" to "Estopa - Tu Calorro", "key" to "estopa/tu-calorro", "id" to 10, "missing" to false),
            obj("n" to 2, "entry" to "Radiohead - Creep", "key" to "radiohead/creep", "id" to 12, "missing" to false),
            obj("n" to 3, "entry" to "Oasis - Wonderwall", "key" to "oasis/wonderwall", "id" to 11, "missing" to false),
            obj("n" to 4, "entry" to "Nobody - Nothing", "key" to "nobody/nothing", "id" to null, "missing" to true),
        )
        val books = read(mirrored(*sets)).getValue("songbooks").jsonObject
        assertEquals(JsonNull, books.getValue("error"))
        val set = books.getValue("books").jsonArray.single().jsonObject.getValue("set").jsonArray.map { it.jsonObject }
        assertEquals(listOf(calorro.toString(), "-1", "null", "null"), set.map { it.getValue("id").toString() })
        for ((made, entry) in set.zip(sets)) assertEquals(JsonObject(entry - "id"), JsonObject(made - "id"))
    }

    @Test
    fun `cards are each phone song's card under its id`() {
        val calorro = addSong(database, "estopa/tu-calorro", "Estopa", "Tu Calorro", status = "wanted")
        val data = mirrored()
        val cards = database.read { db -> data.cards(db, listOfNotNull(Songs.byId(db, calorro))) }
        assertEquals(setOf(calorro), cards.keys)
        val card = cards.getValue(calorro)
        assertEquals(calorro, card.getValue("id").jsonPrimitive.long)
        assertEquals("wanted", card.getValue("status").jsonPrimitive.content)
        assertEquals(JsonObject(estopa - "id" - "status"), JsonObject(card - "id" - "status"))
    }

    @Test
    fun `the mirror's page is read once while it is the same`() {
        addSong(database, "estopa/tu-calorro", "Estopa", "Tu Calorro")
        val data = mirrored()
        val first = read(data)
        assertEquals(first, read(data))
        val blob = data.mirror!!.blobs.listFiles()!!.single()
        blob.writeBytes(libraryPage(mirroredData(emptyList())))  // changed under it, its entry the same: still the one read
        assertEquals(first, read(data))
    }

    @Test
    fun `a page whose data block can't be read is no data`() {
        for (page in listOf("<html>no block</html>", "<script type=\"application/json\" id=\"songs\">{not json</script>",
                            "<script type=\"application/json\" id=\"songs\">[1, 2]</script>",
                            "<script type=\"application/json\" id=\"songs\">{\"songs\": []}")) {
            assertNull(MirrorPageData.dataBlock(page.toByteArray()), page)
        }
        assertNull(MirrorPageData.dataBlock(byteArrayOf(0xff.toByte(), 0xfe.toByte())))
        val read = MirrorPageData.dataBlock(libraryPage(obj("songs" to listOf(obj("title" to "</script><!--")))))
        assertEquals("</script><!--", read!!.getValue("songs").jsonArray.single().jsonObject.getValue("title").jsonPrimitive.content)
    }

    // --- the cards of songs only the phone has ----------------------------------------------------------------

    @Test
    fun `a song only the phone has gets a minimal card, after the computer's`() {
        val mine = addSong(database, "sigur-ros/hoppipolla", "Sigur Rós", "Hoppípolla (Live)", status = "wanted",
                           added = "2026-11-02T00:00:00Z")
        keep(mine, "Sigur Rós/Hoppípolla", "tab.txt", "sheet.txt", "guitar-10.gp5", "guitar-2.gp5", "notes.md")
        val songs = songsOf(read(mirrored()))
        assertEquals(4, songs.size)
        val card = songs.last()
        assertEquals(mine, card.getValue("id").jsonPrimitive.long)
        assertEquals(listOf("id", "artist", "artists", "title", "display", "status", "review", "added", "key", "lyricsFrom",
                            "files", "source", "identity", "sortArtist", "sortTitle", "artistLetter", "titleLetter", "search",
                            "sites"), card.keys.toList())
        assertEquals("Hoppípolla", card.getValue("title").jsonPrimitive.content)
        assertEquals("sigur-ros/hoppipolla", card.getValue("identity").jsonPrimitive.content)
        assertEquals(JsonNull, card.getValue("key"))
        assertEquals("S" to "H", card.getValue("artistLetter").jsonPrimitive.content to card.getValue("titleLetter").jsonPrimitive.content)
        val files = card.getValue("files").jsonArray.map { it.jsonObject }
        assertEquals(listOf("sheet.txt", "guitar-2.gp5", "guitar-10.gp5", "tab.txt"),
                     files.map { it.getValue("name").jsonPrimitive.content }, "the line's order")
        assertEquals(obj("name" to "sheet.txt", "label" to "Sheet text", "href" to "Sigur%20R%C3%B3s/Hopp%C3%ADpolla/sheet.txt",
                         "primary" to true, "source" to null), files.first(), "the one its line opens")
        assertEquals(listOf(true, false, false, false), files.map { it.getValue("primary").jsonPrimitive.boolean })
        assertEquals(obj("name" to "guitar-2.gp5", "label" to "Guitar Pro 2", "href" to "Sigur%20R%C3%B3s/Hopp%C3%ADpolla/guitar-2.gp5",
                         "primary" to false, "source" to null, "download" to "Sigur Rós - Hoppípolla (2).gp5"), files[1])
    }

    @Test
    fun `a minimal card is library_page's card of the song with no key, origin or site (the vector's)`() {
        val cases = Corpus.json("web/library_page.json").getValue("minimal_cards").jsonArray.map { it.jsonObject }
        assertTrue(cases.size >= 4)
        val ids = ArrayList<Long>()
        for (case in cases) {
            val song = case.getValue("song").jsonObject
            fun text(name: String) = song.getValue(name).jsonPrimitive.content
            val id = addSong(database, text("key"), text("artist"), text("title"), status = text("status"),
                             review = song.getValue("review").jsonPrimitive.boolean, added = text("added_at"),
                             artists = song.getValue("artists").jsonArray.map { it.jsonPrimitive.content })
            ids.add(id)
            // where its lyrics came from: the Lyrics tile's link back (lyricsFrom)
            database.writeBlocking { db ->
                db.execute("UPDATE songs SET lyrics_status = ?, lyrics_json = ? WHERE id = ?", text("lyrics_status"),
                           song.getValue("lyrics_json").jsonPrimitive.contentOrNull, id)
            }
            for (file in case.getValue("files").jsonArray) {
                val (name, path) = file.jsonArray.map { it.jsonPrimitive.content }
                keepAt(id, name, path)
            }
            if (case.getValue("ignored").jsonPrimitive.boolean) {
                database.writeBlocking { db ->
                    db.execute("INSERT INTO phone_overrides (tbl, key, written, value) VALUES ('ignore', ?, ?, 'true')",
                               text("key"), "${text("artist")} - ${text("title")}")
                }
            }
        }
        val cards = database.read { db -> MirrorPageData(null).cards(db, ids.mapNotNull { Songs.byId(db, it) }) }
        for ((id, case) in ids.zip(cases)) {
            val expected = case.getValue("card").jsonObject
            assertEquals(expected.getValue("id").jsonPrimitive.long, id, "the phone's ids, in the vector's order")
            assertEquals(expected, cards.getValue(id), case.getValue("song").toString())
        }
    }

    @Test
    fun `with no mirror the page is an empty library, and the phone's songs`() {
        val data = database.read { db -> MirrorPageData(null).data(db, now) }
        assertEquals(listOf("generated", "fold", "songs", "icons", "catalogue", "colours", "noChip", "songbooks", "sites"),
                     data.keys.toList())
        assertEquals(now, data.getValue("generated").jsonPrimitive.content)
        val empty = Json.parseToJsonElement(
            javaClass.classLoader.getResourceAsStream(MirrorPageData.EMPTY)!!.use { it.readBytes().toString(Charsets.UTF_8) },
        ).jsonObject
        for (name in listOf("fold", "icons", "catalogue", "colours", "noChip", "songbooks")) {
            assertEquals(empty.getValue(name), data.getValue(name), name)
            assertEquals(empty.getValue(name).toString(), data.getValue(name).toString(), "$name in its order")
        }
        assertEquals(0, data.getValue("songs").jsonArray.size)
        assertEquals(0, data.getValue("sites").jsonArray.size)
        val books = data.getValue("songbooks").jsonObject
        assertEquals(listOf("books", "error", "keys", "modes", "capoMax", "instruments", "fileLabels"), books.keys.toList(),
                     "the Songbooks tab's menus, with no songbook")
        addSong(database, "estopa/tu-calorro", "Estopa", "Tu Calorro")
        val mirrorless = File(tmp.root, "never-synced")
        val songs = database.read { db -> MirrorPageData(Mirror(mirrorless)).data(db, now) }
        assertEquals(listOf("estopa/tu-calorro"), songsOf(songs).map { it.getValue("identity").jsonPrimitive.content })
    }

    @Test
    fun `the empty library's fold table is normalize_py's fold of the letters it transliterates`() {
        val fold = database.read { db -> MirrorPageData(null).data(db, now) }.getValue("fold").jsonObject
        assertEquals(MirrorPageData.TRANSLITERATED.map { it.toString() }, fold.keys.toList())
        for ((letter, folded) in fold) assertEquals(Normalize.fold(letter), folded.jsonPrimitive.content, letter)
    }

    @Test
    fun `a phone song's card holds what library_page writes of it`() {
        val mine = addSong(database, "song-dongye/banma-banma", "宋冬野", "斑马斑马")
        val card = database.read { db -> MirrorPageData(null).cards(db, listOfNotNull(Songs.byId(db, mine))) }.getValue(mine)
        assertEquals(CardText.sortKey("宋冬野"), card.getValue("sortArtist").jsonPrimitive.content)
        assertEquals("bmbm", card.getValue("initials").jsonPrimitive.content)
        assertEquals(CardText.haystack(listOf("宋冬野", "宋冬野", "斑马斑马", "宋冬野 - 斑马斑马")), card.getValue("search").jsonPrimitive.content)
        assertEquals(0, card.getValue("sites").jsonArray.size)
        assertEquals(JsonNull, card.getValue("source"), "no file, none it opens")
    }

    // --- the cards of songs taken from a file -------------------------------------------------------------------

    private val hoppipolla = mirroredCard(7, "sigur-ros/hoppipolla", "Sigur Rós", "Hoppípolla", "key" to "D",
                                          "files" to listOf(mapOf("name" to "sheet.html", "label" to "Sheet viewer",
                                                                  "href" to "Sigur%20R%C3%B3s/Hopp%C3%ADpolla/sheet.html")))
    private val sheetPath = "Sigur Rós/Hoppípolla/sheet.html"

    /** A file's pages taken into [mirror] as the layer [id]: its library page holding [cards], and the song's sheet. */
    private fun takeFile(mirror: Mirror, id: String, cards: List<JsonObject>, sheet: ByteArray = "<html>sheet</html>".toByteArray()) {
        val page = libraryPage(mirroredData(cards))
        val blobs = mapOf(sha256(page) to page, sha256(sheet) to sheet)
        fun entry(path: String, bytes: ByteArray, unit: String?) = obj(
            "path" to path, "url" to "/offline/x", "size" to bytes.size, "sha256" to sha256(bytes),
            "type" to "text/html; charset=utf-8", "headers" to emptyMap<String, String>(),
            *(if (unit == null) arrayOf<Pair<String, Any?>>() else arrayOf<Pair<String, Any?>>("unit" to unit, "digest" to "e".repeat(64))),
        )
        val manifest = obj("format" to 1, "start" to "index.html",
                           "files" to listOf(entry("index.html", page, null), entry(sheetPath, sheet, "song/sigur-ros/hoppipolla")))
        mirror.takeLayer(id, manifest.toString().toByteArray(), setOf("song/sigur-ros/hoppipolla")) { sha -> blobs[sha]?.inputStream() }
    }

    @Test
    fun `a song taken from a file has the file's card, with its sheet's link`() {
        val mine = addSong(database, "sigur-ros/hoppipolla", "Sigur Rós", "Hoppípolla", status = "wanted")
        val calorro = addSong(database, "estopa/tu-calorro", "Estopa", "Tu Calorro")
        val data = mirrored()
        val filesEstopa = mirroredCard(3, "estopa/tu-calorro", "Estopa", "Tu Calorro (the file's)")
        takeFile(data.mirror!!, "0123456789abcdef", listOf(hoppipolla, filesEstopa))

        val songs = songsOf(read(data))
        assertEquals(listOf("estopa/tu-calorro", "oasis/wonderwall", "radiohead/creep", "sigur-ros/hoppipolla"),
                     songs.map { it.getValue("identity").jsonPrimitive.content })
        assertEquals(JsonObject(estopa - "id"), JsonObject(songs[0] - "id"), "the computer's card first, where it has one")
        assertEquals(calorro, songs[0].getValue("id").jsonPrimitive.long)
        val card = songs.last()
        assertEquals(hoppipolla.keys.toList(), card.keys.toList(), "the file's card, every field in its place")
        assertEquals(JsonObject(hoppipolla - "id" - "status"), JsonObject(card - "id" - "status"))
        assertEquals(mine to "wanted", card.getValue("id").jsonPrimitive.long to card.getValue("status").jsonPrimitive.content,
                     "re-identified as the computer's are")
        val href = card.getValue("files").jsonArray.single().jsonObject.getValue("href").jsonPrimitive.content
        assertEquals("Sigur%20R%C3%B3s/Hopp%C3%ADpolla/sheet.html", href)
        val served = data.mirror.pageFor(sheetPath) { _, _ -> Gate.SERVE }
        assertTrue(served is Looked.Page, "its sheet's link is the file's page: $served")

        val cards = database.read { db -> data.cards(db, listOfNotNull(Songs.byId(db, mine))) }
        assertEquals(card, cards.getValue(mine), "a song's card alone is the same")
    }

    @Test
    fun `the newest file whose page holds the song gives its card, and with none it gets the minimal card`() {
        val mine = addSong(database, "sigur-ros/hoppipolla", "Sigur Rós", "Hoppípolla")
        val data = mirrored()
        val minimal = database.read { db -> data.cards(db, listOfNotNull(Songs.byId(db, mine))) }.getValue(mine)
        assertEquals(JsonNull, minimal.getValue("key"), "no layer yet: the minimal card")

        takeFile(data.mirror!!, "1111111111111111", listOf(hoppipolla))
        takeFile(data.mirror, "2222222222222222", listOf(mirroredCard(8, "sigur-ros/hoppipolla", "Sigur Rós", "Hoppípolla", "key" to "E")),
                 "<html>newer sheet</html>".toByteArray())
        assertEquals("E", songsOf(read(data)).last().getValue("key").jsonPrimitive.content, "the newest layer's")

        takeFile(data.mirror, "2222222222222222", listOf(mirroredCard(9, "radiohead/creep", "Radiohead", "Creep")))
        assertEquals("D", songsOf(read(data)).last().getValue("key").jsonPrimitive.content,
                     "the newest whose library page holds the song")
    }

    @Test
    fun `a file's card is read as untrusted, and one that isn't a card is the minimal card`() {
        val mine = addSong(database, "sigur-ros/hoppipolla", "Sigur Rós", "Hoppípolla")
        val data = mirrored()
        fun shown(vararg more: Pair<String, Any?>): JsonObject {
            takeFile(data.mirror!!, "0123456789abcdef", listOf(JsonObject(hoppipolla + obj(*more))))
            return database.read { db -> data.cards(db, listOfNotNull(Songs.byId(db, mine))) }.getValue(mine)
        }
        val evil = "https://megalobiz.com.evil.example/x"
        val kept = shown("lyricsFrom" to mapOf("source" to "megalobiz", "href" to evil), "evil" to "<script>",
                         "links" to listOf(mapOf("label" to "Chordify", "href" to "https://chordify.net/search/x")))
        assertEquals("D", kept.getValue("key").jsonPrimitive.content, "a card of the fields library_page writes: the file's")
        assertEquals(JsonNull, kept.getValue("lyricsFrom"), "where its lyrics link back to is the phone's own")
        assertTrue("evil" !in kept, "a field library_page never writes is left out")

        val minimal = mapOf(
            "its files a string" to arrayOf<Pair<String, Any?>>("files" to "sheet.html"),
            "a kept file at another site" to arrayOf<Pair<String, Any?>>(
                "files" to listOf(mapOf("name" to "sheet.html", "label" to "Sheet viewer", "href" to "https://evil.example/x"))),
            "a kept file at the server's root" to arrayOf<Pair<String, Any?>>(
                "files" to listOf(mapOf("name" to "sheet.html", "label" to "Sheet viewer", "href" to "/api/sync/export"))),
            "a script for a link" to arrayOf<Pair<String, Any?>>(
                "links" to listOf(mapOf("label" to "Chordify", "href" to "javascript:alert(1)"))),
            "a plain http link deep in it" to arrayOf<Pair<String, Any?>>(
                "youtube" to mapOf("text" to "x", "video" to mapOf("label" to "v", "href" to "http://evil.example/"))),
            "its review a string" to arrayOf<Pair<String, Any?>>("review" to "yes"),
            "its artists no list" to arrayOf<Pair<String, Any?>>("artists" to mapOf("0" to "x")),
            "another song's identity" to arrayOf<Pair<String, Any?>>("identity" to "radiohead/creep"),
        )
        for ((why, more) in minimal) {
            val card = shown(*more)
            assertEquals(JsonNull, card.getValue("key"), "$why: the minimal card")
            assertEquals(emptyList(), card.getValue("files").jsonArray.toList(), "$why: no file the phone hasn't got")
        }
    }

    @Test
    fun `a file's card is the song's only from a layer that keeps a page of it`() {
        val mine = addSong(database, "radiohead/creep", "Radiohead", "Creep")
        val data = mirrored(withCreep = false)
        takeFile(data.mirror!!, "0123456789abcdef", listOf(mirroredCard(9, "radiohead/creep", "Radiohead", "Creep", "key" to "E")))
        val card = database.read { db -> data.cards(db, listOfNotNull(Songs.byId(db, mine))) }.getValue(mine)
        assertEquals(JsonNull, card.getValue("key"), "its page isn't in the layer, so its card would open none: minimal")
    }

    /** [names] kept by the song [id] in its [folder], as a take leaves them: a version and a row of `files` each. */
    private fun keep(id: Long, folder: String, vararg names: String) {
        for (name in names) keepAt(id, name, "$folder/$name")
    }

    private fun keepAt(id: Long, name: String, path: String) = database.writeBlocking { db ->
        db.execute("INSERT INTO versions (provider, tab_id, song_id, slot, kind, url, fetched_at) VALUES ('ug', ?, ?, 'sheet', 'chords', 'u', ?)",
                   "$id/$name", id, now)
        db.execute("INSERT INTO files (version_id, song_id, name, path, sha256, kept_rank, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                   db.lastRowid(), id, name, path, "0".repeat(64), 1, now)
    }
}
