package io.github.danielhp95.caracole.server

import io.github.danielhp95.caracole.core.backup.Backups
import io.github.danielhp95.caracole.core.json.Canonical
import io.github.danielhp95.caracole.core.catalogues.CatalogueSource
import io.github.danielhp95.caracole.core.models.ModelFiles
import io.github.danielhp95.caracole.core.models.ModelsSource
import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.health.Alerts
import io.github.danielhp95.caracole.core.http.Transport
import io.github.danielhp95.caracole.core.index.TabCounts
import io.github.danielhp95.caracole.core.index.IndexTransfer
import io.github.danielhp95.caracole.core.index.MergeProgress
import io.github.danielhp95.caracole.core.index.MergedIndexes
import io.github.danielhp95.caracole.core.index.Paced
import io.github.danielhp95.caracole.core.library.AudioStore
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.library.Overrides
import io.github.danielhp95.caracole.core.library.OverrideChecks
import io.github.danielhp95.caracole.core.library.OverridesError
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.server.routes.lookup.LookupForms
import io.github.danielhp95.caracole.core.lookup.Clients
import io.github.danielhp95.caracole.core.lookup.Pacing
import io.github.danielhp95.caracole.core.sync.PeerClient
import io.github.danielhp95.caracole.core.sync.SyncEngine
import io.github.danielhp95.caracole.core.index.Stamps
import io.github.danielhp95.caracole.core.youtube.YouTubeAudio
import io.github.danielhp95.caracole.core.youtube.YouTubeEngine
import io.github.danielhp95.caracole.mirror.Http
import io.github.danielhp95.caracole.mirror.Mirror
import io.github.danielhp95.caracole.mirror.ServerAddress
import io.github.danielhp95.caracole.server.files.ComputersRecordings
import io.github.danielhp95.caracole.server.files.LibraryFiles
import io.github.danielhp95.caracole.server.files.PhoneGate
import io.github.danielhp95.caracole.server.files.Recordings
import io.github.danielhp95.caracole.server.http.App
import io.github.danielhp95.caracole.server.http.AppConfig
import io.github.danielhp95.caracole.server.http.LibraryName
import io.github.danielhp95.caracole.server.http.RouteModule
import io.github.danielhp95.caracole.server.jobs.Commands
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.JobHistory
import io.github.danielhp95.caracole.server.jobs.JobQueue
import io.github.danielhp95.caracole.server.jobs.JobSpec
import io.github.danielhp95.caracole.server.jobs.JobViews
import io.github.danielhp95.caracole.server.jobs.Outcomes
import io.github.danielhp95.caracole.server.jobs.SongFacts
import io.github.danielhp95.caracole.core.youtube.Due
import io.github.danielhp95.caracole.core.youtube.Outdated
import io.github.danielhp95.caracole.server.lookups.YouTubeAuto
import io.github.danielhp95.caracole.server.jobs.JobsRoutes
import io.github.danielhp95.caracole.server.jobs.PhoneKinds
import io.github.danielhp95.caracole.server.jobs.QueueFull
import io.github.danielhp95.caracole.server.ktor.LocalServer
import io.github.danielhp95.caracole.server.lookups.BackupRunner
import io.github.danielhp95.caracole.server.lookups.CataloguesCheck
import io.github.danielhp95.caracole.server.lookups.CataloguesRunner
import io.github.danielhp95.caracole.server.lookups.AudioRunner
import io.github.danielhp95.caracole.server.lookups.YouTubeRunners
import io.github.danielhp95.caracole.server.lookups.YouTubeSheetRunner
import io.github.danielhp95.caracole.server.lookups.YouTubeSearchRunner
import io.github.danielhp95.caracole.server.lookups.YouTubeVideoRunner
import io.github.danielhp95.caracole.server.lookups.ModelsRunner
import io.github.danielhp95.caracole.server.lookups.GetRunner
import io.github.danielhp95.caracole.server.lookups.HarmonicaRunner
import io.github.danielhp95.caracole.server.lookups.HarpTabsRunner
import io.github.danielhp95.caracole.server.lookups.InboxRetry
import io.github.danielhp95.caracole.server.lookups.InboxRunner
import io.github.danielhp95.caracole.server.lookups.InboxShare
import io.github.danielhp95.caracole.server.lookups.LaCuerdaRunner
import io.github.danielhp95.caracole.server.lookups.LyricsRunner
import io.github.danielhp95.caracole.server.lookups.RenderRunner
import io.github.danielhp95.caracole.server.lookups.ReviewRunner
import io.github.danielhp95.caracole.server.lookups.UgLinkRunner
import io.github.danielhp95.caracole.server.lookups.VersionsRunner
import io.github.danielhp95.caracole.server.page.KeptPage
import io.github.danielhp95.caracole.server.page.LibraryAssets
import io.github.danielhp95.caracole.server.page.LibraryPage
import io.github.danielhp95.caracole.server.page.MirrorPageData
import io.github.danielhp95.caracole.server.page.PageRoutes
import io.github.danielhp95.caracole.core.sync.Behind
import io.github.danielhp95.caracole.core.sync.KnownComputer
import io.github.danielhp95.caracole.server.page.PhonePageData
import io.github.danielhp95.caracole.server.page.ServerControls
import io.github.danielhp95.caracole.server.page.SongbookSection
import io.github.danielhp95.caracole.server.page.StartCard
import io.github.danielhp95.caracole.server.routes.AudioRoutes
import io.github.danielhp95.caracole.server.routes.ExportRoutes
import io.github.danielhp95.caracole.server.routes.YouTubeRoutes
import io.github.danielhp95.caracole.server.routes.GuitarRoutes
import io.github.danielhp95.caracole.server.routes.HarmonicaRoutes
import io.github.danielhp95.caracole.server.routes.LibraryRoutes
import io.github.danielhp95.caracole.server.routes.LookupRoutes
import io.github.danielhp95.caracole.server.routes.PagesRoutes
import io.github.danielhp95.caracole.server.routes.JournalExportRoutes
import io.github.danielhp95.caracole.server.routes.RequestsRoutes
import io.github.danielhp95.caracole.server.routes.ReviewRoutes
import io.github.danielhp95.caracole.server.routes.SearchRoutes
import io.github.danielhp95.caracole.server.routes.ShareRoutes
import io.github.danielhp95.caracole.server.routes.share.SharePictures
import io.github.danielhp95.caracole.server.routes.share.ShareReader
import io.github.danielhp95.caracole.server.routes.SongbookRoutes
import io.github.danielhp95.caracole.server.routes.SyncFileRoutes
import io.github.danielhp95.caracole.server.routes.SyncRoutes
import io.github.danielhp95.caracole.server.routes.SyncSettings
import io.github.danielhp95.caracole.server.routes.TunerRoutes
import io.github.danielhp95.caracole.server.routes.LyricsRoutes
import io.github.danielhp95.caracole.server.routes.UgLinkRoutes
import io.github.danielhp95.caracole.server.routes.sync.Exports
import io.github.danielhp95.caracole.server.routes.sync.Imports
import io.github.danielhp95.caracole.server.routes.sync.MirrorPages
import io.github.danielhp95.caracole.server.routes.VersionsRoutes
import io.github.danielhp95.caracole.server.songbooks.SongbookPagesImpl
import io.github.danielhp95.caracole.server.songbooks.SongbookRunner
import io.github.danielhp95.caracole.viewer.render.PagesDesign
import io.github.danielhp95.caracole.viewer.render.PhoneRender
import io.github.danielhp95.caracole.viewer.harptab.HarpTabs
import io.github.danielhp95.caracole.viewer.sheet.KeyMemo
import io.github.danielhp95.caracole.viewer.version.Versions
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import io.github.danielhp95.caracole.viewer.autochords.ChordModels
import java.io.File
import java.time.Instant
import java.time.LocalDate
import java.time.temporal.ChronoUnit
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import io.github.danielhp95.caracole.mirror.SyncEngine as MirrorSync

