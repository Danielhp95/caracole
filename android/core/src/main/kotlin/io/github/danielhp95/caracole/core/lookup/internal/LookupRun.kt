package io.github.danielhp95.caracole.core.lookup.internal

import io.github.danielhp95.caracole.core.config.ProviderPolicy
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.http.Client
import io.github.danielhp95.caracole.core.index.Stamps
import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.library.IRealPick
import io.github.danielhp95.caracole.core.library.Kept
import io.github.danielhp95.caracole.core.library.KeptFile
import io.github.danielhp95.caracole.core.library.LaCuerdaPick
import io.github.danielhp95.caracole.core.library.OverrideUrls
import io.github.danielhp95.caracole.core.library.OverrideWriters
import io.github.danielhp95.caracole.core.library.Overrides
import io.github.danielhp95.caracole.core.library.OverridesError
import io.github.danielhp95.caracole.core.library.SharedFolder
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.library.Versions
import io.github.danielhp95.caracole.core.lookup.Asked
import io.github.danielhp95.caracole.core.lookup.Asking
import io.github.danielhp95.caracole.core.lookup.InteractiveAsk
import io.github.danielhp95.caracole.core.lookup.Lookup
import io.github.danielhp95.caracole.core.lookup.LookupRequest
import io.github.danielhp95.caracole.core.lookup.LookupResult
import io.github.danielhp95.caracole.core.lookup.LookupWords
import io.github.danielhp95.caracole.core.lookup.Pace
import io.github.danielhp95.caracole.core.lookup.SiteStage
import io.github.danielhp95.caracole.core.lookup.SongPages
import io.github.danielhp95.caracole.core.lookup.SongbookPages
import io.github.danielhp95.caracole.core.lookup.StageContext
import io.github.danielhp95.caracole.core.lookup.StageEnd
import io.github.danielhp95.caracole.core.lookup.sites.NotYet
import io.github.danielhp95.caracole.core.lyrics.Lrclib
import io.github.danielhp95.caracole.core.lyrics.Lyrics
import io.github.danielhp95.caracole.core.lyrics.Megalobiz
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.py.PyPath
import io.github.danielhp95.caracole.core.py.PyRe
import io.github.danielhp95.caracole.core.py.PyRegex
import io.github.danielhp95.caracole.core.py.PyStr
import io.github.danielhp95.caracole.core.py.PyUnicode
import io.github.danielhp95.caracole.core.songbooks.Songbooks
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.longOrNull
import java.io.File
import java.nio.file.Files
import java.nio.file.LinkOption
import java.time.Instant
import java.time.temporal.ChronoUnit
import java.util.concurrent.CancellationException

/** A lookup that can't go on (an ignored song, a pick that isn't one), said in the song's stage: get.py's `_Stop`. */
internal class Stop(message: String) : Exception(message)

/** One run of a [Lookup]: get.py's `_Lookup`, its stages over the lookup's [db] (Lookup's KDoc); [bulkRun], for the
 * lyrics stage alone of work nobody asked for now, the run its sites are asked under at the bulk pace
 * ([InteractiveAsk.bulk]). */
internal class LookupRun(private val lookup: Lookup, private val db: Db, private val bulkRun: String? = null) {
    private val request: LookupRequest = lookup.request
    private val pacing = lookup.pacing
    private val started = pacing.monotonic()
    private val now: Instant = pacing.clock().truncatedTo(ChronoUnit.SECONDS)
    private val runId = bulkRun ?: Pace.lookupRunId(now)
    private val ask = InteractiveAsk(lookup.clients, db, runId, now, lookup.alerts, lookup.cfg, bulk = bulkRun != null)
    private val plain: Asking = SheetFrom(ask)

    private val states = LinkedHashMap<String, String>()
    private val details = LinkedHashMap<String, String>()
    private var files: Map<String, String> = emptyMap()
    private var secondsToSheet: Double? = null
    private var requests: Map<String, Int> = emptyMap()
    private var bug: String? = null
    private var refused: String? = null
    private var songId: Long? = null
    private var display: String = request.display

