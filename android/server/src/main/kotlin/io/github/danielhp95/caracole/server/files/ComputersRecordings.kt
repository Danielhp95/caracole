package io.github.danielhp95.caracole.server.files

import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.library.AudioStore
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.mirror.Http
import io.github.danielhp95.caracole.mirror.ServerAddress
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.io.File
import java.io.IOException
import java.nio.file.Files
import java.nio.file.StandardCopyOption
import java.util.concurrent.ConcurrentHashMap

/**
 * The computer's recordings, on the phone (docs/superpowers/specs/2026-12-27-play-the-recording-design.md, "The phone
 * app"). A sync brings none: what the computer has of a song is said by its card in the library page the last sync
 * copied ([cards], by the songs' keys; library_page._recording): what it is, its address there with its mark, and
 * whether the song's beats were heard in it. [copy] gets it from there, whole, the first time it is played, into
 * [folder], where it stays and plays with no network. Nothing goes the other way.
 *
 * It is asked of the computer the phone syncs with alone ([computer], null where that isn't known), by the mark its card
 * gives: one the computer has changed since is refused there, never played under the other's beats. A copy is named by
 * its song and that mark, so it is no song's any more once a sync brings another ([tidy]).
 */
class ComputersRecordings(
    val folder: File,
    private val cards: () -> Map<String, JsonObject>,
    private val computer: (Db) -> Computer?,
    private val http: Http = Http(connectTimeoutMs = 4_000, readTimeoutMs = 15_000),
) {
    /** The computer the phone syncs with: its address, as typed, and its library's name. */
    class Computer(val address: String, val name: String)

    /** The computer's recording of a song: what its card says of it ([said]); where it is asked for ([path], with its
     * [mark]) and of whom ([from], null: nobody now, so it plays only while it is [here]); and the phone's copy, [file]. */
    class Theirs(val said: JsonObject, val path: String, val mark: String, val from: Computer?, val file: File, val here: Boolean) {
        val name: String? get() = text(said, "name")

        /** The digest of the audio its beats were heard in, where that is this one: "" where the computer's record is
         * too old to name it; null for one nothing was heard in. */
        val heard: String? get() = text(said, "heard")

        /** The computer, as the page names it. */
        val on: String get() = from?.name?.ifEmpty { null } ?: "the computer"
    }

    /** What the computer's cards say now, read once for many songs: a song's recording there, or null for none (none on
     * its card, a kind no browser plays; with no copy here, its file gone there or a computer that can't be asked). */
    fun now(db: Db): (SongRow) -> Theirs? {
        val cards = cards()
        val from = computer(db)
        val kept = folder.list().orEmpty().toHashSet()
        return { song -> theirs(song, cards[song.key]?.get("recording") as? JsonObject, from, kept) }
    }

    private fun theirs(song: SongRow, said: JsonObject?, from: Computer?, kept: Set<String>): Theirs? {
        val path = said?.let { text(it, "src") } ?: return null
        val mark = SRC.matchEntire(path)?.groupValues?.get(1) ?: return null
        val type = text(said, "type")
        val ending = AudioStore.AUDIO_TYPES.entries.firstOrNull { it.value == type }?.key ?: return null
        val name = "${song.id}-$mark$ending"
        val asked = from.takeIf { said["here"] == JsonPrimitive(true) }  // its file gone there (a drive not mounted): of nobody
        return if (asked == null && name !in kept) null else Theirs(said, "/$path", mark, asked, File(folder, name), name in kept)
    }

    /** The song's card's `recording` for one of the computer's: its own card's, at the phone's address, `here` once the
     * phone keeps a copy, and `on`, the computer's name. */
    fun card(song: SongRow, theirs: Theirs): JsonObject = JsonObject(theirs.said + mapOf(
        "here" to JsonPrimitive(theirs.here), "src" to JsonPrimitive("audio/song?song=${song.id}&v=${theirs.mark}"),
        "on" to JsonPrimitive(theirs.on)))

    private val turns = ConcurrentHashMap<String, Any>()

    /** The phone's copy of [theirs], got from the computer first where there is none yet: once, however often it is
     * asked for meanwhile, and whole or not at all. An IOException, or the client's SyncError, where it doesn't come. */
    fun copy(theirs: Theirs): File = synchronized(turns.computeIfAbsent(theirs.file.name) { Any() }) {
        if (theirs.file.isFile) return theirs.file
        val from = theirs.from ?: throw IOException("no computer to ask")
        folder.mkdirs()
        val part = File.createTempFile("coming-", PART, folder)
        try {
            val address = ServerAddress.parse(from.address)
            http.get(address, address.resolve(theirs.path)) { answer ->
                if (answer.status != 200 || answer.header("content-type") != text(theirs.said, "type")) {
                    throw IOException("${from.name} answered ${answer.status}, no such recording")
                }
                if (answer.contentLength > folder.usableSpace - AudioStore.ROOM) throw IOException("no room for it")
                part.outputStream().use { answer.body.copyTo(it) }
                if (part.length() == 0L || part.length() != answer.contentLength) throw IOException("cut short")
            }
            Files.move(part.toPath(), theirs.file.toPath(), StandardCopyOption.ATOMIC_MOVE)
        } finally {
            part.delete()
        }
        theirs.file
    }

    /** The phone's copy of the computer's recording of [song] deleted (Remove: the computer's stays); its name, or null
     * where there was none. */
    fun letGo(db: Db, song: SongRow): String? = now(db)(song)?.takeIf { it.here && it.file.delete() }?.let { it.name.orEmpty() }

    /** After a sync: every copy no song's card names any more deleted (another recording there now, none, the song
     * gone). None while no card can be read: the copies are the songs' as far as the phone knows. */
    fun tidy(db: Db) {
        if (cards().isEmpty()) return
        val now = now(db)
        val named = Songs.list(db).mapNotNullTo(HashSet()) { now(it)?.file?.name }
        folder.listFiles().orEmpty().filter { it.name !in named && !it.name.endsWith(PART) }.forEach(File::delete)
    }

    /** What a stopped app left half got, deleted as the phone starts. */
    fun sweep() = folder.listFiles().orEmpty().filter { it.name.endsWith(PART) }.forEach { it.delete() }

    private companion object {
        const val PART = ".part"
        val SRC = Regex("audio/song\\?song=[0-9]+&v=([0-9a-f]{16})")  // library_page._recording's `src`
        fun text(of: JsonObject, name: String): String? = (of[name] as? JsonPrimitive)?.takeIf { it.isString }?.content
    }
}