/**
 * What the phone's caracole is made of: the app's files and folders, its scope, the computer's address it
 * remembers, the launch's secret and form token, and [transport]: how a request reaches a site, by provider, read on
 * every request (the app's `RealTransport`; a test's refusing or fake transport: it has no default, so no test ever
 * reaches a site by accident). [searchesLacuerda] false: `/api/search`'s `lacuerda_search` null, as the computer's
 * `WebApp(searches_lacuerda=False)` (CaracoleTestRunner's). [catalogues]: where the site catalogues' job lists
 * GitHub's release (GitHub's API; a device test's GitHub on loopback), and [metered]: whether the network is metered
 * now, read as the job runs (the app's ConnectivityManager; none metered by default). [youtube]: the app's yt-dlp (the
 * debug build's :youtube, `ProcessYtDlp` through `YtDlpClient`, one gate a run opened in the main process), null in a
 * build without it. [models]: where the chord
 * models' job downloads them from, with this build's pins (ModelFiles.carried(): `:ml` puts them on the classpath,
 * the release's as a debug build's; a device test's GitHub on loopback and pins of its own), null for a build that
 * carries none (one without `:ml`), whose job and Settings say so. [chords]: the chord models that hear a song's audio
 * (`:ml`'s MlChordModels, E22's), null where nothing can hear (a build without `:ml`, a test's): the audio job then
 * refuses in its words; a phone `:ml` can't hear on (x86_64, Android 12, little memory) says why through
 * ChordModels.phoneProblem.
 * [examiner]: the reader of an audio file's length and tags the audio store needs (the app's, E24's); by default one
 * that reads none ([NO_EXAMINER]: every file refused as audio caracole doesn't read here).
 * [sounds]: what takes the sound out of a video the owner gives (the app's, beside the examiner's); by default none.
 * [build]: which build of [version] this is (the app's version code and install time), in the stamp the library page's
 * data is kept on disk under (Phone.pageStamp): a new install never reads the page another build kept.
 */
data class PhoneDeps(val database: Database, val libraryDir: File, val stateDir: File, val mirror: Mirror?,
                     val scope: CoroutineScope, val settings: SyncSettings, val secret: String, val csrf: String,
                     val transport: (provider: String) -> Transport, val version: String = SyncEngine.CARACOLE,
                     val alerts: Alerts = Alerts.NONE, val pacing: Pacing = Pacing.REAL,
                     val searchesLacuerda: Boolean = true,
                     val catalogues: (Http) -> CatalogueSource = { CatalogueSource.Api(it) },
                     val metered: () -> Boolean = { false },
                     val youtube: YouTubeEngine? = null,
                     val models: ModelsSource? = ModelFiles.carried()?.let { pins -> ModelsSource(pins = { pins }) },
                     val chords: ChordModels? = null, val examiner: AudioStore.Examiner = NO_EXAMINER,
                     val sounds: AudioStore.Sounds = AudioStore.Sounds { _, _, _ -> null },
                     val build: String = "") {
    companion object {
        /** An examiner that reads no audio: what it is handed is refused (AudioStore's NOT_AUDIO), as a phone whose app
         * gave none reads no file. */
        val NO_EXAMINER = AudioStore.Examiner { _, _ -> throw IllegalStateException("not audio caracole reads here") }
    }
}

/**
 * The phone's caracole, assembled: its route modules in this order, PageRoutes, SearchRoutes, JobsRoutes,
 * RequestsRoutes, JournalExportRoutes (the Journal's debugging files), SyncRoutes ([sync], public for the app's
 * unattended sync), SyncFileRoutes (Export and Import a file,
 * whose Sync SyncRoutes hands it; an import's pages a layer of the mirror, the engine's `pagesFromFile`; the export's
 * pages MirrorPages over the mirror), LibraryRoutes, LookupRoutes, UgLinkRoutes (a UG link pasted into the search
 * box), LyricsRoutes (a song's lyrics looked up under a name typed), then milestone 6's, SongbookRoutes, VersionsRoutes,
 * HarmonicaRoutes, ReviewRoutes, ExportRoutes, GuitarRoutes and TunerRoutes (the tuner a sheet's bar opens),
 * AudioRoutes (a sheet from an audio file: the "+" and a card's entry, its uploads staged in [audio], refused while [audioProblem] says why), then YouTubeRoutes
 * ([youtubeRoutes]: a sheet from a YouTube video, a pasted video's panel), then the phone's own ShareRoutes (a song
 * shared to the app, a link alone read by asking its service once: ShareReader; an audio file shared, its page, through
 * [audioRoutes]); the
 * library's files behind them; one job queue for every write, its requests kept in `stateDir/requests.jsonl`
 * (JobHistory.at) across the app's restarts, its command runners (`get`, `versions`, `lacuerda`,
 * `harptabs`, `ug`, `review`, `harmonica`, `render`, `songbook`, `inbox`, `backup`, `catalogues`: [catalogues],
 * `models`: [models], `audio`: AudioRunner over [audio] and [PhoneDeps.chords], `youtube`: YouTubeSheetRunner over
 * [PhoneDeps.youtube] and the same, and its `--video` YouTubeVideoRunner's), and
 * after each job [afterJob]; the
 * phone's own pages ([render]: through its seam the lookup's pdf stage, what follows a sync's take, and the render job
 * queued by [start] when pages are owed), its songbooks' ([songbookPages]: through its seam the songbooks stage); and
 * the local server. Its page has the Sync tab (ServerControls.sync). Building it queues nothing: the app calls
 * [start] once it has wired the queue's listeners. [render] null: the phone's own PhoneRender (a test gives another).
 * The skeletons write it; a lane that must change it is named in its brief.
 */