    private var running: String? = null  // the stage running
    private var sheetFrom: String? = null  // the site the sheet stage said it asks, if it said one
    private var lacuerdaAsked = false
    private var lacuerdaSaid = StageEnd("done", "")  // what LaCuerda's first ask came to
    private var sheetVersion: Long? = null
    private lateinit var overrides: Overrides
    private var found: SongRow? = null
    private val song: SongRow get() = found ?: error("no song yet")

    fun run(): LookupResult {
        report("song", "running")
        overrides = try {
            lookup.readOverrides(db)
        } catch (e: OverridesError) {
            return refuse("Can't read overrides.toml: ${e.message}")
        }
        try {
            lookup.store.ensureCurrentKeys(db)
            try {
                report("song", "done", findSong())
            } catch (e: Stop) {
                return refuse(e.message.orEmpty())
            }
            stage("match") { site(lookup.stages.match) }
            stage("sheet", ::sheet)
            stage("pdf", ::pdf)
            stage("lyrics", ::lyrics)
            stage("ug") { site(lookup.stages.ug, ask.afterTheSheet) }
            stage("lacuerda") { lacuerda(lookup.stages.lacuerda) }
            stage("gtptabs") { site(lookup.stages.gtptabs) }
            stage("harptabs") { site(lookup.stages.harptabs) }
            stage("gametabs") { site(lookup.stages.gametabs) }
            stage("pages", ::pages)
            stage("songbooks", ::songbooks)
            noteLookedUp(song.id)
            ask.recordAnswers()  // a site that answered: a good run
        } finally {
            requests = LinkedHashMap(ask.requests)
            ask.close()
        }
        return result()
    }

    /** The audio's length the lyrics sites are asked with: a staged job's ([lyricsAlone]), none for a lookup. */
    private var length: Double? = null

    /**
     * The lyrics stage alone, over the song of [songId] ([Lookup.lyrics]): reported as it starts and ends, LRCLIB
     * and Megalobiz asked with [length], at the lookup's pace through its envelope, each provider that answered and
     * never blocked a good run at its end; the song's own stage none (the caller's), nor `lookup:songs`.
     */
    fun lyricsAlone(songId: Long, length: Double?): LookupResult {
        overrides = try {
            lookup.readOverrides(db)
        } catch (e: OverridesError) {
            refused = "Can't read overrides.toml: ${e.message}"  // the caller's to say: no stage was reported
            return result()
        }
        this.length = length
        try {
            val song = Songs.byId(db, songId) ?: return result().copy(refused = "no song $songId in the library")
            found = song
            songId(song)
            stage("lyrics", ::lyrics)
            ask.recordAnswers()
        } finally {
            requests = LinkedHashMap(ask.requests)
            ask.close()
        }
        return result()
    }

    private fun songId(song: SongRow) {
        this.songId = song.id
        display = song.display
    }

    private fun result(): LookupResult =
        LookupResult(songId, display, LinkedHashMap(states), LinkedHashMap(details), files, secondsToSheet,
                     pacing.monotonic() - started, requests, bug, refused)

    // --- reporting ----------------------------------------------------------------------------------------------

    private fun report(name: String, state: String, detail: String = "") {
        states[name] = state
        if (state != "running") details[name] = detail
        lookup.progress.stage(name, state, detail)
    }

    /** One stage: what [work] returns is its end; anything it throws but a stop is a bug, said, and the rest go
     * on. */
    private fun stage(name: String, work: () -> StageEnd) {
        report(name, "running")
        running = name
        val out = try {
            work()
        } catch (e: Throwable) {
            if (e is Stop || e is CancellationException || e is InterruptedException || e is VirtualMachineError) throw e
            val said = "${e::class.simpleName}: ${e.message.orEmpty()}"
            bug = bug ?: "$name: $said"
            report(name, "failed", "a bug in caracole: $said")
            return
        } finally {
            running = null
        }
        val end = done(out)
        report(name, end.state, end.detail)
        checkReadable()
    }

    /** A stage's end as get.py reads one: its None ([LookupWords.NOTHING_TO_ASK]) `done` with no words. */
    private fun done(end: StageEnd): StageEnd = if (end == LookupWords.NOTHING_TO_ASK) StageEnd("done", "") else end

