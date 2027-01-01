package io.github.danielhp95.caracole.viewer.render

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.library.Overrides
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.lookup.RenderStats
import io.github.danielhp95.caracole.core.lookup.SongPages
import io.github.danielhp95.caracole.core.sync.Units
import io.github.danielhp95.caracole.mirror.Mirror
import io.github.danielhp95.caracole.viewer.autochords.Relay
import io.github.danielhp95.caracole.viewer.render.internal.Made
import io.github.danielhp95.caracole.viewer.render.internal.RenderError
import io.github.danielhp95.caracole.viewer.render.internal.SongPass
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.io.File
import java.io.IOException
import java.nio.ByteBuffer
import java.nio.charset.CharacterCodingException
import java.nio.charset.CodingErrorAction
import java.util.concurrent.Callable
import java.util.concurrent.Executors
import java.util.concurrent.Future
import java.util.concurrent.TimeUnit

/**
 * The phone renders its own pages: render.py's page path with no PDF (tests/helpers/phone_render.py, its reference),
 * for the songs no mirror page serves at their unit's digest, and every song's progressions recorded.
 *
 * A song's pass ([render], [renderStale]) is render_all's for it, after the auto sheets took the lyrics that came after
 * them ([PlainLyrics]), those that keep what was heard were laid out again over the words that came since (Relay, in
 * render_all's order: after PlainLyrics, whoever made them and whether the mirror serves the song, as
 * tests/helpers/phone_render.py does; a re-lay moves the song's unit, so its pages are then the phone's to make) and the
 * own versions are as they play now ([OwnVersions]): the pages of the versions kept beside
 * its sheet (`version-<tab>.html`), each sheet's .cho and page (`sheet.cho`, `sheet.html`; an auto sheet's beside it,
 * which offers no export and takes the song's version but its shapes and swaps; or alone), the pages of its harmonica
 * tabs (`harmonica-N.html`), each written only when its bytes change and recorded in kv `render:files:<song id>` with
 * the song unit's digest it was made at (WrittenPages: an entry the pass didn't write or find as written keeps the
 * digest it was made at), a page that leaves deleted while it is as written; its progressions (kv
 * `render:progressions:<song id>`); its info.json (InfoJson); and kv `render:<song id>:phone`, the unit's digest and
 * this [build] it was made at, and its sheet's script, which the library page's cards read ([chineseSongs]). No PDF is
 * made, so no page links one, and no PDF's record is written. A song whose pages the mirror serves at its unit's
 * digest (the computer made them of the song as the phone holds it) gets its progressions, its script and its
 * info.json alone, the phone's own pages of it forgotten.
 *
 * A song's pass that fails is the song's alone: its why (render.py's log line, "<song>: <why>", or "no viewer for
 * <song>: …" for a page; "<song>: a bug in caracole: …" for anything else, a StackOverflowError too) is counted in
 * [RenderStats.failed], the pages it made are kept, and the song is stamped all the same, so the next start doesn't
 * fail at it again: a new build, or a change to the song, makes it again. That why is the lookup's pdf stage's
 * failed detail on the phone, as get.py's "chordpro couldn't make the PDF" is the computer's.
 *
 * It is the lookup's pdf stage ([seam]), what follows a sync's take ([afterSync]: the pages the take superseded
 * forgotten, those owed made by the render job), and the render job (PhoneKinds' render kind, keyed by [build]),
 * which the phone queues itself, never this class: at its start when [stale] (Phone.start, once the app has wired
 * the queue), and after a take that owes pages; the job runs [renderStale], which yields between two songs (its
 * `between`, JobContext.yieldToQueued: the lookups queued meanwhile run first), holding no write, and works out the
 * next songs' pages meanwhile, several at once ([Ahead]). [version] is the
 * app's, part of [build] (RenderBuild: the APK's code and data too). Open, so a test of the phone's wiring can stand
 * a stale one in its place.
 */