class Phone(private val deps: PhoneDeps, render: PhoneRender? = null) {
    val queue: JobQueue
    private val store = LibraryStore(deps.libraryDir, File(deps.stateDir, AudioStore.FOLDER),
                                     YouTubeAudio.folder(File(deps.stateDir, "cache")))
    /** The sheets' keys the library page estimated ([KeyMemo]), kept across the app's starts under its version: read
     * as the phone is made, written after a page build that added to them. */
    private val keyMemo = File(deps.stateDir, KEY_MEMO).also { KeyMemo.load(it, deps.version) }

    private val mirrored = MirrorPageData(deps.mirror)

    /** The computer's recordings, which the phone gets from it as they are first played and keeps in
     * `stateDir/cache/recordings/`: of the computer the last sync was with, at the address typed now. */
    private val computers = ComputersRecordings(File(deps.stateDir, "cache/recordings"), mirrored::computerCards, computer = { db ->
        deps.settings.address?.let { at -> KnownComputer.last(db)?.let { ComputersRecordings.Computer(at, it.name) } }
    }).also { it.sweep() }

    private val cards = PhonePageData(mirrored, store, caracole = PhonePageData.shownVersion(deps.version),
                                      youtubeProblem = { cfg -> youtubeProblemOf(cfg) }, recordings = computers,
                                      givenLength = ::givenLength)

    /** The pages the phone makes itself (milestone 5). */
    val render: PhoneRender = render ?: PhoneRender(deps.database, deps.libraryDir, deps.mirror, deps.version)

    /** The songbooks' pages the phone makes itself (milestone 6), of the mirror's sheets where the songs' pages are
     * the computer's, at the phone's build. */
    val songbookPages = SongbookPagesImpl(deps.database, store, deps.mirror, this.render::build)

    /** The phone's settings now: config.py's defaults with what the computer gave at the last sync. */
    private fun config(): PhoneConfig = deps.database.read { db -> PhoneConfig.read(db) }

    /** A lookup's clients, each request sent through the transport the deps give now. */
    private fun clients(): Clients = Clients(config(), File(deps.stateDir, "cache"),
                                             { provider -> Transport { request -> deps.transport(provider).send(request) } },
                                             deps.pacing)

    val parts: PhoneParts

    /** The app's yt-dlp ([PhoneDeps.youtube]): null in a build that carries none (the release, until stage Y5). */
    val youtube: YouTubeEngine? = deps.youtube

    /** The site catalogues' job (`catalogues`), which the app queues ([CataloguesRunner.spec]): GitHub's release read
     * through its API (the owner's choice S1; [PhoneDeps.catalogues], a test's GitHub), asked with caracole's user
     * agent as the settings say it when it runs, stopping for the owner's go-ahead on a network the app says is
     * metered ([PhoneDeps.metered]). */
    val catalogues: CataloguesRunner

    /** The chord models' job (`models`), which the app queues ([ModelsRunner.spec]) and removes ([ModelsRunner.remove]),
     * and the one answer to whether they are here ([ModelsRunner.ready]): [PhoneDeps.models] (null, a build that
     * carries none: the job refuses in its words), stopping for the owner's go-ahead on a metered network as the
     * catalogues do ([PhoneDeps.metered]). */
    val models: ModelsRunner

    /** The audio the owner gave, `stateDir/audio/` ([AudioStore], the audio job's and the audio routes'). */
    val audio: AudioStore

    init {
        val commands = HashMap<String, io.github.danielhp95.caracole.server.jobs.CommandRunner>()
        queue = JobQueue(deps.scope, commands = Commands(commands), history = JobHistory.at(deps.stateDir))
        // The lookup's seams are the real ones, PhoneRender's and SongbookPagesImpl's (SongPages.NONE and
        // SongbookPages.NONE are the corpus's lookup replays', a caracole that makes no page).
        parts = PhoneParts(deps.database, store, deps.stateDir, ::config, queue, cards, ::clients, this.render.seam,
                           songbookPages.seam, deps.alerts, deps.pacing, deps.searchesLacuerda)
        commands["get"] = GetRunner(parts)
        commands["versions"] = VersionsRunner(parts)
        commands["lacuerda"] = LaCuerdaRunner(parts)
        commands["harptabs"] = HarpTabsRunner(parts)
        commands["ug"] = UgLinkRunner(parts)
        commands["review"] = ReviewRunner(parts)
        commands["harmonica"] = HarmonicaRunner(parts)
        commands["render"] = RenderRunner(parts)
        commands["songbook"] = SongbookRunner(parts)
        commands["inbox"] = InboxRunner(parts)
        commands["backup"] = BackupRunner(parts)
        catalogues = CataloguesRunner(parts, source = deps.catalogues, metered = deps.metered,
                                      forget = { search.invalidate() })
        catalogues.sweep()  // the file an import killed in its middle left (up to the whole unpacked index)
        commands[CataloguesRunner.COMMAND] = catalogues
        models = ModelsRunner(parts, deps.models, metered = deps.metered)
        models.sweep()  // what a download killed in its middle left beside the models' folder
        commands[ModelsRunner.COMMAND] = models
        audio = AudioStore(deps.stateDir, deps.examiner, sounds = deps.sounds)
        commands[AudioRunner.COMMAND] = AudioRunner(parts, deps.chords, audio, problem = ::audioProblem,
                                                    names = models::names,
                                                    hold = { hearing -> models.holding(hearing) },
                                                    letGoCopy = computers::letGo)
        commands["lyrics"] = LyricsRunner(parts, deps.chords, audio, problem = ::audioProblem, names = models::names,
                                          hold = { hearing -> models.holding(hearing) })
        tidyAudio()  // the given audio no song names (a merge's older file, a removal's), as the phone starts
        commands[YouTubeSheetRunner.COMMAND] = YouTubeRunners(
            YouTubeSheetRunner(parts, deps.youtube, deps.chords, audio, problem = ::youtubeProblem, names = models::names,
                               hold = { hearing -> models.holding(hearing) }, chordsProblem = ::audioProblem,
                               metered = deps.metered),
            YouTubeVideoRunner(parts, deps.youtube, routeWhy = ::youtubeProblem),
            YouTubeSearchRunner(parts, deps.youtube, routeWhy = ::youtubeProblem, metered = deps.metered),
        )
        sweepYouTube()  // the YouTube audio past its days, and what a stopped download left, as the phone starts
    }