    private fun refuse(why: String): LookupResult {
        refused = why
        report("song", "failed", why)
        for ((name, _) in LookupWords.STAGES.drop(1)) report(name, "skipped", "")
        return result()
    }

    /** The plain envelope, which says in the running sheet stage which site it asks once it asks one, and again when
     * it turns to the other (get.py's `_sheet_from`), for the Requests tab's line and its Sheet step. */
    private inner class SheetFrom(private val inner: Asking) : Asking {
        override fun <T> ask(provider: String, policy: ProviderPolicy?, work: (Client) -> T): Asked<T> =
            inner.ask(provider, policy) { client ->
                sheetFrom(provider)
                work(client)
            }

        override val requests: Map<String, Int> get() = inner.requests
    }

    private fun sheetFrom(provider: String) {
        if (running != "sheet" || sheetFrom == provider) return
        val said = LookupWords.SHEET_FROM[provider] ?: return
        sheetFrom = provider
        report("sheet", "running", said)
    }

    // --- what can be read ---------------------------------------------------------------------------------------

    /** get.kept_sheet: the song's kept sheet, the human one, else the auto-chords one. */
    private fun keptSheet(): KeptFile? {
        val s = found ?: return null
        val kept = Kept.keptFiles(db, s.id).associateBy { it.name }
        return Versions.SHEET_FILE_NAMES.firstNotNullOfOrNull { kept[it] }
    }

    /** get.readable_files: the sheet's text, and its PDF and viewer page where they are. */
    private fun readableFiles(kept: KeptFile): Map<String, String> {
        val folder = lookup.store.folderOf(song)
        val base = kept.path.substringBeforeLast('/', "")
        val stem = kept.name.removeSuffix(PyPath.suffix(kept.name))
        val out = linkedMapOf("sheet" to kept.path)
        for ((name, file) in listOf("pdf" to "$stem.pdf", "viewer" to "$stem.html")) {
            if (Files.isRegularFile(File(folder, file).toPath())) out[name] = if (base.isEmpty()) file else "$base/$file"
        }
        return out
    }

    /** Say the sheet is readable when one is kept, and again when it, its PDF or its viewer page changes. */
    private fun checkReadable() {
        val kept = keptSheet() ?: return
        val readable = readableFiles(kept)
        if (readable == files && kept.versionId == sheetVersion) return
        val first = secondsToSheet == null
        sheetVersion = kept.versionId
        files = readable
        if (first) secondsToSheet = pacing.monotonic() - started
        lookup.progress.readable(readable, pacing.monotonic() - started)
    }

    // --- the song -----------------------------------------------------------------------------------------------

