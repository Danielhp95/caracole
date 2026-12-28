package io.github.danielhp95.caracole.server.page

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.keys.SafeName
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.library.Overrides
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.mirror.Gate
import io.github.danielhp95.caracole.mirror.Looked
import io.github.danielhp95.caracole.mirror.Mirror
import io.github.danielhp95.caracole.mirror.UnitGate
import io.github.danielhp95.caracole.mirror.pageFor
import io.github.danielhp95.caracole.server.files.ComputersRecordings
import io.github.danielhp95.caracole.server.files.PhoneGate
import io.github.danielhp95.caracole.server.page.internal.cards.Cards
import io.github.danielhp95.caracole.core.sync.SyncEngine
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.io.File
import java.time.Instant
import java.time.temporal.ChronoUnit

/**
 * The library page's data and cards from the phone's own library (library_page.song_cards; lane library-cards): every
 * song's card made by the phone as the computer makes it of the same library (internal/cards' [Cards]), in place of
 * the mirror's cards re-identified and the minimal ones; its Sites tab's data the phone's own ([SitesTab] over the
 * phone's records and its own cards, never the computer's mirrored numbers and cooldowns, with or without a mirror;
 * its colours' tables the app's own, `colours` and `noChip`, as its cards' colours are its own records';
 * [youtubeProblem]: why YouTube is no route on this phone, Phone.youtubeProblem's reasons); its icons, its catalogue,
 * its fold table, its generated time and its songbooks still the mirror's ([MirrorPageData.mirrored]), and the
 * mirror's cards of songs the phone hasn't got (their negative ids) after the phone's. With no mirror, the page's data
 * is library_page.build_library_page's of the same library but its `sites` (vectors/web/cards_full.jsonl's).
 *
 * A song's folder holds what the phone keeps and the pages it made; beside them a card links the files of its folder
 * the mirror serves now, as LibraryFiles serves them: those `Mirror.pageFor` answers with a page under the phone's
 * gate (PhoneGate's rule, read through the caller's [Db]): the computer's, at the digest the phone holds the unit at,
 * else a `.caracole` file's layer's. A song the computer's library page has a card of and whose unit the computer
 * listed a file of at that digest is held as the computer holds it, so what no sync carries is said as the computer's
 * card says it (Cards' docstring).
 *
 * [config] is read through the caller's [Db] (PhoneConfig.read on the phone), never a read of its own: every caller
 * builds its cards inside a read or a write it holds. [clock] is the buy list's time for [cards] (fetch_due's ages),
 * as /jobs.json's card is made now. [caracole]: the version of the caracole that writes the page, the data's
 * `caracole` beside its `generated` (build_library_page's), which the page's foot names ("Updated by caracole 0.9.9 ·
 * …"): the app's ([shownVersion]), never the computer's that wrote the mirror's page. [recordings]: the computer's
 * recordings the phone can play, which a song with none of its own shows. [givenLength]: how long a file you gave the
 * phone is, in seconds (Recordings.lengthOf).
 */