    /** Why this phone makes no sheet from a YouTube video now, or null (YouTubeSheetRunner.problemOf over the
     * settings, [PhoneDeps.chords], [ModelsRunner.ready] and [PhoneDeps.youtube]): the job's refusal. */
    fun youtubeProblem(): String? = youtubeProblemOf(config())

    /** [youtubeProblem] under the settings [cfg] a caller has read already (the Sites tab's, inside a read of its
     * own: no read nested in it). */
    private fun youtubeProblemOf(cfg: PhoneConfig): String? =
        YouTubeSheetRunner.problemOf(cfg, deps.youtube, deps.chords, models.ready())

    /** Why the library page offers no sheet from a YouTube video now (`server.youtube.why`, the design's §5.6), null
     * where it does: [youtubeProblem]'s reasons, then YouTube cooling down after a block, "YouTube refused caracole;
     * asked again after …" ("Out of date" offers it all the same: its audio stage says so). */
    fun youtubeOffered(): String? {
        val problem = youtubeProblem()  // its config read first: no read nested in the one below
        return deps.database.read { db -> YouTubeRoutes.offered(problem, db, Instant.now()) }
    }

    /** YouTubeAudio.sweep of the phone's YouTube audio, in a write of its own. */
    private fun sweepYouTube() {
        deps.database.writeBlocking { db ->
            YouTubeAudio.sweep(db, YouTubeAudio.folder(File(deps.stateDir, "cache")), Instant.now(), Stamps.now())
        }
    }

    /** Why this phone makes no sheet from an audio file now, or null (AudioRunner.problemOf over [PhoneDeps.chords]
     * and [ModelsRunner.ready]): the audio job's refusal, and the one answer E24's routes and `server.audio` give. */
    fun audioProblem(): String? = AudioRunner.problemOf(deps.chords, models.ready())

    /** What keeps this phone from making chords whatever the models' files (its Android, its processor, its memory:
     * ChordModels.phoneProblem), or null: Settings' row says it in place of a download (no chords at all: the
     * release's LibraryPage.AUDIO_PROBLEM). */
    fun chordsProblem(): String? = deps.chords.let { chords -> if (chords == null) LibraryPage.AUDIO_PROBLEM else chords.phoneProblem() }

    /** The kept audio files no song names deleted (audio_store.tidy, the computer's scan step's): at the phone's start
     * and after a sync's take, in a write of their own, never under the store's lock. */
    private fun tidyAudio() {
        deps.database.writeBlocking { db -> audio.tidy(db) }
    }

    /** The songs' recordings, put in their sheets' pages as they are sent, and played from there. */
    private val recordings = Recordings(deps.database, audio, makes = { audioProblem() == null }, computers = computers)

    private fun givenLength(file: File): Double? = recordings.lengthOf(file)

    /** The audio routes (a sheet from an audio file: the "+", a card's entry), and an audio file shared to the app
     * staged through them (AudioRoutes.stageShared, the app's ShareActivity) for ShareRoutes' `/share/audio`. */
    val audioRoutes: AudioRoutes = AudioRoutes(parts, audio, ::audioProblem, recordings = recordings)

    /** The files shared to the app that wait for a song, tried again after each job. */
    private val inbox = InboxRetry(parts)

    /** /api/search; its `youtube` read with [youtubeProblem] and the network ([PhoneDeps.metered]: none sent by itself
     * on a metered one). */
    val search: SearchRoutes = SearchRoutes(deps.database, cards, searchesLacuerda = deps.searchesLacuerda,
                                            cacheDir = File(deps.stateDir, "cache"), youtube = {
        SearchRoutes.YouTubeAsked(youtubeProblem(), if (deps.metered()) YouTubeSearchRunner.METERED else null)
    }, ownWords = PhoneWords::search)

    /** The phone's own words where the ports' aren't true on a phone (PhoneWords): every route's answer, and the
     * alert of a request that failed. */
    val words: PhoneWords.Speaker = PhoneWords.Speaker(deps.database)

    private val engine = SyncEngine(
        deps.database, store, deps.stateDir,
        client = { address -> PeerClient(ServerAddress.parse(address)) },
        mirrorRefresh = deps.mirror?.let { mirror ->
            { address: String, say: (String) -> Unit ->
                withContext(Dispatchers.IO) {
                    // How many of the pages the phone lacks are copied, as they come ("120 of 640 pages").
                    MirrorSync(mirror).sync(ServerAddress.parse(address), progress = { at ->
                        if (at.total > 0) say("${at.done} of ${at.total} pages")
                    })
                }
                Unit
            }
        },
        // An import's pages kept as a layer of the mirror, the layers then cut to what the phone still serves.
        pagesFromFile = deps.mirror?.let { SyncFileRoutes.pagesFromFile(it, deps.libraryDir, PhoneGate(deps.database)) },
        // A song's [version] and [harmonica] entries checked as overrides.put_song_entries reads them back.
        checks = OVERRIDE_CHECKS,
    ).also { it.sweep() }  // the index files a sync killed in its middle left

    /** The Sync tab's routes, which the app's unattended sync (`alone`) and Settings' Test (`tested`) ask too. */
    val sync: SyncRoutes = SyncRoutes(engine, queue, deps.settings, deps.database, afterSync = ::afterSync)

    /** The exports made for their one download (`stateDir/cache/peer/`), every one an earlier start left cleared. */
    private val exports = Exports(File(deps.stateDir, "cache")).also { it.clear() }

    /** Export and Import a file: a file staged in `stateDir/peer/import-<id>/`, its import the engine's; the export's
     * pages the mirror's and its layers' (MirrorPages), its start page the phone's own library page's data. */
    private val files = SyncFileRoutes(
        engine, queue, deps.database, deps.libraryDir, Imports(deps.stateDir), exports,
        pages = { MirrorPages(deps.mirror, deps.database.read { db -> MirrorPages.startPage(cards.data(db, now())) }) },
        afterSync = ::afterSync, version = deps.version,
    ).also { sync.files = it }