    private fun findSong(): String {
        val key = Normalize.identityKey(request.artist, request.title)
        if (key in overrides.ignore) {
            throw Stop("${request.display} is ignored (overrides.toml [ignore]). Take it out to fetch it")
        }
        if (!request.tab.isNullOrEmpty()) refuseAnUnusedKind(request.tab)
        var song = Songs.byKey(db, key)
        var said = "in the library"
        if (song == null) {
            refuseWhatWantedCantHold()
            song = try {
                lookup.store.add(db, request.artist, request.title, request.album, request.durationMs,
                                 now = Stamps.of(now))
            } catch (e: IllegalArgumentException) {  // a song the phone can't hold, as wanted.txt can't
                throw Stop("Can't add this song: ${e.message}")
            }
            said = LookupWords.ADDED
        }
        if (song.status == "ignored") {
            throw Stop("${song.display} is ignored (overrides.toml [ignore]). Take it out to fetch it")
        }
        val picked = mutableListOf<String>()
        try {
            request.ug?.takeIf { it.isNotEmpty() }?.let { ug ->
                OverrideWriters.addMatch(db, song.display, ug)
                picked += "[match] $ug"
            }
            request.tab?.takeIf { it.isNotEmpty() }?.let { tab ->
                val tabId = OverrideUrls.tabIdFromUrl(tab)
                OverrideWriters.addPin(db, song.display, listOf(tab) + otherPins(song, tabId, tab))
                picked += "[pin] tab $tabId"
            }
            request.lacuerda?.takeIf { it.isNotEmpty() }?.let { url ->
                val pick = OverrideUrls.lacuerdaPickFromUrl(url).url
                OverrideWriters.addLacuerda(db, song.display, pick)
                Versions.updateSong(db, song.id, mapOf("lacuerda_checked_at" to null), Stamps.of(pacing.clock()))
                picked += "[lacuerda] $pick"
            }
            request.harptabs?.takeIf { it.isNotEmpty() }?.let { url ->
                val pick = OverrideUrls.harptabsPickFromUrl(url).url
                OverrideWriters.addHarptabs(db, song.display, pick)
                picked += "[harptabs] $pick"
            }
            request.gametabs?.takeIf { it.isNotEmpty() }?.let { url ->
                val pick = OverrideUrls.gametabsPickFromUrl(url).url
                OverrideWriters.addGametabs(db, song.display, pick)
                picked += "[gametabs] $pick"
            }
            request.ireal?.takeIf { it.isNotEmpty() }?.let { url ->
                val pick = OverrideUrls.irealPickFromUrl(url).url
                OverrideWriters.addIreal(db, song.display, pick)
                picked += "[ireal] $pick"
            }
            if (picked.isNotEmpty()) overrides = lookup.readOverrides(db)
        } catch (e: OverridesError) {
            throw Stop("Couldn't note your pick in overrides.toml: ${e.message}")
        }
        found = song
        songId = song.id
        display = song.display
        ask.owedSong = song.id
        lookup.progress.song(song.id, song.display)
        return said + if (picked.isNotEmpty()) "; noted in overrides.toml: ${picked.joinToString(", ")}" else ""
    }

    /** get.py's `_refuse_an_unused_kind`: stop before anything is written when the tab asked for is of a type caracole
     * doesn't use (a Guitar Pro file's page, a bass tab's), whose pin would pin nothing. */
    private fun refuseAnUnusedKind(tab: String) {
        val tabId = try {
            OverrideUrls.tabIdFromUrl(tab)
        } catch (_: OverridesError) {
            return  // said as the pin is recorded
        }
        val kind = OverrideUrls.classifyTabUrl(OverrideUrls.pinUrl(tab))
        if (kind != null && kind != OverrideUrls.BARE && kind != OverrideUrls.UNRECOGNIZED) {
            throw Stop("tab $tabId isn't chords, a tab or ukulele chords")
        }
    }

    /** get.py's `_other_pins`: the song's pins that stay beside a tab you pick ([url]), as written: all but those of
     * the pick's kind group, which it replaces. A tab's group is the offline index's type, else the kind the song's
     * own version of it was recorded as, else the type an artist page caracole read gives it (a bare-id tab), else
     * the type its address names (a slugged URL); chords and ukulele chords are one group. A pin whose group none of
     * them knows is kept, and every pin is kept beside a pick whose group none knows. */
    private fun otherPins(song: SongRow, tabId: Long, url: String): List<String> {
        fun kind(tab: Long, address: String?): String? =
            db.one("SELECT type FROM ug_index WHERE tab_id = ?", tab) { it.text(0) }
                ?: db.one("SELECT kind FROM versions WHERE song_id = ? AND provider = 'ug' AND tab_id = ?",
                          song.id, tab.toString()) { it.text(0) }
                ?: db.one("SELECT type FROM ug_artist_tabs WHERE tab_id = ? ORDER BY read_at DESC, page LIMIT 1",
                          tab) { it.text(0) }
                ?: address?.takeIf { it.isNotEmpty() }?.let { OverrideUrls.parseTabUrl(OverrideUrls.pinUrl(it))?.type }
        fun group(tab: Long, address: String?): Int? {
            val type = kind(tab, address)
            return PIN_GROUPS.indexOfFirst { type in it }.takeIf { it >= 0 }
        }
        val mine = group(tabId, url)
        val pasted = overrides.pinUrls[song.key].orEmpty()
        return overrides.pin[song.key].orEmpty().withIndex()
            .filter { (i, pin) -> pin != tabId && (mine == null || group(pin, pasted.getOrNull(i)) != mine) }
            .map { (i, pin) -> if (i < pasted.size) pasted[i] else pin.toString() }
    }

