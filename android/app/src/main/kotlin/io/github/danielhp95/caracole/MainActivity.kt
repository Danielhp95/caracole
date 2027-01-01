package io.github.danielhp95.caracole

import android.Manifest
import android.animation.ValueAnimator
import android.annotation.SuppressLint
import android.app.Activity
import android.app.AlertDialog
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.media.AudioManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.SystemClock
import android.util.Log
import android.view.MotionEvent
import android.view.ScaleGestureDetector
import android.view.View
import android.view.ViewGroup
import android.webkit.CookieManager
import android.webkit.PermissionRequest
import android.webkit.RenderProcessGoneDetail
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.TextView
import android.window.OnBackInvokedCallback
import android.window.OnBackInvokedDispatcher
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout
import androidx.webkit.WebSettingsCompat
import androidx.webkit.WebViewFeature
import io.github.danielhp95.caracole.mirror.Links
import io.github.danielhp95.caracole.mirror.Route
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.async
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.MainScope
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.JsonObject
import java.io.ByteArrayInputStream
import java.io.File
import java.io.IOException
import java.net.URI
import java.util.concurrent.atomic.AtomicReference
import kotlin.coroutines.resume

/**
 * The library screen: a WebView showing the phone's own caracole, its server on `http://127.0.0.1:8738` (a debug
 * build's 8739, [Caracole.PORT]; the library page, and the mirror's pages, caracole's own, unchanged, at their paths on
 * caracole serve: [Links]), with no title bar: the page starts under the status bar, whose area takes the page's own
 * colour ([PageTop]); Sync and Settings are the library page's, at the end of its tab row, and an unattended sync's
 * outcome is a message at its foot ([SyncMessage]). An intent's [LibraryAt.EXTRA] (the notification of a sync that left
 * conflicts) opens the library page there ([LibraryAt]); Settings' Sync, Export and Import a file open the sheet alone
 * over Settings instead ([SyncSheetActivity]).
 * The tuner's page, which a sheet's bar and the home screen's button (TunerWidget) open, is given the phone's microphone, and no other page ([microphone]).
 * The app has no JavaScript bridge: the page reaches it by its `/app/…` links, answered on a tap ([AppLinks]), and it
 * says a message on the library page by calling the page's own function ([PageMessages], [sayOnPage]). The
 * WebView carries the launch's cookie and loads that exact origin alone. A pinch sizes the pages' text ([pinchToSize]),
 * and shows the size it is at over the page while it lasts ([sizeLabel]). A first start opens the library like any
 * other, whose page shows its Getting started card (StartCard); its `/app/catalogues`, and that of the card that offers
 * a newer file (after.js), downloads the site catalogues ([catalogues], [CataloguesFlow]), the page following the job.
 */
class MainActivity : Activity() {
    private lateinit var web: WebView
    private lateinit var opening: OpeningScreen
    /** A page on its way, from the press or Back that asked for it until it paints: the bar at the top ([PageLoad],
     * [LoadBar]). */
    private lateinit var bar: LoadBar
    private lateinit var pageLoad: PageLoad
    /** The site catalogues' download the page's Getting started card asked for ([catalogues]), while it is followed. */
    private var cataloguesFlow: CataloguesFlow? = null
    /** Where links go, once the server has started (the WebView's client reads it on its own threads). */
    @Volatile private var links: Links? = null
    /** The server's files read in this process, once it has started (the WebView's client reads it on its own
     * threads, for an export). */
    @Volatile private var files: LocalFiles? = null
    /** The server's origin, once it has started (read on the WebView's threads too). */
    @Volatile private var origin: String? = null
    private lateinit var settings: Settings
    private lateinit var pinch: TextPinch
    private lateinit var label: SizeLabel
    /** The page's file input to Android's picker (the sync sheet's Import a file). */
    private lateinit var chooser: FileChooser
    /** The tuner's question for the microphone, while Android asks the owner ([microphone]). */
    private var hearing: PermissionRequest? = null
    /** alphaTab's bundle from the APK's assets, which the sandboxed Guitar Pro page asks for with no cookie. */
    private lateinit var alphaTab: AlphaTabAssets
    /** The WebView's own text zoom, as Android's font size has it: what [TextZoom.DEFAULT] stands for. */
    private var ownTextZoom = TextZoom.DEFAULT
    private var scope: CoroutineScope = MainScope()
    /** The screen's own work, from its creation to its end: the server's start, a file handed off. */
    private val screen: CoroutineScope = MainScope()
    private var shown = false
    /** The phone's caracole begun at this screen's first line ([EarlyStart]), until a start fails (Try again begins
     * another). */
    private var early: EarlyStart? = null
    /** The launch's cookie being set beside the start ([withCookie], [Caracole.COOKIE_ORIGIN]), until [start] takes it. */
    private var cookie: Deferred<Boolean>? = null
    /** The page an intent asked the screen to show ([AskedPage]: a song shared to the app, ShareLinkActivity's, or the
     * tuner, TunerWidget's), until the server has started. */
    private var asked: String? = null
    /** Where on the library page an intent asked to open it ([LibraryAt.EXTRA]), until the server has started. */
    private var askedSheet: String? = null
    /** What a finger going down on the page asks of it ([pullToSync]), and its answer: whether a pull may start. */
    private var pullDown: (MotionEvent) -> Unit = {}
    private var pullUp: () -> Unit = {}
    @Volatile private var pullable = false
    private var downSeen = false
    /** A second finger is down: the touch is a pinch's ([pinchToSize]) until it ends, never a pull. */
    private var pinching = false
    /** The page shown as the WebView's renderer died, which the screen recreated opens again. */
    private var goneAt: String? = null
    /** Whether the page shown has finished loading, and a message for the library page said once it has ([sayOnPage]). */
    private var pageReady = false
    private var pendingMessage: PageMessage? = null
    /** Settings were opened over the page, which is asked once it is back whether the library moved ([checkLibrary]). */
    private var settingsOver = false
    /** The end of the last unattended sync the page was asked after ([show]). */
    private var askedAfter = 0L
    /** Which main-frame load the WebView's callbacks are of: one more at each `onPageStarted`, a restore's too. */
    private var pageStarts = 0
    /** Where the reader was on each page the screen left for another document ([leaving]), put back at a history
     * step's commit ([Client.onPageCommitVisible], [place]). */
    private val places = Places()
    /** The address of the last main-frame request the WebView made (its fragment off), until a page commits: a page
     * committed with none asked for it is one the back/forward cache restored (set on the WebView's threads). */
    private val mainRequested = AtomicReference<String?>(null)
    /** The put-back under way ([place]), until the page is at its place or it gives up, and its history index. */
    private var placing: Runnable? = null
    private var placingAt = -1
    /** The history index of the last page committed: a start there at its own address is its reload. */
    private var shownIndex = -1
    /** Whether the last page committed was put back at a place, and how it came: "restored", "loaded" (a history
     * step's load), "reloaded", null for none (a device test's). */
    internal var placedFor: String? = null
        private set
    /** What the last commit was ([Places.Commit]'s name; a device test's). */
    internal var committedAs: String? = null
        private set
    /** For a restored page placed at its commit, what SHOWN's answer found: "held" (the place stood), "again" (put
     * back once more, the WebView's reset to the top having come after it), null for none (a device test's). */
    internal var placeConfirmed: String? = null
        private set
    /** How the last put-back ended ([place]): "placed", "moved", "given up", "touched", "stopped" (the next page),
     * "placed already" (a device test's). */
    internal var placeEnded: String? = null
        private set
    /** The reader's places held, by history index (a device test's). */
    internal val placesHeld: Map<Int, Int> get() = places.held

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        // First: the phone's caracole starts on its own thread while this screen makes its WebView.
        early = EarlyStart.begin(this)
        super.onCreate(savedInstanceState)
        if (savedInstanceState == null) Answered.cancel(this, intent)  // opened by a notification's button
        WindowCompat.setDecorFitsSystemWindows(window, false)
        // Dark icons over the light theme's page until the page shown says its own colour ([pageTop]).
        WindowCompat.getInsetsController(window, window.decorView).isAppearanceLightStatusBars = !night()
        setContentView(R.layout.activity_main)
        web = findViewById(R.id.web)
        opening = OpeningScreen(findViewById(R.id.loading))
        bar = LoadBar(findViewById(R.id.page_load))
        pageLoad = PageLoad(SystemClock::uptimeMillis, post = { delay, run -> web.postDelayed(run, delay) },
                            show = bar::show, hide = bar::hide)
        settings = Settings(this)
        alphaTab = AlphaTabAssets(this)
        chooser = FileChooser(this)
        fitInsets()

