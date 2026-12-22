package io.github.danielhp95.caracole

import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.util.Log
import android.view.View
import android.webkit.CookieManager
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.window.OnBackInvokedCallback
import android.window.OnBackInvokedDispatcher
import io.github.danielhp95.caracole.mirror.Links
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.MainScope
import kotlinx.coroutines.async
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine
import java.io.ByteArrayInputStream
import java.io.File
import java.io.IOException
import java.net.URI
import kotlin.coroutines.resume

/**
 * Settings' Sync, Export and Import a file: the library page's sync sheet alone ([LibraryAt.alone]: `#sheet=export&alone=1`,
 * sync.js's alone), in a screen of its own over Settings, which stays open under it (the owner's ask of 2026-12-22:
 * leaving Settings for the library page was disorienting). The screen is translucent and its WebView's background
 * transparent, so Settings shows through the sheet's dimmed backdrop; the page draws nothing but the sheet, and the
 * WebView shows only once the page has loaded (nothing of the library page glimpsed). The whole flow runs in the
 * sheet as on the library page: the parts and sizes, the export's file handed to the share sheet ([Exports]: its
 * address read once here, in this process), the file to import picked through Android's picker ([FileChooser]), the
 * comparison, a card a conflict, the sync followed and what it did. The sheet's close (Cancel, Done, Escape, or Back
 * here, which cancels the sheet as Escape does) goes to `/app/settings`, which this screen answers by closing, back to
 * Settings; any other `/app/` link closes it too, and no other page loads here. A sync on its way goes on (the queue's
 * job, its foreground service), whatever this screen does; so does an export's copy for the share sheet ([Exports.share],
 * in the app's scope). One screen at a time (singleTop: an intent for it while it is up changes nothing), never
 * recreated by a turn or a switch between light and dark (the manifest's configChanges), so the flow is never lost to
 * them; a page loaded again here (a new form token) opens its flow again (sync.js).
 */