    /** A sheet from a YouTube video, a pasted video's panel and a search's suggested video (POST /youtube, GET
     * /api/youtube/video, POST /youtube/video, POST /youtube/search, GET /youtube/thumb/), refused where
     * [youtubeProblem] says why, a search on a metered network ([PhoneDeps.metered]); POST /request with `youtube` is
     * handed to it by LibraryRoutes. */
    val youtubeRoutes: YouTubeRoutes = YouTubeRoutes(parts, audio, ::youtubeProblem, metered = deps.metered)

    /** The Journal tab's routes, whose drawing of the Journal its debugging files hold too. */
    private val requests = RequestsRoutes(parts, outcomeWords = words::outcome, printed = words::printed)

    /** The library page's routes, its data kept between requests under [pageFingerprint], and across the app's
     * starts in `stateDir/cache/page/library.kept` ([KEPT_PAGE]) under [pageStamp], written in the background. */
    private val pages = PageRoutes(deps.database, LibraryPage(LibraryAssets.load()), cards, ::controls,
                                   libraryName = { config().libraryName.orEmpty() },
                                   keeping = PageRoutes.Keeping(::pageFingerprint, ::held, stamp = ::pageStamp,
                                                                starting = ::starting, awaitStart = ::awaitStart),
                                   kept = KeptPage(file = File(deps.stateDir, KEPT_PAGE),
                                                   later = { write -> deps.scope.launch(Dispatchers.IO) { write.run() } }),
                                   afterBuild = { KeyMemo.save(keyMemo, deps.version) }, changes = { queue.changes })

    private val shareReader = ShareReader(parts)

    /** The route modules, in their order. */
    val modules: List<RouteModule> = listOf(
        pages,
        search,
        JobsRoutes(queue, cards, deps.database, songbooks = { db -> SongbookSection.data(db, store, deps.mirror, cards) },
                   pageToken = { pages.token() }),
        requests,
        // The Journal's debugging files: nothing secret in them, the computer's address as the phone keeps it put out
        JournalExportRoutes(queue, deps.database, ::config, requests::journal, SyncEngine.CARACOLE, deps.version,
                            secrets = { listOf(deps.csrf, deps.secret) + JournalExportRoutes.addressForms(deps.settings.address) }),
        sync,
        files,
        LibraryRoutes(store, queue, cards, deps.database, youtube = youtubeRoutes::sheetFromYoutube),
        LookupRoutes(parts),
        UgLinkRoutes(parts),
        LyricsRoutes(parts, fileLength = { path ->
            java.io.File(path).takeIf { it.isFile }?.let { runCatching { audio.formatAndLength(it).second }.getOrNull() }
        }),
        SongbookRoutes(parts),
        VersionsRoutes(parts, deps.csrf),
        HarmonicaRoutes(parts, deps.csrf),
        ReviewRoutes(parts, deps.csrf),
        ExportRoutes(parts),
        GuitarRoutes(parts),
        TunerRoutes(libraryName = { LibraryName.phone(config().libraryName) }),
        audioRoutes,
        youtubeRoutes,
        ShareRoutes(deps.database, search, deps.csrf, libraryName = { config().libraryName.orEmpty() },
                    links = shareReader, youtube = youtubeRoutes, audio = audioRoutes,
                    pictures = SharePictures(parts, shareReader)),
        PagesRoutes(deps.database, queue, cards, redraw = ::redrawPages, notNow = ::keepPages),
    )

    val app: App = App(
        AppConfig(csrf = deps.csrf, secret = deps.secret, libraryName = { config().libraryName.orEmpty() },
                  words = words),
        modules = modules,
        files = LibraryFiles(deps.libraryDir, deps.mirror, PhoneGate(deps.database), deps.database, recordings),
    )

    val server: LocalServer = LocalServer(app)

    init {
        queue.onEnd = ::afterJob
        queue.remake = ::remade
    }

    /** A request of the phone's own that an earlier start left in the Journal (Android ended the app in its middle, say),
     * for its Try again: what its kind and its key say whole (a download, with its go-ahead, the pages, a backup, a
     * restore of a backup still here, a shared file still waiting). Null for the rest, asked again where they were
     * asked. */
    private fun remade(job: Job): JobSpec? = when (job.spec.kind) {
        PhoneKinds.CATALOGUES.kind -> catalogues.spec(job.key == PhoneKinds.CATALOGUES.key + CataloguesRunner.GO)
        PhoneKinds.MODELS.kind -> models.spec(job.key == PhoneKinds.MODELS.key + ModelsRunner.GO)
        PhoneKinds.RENDER.kind -> renderSpec(PhoneKinds.RENDER)
        PhoneKinds.REDRAW.kind -> renderSpec(PhoneKinds.REDRAW)
        PhoneKinds.BACKUP.kind -> BackupRunner(parts).backup(job.key.removePrefix(PhoneKinds.BACKUP.key))
        PhoneKinds.RESTORE.kind ->
            Backups.of(File(File(deps.stateDir, Backups.FOLDER), job.key.removePrefix(PhoneKinds.RESTORE.key)))
                ?.let { BackupRunner(parts).restore(it) }
        PhoneKinds.INBOX.kind -> InboxShare.spec(parts, job.key.removePrefix(PhoneKinds.INBOX.key))
        else -> null
    }

    /** Whether the app's start goes on after the phone's server answers ([startLater]): until [start] is over. */
    @Volatile private var later = false
    private val started = CountDownLatch(1)

    /** The app's (Caracole): [start] comes later, once the library page is drawn, so the library page served before it
     * asks its check, which waits for it (PageRoutes.token). Called before the server starts: the sheets' design is
     * noted now ([settle]), so [start] writes nothing a page served before it would miss. */
    fun startLater() {
        later = true
        settle()
    }

    /** The design the phone's pages are in, noted before any is made (PagesDesign.settle: a phone with none takes this
     * design silently), and the question a newer one asks not asked where the mirror's pages are all of it already
     * (PhoneRender.takeDesign); read first, so that a start writes nothing once it is noted (a write moves the library
     * page's fingerprint). */
    private fun settle() {
        if (deps.database.read { db -> db.kvGet(PagesDesign.DESIGN_KEY) == null }) {
            deps.database.writeBlocking { db -> PagesDesign.settle(db) }
        }
        if (deps.database.read { db -> PagesDesign.question(db) != null }) render.takeDesign()
    }

    private fun starting(): Boolean = later && started.count > 0

    /** [start] over, or [START_WAIT_SECONDS] gone. */
    private fun awaitStart() {
        started.await(START_WAIT_SECONDS, TimeUnit.SECONDS)
    }

