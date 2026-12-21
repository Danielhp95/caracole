package io.github.danielhp95.caracole

import android.app.Application
import android.content.Context
import android.net.ConnectivityManager
import android.os.Build
import io.github.danielhp95.caracole.core.catalogues.CatalogueSource
import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.health.Alerts
import io.github.danielhp95.caracole.core.models.ModelFiles
import io.github.danielhp95.caracole.core.models.ModelsSource
import io.github.danielhp95.caracole.core.http.RealTransport
import io.github.danielhp95.caracole.core.http.Transport
import io.github.danielhp95.caracole.core.index.IndexTransfer
import io.github.danielhp95.caracole.core.youtube.YouTubeEngine
import io.github.danielhp95.caracole.core.youtube.YtDlpProcess
import io.github.danielhp95.caracole.core.library.AudioStore
import io.github.danielhp95.caracole.mirror.Http
import io.github.danielhp95.caracole.mirror.Mirror
import io.github.danielhp95.caracole.server.Phone
import io.github.danielhp95.caracole.server.PhoneDeps
import io.github.danielhp95.caracole.server.files.FileTypes
import io.github.danielhp95.caracole.server.http.Security
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.SongFacts
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.flow.MutableStateFlow
import java.io.File
import java.net.URI
import java.security.SecureRandom
import java.time.Instant
import java.util.Locale

/**
 * What the app's parts share in its process: the one [Mirror], the phone's caracole ([phone]: its database, its job
 * queue and its server on 127.0.0.1), what keeps its queue's work going ([working]), the launch's secret, and where
 * the mirror's sync stands ([status]).
 *
 * The app's files (the plan's §5.4): `caracole.sqlite` (caracole's schema and the phone's tables: the indexes
 * imported, the songs taken or added), `library/` (the phone's kept files), `state/` (`backups/`, and `cache/`: the
 * index files fetched or picked until they are merged, and `cache/http/<provider>/`, the sites' answers a lookup keeps
 * for ever, as http.py keeps them: under the files folder, never Android's cacheDir, which the system may clear), and
 * the mirror's `blobs/` and `manifest.json`. A lookup reaches the sites through [transport], [RealTransport] in the
 * app, read on every request.
 *
 * All of it is the main process's, the app's yt-dlp's gates ([youtube]) among it. The debug build's `:youtube`
 * process (:youtube's YtDlpService, one yt-dlp run a process) starts none of it: the app has no Application class, its providers are the main process's, and that service
 * touches nothing here, so no database, server or queue opens there.
 */
object Caracole {
    /**
     * The port the server asks for first: a fixed origin keeps the viewers' localStorage across launches. 8738, the
     * debug build's 8739 (app/build.gradle.kts), so that a debug build beside the release keeps an origin of its own;
     * one taken all the same (by another app) makes the server listen on a free port (LocalServer.start).
     */
    const val PORT = BuildConfig.SERVER_PORT
    private const val DATABASE = "caracole.sqlite"

    private val random = SecureRandom()

    /**
     * The launch's secret, 32 random bytes in hex: the cookie the WebView carries ([cookie]) and the server checks on
     * every request, so no other app on the phone can use the server on 127.0.0.1.
     */
    val secret: String = hex(32)

    /** The served pages' form token, made at each launch as caracole serve makes its own. */
    private val csrf: String = hex(32)

    /**
     * The transport a site's request goes through, read on every request: [RealTransport], unless an instrumentation
     * runner set [sitesForTests] (CaracoleTestRunner: a transport that refuses every site, or a test's
     * RoutedTransport to the fake sites server).
     */
    fun transport(): Transport = sitesForTests ?: RealTransport

    /** A test's sites: set by CaracoleTestRunner before Application.onCreate, so the app under test reaches none. */
    @Volatile var sitesForTests: Transport? = null

    /** False under CaracoleTestRunner: `/api/search`'s `lacuerda_search` null, so no page sends LaCuerda a search. */
    @Volatile var searchesLacuerdaForTests: Boolean = true

    /** A test's GitHub (CaracoleTestRunner's `-e catalogues URI`, or a device test's server on loopback): the site
     * catalogues' job lists the release there, read each time it runs; GitHub's API itself when null. */
    @Volatile var cataloguesForTests: URI? = null

    /** A test's GitHub for the chord models (CaracoleTestRunner's, a device test's server on loopback at
     * [CaracoleTestRunner.MODELS_PORT]), read once as the phone starts: the models' job asks it, with no redirect
     * hop; GitHub's API itself when null. */
    @Volatile var modelsForTests: URI? = null

    /** A test's network, metered or not, read each time the catalogues' job asks; Android's when null. */
    @Volatile var meteredForTests: Boolean? = null

