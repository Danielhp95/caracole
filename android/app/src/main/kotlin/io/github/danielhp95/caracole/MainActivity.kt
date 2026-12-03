package io.github.danielhp95.caracole

import android.Manifest
import android.animation.ValueAnimator
import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.util.Log
import android.view.MotionEvent
import android.view.ScaleGestureDetector
import android.view.View
import android.view.ViewGroup
import android.webkit.CookieManager
import android.webkit.RenderProcessGoneDetail
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.ImageButton
import android.widget.PopupMenu
import android.widget.TextView
import android.window.OnBackInvokedCallback
import android.window.OnBackInvokedDispatcher
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout
import io.github.danielhp95.caracole.mirror.Links
import io.github.danielhp95.caracole.mirror.Route
import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.index.Stamps
import io.github.danielhp95.caracole.core.index.TabCounts
import io.github.danielhp95.caracole.server.Phone
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.MainScope
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import java.io.ByteArrayInputStream
import java.io.File
import java.io.IOException
import java.net.URI
import kotlin.coroutines.resume

/**
 * The library screen: a WebView showing the phone's own caracole, its server on `http://127.0.0.1:8738` (a debug
 * build's 8739, [Caracole.PORT]; the library page, and the mirror's pages, caracole's own, unchanged, at their paths on
 * caracole serve: [Links]), with a small bar (the page's title; the sync button, which opens the library page's sync
 * sheet; ⋮ with Library and Settings) and the unattended sync's line under it. An intent's [LibraryAt.EXTRA] (Settings'
 * Export and Import a file, the notification of a sync that left conflicts) opens the library page there ([LibraryAt]).
 * The app has no JavaScript bridge: the page reaches it by its `/app/…` links, answered on a tap ([AppLinks]), and it
 * says a message on the library page by calling the page's own function ([PageMessages], [sayOnPage]). The
 * WebView carries the launch's cookie and loads that exact origin alone. A pinch sizes the pages' text ([pinchToSize]),
 * and shows the size it is at over the page while it lasts ([sizeLabel]). A first start with no computer set and no
 * site's index offers the site catalogues once ([offerCatalogues]), once the opening screen is gone, before Settings
 * opens; until answered (Back is Not now), and gone once a computer is set.
 */
class MainActivity : Activity() {
    private lateinit var web: WebView
    private lateinit var status: TextView
    private lateinit var title: TextView
    private lateinit var opening: OpeningScreen
    /** The first start's offer of the site catalogues (SiteCatalogues.firstStart): its card, and where it stands
     * ([CatalogueOffer]: shown once the opening screen is gone, Back its Not now, gone once a computer is set). */
    private lateinit var offer: View
    private val offerState = CatalogueOffer()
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
    /** alphaTab's bundle from the APK's assets, which the sandboxed Guitar Pro page asks for with no cookie. */
    private lateinit var alphaTab: AlphaTabAssets
    /** The WebView's own text zoom, as Android's font size has it: what [TextZoom.DEFAULT] stands for. */
    private var ownTextZoom = TextZoom.DEFAULT
    private var scope: CoroutineScope = MainScope()
    /** The screen's own work, from its creation to its end: the server's start, a file handed off. */
    private val screen: CoroutineScope = MainScope()
    private var hiding: Job? = null
    private var shown = false
    /** The page an intent asked the screen to show (a song shared to the app: ShareLinkActivity's), until the server
     * has started. */
    private var asked: String? = null
    /** Where on the library page an intent asked to open it ([LibraryAt.EXTRA]), until the server has started. */
    private var askedSheet: String? = null
    /** What a finger going down on the page asks of it ([pullToSync]), and its answer: whether a pull may start. */
    private var pullDown: (MotionEvent) -> Unit = {}
    private var pullUp: () -> Unit = {}
    @Volatile private var pullable = false
    private var downSeen = false
    /** The page shown as the WebView's renderer died, which the screen recreated opens again. */
    private var goneAt: String? = null
    /** Whether the page shown has finished loading, and a message for the library page said once it has ([sayOnPage]). */
    private var pageReady = false
    private var pendingMessage: PageMessage? = null

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        WindowCompat.setDecorFitsSystemWindows(window, false)
        WindowCompat.getInsetsController(window, window.decorView).isAppearanceLightStatusBars = false
        setContentView(R.layout.activity_main)
        web = findViewById(R.id.web)
        status = findViewById(R.id.status)
        title = findViewById(R.id.title)
        opening = OpeningScreen(findViewById(R.id.loading))
        offer = findViewById(R.id.catalogue_offer)
        findViewById<View>(R.id.offer_download).setOnClickListener { offerState.answer(download = true)?.let(::answered) }
        findViewById<View>(R.id.offer_not_now).setOnClickListener { offerState.answer(download = false)?.let(::answered) }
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
        label = sizeLabel()
        pinch = TextPinch(settings.textZoom, frame = { web.postOnAnimation(it) }, apply = { size ->
            sizeText(size)
            label.sized(size)
        })
        pinchToSize()
        web.webViewClient = Client()
        web.webChromeClient = object : WebChromeClient() {
            override fun onReceivedTitle(view: WebView, text: String?) {
                title.text = BarTitle.of(text, view.url, origin, getString(R.string.app_name))
            }

            // The page's file input (the sync sheet's Choose a file): Android's picker, its answer back to the page.
            override fun onShowFileChooser(view: WebView, callback: ValueCallback<Array<Uri>>,
                                           params: FileChooserParams?): Boolean = chooser.open(callback, params)
        }
        // A link with `download` (a Guitar Pro file on the library page, the viewer's Export PDF, the sync sheet's
        // export), or a file the WebView can't show, comes here, not as a navigation: an export to the share sheet
        // ([Exports]), anything else where [follow] sends it.
        web.setDownloadListener { url, _, disposition, _, _ ->
            if (Exports.isExport(url, origin)) shareExport(url, disposition) else follow(url, download = true)
        }