open class PhoneRender(val database: Database, val libraryDir: File, val mirror: Mirror?, val version: String) :
    SongPages {
    private val store = LibraryStore(libraryDir)
    private val stamp: String by lazy { RenderBuild.of(version) }

    /** The songs' pages made, each in the caller's write (the lookup's: render_all(song_ids=…) for its song), newest
     * added first; [between] runs between two songs, after which the overrides and each song are read again. It runs
     * inside the caller's write, so it must never yield to the queue (a lookup it ran would wait for that write):
     * [renderStale] is the render job's, which holds none between two songs. */
    override fun render(db: Db, songIds: Collection<Long>, between: (() -> Unit)?): RenderStats {
        PagesDesign.settle(db)  // before any page is made: a library with none takes this design silently
        store.ensureCurrentKeys(db)
        val given = PlainLyrics.onto(db, libraryDir, Overrides.read(db), only = songIds.toSet())
        val relayed = relayed(db, Overrides.read(db), songIds.toSet())
        var overrides = OwnVersions.upgraded(db, libraryDir, Overrides.read(db))
        val pass = Pass(PagesDesign.design(db))
        val tally = Tally(given.size + relayed.songs.size, relayed.failed)
        for ((n, listed) in songsOf(db, songIds).withIndex()) {
            var song = listed
            if (n > 0 && between != null) {
                between()
                overrides = OwnVersions.upgraded(db, libraryDir, Overrides.read(db))
                song = Songs.byId(db, listed.id) ?: continue // merged into another song meanwhile
            }
            if (ignored(song, overrides)) continue
            tally.count(song.id, renderSong(db, song, overrides, pass))
        }
        return tally.stats()
    }

    /** What the lookup's pdf stage calls (Assembly gives it as PhoneParts.pages): this. */
    open val seam: SongPages get() = this

    /**
     * Whether the phone owes pages, as cheaply as it can tell at the app's start (one query, no song's digest): a song
     * not ignored that this [build] never made (none made it, or another build did), or kv `phone:render-build` not
     * this build's while the library has a song (a new build whose pass never ended, or [owe]). A song changed since
     * it was made is the render job's to find ([owed]): a take's are [afterSync]'s, and a change on the phone makes its
     * song's pages again (a lookup's pdf stage) or calls [owe].
     */
    open fun stale(): Boolean = database.read { db ->
        val overrides = Overrides.read(db)
        val songs = db.query(
            "SELECT s.key, CASE WHEN json_valid(kv.value) THEN json_extract(kv.value, '$.build') END " +
                "FROM songs s LEFT JOIN kv ON kv.key = 'render:' || s.id || '${RenderNames.PHONE_KV}' " +
                "WHERE s.status != ?", RenderNames.IGNORED) { it.text(0)!! to it.text(1) }
            .filter { (key, _) -> key !in overrides.ignore }
        when {
            songs.isEmpty() -> false
            // The design question waits: a new build redraws nothing by itself, but a song never made, or one [owe]d.
            PagesDesign.pending(db) -> db.kvGet(RenderNames.BUILD_KEY) == null || songs.any { (_, made) -> made == null }
            else -> db.kvGet(RenderNames.BUILD_KEY) != build() || songs.any { (_, made) -> made != build() }
        }
    }

    /** The phone's build stamp: the viewer's assets and data hashed, the APK's code, and the app's [version]
     * (RenderBuild). */
    open fun build(): String = stamp

    /** The pages owed made again at the next start (or the next render job): kv `phone:render-build` forgotten, so
     * [stale] is true until a pass ends. A change on the phone that moves a song's pages without making them calls it,
     * in its own write. */
    fun owe(db: Db) {
        db.kvDelete(RenderNames.BUILD_KEY)
    }

    /** Redraw (the library page's answer, Settings' Redraw sheets): this design taken (PagesDesign.accept) and every
     * song's pages owed, whatever build made them (each record's build forgotten, its unit and script kept), so the
     * render job draws every page again, the mirror's served only where it is at least as new. That job's first write
     * (Phone.renderAgain), so no pass goes on in the design before. */
    fun redraw(db: Db) {
        PagesDesign.accept(db)
        val ids = db.query("SELECT key FROM kv WHERE key GLOB 'render:[0-9]*${RenderNames.PHONE_KV}'") { it.text(0)!! }
            .mapNotNull { it.removePrefix("render:").removeSuffix(RenderNames.PHONE_KV).toLongOrNull() }
        for (id in ids) {
            val made = WrittenPages.rendered(db, id) ?: continue
            WrittenPages.noteRendered(db, id, made.copy(build = ""))
        }
        owe(db)
    }

    /** Whether the phone made [songId]'s pages and its unit has moved from the digest they were made at since: a
     * change on the phone that made no page of it (a review's answer, a LaCuerda pick noted), whose pages LibraryFiles
     * no longer serves until they are made again. False for a song it made no page of, or one gone. */
    open fun moved(db: Db, songId: Long): Boolean {
        val made = WrittenPages.rendered(db, songId) ?: return false
        val song = Songs.byId(db, songId) ?: return false
        return made.unit != Units.digestOf(db, RenderNames.unitOf(song.key))
    }

    /** The pages owed made ([owed]'s songs, as listed when it starts; one a lookup made meanwhile passed over), each
     * in a write of its own, [between] two songs holding none, [progress] told how far (done, total); then kv
     * `phone:render-build`, the build the phone's pages were last made by. A song whose pass fails costs the others
     * nothing (its why in the stats' `failed`). What the next songs' pages are made of is worked out meanwhile on
     * [threads] of its own ([Ahead]), none of them left once it ends, so a song's write is short: its rows read again,
     * its files put in their place and recorded. */
    open fun renderStale(between: () -> Unit, progress: (done: Int, total: Int) -> Unit = { _, _ -> }): RenderStats {
        val tally = database.writeBlocking { db ->
            PagesDesign.settle(db)
            store.ensureCurrentKeys(db)
            val given = PlainLyrics.onto(db, libraryDir, Overrides.read(db))
            val relayed = relayed(db, Overrides.read(db), null)
            OwnVersions.upgraded(db, libraryDir, Overrides.read(db))
            Tally(given.size + relayed.songs.size, relayed.failed)
        }
        val (owed, design) = database.read { db -> owed(db).map { it.id } to PagesDesign.design(db) }
        val pass = Pass(design)
        progress(0, owed.size)
        Ahead(owed, pass).use { ahead ->
            for ((n, id) in owed.withIndex()) {
                if (n > 0) between()
                val made = ahead.next()
                database.writeBlocking { db ->
                    val song = Songs.byId(db, id) ?: return@writeBlocking
                    val overrides = OwnVersions.upgraded(db, libraryDir, Overrides.read(db))
                    if (!ignored(song, overrides) && owes(db, song, PagesDesign.pending(db))) {
                        tally.count(id, renderSong(db, song, overrides, pass, made))
                        turned(song, made.late)
                    }
                }
                progress(n + 1, owed.size)
            }
        }
        database.writeBlocking { db -> db.kvSet(RenderNames.BUILD_KEY, build()) }
        return tally.stats()
    }

    /** How many songs [renderStale] works out at once: a thread a core but two, left to the app and the song whose
     * turn it is; at most [THREADS], and one for every [HEAP] of the app's memory, as each holds a page or two. 0:
     * none, each song worked out in its own turn. Open, so a test can say. */
    internal open fun threads(): Int {
        val memory = (Runtime.getRuntime().maxMemory() / HEAP).coerceAtMost(THREADS.toLong()).toInt()
        return minOf(Runtime.getRuntime().availableProcessors() - 2, memory).coerceAtLeast(1)
    }

    /** [song]'s turn over, [late] of its answers worked out in it ([Made]): for a test to see. */
    internal open fun turned(song: SongRow, late: Int) = Unit

    /**
     * What the songs [ids] of a pass are made of, worked out ahead of their turns, in order, on [threads] of its own:
     * each song read on a reader of its own, which it gives back before its pages are built ([Made]), and no more
     * songs in hand than the threads and [SPARE], so that no long library fills the memory. It writes nothing, so a
     * lookup that runs between two songs waits for none of it, and a song it changed is worked out again in its turn.
     */
    private inner class Ahead(private val ids: List<Long>, private val pass: Pass) : AutoCloseable {
        private val threads = threads()
        private val pool = if (threads == 0) null else Executors.newFixedThreadPool(threads) { work ->
            Thread(work, THREAD).apply { isDaemon = true }
        }
        private val hand = ArrayDeque<Future<Made>>()
        private var begun = 0
        @Volatile private var over = false

        /** The next song's, once it is worked out. */
        fun next(): Made {
            if (pool == null) return Made()
            while (begun < ids.size && hand.size < threads + SPARE) {
                val id = ids[begun++]
                hand += pool.submit(Callable { workedOut(id) })
            }
            return hand.removeFirst().get()
        }

        /** Whatever fails here fails again in the song's own turn, which says it. */
        private fun workedOut(id: Long): Made {
            val made = Made()
            if (over) return made
            try {
                database.read { db -> made.look { look(db, id, pass, made) } }
                made.work { over }
            } catch (_: Throwable) {
            }
            return made
        }

        /** No thread left at work, so that none reads a database its caller then closes. */
        override fun close() {
            over = true
            pool ?: return
            pool.shutdown()
            var interrupted = false
            while (true) {
                try {
                    if (pool.awaitTermination(1, TimeUnit.MINUTES)) break
                } catch (_: InterruptedException) {
                    interrupted = true
                }
            }
            if (interrupted) Thread.currentThread().interrupt()
        }
    }

    /** [renderSong]'s pass of the song [id] as it is now, looking ahead for [made]. */
    private fun look(db: Db, id: Long, pass: Pass, made: Made) {
        val song = Songs.byId(db, id) ?: return
        val overrides = Overrides.read(db)
        if (ignored(song, overrides)) return
        val turn = turn(db, song, overrides, pass, made)
        if (turn.mirrored) turn.pass.facts() else turn.pass.pages()
    }

    /** The design question (PagesDesign.pending) answered by itself where Redraw would draw nothing: the computer drew
     * its sheets anew first, so each of the mirror's pages is of this design (the first older one ends the look), and
     * it serves every song the phone has files of its own of, which the pass a new build owes then forgets. At the
     * app's start while the question is asked (Phone.settle), and after a sync. */
    fun takeDesign() {
        val taken = database.read { db ->
            if (!PagesDesign.pending(db)) return@read false
            val pages = mirror?.manifest()?.entries.orEmpty().filter { it.isPage && it.unit != null }.map { it.path }
            // a file opened for each design read: the first page's alone, until each song drawn here is served
            if (pages.isEmpty() || mirroredDesign(pages.first()) < PagesDesign.VERSION) return@read false
            val served = served(1)
            drawnHere(db).all { song ->
                val unit = RenderNames.unitOf(song.key)
                Units.digestOf(db, unit) in served[unit].orEmpty()
            } && pages.none { mirroredDesign(it) < PagesDesign.VERSION }
        }
        if (taken) database.writeBlocking { db -> PagesDesign.accept(db) }
    }

    /** After a sync's take, inside the sync's job, holding no write: the design question answered where the mirror
     * brought every page in it ([takeDesign]), the phone's pages the take superseded forgotten
     * ([forgetSuperseded]), then whether pages are owed now ([owed], each song's digest read), [owe]d if so, so that
     * an app stopped before the render job ran makes them at its next start. It makes none itself: the phone queues
     * the render job for them after the sync, so the sync ends when its stages do and a lookup goes first. */
    open fun afterSync(): Boolean {
        takeDesign()
        database.writeBlocking { db -> forgetSuperseded(db) }
        val owed = database.read { db -> owed(db).isNotEmpty() }
        if (owed) database.writeBlocking { db -> owe(db) }
        return owed
    }

    /**
     * The phone's pages a take superseded, forgotten, each deleted while it is still as written (WrittenPages.forget,
     * render._forget_written(folder=)): a song's page made at a digest its unit has moved from, once the mirror serves
     * the song at its digest now (the computer made its pages of the song as the phone holds it); a songbook's the
     * same way by kv `songbook:<folder>`, and every file of a folder no songbook has any more. A song's page that
     * moved where the mirror serves none stays until the render job makes the song's pages again, never served
     * meanwhile (LibraryFiles serves the phone's page only while it is current). A song a take moved to another
     * folder had its pages deleted by the take itself (Removal.phonesWritten), and a song it removed went with them.
     */
    fun forgetSuperseded(db: Db) {
        val served = served(PagesDesign.design(db))
        for (song in drawnHere(db)) {
            val id = song.id
            val unit = RenderNames.unitOf(song.key)
            val now = Units.digestOf(db, unit) ?: continue
            if (now !in served[unit].orEmpty()) continue
            val moved = WrittenPages.record(db, id).keys.filter { WrittenPages.written(db, id, it)?.unitDigest != now }
            if (moved.isNotEmpty()) WrittenPages.forget(db, id, moved, store.folderOf(song))
        }
        for (folder in WrittenPages.songbookFolders(db)) {
            val names = WrittenPages.songbook(db, folder).keys
            val unit = WrittenPages.songbookUnit(db, folder)
            if (unit == null) {
                WrittenPages.forgetSongbook(db, folder, names, libraryDir, gone = true)
                continue
            }
            val now = WrittenPages.songbookDigest(db, unit) ?: continue
            if (now !in served[unit].orEmpty()) continue
            val moved = names.filter { WrittenPages.songbookWritten(db, folder, it)?.unitDigest != now }
            if (moved.isNotEmpty()) WrittenPages.forgetSongbook(db, folder, moved, libraryDir)
        }
    }

    /** The songs the phone keeps files of its own of (kv `render:files:<song id>`). */
    private fun drawnHere(db: Db): List<SongRow> =
        db.query("SELECT key FROM kv WHERE key GLOB '${RenderNames.FILES_KEY}[0-9]*'") { it.text(0)!! }
            .mapNotNull { it.removePrefix(RenderNames.FILES_KEY).toLongOrNull() }.mapNotNull { Songs.byId(db, it) }

    /** The songs the phone owes a pass over, newest added first: every song not ignored whose record
     * (`render:<song id>:phone`) isn't of its unit's digest now and this [build]; while the design question waits
     * (PagesDesign.pending), a song whose only change is the build is owed nothing. */
    fun owed(db: Db): List<SongRow> {
        val overrides = Overrides.read(db)
        val pending = PagesDesign.pending(db)
        return Songs.list(db).filter { !ignored(it, overrides) && owes(db, it, pending) }
    }

    /** Whether the song's record is of another unit's digest or (unless the design question waits: [pending]) another
     * build than now's. */
    private fun owes(db: Db, song: SongRow, pending: Boolean): Boolean {
        val made = WrittenPages.rendered(db, song.id) ?: return true
        return (!pending && made.build != build()) || made.unit != Units.digestOf(db, RenderNames.unitOf(song.key))
    }

    /** What one pass over songs reads once: the units the mirror serves pages of at least the phone's [design], and
     * YouTube's mark. */
    private inner class Pass(design: Int) {
        val served: Map<String, Set<String>> = served(design)
        private val youtube: JsonObject by lazy { youtubeMark() }

        fun mark(): JsonObject = youtube
    }

    /** The song's pass, at its unit's [digest] now, and whether the mirror serves its pages there. */
    private class Turn(val pass: SongPass, val digest: String, val mirrored: Boolean)

    private fun turn(db: Db, song: SongRow, overrides: Overrides, pass: Pass, made: Made): Turn {
        val unit = RenderNames.unitOf(song.key)
        val digest = Units.digestOf(db, unit) ?: ""
        return Turn(SongPass(db, libraryDir, overrides, PhoneConfig.read(db).rank, pass::mark, song, digest, made),
                    digest, mirrored = digest in pass.served[unit].orEmpty())
    }

    /** One song's pass ([SongPass], what it works out taken from [made] where it was worked out ahead), its files on
     * the disk, then the phone's record of it and its info.json; what fails is the song's alone, said as [attempt]
     * says it. */
    private fun renderSong(db: Db, song: SongRow, overrides: Overrides, pass: Pass, made: Made = Made()): Done {
        val turn = turn(db, song, overrides, pass, made)
        val songPass = turn.pass
        val why = attempt(song) {
            if (turn.mirrored) {
                songPass.facts()
                WrittenPages.forget(db, song.id, WrittenPages.record(db, song.id).keys, store.folderOf(song))
            } else {
                songPass.pages()
            }
        }
        val sync = attempt(song) { songPass.sync() }
        WrittenPages.noteRendered(db, song.id, Rendered(turn.digest, build(), songPass.script))
        val info = attempt(song) { InfoJson.write(db, libraryDir, Songs.byId(db, song.id) ?: song) }
        return Done(songPass.wrote, why ?: sync ?: info ?: songPass.failures.firstOrNull())
    }

    /** [block], and null; or why it failed, as render_all logs a song's failure: a sheet that can't be read or a file
     * that can't be written ("<song>: <why>"), else a bug (render.py's would stop the pass; the phone's is the song's
     * alone, StackOverflowError, Python's RecursionError, among them). */
    private inline fun attempt(song: SongRow, block: () -> Unit): String? = try {
        block()
        null
    } catch (e: RenderError) {
        "${song.display}: ${e.message}"
    } catch (e: IOException) {
        "${song.display}: ${e.message}"
    } catch (e: Exception) {
        "${song.display}: ${RenderNames.BUG}: $e"
    } catch (e: StackOverflowError) {
        "${song.display}: ${RenderNames.BUG}: $e"
    }

    /** What a song's pass came to: whether a page was written, and why it failed. */
    private class Done(val wrote: Boolean, val why: String?)

    /** A pass's counts: [given] auto sheets took lyrics or were re-laid first, and [relayFailed] those whose re-lay
     * failed, each a failure of the pass as render_all logs it, though its pages are made from the sheet it has. */
    private class Tally(val given: Int = 0, relayFailed: Map<Long, String> = emptyMap()) {
        var written = 0
        var unchanged = 0
        val failed = LinkedHashMap(relayFailed)

        fun count(songId: Long, done: Done) {
            when {
                done.why != null -> failed[songId] = done.why
                done.wrote -> written++
                else -> unchanged++
            }
        }

        fun stats() = RenderStats(written, unchanged, failed, given)
    }

    /** The re-lay of [render] and [renderStale] (Relay.onto, render_all's relay_onto_sheets): open, so a test can put a
     * failure in it. */
    internal open fun relayed(db: Db, overrides: Overrides, only: Collection<Long>?): Relay.Relayed =
        Relay.onto(db, libraryDir, overrides, only)

    /** The songs of [ids] the library still has, newest added first as list_songs gives them (render._songs_of). */
    private fun songsOf(db: Db, ids: Collection<Long>): List<SongRow> =
        ids.mapNotNull { Songs.byId(db, it) }.distinctBy { it.id }
            .sortedWith(compareByDescending<SongRow> { it.addedAt }.thenByDescending { it.id })

    private fun ignored(song: SongRow, overrides: Overrides) =
        song.status == RenderNames.IGNORED || song.key in overrides.ignore

    /** Each song unit the mirror holds a page of, with the digests it was made at (each entry's): the computer's
     * manifest's, but a digest any of whose pages is drawn in an older design than [design] (the phone's, PagesDesign:
     * the newer page wins, a tie the computer's), whose song the phone then draws itself. A page a `.caracole` file's
     * layer holds (lane sync-phone's Mirror.pageFor) isn't read here yet: once that lands, a song such a layer serves at
     * its digest is one the phone needn't make (written-pages' to switch). */
    private fun served(design: Int): Map<String, Set<String>> {
        val entries = mirror?.manifest()?.entries ?: return emptyMap()
        val out = HashMap<String, MutableSet<String>>()
        val older = HashSet<Pair<String, String>>()
        for (e in entries) {
            val unit = e.unit ?: continue
            val digest = e.digest ?: continue
            if (!e.isPage) continue
            out.getOrPut(unit) { HashSet() }.add(digest)
            // design 1 is every page's at least: no page read then
            if (design > 1 && mirroredDesign(e.path) < design) older.add(unit to digest)
        }
        for ((unit, digest) in older) out[unit]?.remove(digest)
        return out
    }

    /** The design the mirror's page at [path] is drawn in (its head's tag, PagesDesign.pageVersion), 1 for one it
     * can't read. */
    private fun mirroredDesign(path: String): Int {
        val file = mirror?.lookup(path)?.file ?: return 1
        val head = try {
            file.inputStream().use { input ->  // its first bytes (readNBytes is Android 13's)
                val bytes = ByteArray(PagesDesign.HEAD)
                var got = 0
                while (got < bytes.size) {
                    val n = input.read(bytes, got, bytes.size - got)
                    if (n < 0) break
                    got += n
                }
                bytes.copyOf(got)
            }
        } catch (_: IOException) {
            return 1
        }
        return PagesDesign.pageVersion(head)
    }

    /** icons.page_icon(…, YOUTUBE), as the computer's library page carries it in the mirror (its data's `icons`),
     * else as a library with no icon kept has it (caracole/page/empty_library.json). */
    private fun youtubeMark(): JsonObject =
        (mirroredIcons() ?: EMPTY_ICONS)[RenderNames.YOUTUBE] as? JsonObject ?: JsonObject(emptyMap())

    private fun mirroredIcons(): JsonObject? {
        val mirror = mirror ?: return null
        val start = mirror.manifest()?.start ?: return null
        val page = mirror.lookup(start) ?: return null
        val bytes = try {
            page.file.readBytes()
        } catch (_: IOException) {
            return null
        }
        return dataBlock(bytes)?.get("icons") as? JsonObject
    }

    companion object {
        /** What [renderStale]'s threads are named. */
        internal const val THREAD = "caracole-redraw"

        /** The most songs worked out at once. */
        private const val THREADS = 4

        /** The songs worked out beside those being worked on: what the next turns take. */
        private const val SPARE = 2

        /** The app's memory for each thread. */
        private const val HEAP = 48L * 1024 * 1024

        /** kv render:<song id>:phone's songs whose sheet is Chinese (render.chinese_songs, the phone's): the
         * library page shows their names in the characters the viewer shows Chinese in. */
        fun chineseSongs(db: Db): Set<Long> =
            db.query("SELECT key FROM kv WHERE key GLOB 'render:[0-9]*:phone' AND json_valid(value) " +
                         "AND json_type(value, '$.script') = 'text'") { it.text(0)!! }
                .mapNotNull { it.removePrefix("render:").removeSuffix(RenderNames.PHONE_KV).toLongOrNull() }.toSet()

        private const val OPEN = "<script type=\"application/json\" id=\"songs\">"
        private const val CLOSE = "</script>"

        /** icons.SOURCES[provider].name ("UG", "gtptabs"), as a library with no icon kept names it
         * (caracole/page/empty_library.json's `icons`, every source's): the source a viewer's `kinds` labels a file
         * with (SongPass); null for a provider it names none of. */
        internal fun sourceName(provider: String): String? =
            ((EMPTY_ICONS[provider] as? JsonObject)?.get("name") as? JsonPrimitive)?.takeIf { it.isString }?.content

        private val EMPTY_ICONS: JsonObject by lazy {
            val path = "caracole/page/empty_library.json"
            val stream = PhoneRender::class.java.classLoader?.getResourceAsStream(path)
                ?: throw IllegalStateException("$path isn't on the classpath")
            (Json.parseToJsonElement(stream.use { it.readBytes().toString(Charsets.UTF_8) }) as JsonObject)["icons"]
                as? JsonObject ?: JsonObject(emptyMap())
        }

        /** The library page's data block (library_page._DATA's), or null for a page that holds none it can read. */
        private fun dataBlock(page: ByteArray): JsonObject? {
            val text = try {
                Charsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(page)).toString()
            } catch (_: CharacterCodingException) {
                return null
            }
            val start = text.indexOf(OPEN).takeIf { it >= 0 }?.plus(OPEN.length) ?: return null
            val end = text.indexOf(CLOSE, start).takeIf { it >= 0 } ?: return null
            return try {
                Json.parseToJsonElement(text.substring(start, end)) as? JsonObject
            } catch (_: IllegalArgumentException) {
                null
            }
        }
    }
}