    /** A device test's reader of an audio file's length and tags, read each time the audio store asks; none: the
     * app's own (PhoneExaminer: `:autochords`' lengths and Android's tags in a build with `:ml`, none without). */
    @Volatile var examinerForTests: AudioStore.Examiner? = null

    /** A device test's yt-dlp (YouTubeEndToEndTest's ClipYtDlp, whose one download is the committed clip), read
     * each time a job takes the engine's process: in place of `:youtube`'s, the app's own gate, readiness and folder
     * kept; null, `:youtube`'s own. A release has no engine to put it in. */
    @Volatile var youtubeForTests: YtDlpProcess? = null

    /** Where the catalogues' job lists the release: GitHub's API, or [cataloguesForTests]. */
    private fun catalogues(http: Http): CatalogueSource =
        cataloguesForTests?.let { CatalogueSource.Api(http, base = it) } ?: CatalogueSource.Api(http)

    /** Whether the network the phone uses now is metered (mobile data, a hotspot): [meteredForTests], else Android's
     * ConnectivityManager, a phone with no way to tell taken as metered. */
    fun metered(context: Context): Boolean = meteredForTests
        ?: (context.getSystemService(ConnectivityManager::class.java)?.isActiveNetworkMetered ?: true)

    /** The phone's alerts: [AndroidAlerts] from the start, unless something set others before (lane alerts-backups'
     * Android notifications; they tell no one until it lands). */
    var alerts: Alerts = Alerts.NONE

    /** The process's own work: the phone's job queue, and what a screen starts that must outlive it. */
    val background = CoroutineScope(SupervisorJob() + Dispatchers.Default)

    @Volatile private var mirror: Mirror? = null
    @Volatile private var phone: Phone? = null
    @Volatile private var working: Working? = null

    /** The copy of the library, in the app's files folder: `blobs/` and `manifest.json`. */
    fun mirror(context: Context): Mirror = mirror ?: synchronized(this) {
        mirror ?: Mirror(context.applicationContext.filesDir).also { mirror = it }
    }

    /**
     * The phone's caracole, its server listening: made once a process, by the first caller, on its own thread (never
     * the main one: it opens the database, migrating and seeding it on the first start, and binds the port). [later]
     * (the library screen's start, EarlyStart): what can wait is left until [afterDraw] ([afterStart]: the phone's
     * start-time jobs, WorkManager's schedules, the models' sweep, the database's warm-up), so it doesn't compete with
     * the first page; else, and for any other first caller (a worker, a share, Settings), it is done at once.
     */
    fun phone(context: Context, starting: () -> Unit = {}, later: Boolean = false): Phone = phone ?: synchronized(this) {
        check(!isModelsProcess(processName(), context.packageName)) {
            "the phone's caracole doesn't start in the chord models' process"
        }
        phone ?: start(context.applicationContext, starting, later).also { phone = it }
    }

    /** The phone [afterStart] ran for (or runs for): once a phone. */
    @Volatile private var afterStarted: Phone? = null

    /**
     * The library page drawn (MainActivity), or [AFTER_DRAW_MOST_MS] after a [later] start whatever happened: what
     * the start left for after the first page, on a background thread, once ([afterStart]). Nothing before the phone
     * has started.
     */
    fun afterDraw(context: Context) {
        val phone = phone ?: return
        if (afterStarted === phone) return
        background.launch(Dispatchers.IO) { afterStart(context.applicationContext, phone) }
    }

    /**
     * What a start does once nothing else waits for it, once a phone: the phone's own start-time jobs (Phone.start:
     * its pages made again for a new build, then the database's warm-up), the automatic YouTube pass's daily work and
     * the catalogues' weekly look scheduled with WorkManager, and the chord models' old checkpoints swept; each failure
     * logged, the rest going on.
     */
    private fun afterStart(context: Context, phone: Phone) {
        synchronized(this) {
            if (afterStarted === phone) return
            afterStarted = phone
        }
        // The phone's own start-time jobs (its pages made again for a new build), once the service hears them.
        guarded("the phone's start-time jobs") { phone.start() }
        // The automatic YouTube pass (YouTubeWorker): daily on a phone with no computer.
        guarded("scheduling YouTube's daily pass") { YouTubeWorker.schedule(context, phone) }
        // The weekly look for newer site catalogues (CataloguesWorker), while its switch is on.
        guarded("scheduling the weekly look for newer site catalogues") { CataloguesWorker.schedule(context, phone) }
        // A hearing's checkpoints a killed app left a day ago; a failure logged, the start going on.
        guarded("sweeping the chord models' old checkpoints") { PhoneChords.sweep(context, File(context.filesDir, "state")) }
    }