    /**
     * What the phone queues at its start, called by the app once it has wired the queue's listeners (Caracole.start:
     * `queue.onBusy`, so the foreground service hears every job, this one too): the render job when the phone owes
     * pages ([PhoneRender.stale]: a new build's, say). Nothing while the render is neutral, nor while the overrides
     * can't be read (OverridesError): the phone starts all the same, so that its Backups can restore a library. Then
     * the database's warm-up, one search in the background (Database.warmUp). The app calls it once the library page
     * is drawn ([startLater]), so neither competes with the first page.
     */
    fun start() {
        try {
            settle()
            val stale = try {
                render.stale()
            } catch (_: OverridesError) {
                false
            }
            if (stale) renderAgain()
        } finally {
            started.countDown()
        }
        // The database's warm-up (Warmup): one search in the background, so the owner's first is quick.
        deps.scope.launch(Dispatchers.IO) { runCatching { deps.database.warmUp() } }
    }

    /** After a sync's take, inside the sync's job (SyncRoutes' `afterSync`, its stages over): the copy reloaded, the
     * phone's pages of what the take moved forgotten, the search's answers forgotten, and the pages owed then made by
     * the render job, queued after the sync, never inside it, which makes the phone's songbook pages again after them;
     * with none owed, those songbook pages made again now (SongbookPagesImpl.renderOwn: a song the take moved, its
     * sheet the mirror's now). A full queue leaves them owed, for the next start's or take's render job. */
    internal fun afterSync() {
        tidyAudio()  // a song the take removed, or merged into another, leaves its given audio to go
        deps.mirror?.reload()
        deps.database.read(computers::tidy)  // and the copies of what the computer's new page names no more
        val owed = render.afterSync()
        if (!owed) deps.database.writeBlocking { db -> songbookPages.renderOwn(db) }
        search.invalidate()
        if (owed) {
            try {
                renderAgain()
            } catch (_: QueueFull) {
            }
        }
    }

    /** After each job: the search's answers forgotten (a lookup, a sync or an import may have changed what it
     * finds), a job that failed told ([Alerts.failed]: the app decides whether its owner was looking), the pages of
     * its song owed and the render job queued when it moved the song and made no page of it ([PhoneRender.moved]: a
     * review's answer, a LaCuerda pick noted; a full queue leaves them owed, for the next start), what a restore owes
     * ([afterRestore]), and the files shared to the app that wait for a song tried again ([InboxRetry]). */
    private fun afterJob(job: Job) {
        search.invalidate()
        if (job.state == Job.FAILED && !job.quiet) {
            deps.alerts.failed(job.display, words.line(JobViews.line(job).text))
        }
        if (job.state == Job.DONE && job.spec.kind != PhoneKinds.RENDER.kind && job.spec.kind != PhoneKinds.REDRAW.kind &&
            deps.database.read { db ->
                // its song: the one it named, else the song of its key (a review's, keyed by its song alone)
                val song = job.songId ?: Songs.byKey(db, job.key)?.id
                song != null && render.moved(db, song)
            }) {
            deps.database.writeBlocking { db -> render.owe(db) }
            try {
                renderAgain()
            } catch (_: QueueFull) {
            }
        }
        if (job.spec.kind == PhoneKinds.RESTORE.kind && (job.state == Job.DONE || job.state == Job.FAILED)) afterRestore()
        inbox.afterJob(job)
        if (noteNoSheet(job)) onNoSheet()
    }

    /** After a restore, asked on the Backups screen or run again from the Journal, done, or failed once its tables came
     * back (Backups.PartlyRestored; nothing for one refused whole): the copy of the computer's library read again, and
     * the phone's pages, every one owed, made again by the render job; a full queue leaves them owed, for the next
     * start's. */
    private fun afterRestore() {
        deps.mirror?.reload()
        if (!render.stale()) return
        try {
            renderAgain()
        } catch (_: QueueFull) {
        }
    }

    /** The automatic YouTube pass (the design's §5.3): what the app's YouTubeWorker runs. */
    val youtubeAuto: YouTubeAuto = YouTubeAuto(parts, ::youtubeProblem, deps.metered,
                                               outdated = { db, now -> Outdated.state(db, deps.youtube?.version, now) })

    /** Told after a lookup left its song "Not on the sites" (noted for the automatic pass): the app's YouTubeWorker
     * .soon; nothing by default. Never inside a job: a lookup never runs yt-dlp. */
    @Volatile var onNoSheet: () -> Unit = {}

    /** A lookup done whose outcome is "Not on the sites" (Outcomes, as the Requests tab says it) notes its song for the
     * automatic pass, kv `youtube-wanted:<id>` (Due.WANTED_PREFIX), its time; whether it did. */
    private fun noteNoSheet(job: Job): Boolean {
        if (deps.youtube == null) return false  // no yt-dlp: no pass to note a song for
        if (job.state != Job.DONE || !job.looksUp) return false
        val now = Instant.now()
        val song = deps.database.read { db ->
            val (id, facts) = SongFacts.ended(queue).songOf(db, job, parts.cards, now)
            val outcome = Outcomes.outcome(job, JobViews.line(job, facts = facts), facts, id)
            id.takeIf { outcome.word == Outcomes.NOT_ON_THE_SITES }
        } ?: return false
        deps.database.writeBlocking { db -> db.kvSetJson(Due.WANTED_PREFIX + song, JsonPrimitive(Stamps.of(now))) }
        return true
    }

    /** Redraw (the library page's answer, Settings' Redraw sheets): the render job queued under its name, which takes
     * this design as it starts and owes every song's pages ([renderAgain], PhoneRender.redraw), then draws them, its
     * progress in the Journal. Nothing is written before: one cancelled in the queue leaves the question and the sheets
     * as they were (caracole serve's `render --redraw` alike), a render job that runs ends in the design it began in,
     * and the tap waits for no other job's write (the catalogues' import is one, of a minute or more). */
    fun redrawPages(): Job = renderAgain(PhoneKinds.REDRAW)

    /** Not now (the library page's answer): what its card offers put away, which Settings offers still. The design
     * declined noted, where the page asked, the pages left as they are; and the newer file of the site catalogues said
     * (CataloguesCheck); neither while its own job waits or runs. Noted within [NOTED_MILLIS], or, while another job
     * writes for longer than that (the catalogues' import), once it has: the answer never waits for it. */
    fun keepPages() {
        val going = queue.snapshot().filter { it.active }.map { it.spec.kind }
        val noted = deps.scope.async(Dispatchers.IO) {
            deps.database.write { db ->
                if (PhoneKinds.REDRAW.kind !in going && PagesDesign.question(db) != null) PagesDesign.decline(db)
                if (PhoneKinds.CATALOGUES.kind !in going) CataloguesCheck.toSay(db)?.let { CataloguesCheck.said(db, it.name) }
            }
        }
        runBlocking { withTimeoutOrNull(NOTED_MILLIS) { noted.await() } }
    }