    // --- the stages ---------------------------------------------------------------------------------------------

    /** A site's stage, asked through [asking] about the song as it is now; a file it would write where another
     * song keeps one fails it in get.py's words. The song is read again after. [LookupWords.NOTHING_TO_ASK] is
     * get.py's None: kept as it is for the lyrics' `_then` ([nothing]), else `done` with no words, as get.py's stage
     * reads a None. */
    private fun site(stage: SiteStage, asking: Asking = plain, nothing: Boolean = false): StageEnd {
        val current = Songs.byId(db, song.id) ?: song
        found = current
        return try {
            stage.run(StageContext(db, current, overrides, lookup.cfg, lookup.store, asking, now,
                                  lookup.clients.cacheDir, length) { askedUnderName = true })
                .let { if (nothing) it else done(it) }
        } catch (e: SharedFolder) {
            StageEnd("failed", LookupWords.sharedFolder(e))
        } finally {
            found = Songs.byId(db, song.id) ?: found
        }
    }

    /** The LaCuerda song or version picked for the song (`[lacuerda]`), or null. */
    private fun picked(): LaCuerdaPick? = overrides.lacuerda[song.key]

    /** Whether the sheet kept is the LaCuerda one picked. */
    private fun holdsPick(): Boolean {
        val pick = picked() ?: return false
        val kept = keptSheet() ?: return false
        val version = Versions.get(db, kept.versionId) ?: return false
        return version.provider == "lacuerda" && pick.holds(version.tabId)
    }

    /** The sheet: the LaCuerda one picked first; Ultimate Guitar's only when LaCuerda can't give it, the stage then
     * saying why not before what Ultimate Guitar gave. Without a LaCuerda pick, the iReal Pro chart picked first, and
     * Ultimate Guitar's after it when it kept none: the stage says what the pick came to before what Ultimate Guitar
     * gave, or alone when Ultimate Guitar gave nothing either (get.py's `sheet`). */
    private fun sheet(): StageEnd {
        if (picked() == null) {
            if (chartPicked() != null) {
                val charted = ireal()
                if (charted != null && holdsChart()) return charted
                if (charted != null && charted.state != "done") {
                    val ug = sheetFromUg()
                    if (keptSheet() != null || ug.state !in setOf("done", "skipped")) {
                        return StageEnd(ug.state, "${charted.detail}; ${ug.detail}")
                    }
                    return charted
                }
            }
            return sheetFromUg()
        }
        val said = lacuerda(lookup.stages.lacuerdaPick).detail
        if (holdsPick()) return StageEnd("done", said)
        val ug = sheetFromUg()
        return StageEnd(ug.state, if (said.isNotEmpty()) "$said; ${ug.detail}" else ug.detail)
    }

    /** Ultimate Guitar's first pass; without a sheet from it, LaCuerda's, when it would be asked tonight; without one
     * from either, iReal Pro's forum's chart, for a song its index has a candidate for (asked nothing otherwise). */
    private fun sheetFromUg(): StageEnd {
        val ug = site(lookup.stages.ugSheet)
        if (keptSheet() != null) return ug
        val lc = lacuerda(lookup.stages.lacuerda)
        if (keptSheet() != null) return StageEnd("done", lc.detail)
        val charted = ireal()
        if (charted != null && keptSheet() != null) return charted
        return StageEnd(if (ug.state == "done") "skipped" else ug.state, ug.detail)
    }

    /** get.py's `_ireal`: iReal Pro's forum's part of the sheet stage, through the plain envelope; null for its None
     * (nothing to ask). */
    private fun ireal(): StageEnd? =
        site(lookup.stages.ireal, nothing = true).takeIf { it != LookupWords.NOTHING_TO_ASK }

    /** The chart picked for the song on iReal Pro's forum (`[ireal]`), or null. */
    private fun chartPicked(): IRealPick? = overrides.ireal[song.key]