class SyncSheetActivity : Activity() {
    private lateinit var web: WebView
    private lateinit var chooser: FileChooser
    private val screen = MainScope()
    @Volatile private var origin: String? = null
    @Volatile private var links: Links? = null
    @Volatile private var files: LocalFiles? = null
    /** The page has loaded, its sheet open: Back cancels it in the page. */
    private var ready = false
    private val onBack: Any? = if (Build.VERSION.SDK_INT >= 33) OnBackInvokedCallback { back() } else null

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val flow = intent.getStringExtra(FLOW)
        if (flow == null || LibraryAt.alone("/", flow) == null) {
            finish()
            return
        }
        chooser = FileChooser(this)
        web = WebView(this)
        web.id = R.id.web  // the library screen's id: what the device tests reach a page's WebView by
        web.setBackgroundColor(Color.TRANSPARENT)
        web.visibility = View.INVISIBLE  // until the page has drawn its sheet alone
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
            setSupportZoom(false)
            builtInZoomControls = false
            displayZoomControls = false
            textZoom = TextZoom.applied(textZoom, Settings(this@SyncSheetActivity).textZoom)
        }
        web.webViewClient = Client()
        web.webChromeClient = object : WebChromeClient() {
            // The sheet's Choose a file: Android's picker, its answer back to the page.
            override fun onShowFileChooser(view: WebView, callback: ValueCallback<Array<Uri>>,
                                           params: FileChooserParams?): Boolean = chooser.open(callback, params)
        }
        // The export's link (`download`): to the share sheet.
        web.setDownloadListener { url, _, disposition, _, _ ->
            val files = files ?: return@setDownloadListener
            if (!Exports.isExport(url, origin)) return@setDownloadListener
            Exports.share(this, files, url, disposition)  // in the app's scope: Done pressed at once loses nothing
            exportHandedForTests?.invoke(this)
        }
        setContentView(web)
        if (Build.VERSION.SDK_INT >= 33) {
            onBackInvokedDispatcher.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT,
                                                                  onBack as OnBackInvokedCallback)
        }
        screen.launch { start(flow) }
    }

    /** The phone's caracole (started already, as a rule: Settings is the library screen's), the launch's cookie, then
     * the page with the sheet alone at [flow]; what stops it said in a toast, and the screen closed. */
    private suspend fun start(flow: String) {
        val app = applicationContext
        val phone = Caracole.background.async(Dispatchers.IO) { guarded("the phone's caracole didn't start") { Caracole.phone(app) } }
            .await()
            .getOrElse {
                Handoff.toast(this, getString(R.string.no_server, why(it)))
                finish()
                return
            }
        val at = phone.server.origin
        origin = at
        val links = Links(URI(at)) { Caracole.isFile(this, it) }
        this.links = links
        files = LocalFiles(phone.app::handle, URI(at), Caracole.secret)
        if (!withCookie(Caracole.COOKIE_ORIGIN)) {
            Handoff.toast(this, getString(R.string.no_cookie))
            finish()
            return
        }
        web.loadUrl(LibraryAt.alone(links.address(""), flow) ?: return)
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

    /** Back: the sheet cancelled as Escape cancels it (its close then comes back here as `/app/settings`); with no
     * sheet open, or the page not loaded, the screen closes. */
    private fun back() {
        if (!ready) {
            finish()
            return
        }
        web.evaluateJavascript(CANCEL) { answer -> if (answer != "true") finish() }
    }

    @SuppressLint("GestureBackNavigation")
    @Deprecated("Android 13 and later use onBack")
    override fun onBackPressed() = back()

    /** The picker's answer, for the sheet's file input. */
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        if (!chooser.result(requestCode, resultCode, data)) super.onActivityResult(requestCode, resultCode, data)
    }

    override fun onDestroy() {
        screen.cancel()
        if (::web.isInitialized) {
            if (Build.VERSION.SDK_INT >= 33) onBackInvokedDispatcher.unregisterOnBackInvokedCallback(onBack as OnBackInvokedCallback)
            web.destroy()
        }
        super.onDestroy()
    }

    private inner class Client : WebViewClient() {
        /** The phone's server, at its exact origin, is all the WebView loads; an export's address read here once
         * ([Exports.copy]), as the library screen reads it. */
        override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? {
            val url = request.url.toString()
            if (request.method == "GET" && Exports.isExport(url, origin)) return exportAnswer(url)
            return if (links?.loads(url) == true) null else notFound()
        }

        private fun exportAnswer(url: String): WebResourceResponse {
            val files = files ?: return notFound()
            return try {
                when (val got = Exports.copy(files, url, File(cacheDir, Exports.FOLDER),
                                             starting = Exports.readying(this@SyncSheetActivity))) {
                    is Exports.Copied.File -> WebResourceResponse(Exports.typeOf(url), null, 200, "OK",
                        mapOf("Content-Disposition" to got.disposition), ByteArrayInputStream(ByteArray(0)))
                    is Exports.Copied.Refused -> {
                        runOnUiThread { Handoff.toast(this@SyncSheetActivity, got.message ?: getString(R.string.export_gone)) }
                        notFound()
                    }
                }
            } catch (e: IOException) {
                runOnUiThread {
                    Handoff.toast(this@SyncSheetActivity, getString(R.string.export_failed, e.message ?: e.javaClass.simpleName))
                }
                notFound()
            }
        }

        /** `/app/settings` (the sheet closed) and any other `/app/` link: back to Settings. The library page loads
         * (a reload under the sheet stays alone: sync.js); nothing else does. */
        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
            if (!request.isForMainFrame) return false
            val url = request.url.toString()
            if (AppLinks.isApp(url, origin)) {
                finish()
                return true
            }
            if (LibraryAt.isLibrary(url, origin)) return false
            Log.i(TAG, "a page other than the sheet's: not loaded over Settings")
            return true
        }

        override fun onPageFinished(view: WebView, url: String?) {
            if (!LibraryAt.isLibrary(url, origin)) return
            ready = true
            web.visibility = View.VISIBLE
        }

        override fun onRenderProcessGone(view: WebView, detail: android.webkit.RenderProcessGoneDetail): Boolean {
            finish()
            return true
        }
    }

    private fun notFound() =
        WebResourceResponse("text/plain", "utf-8", 404, "Not Found", emptyMap(), ByteArrayInputStream(ByteArray(0)))

    companion object {
        /** The intent's extra: the sheet's flow, "sync", "export" or "import" (LibraryAt.alone). */
        const val FLOW = "flow"

        /** The device tests' hook, called as an export is handed over to the share sheet (ExportImportTest closes the
         * screen there); null in the app. */
        @Volatile internal var exportHandedForTests: ((Activity) -> Unit)? = null
        private const val TAG = "caracole"

        /** The sheet cancelled as Escape cancels it: true when one was open. */
        private const val CANCEL = "(() => { const s = document.getElementById('sync-sheet');" +
            " if (!s || !s.open) return false; s.dispatchEvent(new Event('cancel', { cancelable: true })); return true; })()"
    }
}