    /** How long a [later] start waits for the first page at most before [afterStart] runs all the same: 10 s. */
    const val AFTER_DRAW_MOST_MS = 10_000L

    /** The chord models' process's name's end (`:ml`'s, its MlService's): nothing of the phone's caracole (its
     * database, its queue, its server) starts there, so the models' memory and their end are theirs alone. Named,
     * never the class, which a build without `:ml` doesn't have. */
    const val MODELS_PROCESS = ":ml"

    /** Whether the process [name] of [packageName] is the chord models' ([MODELS_PROCESS]). */
    internal fun isModelsProcess(name: String, packageName: String): Boolean = name == packageName + MODELS_PROCESS

    /** This process's name: Android's, else its command line's first part (before Android 9). */
    private fun processName(): String = if (Build.VERSION.SDK_INT >= 28) Application.getProcessName()
        else File("/proc/self/cmdline").readText(Charsets.UTF_8).substringBefore('\u0000')

    /** The library's database file, which the opening screen reads the header of (OpeningSteps.updating). */
    fun databaseFile(context: Context): File = File(context.filesDir, DATABASE)

    /** The phone's caracole once it has started, else null. */
    fun started(): Phone? = phone

    /** What keeps the phone's caracole working while its queue works ([SyncService]), once it has started. */
    internal fun working(): Working? = working

    private fun start(context: Context, starting: () -> Unit, later: Boolean): Phone {
        val files = context.filesDir
        val database = openDatabase(File(files, DATABASE))
        var made: Phone? = null
        try {
            starting()  // the database open: caracole's own server next (MainActivity's opening screen)
            val library = File(files, "library").apply { mkdirs() }
            val state = File(files, "state").apply { mkdirs() }
            cacheDir(context).mkdirs()
            if (alerts === Alerts.NONE) alerts = AndroidAlerts(context)
            val phone = Phone(PhoneDeps(
                database = database, libraryDir = library, stateDir = state, mirror = mirror(context), scope = background,
                settings = SavedAddress(Settings(context)), secret = secret, csrf = csrf,
                transport = { _ -> transport() }, version = BuildConfig.VERSION_NAME, alerts = alerts,
                searchesLacuerda = searchesLacuerdaForTests, catalogues = ::catalogues, metered = { metered(context) },
                youtube = youtube(context)?.let(::withTestsProcess),
                // `:ml`'s chord models (src/ml's PhoneChords, both builds of the ml shell; src/noMl's none); the models'
                // source this build's pins (ModelFiles.carried, `:ml`'s), asked of GitHub, or a test's.
                chords = PhoneChords.of(context, state),
                models = ModelFiles.carried()?.let { pins ->
                    modelsForTests?.let { ModelsSource(base = it, redirects = emptySet(), pins = { pins }) }
                        ?: ModelsSource(pins = { pins })
                },
                examiner = { file, format -> (examinerForTests ?: PhoneExaminer).examine(file, format) },
                sounds = PhoneSounds, build = build(context),
            ))
            made = phone
            // A job the queue gets (a sync from the Sync tab, an add, a removal, a lookup) keeps the process going in
            // the foreground until none waits or runs: the queue tells, the service follows, a lookup's line the
            // library page's, read with what the library knows of its song (jobs_routes.song_of's facts).
            val working = Working(phone.queue::snapshot, background, start = { SyncService.start(context) },
                                  facts = { job -> songFacts(phone, job) })
            phone.queue.onBusy = working::busy
            if (later) phone.startLater()  // a page served before afterStart asks its check, which waits for it
            phone.server.start(PORT)
            this.working = working
            // The automatic YouTube pass (YouTubeWorker): soon after a lookup left its song with no sheet.
            phone.onNoSheet = { guarded("asking YouTube's pass for soon") { YouTubeWorker.soon(context, phone) } }
            if (later) {
                // what waits for the first page, and runs all the same if it never comes
                background.launch { delay(AFTER_DRAW_MOST_MS); afterDraw(context) }
            } else {
                afterStart(context, phone)
            }
            return phone
        } catch (e: Throwable) {
            // A start that failed late leaves nothing behind: its server stopped (Try again's then takes the same
            // port, so the viewers' origin and their localStorage stay), the queue's service unwired, then the database.
            made?.let { phone ->
                phone.queue.onBusy = {}
                runCatching { phone.server.close() }
            }
            this.working = null
            database.close()
            throw e
        }
    }