    /** Whether the sheet kept is the chart picked on iReal Pro's forum. */
    private fun holdsChart(): Boolean {
        val pick = chartPicked() ?: return false
        val kept = keptSheet() ?: return false
        val version = Versions.get(db, kept.versionId) ?: return false
        return version.provider == "ireal" && pick.holds(version.tabId)
    }

    /** LaCuerda, asked once a lookup: for the sheet ([stage] its pick's, or its stage's), and again at the lacuerda
     * stage, which then says what that came to. Without a sheet yet, or for a pick, the plain envelope; with one,
     * within [LookupWords.SHEETS_SHARE]. */
    private fun lacuerda(stage: SiteStage): StageEnd {
        if (lacuerdaAsked) return LookupWords.lacuerdaAgain(lacuerdaSaid)
        lacuerdaAsked = true
        val first = keptSheet() == null || picked() != null
        val out = site(stage, if (first) plain else ask.afterTheSheet)
        lacuerdaSaid = out
        return out
    }

    /** The song's pages (render.py's `render_all` for this song alone: milestone 5's PhoneRender), or none. */
    private fun pdf(): StageEnd {
        if (keptSheet() == null) return StageEnd("skipped", LookupWords.NO_SHEET_YET)
        if (lookup.pages === SongPages.NONE) return StageEnd("skipped", LookupWords.NO_PDFS)
        val stats = lookup.pages.render(db, listOf(song.id), null)
        val failed = stats.failed[song.id] ?: stats.failed.values.firstOrNull()
        if (failed != null) return StageEnd("failed", failed)
        return StageEnd("done", if (stats.written > 0) LookupWords.PAGES_MADE else LookupWords.UP_TO_DATE)
    }

    /** Whether a lyrics site was asked under `[lyrics]`' `as` in this lyrics stage (StageContext.askedUnderName),
     * so that the stage says the name once ([Lyrics.saidUnder]). */
    private var askedUnderName = false

    /** LRCLIB, then Megalobiz for the timed lyrics LRCLIB left the song without, then AZLyrics for a song still
     * without any. Megalobiz skipped before it was asked (its cooldown) answered no miss: a song LRCLIB missed is put
     * back to pending, as an error or a cut turn puts it (Megalobiz.megalobizLyrics), unless AZLyrics then found its
     * lyrics (get.py's `lyrics`). A record you picked (`[lyrics]`) is final: its own site alone is asked, for it
     * alone, and nothing is put back to pending, no other site's cooldown or error concerning it. */
    private fun lyrics(): StageEnd {
        val record = Lyrics.pickedRecord(song, overrides.lyrics)
        askedUnderName = false
        if (record != null && record.site != Lrclib.PROVIDER) {
            val own = site(if (record.site == Megalobiz.PROVIDER) lookup.stages.megalobiz else lookup.stages.azlyrics,
                           nothing = true)
            if (own != LookupWords.NOTHING_TO_ASK) return own
            val status = (Songs.byId(db, song.id) ?: song).lyricsStatus
            return StageEnd("done", if (status == "found" || status == "instrumental") "already there"
                                    else Lyrics.pickedSaid(record, kept = false, gone = false))
        }
        var out = site(lookup.stages.lrclib)
        val megalobiz = site(lookup.stages.megalobiz, nothing = true)
        out = then(out, megalobiz)
        out = then(out, site(lookup.stages.azlyrics, nothing = true))
        if (record == null && megalobiz != LookupWords.NOTHING_TO_ASK && megalobiz.state != "done" &&
            Songs.byId(db, song.id)?.lyricsStatus == "missing") {
            Versions.updateSong(db, song.id, linkedMapOf("lyrics_status" to "pending", "lyrics_at" to null),
                                Stamps.of(now))
            found = Songs.byId(db, song.id) ?: found
        }
        val name = if (record == null && askedUnderName) Lyrics.askedName(song, overrides.lyrics) else null
        return StageEnd(out.state, Lyrics.saidUnder(out.detail, name))
    }

    private fun then(out: StageEnd, then: StageEnd): StageEnd {
        if (then == LookupWords.NOTHING_TO_ASK) return out
        val current = Songs.byId(db, song.id) ?: song
        found = current
        return LookupWords.then(out, then, current.lyricsStatus == "found")
    }