        ownTextZoom = web.settings.textZoom
        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = false
            allowContentAccess = false
            javaScriptCanOpenWindowsAutomatically = false
            setSupportMultipleWindows(false)
            setGeolocationEnabled(false)
            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
            safeBrowsingEnabled = false
            // A pinch sizes the text alone, and the page reflows to the screen's width: it is never zoomed as a
            // picture, nor wider than the screen.
            setSupportZoom(false)
            builtInZoomControls = false
            displayZoomControls = false
            textZoom = TextZoom.applied(ownTextZoom, settings.textZoom)
        }
        // The back/forward cache: the library page, sent `private, no-cache` (never `no-store`), kept alive under the
        // page a press opened, so Back shows it at once, at the reader's place, with no request (a restore: [Client]).
        if (WebViewFeature.isFeatureSupported(WebViewFeature.BACK_FORWARD_CACHE)) {
            WebSettingsCompat.setBackForwardCacheEnabled(web.settings, true)
        }
        label = sizeLabel()
        pinch = TextPinch(settings.textZoom, frame = { web.postOnAnimation(it) }, apply = { size ->
            sizeText(size)
            label.sized(size)
        })
        pinchToSize()
        web.webViewClient = Client()
        web.webChromeClient = object : WebChromeClient() {
            // The page's file input (the sync sheet's Choose a file): Android's picker, its answer back to the page.
            override fun onShowFileChooser(view: WebView, callback: ValueCallback<Array<Uri>>,
                                           params: FileChooserParams?): Boolean = chooser.open(callback, params)

            override fun onPermissionRequest(request: PermissionRequest) = microphone(request)

            override fun onPermissionRequestCanceled(request: PermissionRequest) {  // its page was left
                if (hearing == request) hearing = null
            }
        }
        // A link with `download` (a Guitar Pro file on the library page, the viewer's Export PDF, the sync sheet's
        // export), or a file the WebView can't show, comes here, not as a navigation: an export to the share sheet
        // ([Exports]), anything else where [follow] sends it.
        web.setDownloadListener { url, _, disposition, _, _ ->
            pageLoad.end()  // a navigation that came to a download brings no page
            if (Exports.isExport(url, origin)) shareExport(url, disposition) else follow(url, download = true)
        }

        pullToSync()
        backCallback()
        // The launch's cookie, set while the phone's caracole starts: it is the host's, whatever port it takes.
        cookie = screen.async { withCookie(Caracole.COOKIE_ORIGIN) }
        screen.launch { start(savedInstanceState) }
    }

    /**
     * The phone's caracole started (in this process, once: [EarlyStart], begun at [onCreate]'s first line), and the
     * launch's cookie set beside it, then its library page, or the history Android saved when it is today's origin's. A
     * first start opens nothing else: the library page's Getting started card leads to the catalogues and Settings.
     * What the start left for later runs once the page is drawn (Caracole.afterDraw, [Client.onPageFinished]).
     */
    private suspend fun start(saved: Bundle?) {
        val begun = early ?: EarlyStart.begin(this).also { early = it }
        val phone = try {
            if (!begun.phone.isCompleted) {
                // What the opening screen says (OpeningSteps): the library opened, upgraded first after an update.
                begun.updating.await()?.let { updating -> opening.show(OpeningSteps.Step.OPEN, updating) }
                begun.opened.await()
                if (!begun.phone.isCompleted) opening.show(OpeningSteps.Step.START)
            }
            begun.phone.await()
        } catch (e: CancellationException) {
            throw e
        } catch (e: Throwable) {
            // Anything, an Error among them (the bundled SQLite's native library that won't load, say): said on the
            // screen, never a crash.
            early = null
            opening.failed(getString(R.string.no_server, e.message ?: e.javaClass.simpleName)) {
                screen.launch { start(saved) }  // Try again: Caracole.phone keeps only a start that worked
            }
            return
        }
        opening.show(OpeningSteps.Step.DRAW)
        val fading = screen.launch { delay(LOADING_MOST_MS); loaded() }  // never left over a page that came some other way
        val origin = phone.server.origin
        files = LocalFiles(phone.app::handle, URI(origin), Caracole.secret)
        links = Links(URI(origin)) { Caracole.isFile(this, it) }
        this.origin = origin
        val set = (cookie ?: screen.async { withCookie(Caracole.COOKIE_ORIGIN) }).await()
        cookie = null  // Try again sets it anew
        if (!set) {
            fading.cancel()  // the failure stays said: no fade of the opening screen under Try again
            opening.failed(getString(R.string.no_cookie)) { screen.launch { start(saved) } }
            return
        }
        // The intent's ask, for a screen that has shown no page yet: a new one, or one made again before its first page
        // (the phone's colours changed as it opened), which saved none. Once one was shown, the ask was answered.
        val first = saved?.getString(SavedScreen.ORIGIN) == null
        val page = asked ?: if (first) AskedPage.of(intent?.getStringExtra(SharedLink.PAGE)) else null
        val sheet = askedSheet ?: if (first) intent?.getStringExtra(LibraryAt.EXTRA) else null
        asked = null
        askedSheet = null
        if (page != null) {
            // The tuner asked of a screen Android had put away: over the history it had, so Back is the page left there.
            if (page == AskedPage.TUNER) historyBack(saved, origin)
            showPage(page)
        } else if (sheet != null) {
            showSheet(sheet)
        } else if (saved != null && SavedScreen.reopened(saved.getString(SavedScreen.GONE_AT),
                                                         saved.getString(SavedScreen.ORIGIN), origin,
                                                         links!!::loads) != null) {
            // the renderer died: the page it showed, opened again
            web.loadUrl(saved.getString(SavedScreen.GONE_AT)!!)
            shown = true
        } else if (historyBack(saved, origin)) {
            shown = true
        } else {
            showLibrary()
        }
    }

    /** The WebView's history as Android saved it with the screen ([SavedScreen]), when it is today's [origin]'s; false
     * with none to bring back. */
    private fun historyBack(saved: Bundle?, origin: String): Boolean {
        if (saved == null || !SavedScreen.restores(saved.getString(SavedScreen.ORIGIN), origin)) return false
        if (web.restoreState(saved) == null) return false
        backCallback()  // at once: Back goes back in it, never out of the app
        return true
    }

    /** A song shared to the app, or the home screen's tuner button pressed, while the screen was open (MainActivity is
     * single-task): its page; or the sync sheet an intent asked for ([LibraryAt.EXTRA]); either once the server has
     * started. */
    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        Answered.cancel(this, intent)
        val page = AskedPage.of(intent.getStringExtra(SharedLink.PAGE))
        val sheet = intent.getStringExtra(LibraryAt.EXTRA)
        when {
            page != null -> if (origin != null) showPage(page) else asked = page
            sheet != null -> if (origin != null) showSheet(sheet) else askedSheet = sheet
        }
    }

    /** The launch's cookie, set for [origin] before the WebView asks it for anything; false when it can't be. */
    private suspend fun withCookie(origin: String): Boolean = suspendCancellableCoroutine { done ->
        val cookies = CookieManager.getInstance()
        cookies.setAcceptCookie(true)
        cookies.setCookie(origin, Caracole.cookie()) { set ->
            cookies.flush()
            if (done.isActive) done.resume(set)
        }
    }

    override fun onResume() {
        super.onResume()
        pinch.set(settings.textZoom) // as Settings may have left it
        PageMessages.taker = ::sayOnPage
        if (!shown && origin != null) showLibrary()
        if (pageReady) PageMessages.sayKept()  // a share's answer nothing else could say (notifications refused)
        cataloguesFlow?.closeAnswered()
        if (settingsOver) {
            settingsOver = false
            checkLibrary(unasked = false)
        }
    }

    override fun onPause() {
        PageMessages.taker = null
        super.onPause()
    }

    /** The headphones pulled out, or a Bluetooth one gone: a recording would go on out loud ([pauseSound]). */
    private val headphonesGone = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) = pauseSound()
    }

    /** The recording the page plays, a sheet's or a card's, paused where it is: the page hears of it as of a pause of
     * its own, and its ▶ goes on from there. The WebView plays on by itself with the app out of sight. */
    private fun pauseSound() = web.evaluateJavascript(PAUSE, null)

    override fun onStart() {
        super.onStart()
        registerReceiver(headphonesGone, IntentFilter(AudioManager.ACTION_AUDIO_BECOMING_NOISY))
        scope = MainScope()
        scope.launch { Caracole.status.collect { show(it) } }
    }

    /**
     * A pull down at the library page's top, on its Library tab ([PullToSync.mayPull]), never from what takes its own
     * touches (a songbook song's grip: [PullToSync.pullableAt]), runs the quiet sync, Sync on Wi-Fi's
     * ([Syncs.run], `probe` false: no address, or nothing answering, is said at the page's foot), its spinner shown while a
     * sync runs ([Caracole.status]); with a dialog open over the page ([PullToSync.OPEN_LAYER_JS]) it syncs nothing.
     */
    private fun pullToSync() {
        val pull = findViewById<SwipeRefreshLayout>(R.id.pull)
        pull.setColorSchemeResources(R.color.accent)
        // The page asked as each finger goes down: until it says yes at that point, no pull starts (a drag in an open
        // sheet, or in a box scrolled down, is the page's).
        // SwipeRefreshLayout asks first at the finger's down, before the page has heard of it: that one is let
        // through (it only notes where the finger is); every later ask, the drag's, waits for the page's yes.
        pullDown = { event ->
            downSeen = true
            pullable = false
            val density = resources.displayMetrics.density
            web.evaluateJavascript(PullToSync.pullableAt(event.x / density, event.y / density)) { pullable = it == "true" }
        }
        pullUp = {
            downSeen = false
            pullable = false
        }
        pull.setOnChildScrollUpCallback { _, _ ->
            PullToSync.held(downSeen, pullable, pinching) ||
                !PullToSync.mayPull(web.url, origin, web.canScrollVertically(-1))
        }
        pull.setOnRefreshListener {
            // A sync already running (Sync on Wi-Fi's, the sheet's): the spinner follows it, nothing more asked.
            if (Caracole.status.value is SyncState.Running) return@setOnRefreshListener
            web.evaluateJavascript(PullToSync.OPEN_LAYER_JS) { open ->
                if (open == "true") {
                    pull.isRefreshing = false
                    return@evaluateJavascript
                }
                screen.launch {
                    try {
                        Syncs.run(applicationContext, probe = false)
                    } finally {
                        pull.isRefreshing = Caracole.status.value is SyncState.Running
                    }
                }
            }
        }
        screen.launch {
            Caracole.status.collect { state -> if (state !is SyncState.Running) pull.isRefreshing = false }
        }
    }

    override fun onStop() {
        unregisterReceiver(headphonesGone)
        pauseSound()
        scope.cancel()
        super.onStop()
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        val gone = goneAt
        if (gone != null) {  // the renderer died, its WebView with it: the page it showed, to open again
            outState.putString(SavedScreen.GONE_AT, gone)
            outState.putString(SavedScreen.ORIGIN, origin)
            return
        }
        if (shown) {
            web.saveState(outState)
            outState.putString(SavedScreen.ORIGIN, origin)
        }
    }

    override fun onDestroy() {
        // In the opening too (Back, a recreation): its pulse stops with the screen, and the start, which goes on in
        // the process, shows nothing on it.
        opening.stop()
        pageLoad.end()
        cataloguesFlow?.close()
        screen.cancel()
        stopPlacing()
        web.destroy()
        super.onDestroy()
    }

    /** Whether the opening screen's animation, its current note's pulse, runs (a device test's). */
    internal val openingShines: Boolean get() = opening.shining

    /** The page-load bar, for a device test: whether it shows, and when (SystemClock.uptimeMillis) its last load
     * started, was shown and ended, -1 for not yet. */
    internal val loadBarShowing: Boolean get() = bar.showing
    internal val loadStartedAt: Long get() = pageLoad.startedAt
    internal val loadShownAt: Long get() = pageLoad.shownAt
    internal val loadEndedAt: Long get() = pageLoad.endedAt

    /** A page of the phone's server by its path and query ("/share?text=…", already encoded), once it has started; the
     * tuner when it is open already stays as it is, listening ([AskedPage.isOpen]). */
    private fun showPage(page: String) {
        val origin = origin ?: return
        if (!AskedPage.isOpen(page, web.url, origin)) {
            if (shown) leaving(opensNew = true)  // a history just brought back shows no page yet: no place to keep
            pageLoad.start(origin + page)
            web.loadUrl(origin + page)
        }
        shown = true
    }

    /**
     * The share page's Cancel: the screen back where it was before the share (the WebView's history before its first
     * share page, else the library page), and the app that shared in front again.
     */
    private fun leaveShare() {
        val history = web.copyBackForwardList()
        var at = history.currentIndex
        while (at >= 0 && SharedLink.isSharePage(history.getItemAtIndex(at)?.url, origin)) at--
        if (at >= 0 && at < history.currentIndex) {
            leaving(opensNew = false)
            pageLoad.start(history.getItemAtIndex(at)?.url)
            web.goBackOrForward(at - history.currentIndex)
        } else {
            showLibrary()
        }
        moveTaskToBack(true)
    }

    /** Opens the library page, the server's own, once it has started. */
    private fun showLibrary() {
        val links = links ?: return
        leaving(opensNew = true)
        pageLoad.start(links.address(""))
        web.loadUrl(links.address(""))
        shown = true
    }

    /**
     * The library page at [name] ([LibraryAt]: the sync sheet at sync, export or import, a tab, a song's card; the page
     * alone for any other word): the sheet is where the phone and the computer, or a file, compare their libraries and each takes what the other
     * changed. From the library page itself a change of its address alone (sync.js hears it and opens the sheet);
     * from any other page, the library page with the sheet open.
     */
    private fun showSheet(name: String) {
        val links = links ?: return
        askToNotify()
        val address = LibraryAt.address(links.address(""), name)
        // On the library page already, a change of its fragment alone: no page loads.
        if (!PageLoad.fragmentNavigation(address, web.url)) {
            leaving(opensNew = true)
            pageLoad.start(address)
        }
        web.loadUrl(address)
        shown = true
    }

    /** Android 13 and later show the notification of a job that runs (SyncService: a sync, the site catalogues'
     * download), and of a sync that left conflicts, only once asked; it runs either way. */
    private fun askToNotify() {
        if (Build.VERSION.SDK_INT < 33) return
        if (checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED) return
        requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), NOTIFY)
    }

    /** A page asks for what the phone hears: the tuner's alone to have ([MicrophoneAsk]), at once where Android has given
     * it to caracole; else Android asks the owner, and the page has their answer ([onRequestPermissionsResult]). */
    private fun microphone(request: PermissionRequest) {
        if (!MicrophoneAsk.grants(request.origin?.toString(), web.url, origin, request.resources.toList())) return request.deny()
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
            return request.grant(arrayOf(MicrophoneAsk.MICROPHONE))
        }
        hearing = request
        requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), HEAR)
    }

    /** Android's answer for the microphone, to the page that waits for it; none (the question put away) is a no. */
    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode != HEAR) return
        val asked = hearing ?: return
        hearing = null
        if (grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED) asked.grant(arrayOf(MicrophoneAsk.MICROPHONE))
        else asked.deny()
    }

    /** Settings, at [card] when one is named (SettingsActivity.CARD: "computer"). */
    private fun openSettings(card: String? = null) {
        settingsOver = true
        startActivity(Intent(this, SettingsActivity::class.java).putExtra(SettingsActivity.CARD, card))
    }

    /**
     * An unattended sync's end ([Syncs.run]), heard within [SAY_ENDED_MS] of it: what it came to, said as a message at
     * the foot of the library page with its one action ([SyncMessage]: Choose, Journal, Settings), while the screen
     * shows the library page; on any other page nothing (a conflict still notifies). Nothing while it runs: a pull's
     * spinner says it does, and a sync from the sheet says how it goes in the sheet. However long ago it ended, the
     * library page is asked once after it whether the library moved ([checkLibrary]).
     */
    private fun show(state: SyncState) {
        val outcome = (state as? SyncState.Ended)?.outcome ?: return
        if (System.currentTimeMillis() - outcome.at <= SAY_ENDED_MS) {
            if (outcome.ok && !shown) showLibrary()
            PageMessages.offer(SyncMessage.of(outcome))
        }
        if (outcome.at != askedAfter && checkLibrary(unasked = true)) askedAfter = outcome.at
    }

    /**
     * The library page shown asks whether the library moved under it (library.js `check`), nobody having left it: by a
     * sync, or by what was done in Settings (a sync, a file's import, a restore, Redraw). It loads again, where the
     * reader is, only where it did; [unasked]: never with a card open, after a sync that ran by itself. Whether the
     * page was there to ask.
     */
    private fun checkLibrary(unasked: Boolean): Boolean {
        if (!pageReady || !LibraryAt.isLibrary(web.url, origin)) return false
        web.evaluateJavascript("window.caracoleLibrary && window.caracoleLibrary.check({ unasked: $unasked })", null)
        return true
    }

    /** The picker's answer, for the page's file input ([chooser]). */
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        if (!chooser.result(requestCode, resultCode, data)) super.onActivityResult(requestCode, resultCode, data)
    }

    /** The sync sheet's export at [url], read from the phone's server in this process and handed to Android's share
     * sheet ([Exports]). */
    private fun shareExport(url: String, disposition: String?) {
        val files = files ?: return
        Log.i(TAG, "an export heard by the download listener: to the share sheet")
        Exports.share(this, files, url, disposition)
    }

    /** The opening screen (OpeningScreen), shown from the app's start until its first page is drawn; what stops the
     * app from opening is said on it instead ([OpeningScreen.failed]), and it stays. */
    private fun loaded() {
        opening.done()
    }

    /**
     * The status bar's strip and icons as the page shown has its top ([PageTop]): its own background, read after each
     * load and each tap (a sheet's theme changed there), so a sheet in its own Dark theme in a light system gets a dark
     * strip and light icons. A page that answers no opaque colour leaves them as they were.
     */
    private fun pageTop() {
        web.evaluateJavascript(PageTop.READ) { answer ->
            val color = PageTop.of(answer) ?: return@evaluateJavascript
            window.decorView.setBackgroundColor(color)
            WindowCompat.getInsetsController(window, window.decorView).isAppearanceLightStatusBars = PageTop.lightIcons(color)
        }
    }

    /** Light and dark switched: the page follows by itself, and the strip above it once it has ([pageTop]). */
    override fun onConfigurationChanged(newConfig: Configuration) {
        super.onConfigurationChanged(newConfig)
        web.post {
            web.postVisualStateCallback(0, object : WebView.VisualStateCallback() {
                override fun onComplete(requestId: Long) = pageTop()
            })
        }
    }

    private fun night() =
        resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK == Configuration.UI_MODE_NIGHT_YES

    /**
     * Where a link the page follows goes ([Links.route]; with [download], one the WebView's download listener heard);
     * true when the WebView doesn't load it. The viewer's Export PDF prints the viewer shown ([Printer]). An address
     * on the web opens the browser only on the owner's tap ([gesture], [Handoff.opensBrowser]), else it goes nowhere.
     */
    private fun follow(url: String, download: Boolean = false, gesture: Boolean = false): Boolean {
        val links = links ?: return true
        if (AppLinks.isApp(url, origin)) {
            if (gesture && !download) AppLinks.of(url, origin)?.let(::act)
            else Log.i(APP, "an app link with no tap: not answered")
            return true
        }
        if (!download && SharedLink.isCancel(url, origin)) {
            leaveShare()
            return true
        }
        return when (val route = links.route(url, download)) {
            Route.Page -> false
            is Route.File -> { handOff(route.path); true }
            is Route.Browser -> {
                if (Handoff.opensBrowser(gesture, download)) Handoff.openBrowser(this, route.url)
                else Log.i(TAG, "a navigation to the web with no tap: not opened")
                true
            }
            is Route.Print -> { Printer.print(this, web, route.url); true }
            Route.Ignored -> true
        }
    }

    /** What a link of the page to the app asks ([AppLinks]), answered on the owner's tap. */
    private fun act(link: AppLink) {
        when (link) {
            AppLink.Sync -> showSheet(SYNC)
            is AppLink.Settings -> openSettings(card = link.card)
            AppLink.Catalogues -> catalogues()
        }
    }

    /**
     * The library page's Download of the site catalogues (the Getting started card's, a newer file's): asked as Settings
     * asks it ([CataloguesFlow]: the job queued, a metered network's question over the library), and handed to the page
     * ([followOnPage]), which says how far it has got and its end; the download's notification (SyncService, its bar)
     * and the Journal follow it too.
     */
    private fun catalogues() {
        askToNotify()
        val flow = cataloguesFlow ?: CataloguesFlow(this, { screen }, settings, {
            withContext(Dispatchers.IO) { guarded("the phone's caracole didn't start") { Caracole.phone(applicationContext) } }.getOrNull()
        }, queued = ::followOnPage, full = { PageMessages.offer(PageMessage(it)) }).also { cataloguesFlow = it }
        flow.download(meteredOk = false)
    }

    /** The library page shown follows a request the app queued ([PageJob]); one that loads finds it in its data. */
    private fun followOnPage(view: JsonObject) {
        if (pageReady && LibraryAt.isLibrary(web.url, origin)) web.evaluateJavascript(PageJob.script(view), null)
    }

    /** The question the catalogues' download asks on a metered network, while it is open over the library (a device
     * test answers it). */
    internal val cataloguesAsked: AlertDialog? get() = cataloguesFlow?.asked

    /**
     * [message] said on the library page ([PageMessage.script]), the screen in front: false unless it shows the library
     * page; while the page loads, kept and said once it is whole ([Client.ready]: it finished loading, or it was
     * restored whole).
     */
    private fun sayOnPage(message: PageMessage): Boolean {
        if (!LibraryAt.isLibrary(web.url, origin)) return false
        if (pageReady) web.evaluateJavascript(message.script(), null) else pendingMessage = message
        return true
    }

    /**
     * The library's file at [path] to another app: read from the phone's server in this process ([LocalFiles], the
     * launch's cookie and all), copied into the cache's handoff/ and handed over ([Handoff]); or why it can't be.
     */
    private fun handOff(path: String) {
        val files = files ?: return
        screen.launch {
            val refused: String? = try {
                withContext(Dispatchers.IO) {
                    when (val got = files.get(path)) {
                        is Fetched.File -> {
                            val copy = Handoff.copyInto(File(cacheDir, Handoff.FOLDER), path, got)
                            withContext(Dispatchers.Main) { Handoff.openFile(this@MainActivity, copy, got.type) }
                            null
                        }
                        is Fetched.Refused ->
                            if (got.status == 404) getString(R.string.missing)
                            else got.message ?: getString(R.string.not_served, got.status)
                    }
                }
            } catch (e: IOException) {
                getString(R.string.handoff_failed, e.message ?: e.javaClass.simpleName)
            }
            if (refused != null) Handoff.toast(this@MainActivity, refused)
        }
    }

    private inner class Client : WebViewClient() {
        override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? {
            if (request.isForMainFrame) mainRequested.set(request.url.toString().substringBefore('#'))
            return answer(request)
        }

        private fun answer(request: WebResourceRequest): WebResourceResponse? =
            // alphaTab's bundle first, from the APK ([AlphaTabAssets]); an export, read here once ([exportAnswer]).
            // Then the phone's server, at its exact origin, is all the WebView loads: anything else (another port of
            // 127.0.0.1 among them, which the launch's cookie would reach, cookies ignoring the port) is a 404 here
            // and reaches no socket.
            alphaTab.answer(request) ?: exportAnswer(request)
                ?: if (links?.loads(request.url.toString()) == true) null else notFound()

        /**
         * An export's address, should the WebView ask it itself before its download listener hears it: the phone's
         * server sends an export once, so the file is read here, in this process, and copied for the share sheet
         * ([Exports.copy]), and the WebView gets an empty attachment of the same name, which its download listener
         * then shares from that copy. Null for any other request.
         */
        private fun exportAnswer(request: WebResourceRequest): WebResourceResponse? {
            val url = request.url.toString()
            if (request.method != "GET" || !Exports.isExport(url, origin)) return null
            val files = files ?: return notFound()
            Log.i(TAG, "an export asked by the WebView itself: read here, once")
            return try {
                when (val got = Exports.copy(files, url, File(cacheDir, Exports.FOLDER),
                                             starting = Exports.readying(this@MainActivity))) {
                    is Exports.Copied.File -> WebResourceResponse(Exports.typeOf(url), null, 200, "OK",
                        mapOf("Content-Disposition" to got.disposition), ByteArrayInputStream(ByteArray(0)))
                    // The listener hears no download, and says nothing: the refusal is said here.
                    is Exports.Copied.Refused -> {
                        runOnUiThread { Handoff.toast(this@MainActivity, got.message ?: getString(R.string.export_gone)) }
                        notFound()
                    }
                }
            } catch (e: IOException) {
                runOnUiThread {
                    Handoff.toast(this@MainActivity, getString(R.string.export_failed, e.message ?: e.javaClass.simpleName))
                }
                notFound()
            }
        }

        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
            if (!request.isForMainFrame) return false
            val url = request.url.toString()
            if (follow(url, gesture = request.hasGesture())) {
                // A redirect taken over (a Guitar Pro file only the computer's pages list, handed to another app):
                // its navigation is cancelled, with no onPageStarted, so nothing else ends the bar its first hop began.
                pageLoad.takenOver(redirect = request.isRedirect)
                return true
            }
            // A page the WebView loads: the bar, unless a fragment navigation (to an address with a fragment, of the
            // page shown), which loads no page.
            if (!PageLoad.fragmentNavigation(url, view.url)) {
                leaving(opensNew = true)
                pageLoad.start(url)
            }
            return false
        }

        // The first page drawn: the logo the app opened with goes.
        // A page the back/forward cache restored (the library under a sheet) sends onPageStarted and this, no
        // onPageFinished and no request: its document, whole already, is ready here. A page loaded is ready at its
        // onPageFinished. A page a history step brought back, restored or loaded afresh (an entry the cache let go),
        // goes back to the reader's place ([places]): the WebView puts a restored one at its top as it commits it, and
        // puts none back on an entry its cache held.
        override fun onPageCommitVisible(view: WebView, url: String?) {
            pageLoad.arrived(url)
            loaded()
            val asked = mainRequested.getAndSet(null) == url?.substringBefore('#')
            val history = view.copyBackForwardList()
            val index = history.currentIndex
            val y = places.waiting(index, history.currentItem?.url, view.width, view.settings.textZoom)
            val commit = Places.commitOf(asked, sameEntry = index == shownIndex)
            committedAs = commit.name
            shownIndex = index
            val start = pageStarts
            placedFor = null
            placeConfirmed = null
            // A restored page is placed here, at its commit, with no round trip to the page first: a frame drawn at the
            // top the WebView put it at would mark the list's runs at the place as skipped (content-visibility), and
            // they would paint blank a frame or two after the scroll.
            val early = y != null && commit == Places.Commit.RESTORED
            if (early) {
                placedFor = places.committed(index, commit, null)
                place(y!!, index)
            }
            view.evaluateJavascript(SHOWN) { answer ->
                // A load begun since (the page's own reload): the place, still waiting, goes to it.
                if (start != pageStarts) return@evaluateJavascript
                if (commit == Places.Commit.RESTORED && answer.contains("complete") && !pageReady) ready(view, url)
                if (y == null) return@evaluateJavascript
                if (early) {
                    // Confirmed: put back again only if the WebView's own move to the top came after the put-back
                    // (in a pageshow, a restored page still reads its old place: the reset comes later), never if the
                    // reader or the page moved it since.
                    if (placing == null && web.scrollY == 0 && placeEnded in PLACED) {
                        placeConfirmed = "again"
                        place(y, index)
                    } else {
                        placeConfirmed = "held"
                    }
                    return@evaluateJavascript
                }
                val type = answer.trim('"').substringAfter(' ', "")  // SHOWN's: "complete back_forward"
                // A page opened anew over the one shown is never placed, and uses its place up (a new entry dropped the
                // places past the page left already); a restored page reloading itself keeps it for that reload
                // (Places.committed).
                val how = places.committed(index, commit, type) ?: return@evaluateJavascript
                placedFor = how
                place(y, index)
            }
        }

        override fun onPageStarted(view: WebView, url: String?, favicon: android.graphics.Bitmap?) {
            pageStarts++
            stopPlacing()
            // The page shown reloaded (a reader's, or its own script's): the place it is at, unless one still waits
            // to be put back on it.
            val history = view.copyBackForwardList()
            val item = history.currentItem
            if (url != null && history.currentIndex == shownIndex && item?.url == url &&
                places.waiting(shownIndex, url, web.width, web.settings.textZoom) == null) {
                places.leaving(shownIndex, url, web.scrollY, web.width, opensNew = false,
                               zoom = web.settings.textZoom, view = web.height, full = fullHeight())
            }
            pageReady = false
            // The load's page began; a load no start saw begin (a script's history.back(), a form's POST): the bar
            // from here.
            pageLoad.began()
        }

        // A bfcache restore may send no onPageCommitVisible. A navigation that brings no page (answered 204, or
        // dropped) sends this, of its address, and no onPageStarted (PageLoad.arrived).
        override fun onPageFinished(view: WebView, url: String?) {
            pageLoad.arrived(url)
            loaded()
            ready(view, url)
            Caracole.afterDraw(applicationContext)  // the first page drawn: what the start left for after it (once)
        }

        /**
         * The page shown is whole (loaded, or restored): the status bar's colours from it, the WebView focused for a
         * keyboard's keys, and the message kept for the library page said. Run again for one page, it says nothing
         * twice (the message is let go once said).
         */
        fun ready(view: WebView, url: String?) {
            pageTop()
            // A keyboard's keys (a page turner pedal's too) go to the focused view, and a WebView that has loaded a
            // page is not the focused one until it asks, so the first press would go nowhere: the page scrolls by them
            // as a browser's does (the pages take no key). Asked upward, the page's own focus stays where it was: asked
            // as FOCUS_DOWN, the WebView focuses the first link (the sheet's ‹), and Space on a focused link is its own
            // press.
            if (!view.hasFocus()) view.requestFocus(View.FOCUS_UP)
            pageReady = true
            val pending = pendingMessage
            pendingMessage = null
            if (pending != null && LibraryAt.isLibrary(url, origin)) view.evaluateJavascript(pending.script(), null)
            else PageMessages.sayKept()
        }

        override fun doUpdateVisitedHistory(view: WebView, url: String?, isReload: Boolean) = backCallback()

        override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
            if (request.isForMainFrame) pageLoad.end()
        }

        override fun onReceivedHttpError(view: WebView, request: WebResourceRequest, errorResponse: WebResourceResponse) {
            if (request.isForMainFrame) pageLoad.end()
        }

        override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
            // The page's renderer died (killed for memory, say): start the screen again rather than crash, on the
            // page it showed (SavedScreen.GONE_AT), its WebView's history gone with it.
            goneAt = view.url
            pageLoad.end()
            (view.parent as? ViewGroup)?.removeView(view)
            view.destroy()
            recreate()
            return true
        }
    }

    // Back goes back in the WebView, then leaves. From Android 13 a callback, registered while there is
    // somewhere to go back to (Android 16 sends a targetSdk 36 app no onBackPressed).
    private var backRegistered = false
    private val onBack: Any? = if (Build.VERSION.SDK_INT >= 33) OnBackInvokedCallback { goBack() } else null

    /** Back in the WebView: the bar, when the entry behind is another document (a layer, a search, a tab is the same
     * one, which no page loads for). */
    private fun goBack() {
        val history = web.copyBackForwardList()
        val behind = if (history.currentIndex > 0) history.getItemAtIndex(history.currentIndex - 1)?.url else null
        if (behind != null && !PageLoad.sameDocument(behind, history.currentItem?.url)) {
            leaving(opensNew = false)
            pageLoad.start(behind)
        }
        web.goBack()
    }

    /** The page shown, left for another document: where the reader was on it ([places]); [opensNew], for a new
     * entry after it. */
    private fun leaving(opensNew: Boolean) {
        val history = web.copyBackForwardList()
        val item = history.currentItem ?: return
        places.leaving(history.currentIndex, item.url, web.scrollY, web.width, opensNew,
                       zoom = web.settings.textZoom, view = web.height, full = fullHeight())
    }

    /** The page shown's full height, in the view's pixels. */
    private fun fullHeight(): Int {
        @Suppress("DEPRECATION") // the page's CSS px to the view's: no other way to read its height in them
        return (web.contentHeight * web.scale).toInt()
    }

    /**
     * The page just committed at history [index] put at [spot], the WebView's scroll it was left at (scaled when the
     * text size changed since, the line at the screen's middle kept: [Places.Spot.at]), once it is tall enough for it: tried at once and every [PLACE_STEP_MS] for [PLACE_MOST_MS] at most, then given up quietly. Only
     * while the page is where it was at the commit: any scroll of it (the reader's, a key's that scrolls, the page's
     * own) or a touch ([stopPlacing]) ends it, never fought, and uses its place up; the next page's start ends it too,
     * its place still waiting for a reload of the same page.
     */
    private fun place(spot: Places.Spot, index: Int) {
        stopPlacing()
        placeEnded = null
        val from = web.scrollY
        if (from != 0) {  // placed already (the WebView, or the reader)
            placeEnded = "placed already"
            places.used(index)
            return
        }
        val until = SystemClock.uptimeMillis() + PLACE_MOST_MS
        val step = object : Runnable {
            var before = -1
            override fun run() {
                if (placing !== this) return
                if (web.scrollY != from) return stopPlacing("moved")
                val full = fullHeight()
                val y = spot.at(full, web.height, before)
                before = full
                if (y != null) {
                    web.scrollTo(web.scrollX, y)
                    return stopPlacing("placed")
                }
                if (SystemClock.uptimeMillis() >= until) return stopPlacing("given up")
                web.postDelayed(this, PLACE_STEP_MS)
            }
        }
        placing = step
        placingAt = index
        step.run()
    }

    /** The put-back ended: its place used up, but by a "stopped" (the next page's start, a reload's among them, which
     * finds it still waiting). */
    private fun stopPlacing(why: String = "stopped") {
        val was = placing ?: return
        web.removeCallbacks(was)
        placing = null
        placeEnded = why
        if (why != "stopped") places.used(placingAt)
    }

    private fun backCallback() {
        if (Build.VERSION.SDK_INT < 33) return
        val want = web.canGoBack()
        if (want == backRegistered) return
        val callback = onBack as OnBackInvokedCallback
        if (want) onBackInvokedDispatcher.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, callback)
        else onBackInvokedDispatcher.unregisterOnBackInvokedCallback(callback)
        backRegistered = want
    }

    // Android 8 to 12 alone: from 13 the manifest's enableOnBackInvokedCallback sends Back to backCallback's.
    @SuppressLint("GestureBackNavigation")
    @Deprecated("Android 13 and later use backCallback")
    override fun onBackPressed() {
        when {
            web.canGoBack() -> goBack()
            else -> @Suppress("DEPRECATION") super.onBackPressed()
        }
    }

    /**
     * Two fingers apart make the text larger, together smaller ([TextPinch]), kept in [Settings]. A touch of one
     * finger goes on to the page as it was: a scroll, a tap, a swipe, a double tap. A second finger makes the touch
     * the pinch's: the page lets go of it (a touch cancelled: no scroll, swipe or tap comes of it) and sees none of
     * the rest. The WebView never sees two fingers: before a pinch is told apart from a slip, it would zoom the page
     * as a picture with them, its own zoom off or not (WebView 133 did, by about a fifth each pinch).
     */
    @SuppressLint("ClickableViewAccessibility") // no click here: a tap reaches the page untouched
    private fun pinchToSize() {
        val detector = ScaleGestureDetector(this, object : ScaleGestureDetector.SimpleOnScaleGestureListener() {
            override fun onScaleBegin(detector: ScaleGestureDetector): Boolean {
                pinch.begin()
                label.began(pinch.zoom)
                return true
            }

            override fun onScale(detector: ScaleGestureDetector): Boolean {
                pinch.scale(detector.scaleFactor)
                return true
            }

            override fun onScaleEnd(detector: ScaleGestureDetector) {
                val size = pinch.end()
                settings.textZoom = size
                label.ended(size)
            }
        })
        detector.isQuickScaleEnabled = false // a double tap held and dragged stays the page's
        detector.isStylusScaleEnabled = false
        web.setOnTouchListener { view, event ->
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> { stopPlacing("touched"); pullDown(event) }
                MotionEvent.ACTION_UP -> { pullUp(); pageTop() }  // a tap may have changed the page's theme
                MotionEvent.ACTION_CANCEL -> pullUp()
            }
            detector.onTouchEvent(event)
            if (event.actionMasked == MotionEvent.ACTION_POINTER_DOWN && !pinching) {
                pinching = true
                // The touch the page knows of, its first finger's, cancelled.
                val cancel = MotionEvent.obtain(event.downTime, event.eventTime, MotionEvent.ACTION_CANCEL,
                    event.getX(0), event.getY(0), 0)
                cancel.source = event.source
                view.onTouchEvent(cancel)
                cancel.recycle()
            }
            val pinched = pinching
            if (event.actionMasked == MotionEvent.ACTION_UP || event.actionMasked == MotionEvent.ACTION_CANCEL) pinching = false
            pinched
        }
    }

    /**
     * The pill near the top of the page that shows the size a pinch is at ([SizeLabel]): "135%", in caracole's copper,
     * not a Toast, which would queue behind the last one. A screen reader hears the size once, at the pinch's end
     * (`announceForAccessibility`: a live region would read every step).
     */
    private fun sizeLabel(): SizeLabel {
        val pill = findViewById<TextView>(R.id.size_label)
        return SizeLabel(
            show = { size ->
                pill.animate().cancel() // a fade under way stops, and its end, which hides the pill, never comes
                pill.alpha = 1f
                pill.text = getString(R.string.text_size, size)
                pill.visibility = View.VISIBLE
            },
            hide = { fade ->
                if (fade) pill.animate().alpha(0f).setDuration(FADE_MS).withEndAction { pill.visibility = View.GONE }
                else pill.visibility = View.GONE
            },
            announce = { size ->
                @Suppress("DEPRECATION") // Android 16's advice is a live region, which would speak at each step
                web.announceForAccessibility(getString(R.string.text_size_said, size))
            },
            later = { delay, block ->
                val run = Runnable(block)
                pill.postDelayed(run, delay)
                ({ pill.removeCallbacks(run) })
            },
            // Animations off (the accessibility setting Remove animations): hidden at once, never faded.
            calm = { !ValueAnimator.areAnimatorsEnabled() },
        )
    }

    /**
     * The pages' text at [percent] of their own, as Android's font size draws them. A sheet viewer measures its chords to keep each over its syllable,
     * and measures them again when the window changes size (viewer.js's `resize` listener): told of one, it lays the
     * sheet out again in the new size. Other pages reflow by themselves, and a resize changes nothing on them.
     */
    private fun sizeText(percent: Int) {
        web.settings.textZoom = TextZoom.applied(ownTextZoom, percent)
        web.evaluateJavascript(RELAYOUT, null)
    }

    /** Edge to edge, with no bar: the page under the status bar (the page, not the status icons, takes the top inset:
     * the spec's 9.12), above the navigation bar and the keyboard. */
    private fun fitInsets() {
        ViewCompat.setOnApplyWindowInsetsListener(findViewById(R.id.root)) { root, insets ->
            val sys = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
            val ime = insets.getInsets(WindowInsetsCompat.Type.ime())
            root.setPadding(sys.left, sys.top, sys.right, maxOf(sys.bottom, ime.bottom))
            WindowInsetsCompat.CONSUMED
        }
    }

    private fun notFound() =
        WebResourceResponse("text/plain", "utf-8", 404, "Not Found", emptyMap(), ByteArrayInputStream(ByteArray(0)))

    companion object {
        /** The sheet's network sync, the tab row's Sync's and the notification's. */
        const val SYNC = "sync"

        /** A catalogues job's line's tone while it waits for the go-ahead (a metered network): not done yet. */
        /** The log's tag for the sync sheet's export, which reaches the app by one way or the other. */
        private const val TAG = "caracole-export"
        /** The log's tag for the page's links to the app ([AppLinks]). */
        private const val APP = "caracole-app"
        private const val NOTIFY = 1
        private const val HEAR = 2
        private const val RELAYOUT = "window.dispatchEvent(new Event('resize'))"
        private const val PAUSE = "document.querySelectorAll('audio').forEach((sound) => sound.pause())"
        /** The page shown's state and how it came (a restored one is complete at its onPageCommitVisible; a history
         * step's load is `back_forward`). */
        private const val SHOWN =
            "document.readyState + ' ' + ((performance.getEntriesByType('navigation')[0] || {}).type || '')"
        /** How often, and how long at most, a page brought back is tried at its place ([place]). */
        private const val PLACE_STEP_MS = 50L
        /** How a put-back ended with the page at its place. */
        private val PLACED = setOf("placed", "placed already")
        private const val PLACE_MOST_MS = 5_000L
        private const val FADE_MS = 250L
        /** How long after its end an unattended sync's outcome is still said on the page ([show]). */
        private const val SAY_ENDED_MS = 5_000L
        /** The opening logo's fade, and the most it stays over the screen whatever came of the first page. */
        private const val LOADING_MOST_MS = 15_000L
    }
}