        findViewById<ImageButton>(R.id.sync).setOnClickListener { showSheet(SYNC) }
        pullToSync()
        findViewById<ImageButton>(R.id.more).setOnClickListener { menu(it) }
        backCallback()
        screen.launch { start(savedInstanceState) }
    }

    /**
     * The phone's caracole started (in this process, once), then the launch's cookie set for its origin, then its
     * library page, or the history Android saved when it is today's origin's. A first start, with nothing set up
     * (no copy, no address), opens Settings too.
     */
    private suspend fun start(saved: Bundle?) {
        val phone = try {
            withContext(Dispatchers.IO) {
                // What the opening screen says (OpeningSteps): the library opened, upgraded first after an update.
                if (Caracole.started() == null) {
                    val updating = OpeningSteps.updating(Caracole.databaseFile(this@MainActivity), Database.SCHEMA_VERSION)
                    runOnUiThread { opening.show(OpeningSteps.Step.OPEN, updating) }
                }
                Caracole.phone(this@MainActivity) { runOnUiThread { opening.show(OpeningSteps.Step.START) } }
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Throwable) {
            // Anything, an Error among them (the bundled SQLite's native library that won't load, say): said on the
            // screen, never a crash.
            say(getString(R.string.no_server, e.message ?: e.javaClass.simpleName))
            return
        }
        opening.show(OpeningSteps.Step.DRAW)
        screen.launch { delay(LOADING_MOST_MS); loaded() }  // never left over a page that came some other way
        val origin = phone.server.origin
        files = LocalFiles(phone.app::handle, URI(origin), Caracole.secret)
        links = Links(URI(origin)) { Caracole.isFile(this, it) }
        this.origin = origin
        if (!withCookie(origin)) {
            say(getString(R.string.no_cookie))
            return
        }
        val page = asked ?: if (saved == null) SharedLink.shown(intent?.getStringExtra(SharedLink.PAGE)) else null
        val sheet = askedSheet ?: if (saved == null) intent?.getStringExtra(LibraryAt.EXTRA) else null
        asked = null
        askedSheet = null
        if (page != null) {
            showPage(page)
        } else if (sheet != null) {
            showSheet(sheet)
        } else if (saved != null && SavedScreen.reopened(saved.getString(SavedScreen.GONE_AT),
                                                         saved.getString(SavedScreen.ORIGIN), origin,
                                                         links!!::loads) != null) {
            // the renderer died: the page it showed, opened again
            web.loadUrl(saved.getString(SavedScreen.GONE_AT)!!)
            shown = true
        } else if (saved != null && SavedScreen.restores(saved.getString(SavedScreen.ORIGIN), origin) &&
            web.restoreState(saved) != null) {
            shown = true
        } else {
            showLibrary()
        }
        val first = saved == null && page == null && sheet == null
        val setUp = settings.server.isNotBlank() || Caracole.mirror(this).manifest() != null
        if (saved?.getBoolean(OFFERING) == true) {
            offerState.restore(saved.getBoolean(OFFER_SETTINGS))
            showOffer()
        } else if (first && withContext(Dispatchers.IO) { offerCatalogues(phone) }) {
            offerState.offer(thenSettings = !setUp)
            showOffer()
        } else if (first && !setUp) {
            openSettings()
        }
    }

    /**
     * Whether the first start offers the site catalogues ([SiteCatalogues.firstStart]: no computer set, never offered,
     * no site's index, looked at last). kv [SiteCatalogues.OFFERED] is written once it is answered ([answered]), so
     * a start that ends before (the app swiped away) offers it again; or here, once a site's index is found there
     * (decided: no later start looks again), so a start counts no table once it is decided. False when the database
     * can't say.
     */
    private fun offerCatalogues(phone: Phone): Boolean = try {
        val db = phone.parts.database
        val start = db.read { d ->
            SiteCatalogues.firstStart(settings.server, d.kvGet(SiteCatalogues.OFFERED)) {
                TabCounts.of(d).values.any { it > 0 }
            }
        }
        if (start == SiteCatalogues.FirstStart.DECIDED) db.writeBlocking { it.kvSet(SiteCatalogues.OFFERED, Stamps.now()) }
        start == SiteCatalogues.FirstStart.OFFER
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        false
    }

    /** The offer shown once the opening screen is gone (never live under the logo, nor drawn over it), Back answering
     * it Not now. */
    private fun showOffer() {
        opening.whenGone {
            if (!offerState.openingGone()) return@whenGone
            offer.visibility = View.VISIBLE
            offerBack(true)
        }
    }

    /**
     * The offer answered ([CatalogueOffer.Answer]): the card gone, kv [SiteCatalogues.OFFERED] written, so no start
     * offers it again; Download queues the catalogues' job; Settings opened where the answer says (Download's, whose
     * row follows the job and asks before a download on a metered network; Not now's only where a first start would
     * have). Download asks to show notifications (from Android 13), so that the download's, with its bar, shows: in
     * Settings, which it opens, so that the question is never left under it; here when it opens none.
     */
    private fun answered(answer: CatalogueOffer.Answer) {
        val download = answer.download
        offer.visibility = View.GONE
        offerBack(false)
        if (download && !answer.openSettings) askToNotify()
        val app = applicationContext
        screen.launch {
            withContext(Dispatchers.IO) {
                guarded<Unit>("the catalogues' offer couldn't be answered") {
                    val phone = Caracole.phone(app)
                    phone.parts.database.writeBlocking { it.kvSet(SiteCatalogues.OFFERED, Stamps.now()) }
                    if (download) SiteCatalogues.queue(phone, meteredOk = false)
                }
            }
            if (answer.openSettings) openSettings(askToNotify = download)
        }
    }

    /** Back while the offer shows is its Not now (from Android 13 a callback over the WebView's; before, onBackPressed). */
    private val offerBackCallback: Any? =
        if (Build.VERSION.SDK_INT >= 33) OnBackInvokedCallback { offerState.back()?.let(::answered) } else null
    private var offerBackRegistered = false

    private fun offerBack(want: Boolean) {
        if (Build.VERSION.SDK_INT < 33 || want == offerBackRegistered) return
        val callback = offerBackCallback as OnBackInvokedCallback
        if (want) onBackInvokedDispatcher.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_OVERLAY, callback)
        else onBackInvokedDispatcher.unregisterOnBackInvokedCallback(callback)
        offerBackRegistered = want
    }

    /** A song shared to the app while the screen was open (MainActivity is single-task): its page; or the sync sheet
     * an intent asked for ([LibraryAt.EXTRA]); either once the server has started. */
    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        val page = SharedLink.shown(intent.getStringExtra(SharedLink.PAGE))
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
        pinch.set(settings.textZoom) // as Settings' Reset may have left it
        PageMessages.taker = ::sayOnPage
        if (!shown && origin != null) showLibrary()
        // A computer set meanwhile (⋮ › Settings while the offer waited): the offer, made to a phone with none, is
        // moot, and goes, opening nothing.
        offerState.resumed(settings.server)?.let(::answered)
    }

    override fun onPause() {
        PageMessages.taker = null
        super.onPause()
    }

    override fun onStart() {
        super.onStart()
        scope = MainScope()
        scope.launch { Caracole.status.collect { show(it) } }
    }

    /**
     * A pull down at the library page's top, on its Library tab ([PullToSync.mayPull]), never from what takes its own
     * touches (a songbook song's grip: [PullToSync.pullableAt]), runs the quiet sync, Sync on Wi-Fi's
     * ([Syncs.run], `probe` false: no address, or nothing answering, is said on the bar), its spinner shown while a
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
            (downSeen && !pullable) || !PullToSync.mayPull(web.url, origin, web.canScrollVertically(-1))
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
        scope.cancel()
        super.onStop()
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        offerState.saved()?.let { thenSettings ->
            outState.putBoolean(OFFERING, true)
            outState.putBoolean(OFFER_SETTINGS, thenSettings)
        }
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
        // In the opening too (Back, a recreation): its shine stops with the screen, and the start, which goes on in
        // the process, shows nothing on it.
        opening.stop()
        offerBack(false)
        screen.cancel()
        web.destroy()
        super.onDestroy()
    }

    /** Whether the opening screen's shine runs (a device test's). */
    internal val openingShines: Boolean get() = opening.shining

    /** A page of the phone's server by its path and query ("/share?text=…", already encoded), once it has started. */
    private fun showPage(page: String) {
        val origin = origin ?: return
        web.loadUrl(origin + page)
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
        if (at >= 0 && at < history.currentIndex) web.goBackOrForward(at - history.currentIndex) else showLibrary()
        moveTaskToBack(true)
    }

    /** Opens the library page, the server's own, once it has started. */
    private fun showLibrary() {
        val links = links ?: return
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
        web.loadUrl(LibraryAt.address(links.address(""), name))
        shown = true
    }

    /** Android 13 and later show the notification of a job that runs (SyncService: a sync, the site catalogues'
     * download), and of a sync that left conflicts, only once asked; it runs either way. */
    private fun askToNotify() {
        if (Build.VERSION.SDK_INT < 33) return
        if (checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED) return
        requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), NOTIFY)
    }

    /** Settings; with [askToNotify], asking to show notifications as it opens (SettingsActivity.ASK_TO_NOTIFY); at
     * [card] when one is named (SettingsActivity.CARD: "computer"). */
    private fun openSettings(askToNotify: Boolean = false, card: String? = null) {
        offerState.settingsSeen()  // the offer's Not now needn't open it again
        startActivity(Intent(this, SettingsActivity::class.java).putExtra(SettingsActivity.ASK_TO_NOTIFY, askToNotify)
                          .putExtra(SettingsActivity.CARD, card))
    }

    private fun menu(anchor: View) {
        val popup = PopupMenu(this, anchor)
        popup.menuInflater.inflate(R.menu.main, popup.menu)
        popup.setOnMenuItemClickListener { item ->
            when (item.itemId) {
                R.id.library -> showLibrary()
                R.id.settings -> openSettings()
            }
            true
        }
        popup.show()
    }

    /**
     * The unattended sync's line ([Syncs.run], [SyncLine]): nothing while it runs (a pull's spinner says it does); at its
     * end, for a few seconds, what it came to in its own words ("Up to date: 1 taken", "2 changed on both sides: tap
     * Sync to choose", or why it failed). A sync from the sheet says how it goes in the sheet.
     */
    private fun show(state: SyncState) {
        hiding?.cancel()
        status.maxLines = 1  // a sync's outcome: one line, never the bar's height changing
        val now = System.currentTimeMillis()
        val text = SyncLine.text(state, now)
        if (text == null) {
            status.visibility = View.GONE
            return
        }
        status.text = text
        status.visibility = View.VISIBLE
        val outcome = (state as SyncState.Ended).outcome
        if (outcome.ok && !shown) showLibrary()
        hiding = scope.launch {
            delay(SyncLine.SHOW_ENDED_MS - (now - outcome.at))
            status.visibility = View.GONE
        }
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
        screen.launch { Exports.share(this@MainActivity, files, url, disposition) }
    }

    /** The opening screen (OpeningScreen), shown from the app's start until its first page is drawn or a message is said. */
    private fun loaded() {
        opening.done()
    }

    /** What stops the app from opening ("Couldn't start · …"), in the status bar whole, on as many lines as it takes:
     * the bar is one line, ellipsized, for a sync's words alone, which change as it goes. */
    private fun say(text: String) {
        loaded()
        hiding?.cancel()
        status.maxLines = Int.MAX_VALUE
        status.text = text
        status.visibility = View.VISIBLE
    }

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
            AppLink.Catalogues -> Log.i(APP, "the site catalogues asked from the page: not yet answered")
        }
    }

    /**
     * [message] said on the library page ([PageMessage.script]), the screen in front: false unless it shows the library
     * page; while the page loads, kept and said once it has finished ([Client.onPageFinished]).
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
        override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? =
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
                    is Exports.Copied.File -> WebResourceResponse(Exports.TYPE, null, 200, "OK",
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

        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean =
            if (request.isForMainFrame) follow(request.url.toString(), gesture = request.hasGesture()) else false

        // A keyboard's keys (a page turner pedal's too) go to the focused view, and a WebView that has loaded a page is
        // not the focused one until it asks, so the first press would go nowhere: the page scrolls by them as a
        // browser's does (the pages take no key). Asked upward, the page's own focus stays where it was: asked as
        // FOCUS_DOWN, the WebView focuses the first link (the sheet's ‹), and Space on a focused link is its own press.
        // The first page drawn: the logo the app opened with goes.
        override fun onPageCommitVisible(view: WebView, url: String?) = loaded()

        override fun onPageStarted(view: WebView, url: String?, favicon: android.graphics.Bitmap?) {
            pageReady = false
        }

        override fun onPageFinished(view: WebView, url: String?) {
            loaded()
            if (!view.hasFocus()) view.requestFocus(View.FOCUS_UP)
            pageReady = true
            val pending = pendingMessage ?: return
            pendingMessage = null
            if (LibraryAt.isLibrary(url, origin)) view.evaluateJavascript(pending.script(), null)
        }

        override fun doUpdateVisitedHistory(view: WebView, url: String?, isReload: Boolean) = backCallback()

        override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
            // The page's renderer died (killed for memory, say): start the screen again rather than crash, on the
            // page it showed (SavedScreen.GONE_AT), its WebView's history gone with it.
            goneAt = view.url
            (view.parent as? ViewGroup)?.removeView(view)
            view.destroy()
            recreate()
            return true
        }
    }

    // Back goes back in the WebView, then leaves. From Android 13 a callback, registered while there is
    // somewhere to go back to (Android 16 sends a targetSdk 36 app no onBackPressed).
    private var backRegistered = false
    private val onBack: Any? = if (Build.VERSION.SDK_INT >= 33) OnBackInvokedCallback { web.goBack() } else null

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
        val answer = offerState.back()
        when {
            answer != null -> answered(answer)
            web.canGoBack() -> web.goBack()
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
        var pinching = false
        web.setOnTouchListener { view, event ->
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> pullDown(event)
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> pullUp()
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
     * The pill near the top of the page that shows the size a pinch is at ([SizeLabel]): "135%", in the bar's colours,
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

    /** Edge to edge: the bar under the status bar, the page above the navigation bar and the keyboard. */
    private fun fitInsets() {
        val bar = findViewById<View>(R.id.bar)
        ViewCompat.setOnApplyWindowInsetsListener(findViewById(R.id.root)) { root, insets ->
            val sys = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
            val ime = insets.getInsets(WindowInsetsCompat.Type.ime())
            bar.setPadding(bar.paddingLeft, sys.top, bar.paddingRight, 0)
            root.setPadding(sys.left, 0, sys.right, maxOf(sys.bottom, ime.bottom))
            WindowInsetsCompat.CONSUMED
        }
    }

    private fun notFound() =
        WebResourceResponse("text/plain", "utf-8", 404, "Not Found", emptyMap(), ByteArrayInputStream(ByteArray(0)))

    companion object {
        /** The sheet's network sync, the bar's button's and the notification's. */
        const val SYNC = "sync"

        /** The saved state's: the catalogues' offer still to answer, and whether Settings opens after it. */
        private const val OFFERING = "catalogues_offering"
        private const val OFFER_SETTINGS = "catalogues_offer_settings"
        /** The log's tag for the sync sheet's export, which reaches the app by one way or the other. */
        private const val TAG = "caracole-export"
        /** The log's tag for the page's links to the app ([AppLinks]). */
        private const val APP = "caracole-app"
        private const val NOTIFY = 1
        private const val RELAYOUT = "window.dispatchEvent(new Event('resize'))"
        private const val FADE_MS = 250L
        /** The opening logo's fade, and the most it stays over the screen whatever came of the first page. */
        private const val LOADING_MOST_MS = 15_000L
    }
}