    /** The song's pages again where it keeps a sheet or a harmonica tab (a song with no sheet's too), and the library
     * page, which the phone makes as it is asked for. */
    private fun pages(): StageEnd {
        if (lookup.pages !== SongPages.NONE && (keptSheet() != null || keepsHarmonicaTabs())) {
            lookup.pages.render(db, listOf(song.id), null)
        }
        return StageEnd("done", LookupWords.LIBRARY_PAGE)
    }

    /** inbox.harmonica_files of the song: whether it keeps a harmonica tab. */
    private fun keepsHarmonicaTabs(): Boolean =
        db.query("SELECT f.name FROM files f JOIN versions v ON v.id = f.version_id WHERE v.kind = ? AND f.song_id = ?",
                 HARMONICA_KIND, song.id) { it.text(0) }.any { it != null && PyRe.fullmatch(HARMONICA_FILE, it) != null }

    /** The songbooks that list the song, made again; none while milestone 6's songbooks aren't on the phone. */
    private fun songbooks(): StageEnd {
        if (lookup.songbooks === SongbookPages.NONE) return StageEnd("skipped", NotYet.WORDS)
        return SongbooksStage.end(read = { Songbooks.all(db) }, leaves = !request.songbooks,
                                  listing = { books -> Songbooks.listing(db, books, song).map { it.name } },
                                  running = { names -> lookup.progress.stage("songbooks", "running", names) },
                                  render = { names -> lookup.songbooks.render(db, names) })
    }

    /** ug/fetch.py's note_looked_up: the last songs a lookup fetched, newest last (kv `lookup:songs`). */
    private fun noteLookedUp(id: Long) {
        val was = db.kvGet(LOOKED_UP)?.let { runCatching { PyJson.loads(it) }.getOrNull() } as? JsonArray
        val ids = was.orEmpty().mapNotNull { (it as? JsonPrimitive)?.longOrNull }.filter { it != id }
        db.kvSetJson(LOOKED_UP, JsonArray((ids + id).takeLast(LOOKED_UP_KEPT).map(::JsonPrimitive)))
    }

    /** What get.py's `find_song` refuses before it adds a song, as wanted.append_wanted's `_checked_line` and
     * `format_line` do: an artist whose name, cleaned as its line writes it, holds " - ", and an artist or a title that
     * is nothing once cleaned. The phone keeps no wanted.txt, but its song syncs to one. */
    private fun refuseWhatWantedCantHold() {
        val artist = wantedClean(request.artist)
        if (PyRe.search(SEPARATOR, artist) != null) {
            throw Stop("Can't add this song: an artist name can't hold ' - ': ${PyStr.repr(request.artist)}")
        }
        if (artist.isEmpty() || wantedClean(request.title).isEmpty()) {
            throw Stop("Can't add this song: it needs an artist and a title")
        }
    }

    /** wanted._clean: NFC, single spaces, no stray zero-width characters at the ends. */
    private fun wantedClean(s: String): String =
        Py.strip(Py.split(PyUnicode.nfc(s)).joinToString(" ").trim { it in INVISIBLE })

    private companion object {
        val SEPARATOR = PyRegex.compile("""\s+[-–—]\s+""")  // wanted._SEPARATOR
        const val INVISIBLE = "\u200b\u200e\u200f\ufeff"  // wanted._INVISIBLE
        /** get.py's `_other_pins` groups, the kinds a pin replaces: ug/fetch.py's CHORDS_KINDS + UKULELE_KINDS (either
         * is the sheet), and TAB_KINDS. */
        val PIN_GROUPS: List<Set<String>> = listOf(setOf("chords", "ukulele"), setOf("tabs"))
        const val HARMONICA_KIND = "harmonica"  // inbox.HARMONICA_KIND
        val HARMONICA_FILE = PyRegex.compile("""harmonica-(\d+)\.txt""")  // inbox.HARMONICA_FILE
        const val LOOKED_UP = "lookup:songs"  // ug/fetch._LOOKED_UP
        const val LOOKED_UP_KEPT = 50
    }
}