    /** Whether the phone's pages are in this build's design (Settings' line): false while the question waits. */
    fun pagesCurrent(): Boolean = deps.database.read { db -> !PagesDesign.pending(db) }

    /**
     * The render job (PhoneKinds' render kind, keyed by the phone's build, its words PhoneKinds'): the pages the phone
     * owes made by this build, the lookups queued meanwhile run first between two songs (JobContext.yieldToQueued), its
     * stage saying how far, then the songbook pages the phone made made again where their songs or the build moved
     * (SongbookPagesImpl.renderOwn); a song whose pages couldn't be made fails the job, with why. One waiting already
     * is joined. A Redraw's ([redrawPages]) takes this build's design first and owes every song's pages.
     */
    fun renderAgain(kind: PhoneKinds.Kind = PhoneKinds.RENDER): Job = queue.submit(renderSpec(kind)).first

    private fun renderSpec(kind: PhoneKinds.Kind): JobSpec {
        val stage = kind.stage.first
        return JobSpec(
            title = kind.title, key = kind.key + render.build(), kind = kind.kind,
            display = kind.display, stages = listOf(kind.stage),
            run = { job ->
                job.stage(stage, "running")
                if (kind == PhoneKinds.REDRAW) deps.database.writeBlocking { db -> render.redraw(db) }
                val made = render.renderStale(between = { job.yieldToQueued() }) { done, total ->
                    job.stage(stage, "running", PhoneKinds.fill(kind.running, "done" to done, "total" to total))
                    job.progress(stage, done.toLong(), total.toLong())  // as numbers: the page's bar
                }
                deps.database.writeBlocking { db -> songbookPages.renderOwn(db) }
                search.invalidate()
                val failed = made.failed.values.firstOrNull()
                if (failed != null) {
                    val line = PhoneKinds.fill(kind.failed, "why" to failed)
                    job.stage(stage, "failed", line)
                    throw IllegalStateException(line)
                }
                // a redraw counts every song it drew, whether or not its bytes changed
                val n = if (kind == PhoneKinds.REDRAW) made.written + made.unchanged else made.written
                job.stage(stage, "done", PhoneKinds.fill(kind.done, "songs" to PhoneKinds.songs(n.toLong())))
            },
        )
    }

    /** The songs a review must come first for (library_routes.library's `held`: LookupForms.reviewFirst, as POST
     * /fetch refuses them), which the page offers no Fetch for: none while the overrides can't be read (the page says
     * what is wrong with them; POST /fetch refuses as it can). Read in the page's build alone (PageRoutes.Keeping):
     * the kept page's `fetchable`, which no request's [controls] carries again. */
    private fun held(db: io.github.danielhp95.caracole.core.db.Db): Set<Long> {
        val overrides = try {
            Overrides.read(db)
        } catch (_: OverridesError) {
            return emptySet()
        }
        return Songs.list(db).filter { LookupForms.reviewFirst(it, overrides) }.mapTo(HashSet()) { it.id }
    }

    /**
     * What the library page's data is read from, as it is now (PageRoutes' fingerprint; the spec's D2): equal only
     * while none of it moved. Each part, and the write it sees:
     *
     * - `Database.writeCount`: any write of this process (a job, the sync's take, a restore, the catalogues' merge, a
     *   WorkManager pass, a route's write), the overrides and the settings among them;
     * - caracole.sqlite's and its `-wal`'s identity (KeyMemo.identity: the file, its size and time): a write by
     *   another connection, a database put in its place;
     * - the queue's requests ended ([JobQueue.ended]): what a job wrote that no count sees (the models' files, say);
     * - the mirror's list as the page reads it (the very one, until a sync's take reloads it) and its file's identity,
     *   the layers as read and each one's list's identity: a sync's or an import's pages;
     * - each folder two deep in the library (each song's, `Artist/Title`, and each songbook's, `_songbooks/<folder>`),
     *   and each one above them, by name with its identity: a file in, out of or put in place of one in a song's
     *   folder, a songbook's pages made;
     * - the folder of the computer's recordings the phone keeps: a card says whether its own is here.
     *
     * A file edited in place in a folder whose time doesn't move is missed for KeptPage.KEPT_MILLIS at most.
     *
     * Each element must print its value (`toString`): the page's token is the hash of the list's text
     * (KeptPage.token). `Same` prints its object's identity.
     */
    internal fun pageFingerprint(): List<Any?> {
        val ended = queue.ended  // first: a job that ends after it builds the next page again
        val writes = deps.database.writeCount
        val db = deps.database.path
        val mirror = deps.mirror
        val layers = mirror?.layers()
        return listOf(
            // what a process starts again (a count, a list as read) or moves as it opens the database (its WAL's time), and
            // the recordings, which a sheet's Play moves with no page built after it: the next start's check sees them
            ended, writes, KeyMemo.identity(File(db.path + "-wal")), mirror?.let { Same(it.manifest()) }, layers?.let(::Same),
            KeyMemo.identity(computers.folder),
            // what survives it ([pageStamp]: from [SURVIVES] on)
            KeyMemo.identity(db), mirror?.let { KeyMemo.identity(it.manifestFile) },
            layers?.map { KeyMemo.identity(it.manifestFile) }, folders(deps.libraryDir),
        )
    }

    /**
     * The stamp the library page's data is kept on disk under (KeptPage.file), of a [fingerprint] taken just before:
     * what of it survives a process (caracole.sqlite's identity, which a checkpoint moves; the mirror's list's file and
     * its layers'; every folder two deep in the library), the app's version and [PhoneDeps.build], the sheets' design
     * (PagesDesign.VERSION), and the day (the cards' and the Sites tab's days said relative to it). A write to the
     * database alone, made after the last build by a process Android then ended, moves none of it, nor does a recording
     * got from the computer: the page's check builds once to see (PageRoutes.token).
     */
    internal fun pageStamp(fingerprint: List<Any?>): String = Canonical.sha256Hex(
        listOf(deps.version, deps.build, PagesDesign.VERSION, LocalDate.now(), fingerprint.drop(SURVIVES))
            .toString().toByteArray(),
    )