class PhonePageData(val mirror: MirrorPageData, val store: LibraryStore,
                    val config: (Db) -> PhoneConfig = { db -> PhoneConfig.read(db) },
                    val clock: () -> Instant = { Instant.now() },
                    val caracole: String = SyncEngine.CARACOLE,
                    val youtubeProblem: (PhoneConfig) -> String? = { null },
                    private val recordings: ComputersRecordings? = null,
                    private val givenLength: (File) -> Double? = { null }) : PageData, SongCards {
    /** The Sites tab's data, the phone's own (its counts of the tables read from sitemaps kept between pages). */
    private val sites = SitesTab()

    /** Drop what is kept in memory between pages, as a new process starts without it: the mirror's pages parsed and
     * the Sites tab's counts (Phone.forgetPages). */
    fun forget() {
        mirror.forget()
        sites.forget()
    }

    override fun data(db: Db, now: String): JsonObject {
        val base = mirror.mirrored(db, now)
        val at = runCatching { Instant.parse(now) }.getOrElse { clock() }.truncatedTo(ChronoUnit.SECONDS)
        val mine = made(db, now = at).cards(Songs.list(db), only = false)
        val theirs = (base["songs"] as? JsonArray).orEmpty()
        val cfg = config(db)
        val out = LinkedHashMap<String, JsonElement>()
        for ((name, value) in base) {
            if (name == VERSION || name in COLOURS) continue  // the computer's, which wrote the mirror's page
            out[name] = when (name) {
                "songs" -> JsonArray(mine + theirs)
                // The phone's own, never the computer's mirrored numbers and cooldowns.
                "sites" -> sites.data(db, cfg, mine, at, youtubeProblem(cfg))
                else -> value
            }
            if (name == "generated") out[VERSION] = JsonPrimitive(caracole)
            if (name == "catalogue") for (table in COLOURS) out[table] = MirrorPageData.own(table)
        }
        out.putIfAbsent(VERSION, JsonPrimitive(caracole))
        for (table in COLOURS) out.putIfAbsent(table, MirrorPageData.own(table))
        if ("sites" !in out) out["sites"] = sites.data(db, cfg, mine, at, youtubeProblem(cfg))
        return JsonObject(out)
    }

    override fun cards(db: Db, songs: List<SongRow>): Map<Long, JsonObject> {
        val made = made(db, now = clock().truncatedTo(ChronoUnit.SECONDS)).cards(songs, only = true)
        return songs.zip(made).associate { (song, card) -> song.id to card }
    }

    /** library_page.result_cards of [songs], /api/search's rows' (Cards.results). */
    override fun results(db: Db, songs: List<SongRow>): Map<Long, JsonObject> =
        made(db, now = clock().truncatedTo(ChronoUnit.SECONDS)).results(songs)

    private fun made(db: Db, now: Instant): Cards {
        val served = Served(db, mirror.mirror)
        val computers = mirror.computerCards()
        val theirs = recordings?.now(db)
        return Cards(db, store.libraryDir, config(db), Overrides.read(db), now,
                     names = { song -> Cards.folderNames(store.libraryDir, song) + served.names(song) },
                     computers = { song -> computers[song.key]?.takeIf { served.asListed(song) } },
                     recordings = { song -> theirs?.invoke(song)?.let { recordings.card(song, it) } },
                     givenLength = givenLength)
    }

    /**
     * What the mirror serves of each song's folder, read once for a build through [db]: the paths its lists name in
     * the folder (the computer's and each layer's), each counted as LibraryFiles counts it ([Mirror.pageFor] under the
     * phone's gate, each unit's answer asked once).
     */
    private class Served(private val db: Db, private val mirror: Mirror?) {
        private val answers = HashMap<Pair<String, String?>, Gate>()
        private val gate = UnitGate { unit, digest -> answers.getOrPut(unit to digest) { PhoneGate.check(db, unit, digest) } }

        /** Each folder's paths in the lists, the computer's first, each once. */
        private val byFolder: Map<String, Set<String>> by lazy {
            val found = HashMap<String, LinkedHashSet<String>>()
            val mirror = mirror ?: return@lazy found
            val lists = listOfNotNull(mirror.manifest()) + mirror.layers().mapNotNull { it.manifest() }
            for (list in lists) for (entry in list.entries) {
                val cut = entry.path.lastIndexOf('/')
                if (cut > 0) found.getOrPut(entry.path.substring(0, cut)) { LinkedHashSet() }.add(entry.path)
            }
            found
        }

        /** The computer's list's digests of each song unit it names, by unit. */
        private val listed: Map<String, Set<String>> by lazy {
            val found = HashMap<String, MutableSet<String>>()
            for (entry in mirror?.manifest()?.entries.orEmpty()) {
                val unit = entry.unit ?: continue
                found.getOrPut(unit) { HashSet() }.add(entry.digest ?: continue)
            }
            found
        }

        /** The names of the song's folder's files the mirror serves now. */
        fun names(song: SongRow): Set<String> {
            val mirror = mirror ?: return emptySet()
            val paths = byFolder[folderOf(song)] ?: return emptySet()
            return paths.filter { mirror.pageFor(it, gate) is Looked.Page }.mapTo(HashSet()) { it.substringAfterLast('/') }
        }

        /** Whether the computer listed a file of the song's unit at the digest the phone holds it at now, so that its
         * library page's card of it is of the song as the phone holds it. */
        fun asListed(song: SongRow): Boolean {
            val unit = SONG + song.key
            return listed[unit].orEmpty().any { gate.check(unit, it) == Gate.SERVE }
        }

        private fun folderOf(song: SongRow): String {
            val (artist, title) = SafeName.songFolder(song.artist, song.title)
            return "$artist/$title"
        }
    }

    companion object {
        private const val SONG = "song/"
        private const val VERSION = "caracole"

        /** The page's colours: the chips' names and how each is often heard (`colours`), the others' names and why
         * each is no chip (`noChip`): the app's own (its harmony.json's CHIPS, as progressions.colours_table writes
         * them), never the mirror's, as its cards' colours are its own records' (an older computer's page has none). */
        private val COLOURS = listOf("colours", "noChip")

        /** The app's version as its pages name it: its versionName without a debug build's suffix ("0.9.9-debug+abc1234"
         * is "0.9.9"). */
        fun shownVersion(versionName: String): String = versionName.substringBefore("-debug")
    }
}