    /**
     * The phone's database at [file], made whole on the first start ([PhoneDatabase]): migrated, seeded with the kv
     * records a fresh computer's database holds (IndexTransfer.seedFresh), and its WAL checkpointed into the file and
     * truncated, so a close that leaves its WAL behind (a connection's close failing) leaves an empty one, never a
     * database the next start can't name.
     */
    internal fun openDatabase(file: File): Database = PhoneDatabase.open(file, { Database(it) }) { fresh ->
        fresh.writeBlocking { db ->
            IndexTransfer.seedFresh(db)
            db.query("PRAGMA wal_checkpoint(TRUNCATE)") { }
        }
    }

    /** The launch's cookie, for the server's origin alone (the WebView loads no other: Links). */
    fun cookie(): String = "${Security.SECRET_COOKIE}=$secret; Path=/; HttpOnly; SameSite=Lax"

    /** Where the launch's cookie is set before the server has a port ([cookie]: a cookie is a host's, whatever the
     * port, and the server listens on 127.0.0.1 alone), so it is set while the phone's caracole starts. */
    const val COOKIE_ORIGIN = "http://127.0.0.1/"

    /** Which build this is ([PhoneDeps.build]): its version code and when it was installed, so the library page kept
     * on disk by another build is never read. */
    private fun build(context: Context): String {
        val installed = try {
            context.packageManager.getPackageInfo(context.packageName, 0).lastUpdateTime
        } catch (e: Exception) {
            0L
        }
        return "${BuildConfig.VERSION_CODE}:$installed"
    }

    /** Where an index waits to be merged: `files/state/cache/`. */
    /** What the library knows of [job]'s song now (SongFacts.songOf, as /jobs.json reads it); null for none, or when
     * the database can't be read (the line then says what a new song's says). */
    private fun songFacts(phone: Phone, job: Job): SongFacts? = try {
        phone.parts.database.read { db -> SongFacts.songOf(db, job, phone.parts.cards, Instant.now()).second }
    } catch (e: Exception) {
        null
    }

    fun cacheDir(context: Context): File = File(context.applicationContext.filesDir, "state/cache")

    /**
     * The app's yt-dlp for the phone's jobs: `:youtube`'s ([PhoneYouTube], both builds), its runner's folder
     * `files/state/cache/youtube`; null on a phone whose processor the APK carries no Python for (an x86_64 phone of the
     * release, which carries arm64-v8a's alone).
     */
    internal fun youtube(context: Context): YouTubeEngine? =
        PhoneYouTube.engine(context.applicationContext, File(cacheDir(context), YOUTUBE), Build.SUPPORTED_ABIS.toList())

    /** [real], its process [youtubeForTests]'s while a test sets one. */
    private fun withTestsProcess(real: YouTubeEngine): YouTubeEngine = object : YouTubeEngine by real {
        override fun process(): YtDlpProcess = youtubeForTests ?: real.process()
    }

    private const val YOUTUBE = "youtube"

    /**
     * Whether [path] of the library ("Estopa/Tu calorro/sheet.pdf") is a file another app opens rather than a page the
     * WebView shows: one the copy lists that is no page, or of a kind the phone's own folder serves (FileTypes).
     */
    fun isFile(context: Context, path: String): Boolean {
        val listed = mirror(context).lookup(path)
        if (listed != null) return !listed.entry.isPage
        return FileTypes.suffix(path).lowercase(Locale.ROOT) in FileTypes.TYPES
    }

    fun http() = Http(userAgent = "caracole-android/${BuildConfig.VERSION_NAME}")

    /** Where the sync stands, for the screens that show it. */
    val status = MutableStateFlow<SyncState>(SyncState.Idle)

    /** [bytes] random bytes in lowercase hex, each digit written by hand (no locale's formatting). */
    private fun hex(bytes: Int): String = buildString {
        for (b in ByteArray(bytes).also { random.nextBytes(it) }) append(HEX[(b.toInt() shr 4) and 15]).append(HEX[b.toInt() and 15])
    }

    private const val HEX = "0123456789abcdef"
}

/** Where a sync stands. */
sealed interface SyncState {
    data object Idle : SyncState

    /** Running: [doing] is the stage it is at and what that says ("Copying the computer's pages · 120 of 640
     * pages", Working.doing), null before its job runs a stage. */
    data class Running(val doing: String?) : SyncState

    /** Over, with its [outcome]. */
    data class Ended(val outcome: Outcome) : SyncState
}

/**
 * How a sync ended, [at] a time: [ok], and what it did ([text]: "12 new files, 2 removed") or why it failed; [next],
 * what is left to do, said as the message's one action ([SyncMessage]): `"choose"` (conflicts left), `"journal"` (a
 * unit not synced, or a failure of its job), `"settings"` (no address), or null.
 */
data class Outcome(val at: Long, val ok: Boolean, val text: String, val next: String? = null)