    /** An object compared by its identity alone (the mirror's list as read: a new one after each reload). */
    private class Same(val of: Any?) {
        override fun equals(other: Any?): Boolean = other is Same && other.of === of
        override fun hashCode(): Int = System.identityHashCode(of)
        override fun toString(): String = "Same@${System.identityHashCode(of)}"  // in the page's token (KeptPage.token)
    }

    /** Each folder in [dir] and each folder in those, by its path under [dir] with its identity, no link followed. */
    private fun folders(dir: File): List<Pair<String, String?>> {
        val out = ArrayList<Pair<String, String?>>()
        for (top in listed(dir)) {
            out.add(top.name to KeyMemo.identity(top))
            for (inner in listed(top)) out.add("${top.name}/${inner.name}" to KeyMemo.identity(inner))
        }
        return out
    }

    /** The folders in [dir] (no link), by name. */
    private fun listed(dir: File): List<File> = try {
        java.nio.file.Files.newDirectoryStream(dir.toPath()).use { entries ->
            entries.filter { java.nio.file.Files.isDirectory(it, java.nio.file.LinkOption.NOFOLLOW_LINKS) }
                .map { it.toFile() }.sortedBy { it.name }
        }
    } catch (_: java.io.IOException) {
        emptyList()
    } catch (_: java.nio.file.DirectoryIteratorException) {
        emptyList()
    }

    /** The caches the library page keeps in memory dropped, as a new process starts without them: its kept data, the
     * mirror's pages parsed and the Sites tab's counts (PhonePageData.forget), and the sheets' keys in memory read
     * again from the file a start reads (KeyMemo.load: what was saved is kept). For a measure of the first page after
     * a start without killing the process (the spec's call 9). */
    fun forgetPages() {
        pages.forget()
        cards.forget()
        KeyMemo.load(keyMemo, deps.version)
    }

    /** What the served page carries of the queue: the songs with a job that waits or runs, and those jobs; and the
     * Getting started card ([StartCard]: a site's catalogue on the phone, a sync with a computer), the sheets' design
     * question and the newer file of the site catalogues to offer, read in one read. No `held`: the page's `fetchable` is read with its data ([held]), never
     * again for each request. */
    private fun controls(): ServerControls {
        val active = queue.snapshot().filter { it.state == "queued" || it.state == "running" }
        val removing = active.filter { it.spec.kind == "remove" }.mapNotNull { it.spec.songId }.toSet()
        val busy = active.filter { it.spec.kind != "remove" }.mapNotNull { it.spec.songId }.toSet()
        val (start, redraw, newer) = deps.database.read { db ->
            // a sync with a computer: its record (SyncEngine.PEER_KEY), which only a sync's agreement writes
            val synced = db.query("SELECT 1 FROM kv WHERE key >= ? AND key < ? LIMIT 1", SyncEngine.PEER_KEY,
                                  SyncEngine.PEER_KEY.dropLast(1) + ";") { true }.isNotEmpty()
            Triple(StartCard.of(hasIndex = TabCounts.of(db).values.any { it > 0 }, synced = synced),
                   PagesDesign.question(db), CataloguesCheck.toSay(db))  // the page's card asks both (PagesRoutes answers)
        }
        // One side behind: the app's version and the computer's as the last sync learned it (Behind, KnownComputer).
        val behind = deps.database.read { db -> Behind.of(deps.version, KnownComputer.at(db, deps.settings.address.orEmpty())) }
        return ServerControls(
            csrf = deps.csrf, busy = busy, active = active.size, removing = removing,
            jobs = active.map { JobViews.view(it, queue) }, sync = true, guitar = GuitarRoutes.available(),
            audio = audioProblem(),
            inApp = true, youtube = youtubeOffered(), youtubeOff = !config().provider("youtube").enabled, start = start,
            redraw = redraw, behind = behind, catalogues = newer?.words(),
        )
    }

    /** The computer's index in [file] merged, as a job of kind "index" (key "index"), so it never writes beside a
     * sync, and what it read recorded (MergedIndexes: the next sync asks the computer for none of it again); the file
     * is deleted after, and the WAL the merge grew given back (Database.checkpoint). The device tests' and the e2e's
     * way to give the phone an index (the app queues none). */
    fun importIndex(file: File): Job = queue.submit(importSpec(file)).first

    /** [importIndex]'s job: its stage says each step of the merge as a sync's index stage says them (Paced, each
     * step's words its detail: "Importing · gtptabs.com", "Tidying the
     * database"), its line "Merging the computer's catalogues · …" (JobViews). */
    internal fun importSpec(file: File): JobSpec =
        JobSpec(
            title = "Import the computer's catalogues", key = "index", kind = "index", display = "The computer's catalogues",
            stages = listOf("merge" to "Merging the catalogues"),
            run = { job ->
                job.stage("merge", "running")
                val paced = Paced({ words -> job.stage("merge", "running", words) })
                try {
                    val merged = deps.database.write { db ->
                        IndexTransfer.merge(db, file, now(), progress = { paced.say(it.words(), it.step) })
                            .also { MergedIndexes.record(db, it) }
                    }
                    paced.say(MergeProgress.TIDYING)
                    deps.database.checkpoint()
                    search.invalidate()
                    job.stage("merge", "done", if (merged.changed) "merged" else "nothing newer")
                    job.outcome(JsonObject(mapOf(
                        "changed" to JsonPrimitive(merged.changed),
                        "sites" to JsonArray(merged.sites.keys.sorted().map { JsonPrimitive(it) }),
                    )))
                } finally {
                    file.delete()
                }
            },
        )

    private fun now(): String = Instant.now().truncatedTo(ChronoUnit.SECONDS).toString()

    companion object {
        /** The sheets' keys kept across the app's starts, under `stateDir` (KeyMemo's file). */
        const val KEY_MEMO = "cache/page/keys.json"

        /** The library page's data kept across the app's starts, under `stateDir` (KeptPage's file, KeptFile). */
        const val KEPT_PAGE = "cache/page/library.kept"

        /** Where [pageFingerprint]'s parts that survive a process begin ([pageStamp]). */
        private const val SURVIVES = 6

        /** How long the page's check waits for the app's start ([startLater]) at most. */
        const val START_WAIT_SECONDS = 10L

        /** How long Not now's answer waits for its note at most ([keepPages]). */
        private const val NOTED_MILLIS = 1_000L
    }
}

/** The viewer's checks of an overrides entry, which core's take reaches through OverrideChecks: viewer/version.py's
 * `key_version` and viewer/harptab.py's `check_spec`, as Python's reader runs them on every load. */
internal val OVERRIDE_CHECKS = OverrideChecks(Versions::keyVersion, HarpTabs::checkSpec)
