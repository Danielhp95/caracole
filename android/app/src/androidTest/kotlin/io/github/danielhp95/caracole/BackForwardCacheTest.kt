package io.github.danielhp95.caracole

import android.content.Intent
import android.graphics.Bitmap
import android.net.Uri
import android.os.Bundle
import android.os.SystemClock
import android.util.Log
import android.view.KeyEvent
import android.view.View
import android.webkit.RenderProcessGoneDetail
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.lifecycle.Lifecycle
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.runner.lifecycle.ActivityLifecycleMonitorRegistry
import androidx.test.runner.lifecycle.Stage
import androidx.webkit.WebSettingsCompat
import androidx.webkit.WebViewFeature
import io.github.danielhp95.caracole.Pages.evaluate
import io.github.danielhp95.caracole.Pages.url
import io.github.danielhp95.caracole.Pages.waitUntil
import io.github.danielhp95.caracole.core.library.Kept
import io.github.danielhp95.caracole.core.library.Versions
import io.github.danielhp95.caracole.mirror.ServerAddress
import io.github.danielhp95.caracole.mirror.SyncEngine
import kotlinx.serialization.json.JsonObject
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.util.Collections

/**
 * The WebView's back/forward cache (MainActivity: `WebSettingsCompat.setBackForwardCacheEnabled`), on a device or an
 * emulator, with the copy synced from a real caracole serve first, as android/scripts/device-test.sh runs it:
 *
 *     android/scripts/device-test.sh BackForwardCacheTest="$(mktemp -d)"
 *
 * The library page, sent `private, no-cache`, is kept alive under the page a tile's press opened: Back from a sheet, a
 * harmonica tab or the Guitar Pro page (of a file the phone holds itself: one only the computer's pages list is handed
 * to another app, GuitarRoutes) shows the very document left (`pageshow` persisted, the test's own token still in its
 * `window`), with no request, at the reader's place (`scrollY` as it was, three seconds on: the WebView puts the page
 * at its top as it commits it, and MainActivity puts it back), the bar ended and hidden.
 * A restore sends the app `onPageStarted` and `onPageCommitVisible` but no `onPageFinished`: a message the app had for
 * the library page while it came back is said on it, and one after it at once. Settings opened over a sheet, and the
 * app sent to the background, evict nothing. A page not restored (a pinch's text size evicts it: a settings change)
 * comes back whole from the WebView's HTTP cache, and a reload, revalidated by the phone's 304 (its `Content-Length:
 * 0`), draws it whole too, twice. What each measured is logged as `RESULT`. Without `server` it is skipped.
 */
@RunWith(AndroidJUnit4::class)
class BackForwardCacheTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context get() = instrumentation.targetContext
    private val server: String? = InstrumentationRegistry.getArguments().getString("server")
    private val found = JSONObject()

    @Before
    fun setUp() {
        assumeTrue("needs -e server http://10.0.2.2:<port>", server != null)
        SyncDevice.mayNotify()
        if (Caracole.mirror(context).manifest() == null) {
            Settings(context).server = server!!
            SyncEngine(Caracole.mirror(context), Caracole.http()).sync(ServerAddress.parse(server))
            Caracole.started()?.search?.invalidate()
            Caracole.mirror(context).reload()!!
        }
    }

    @Test
    fun theLibraryComesBackAliveFromASheet() = comesBackAlive("sheet", LAST_SHEET)

    @Test
    fun theLibraryComesBackAliveFromAHarmonicaTab() = comesBackAlive("harmonica", HARMONICA)

    @Test
    fun theLibraryComesBackAliveFromTheGuitarProPage() {
        val path = guitarFile()
        comesBackAlive("guitar", "a.play[data-kind=\"guitar\"]#$GUITAR_TILE", mark = { main ->
            val id = evaluate(main, """(() => { const a = [...document.querySelectorAll('a.play[data-kind="guitar"]')]
                .find((e) => new URL(e.href).searchParams.get('file') === ${JSONObject.quote(path)});
                if (!a) return null; a.id = '$GUITAR_TILE'; return a.getAttribute('href'); })()""")
            record("guitar: tile", id ?: JSONObject.NULL)
            assertTrue("a Guitar Pro tile opening the phone's own file's page: $id", (id as? String)?.startsWith("guitar?file=") == true)
        }, away = { main ->
            waitUntil("alphaTab to draw the score", 90_000) {
                evaluate(main, "Number(document.documentElement.dataset.rendered) >= 1") == true
            }
        })
    }

    @Test
    fun aMessageWaitingIsSaidOnTheRestoredPage() {
        val waiting = PageMessage("Said as the library came back")
        val after = PageMessage("Said on the library kept alive")
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val watch = Watch.on(main)
            library(main)
            leave(main, LAST_SHEET, "sheet")
            // Offered as the restore begins, before the page could be said to be ready: the app keeps it.
            watch.armed = { url ->
                if (url?.substringBefore('#') == Pages.address("")) {
                    watch.armed = null
                    watch.offered = PageMessages.offer(waiting)
                }
            }
            back()
            val restored = backAtLibrary(main)
            record("message: restored", restored)
            assertTrue("restored: $restored", restored.getBoolean("kept"))
            assertEquals("the app took the message as the library came back", true, watch.offered)
            waitUntil("the waiting message said", 5_000) { said(main) == waiting.text }
            var taken = false
            instrumentation.runOnMainSync { taken = PageMessages.offer(after) }
            assertTrue("the restored library takes a message", taken)
            waitUntil("the next message said at once", 2_000) { said(main) == after.text }
        }
        Log.i(TAG, "RESULT $found")
    }

    /** Settings opened from a sheet and closed: the library behind the sheet still comes back alive. */
    @Test
    fun aVisitToSettingsLeavesTheLibraryAlive() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val watch = Watch.on(main)
            library(main)
            val before = leave(main, LAST_SHEET, "sheet")
            val zoom = textZoom(main)
            try {
                Pages.tapLink(main, Pages.origin() + "/app/settings")
                waitUntil("Settings in front") { resumed().any { it is SettingsActivity } }
            } finally {
                instrumentation.runOnMainSync {
                    ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED)
                        .filterIsInstance<SettingsActivity>().forEach { it.finish() }
                }
            }
            waitUntil("the main screen again") { resumed().any { it is MainActivity } && hasFocus(main) }
            assertEquals("the text size as it was", zoom, textZoom(main))
            assertAlive(main, watch, "settings", before)
        }
        Log.i(TAG, "RESULT $found")
    }

    /** The app sent to the background over a sheet (stopped) and brought back: the library still comes back alive. */
    @Test
    fun theAppInTheBackgroundLeavesTheLibraryAlive() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val watch = Watch.on(main)
            library(main)
            val before = leave(main, LAST_SHEET, "sheet")
            main.moveToState(Lifecycle.State.CREATED)
            main.moveToState(Lifecycle.State.RESUMED)
            waitUntil("the main screen again") { resumed().any { it is MainActivity } && hasFocus(main) }
            assertAlive(main, watch, "background", before)
        }
        Log.i(TAG, "RESULT $found")
    }

    /**
     * A library the cache let go (a pinch on the sheet changed the text size: a settings change, which evicts) comes
     * back by Back whole, every line of it, and at the reader's place: the same song at the screen's middle, within a
     * row (the WebView puts no place back on an entry its cache held: MainActivity does, the line at the screen's middle
     * kept as the text size changed every line's, once the page's height has settled); then a reload, which the phone
     * answers 304 with `Content-Length: 0`, draws it whole, and a second one too (the length never taken into the page
     * the WebView keeps). Then the same from a place near the top, the text size made smaller again: near either end of
     * the list is where a place scaled by the scrollable heights missed the reader's song by rows.
     */
    @Test
    fun aLibraryNotRestoredComesBackWholeAtItsPlaceAndARevalidatedReloadDrawsItWhole() {
        val saved = Settings(context).textZoom
        try {
            ActivityScenario.launch(MainActivity::class.java).use { main ->
                val watch = Watch.on(main)
                library(main)
                val lines = lines(main)
                assertTrue("a library of lines: $lines", lines > 0)
                val before = leave(main, LAST_SHEET, "sheet")
                val zoom = textZoom(main)
                Pages.pinch(main, 0.25f, 0.6f)
                waitUntil("the text size changed") { textZoom(main) != zoom }
                watch.clear()
                back()
                val back = backAtLibrary(main)
                assertFalse("evicted by the text size: $back", back.getBoolean("kept"))
                assertEquals("Back drew the library whole", lines, lines(main))
                // The text size changed: every line is another height, so the place is the song at the screen's
                // middle (within a row), never the pixel.
                val settled = songKept(main, "not restored", before)
                assertEquals("put back as a history step's load", "loaded", placedFor(main))
                record("not restored: back", back.put("requests", JSONArray(watch.requests())).put("settled", settled))
                for (n in 1..2) {
                    watch.clear()
                    evaluate(main, "window.__reloading = $n; true")
                    main.onActivity { it.findViewById<WebView>(R.id.web).reload() }
                    waitUntil("reload $n loaded") {
                        evaluate(main, "window.__reloading === undefined && document.readyState === 'complete' && " +
                            "!!document.querySelector('a.play[data-kind=\"sheet\"]')") == true
                    }
                    val timing = navigation(main)
                    record("not restored: reload $n", JSONObject().put("timing", timing).put("requests", JSONArray(watch.requests())))
                    assertEquals("reload $n asked the page", 1, watch.requests().size)
                    assertTrue("reload $n revalidated, a 304 (only headers came): $timing",
                               timing.getLong("transferSize") in 1 until timing.getLong("encodedBodySize"))
                    assertEquals("reload $n drew the library whole", lines, lines(main))
                }
                // Near the top: a sheet's line that, at the middle, leaves the page scrolled at least 30% of the view
                // (below that, the smaller text size would put its line above the middle with the page at its top).
                assertEquals("a sheet's line near the top that can be at the middle", true, evaluate(main, NEAR_TOP_JS))
                val top = leave(main, NEAR_TOP, "sheet, near the top")
                val larger = textZoom(main)
                Pages.pinch(main, 0.6f, 0.25f)
                waitUntil("the text size made smaller") { textZoom(main) != larger }
                back()
                val backTop = backAtLibrary(main)
                assertFalse("evicted by the text size: $backTop", backTop.getBoolean("kept"))
                val settledTop = songKept(main, "not restored, near the top", top)
                assertEquals("put back as a history step's load", "loaded", placedFor(main))
                record("not restored, near the top: back", backTop.put("settled", settledTop))
            }
        } finally {
            Settings(context).textZoom = saved
        }
        Log.i(TAG, "RESULT $found")
    }

    /**
     * Back from a sheet scrolled down, then the same sheet opened again from the library: a new page, at its top,
     * never at the place the reader left the earlier one.
     */
    @Test
    fun aSheetOpenedAgainAfterBackOpensAtItsTop() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val watch = Watch.on(main)
            library(main)
            val before = leave(main, LAST_SHEET, "sheet")
            val sheet = url(main)
            evaluate(main, "window.scrollTo(0, 400); true")
            // The page's scroll, and the WebView's view, which follows it a frame later: what the app notes as it goes.
            waitUntil("the sheet scrolled down") {
                (evaluate(main, "scrollY") as Number).toDouble() > 100 && scrollOf(main) > 100
            }
            val at = historyIndex(main)
            assertAlive(main, watch, "sheet again: back", before)
            val held = placesHeld(main)
            record("sheet again: places held after Back", JSONObject(held.mapKeys { it.key.toString() }))
            assertTrue("the sheet's place noted as it was left, below its top: $held at $at", (held[at] ?: 0) > 100)
            Pages.press(main, LAST_SHEET)
            waitUntil("the same sheet again") {
                url(main).substringBefore('#') == sheet.substringBefore('#') &&
                    evaluate(main, "document.readyState") == "complete" && load(main).first
            }
            val since = SystemClock.uptimeMillis()
            var y = 0.0
            while (SystemClock.uptimeMillis() - since < SETTLE_MS) {
                y = maxOf(y, (evaluate(main, "scrollY") as Number).toDouble())
                Thread.sleep(50)
            }
            record("sheet again: highest scrollY", y)
            assertEquals("the sheet opened again at its top, never at the place left", 0.0, y, 1.0)
            assertEquals("no place put back on a page loaded anew", null, placedFor(main))
        }
        Log.i(TAG, "RESULT $found")
    }

    /**
     * A sheet scrolled down, then opened anew over itself at its own address and index (`location.replace` of it, as a
     * same-address link or the app's own page opens one): its place, noted as it was left, is used up at the new
     * page's commit (whole by the time its commit is heard, as these inline pages often are: a page asked for at the
     * entry shown), so a reload of the new page from its top is left at its top.
     */
    @Test
    fun aSheetOpenedAnewOverItselfUsesItsPlaceUpAndItsReloadFromTheTopStaysThere() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            library(main)
            leave(main, LAST_SHEET, "sheet")
            val sheet = url(main)
            assertTrue("a sheet's address has no fragment: $sheet", '#' !in sheet)
            evaluate(main, "window.scrollTo(0, 400); true")
            waitUntil("the sheet scrolled down") {
                (evaluate(main, "scrollY") as Number).toDouble() > 100 && scrollOf(main) > 100
            }
            val at = historyIndex(main)
            evaluate(main, "window.__anew = 1; location.replace(location.href); true")
            waitUntil("the sheet opened anew") {
                evaluate(main, "window.__anew === undefined && document.readyState === 'complete'") == true &&
                    load(main).let { (ended, showing) -> ended && !showing }
            }
            Thread.sleep(500)
            val opened = JSONObject().put("index", historyIndex(main)).put("url", url(main)).put("placed", placed(main))
                .put("scrollY", evaluate(main, "scrollY")).put("commit", committedAs(main))
                .put("type", evaluate(main, "performance.getEntriesByType('navigation')[0].type"))
            record("sheet anew: opened", opened)
            assertEquals("opened anew at the same history index: $opened", at, historyIndex(main))
            assertEquals("at the same address: $opened", sheet, url(main))
            assertEquals("a page loaded at the entry shown: $opened", "SAME_ENTRY", committedAs(main))
            assertEquals("no place put back on a page opened anew: $opened", null, placedFor(main))
            assertEquals("its place used up: $opened", null, placesHeld(main)[at])
            evaluate(main, "window.scrollTo(0, 0); true")
            waitUntil("the reader at the sheet's top") { (evaluate(main, "scrollY") as Number).toDouble() == 0.0 && scrollOf(main) == 0 }
            evaluate(main, "window.__reloading = 1; true")
            main.onActivity { it.findViewById<WebView>(R.id.web).reload() }
            waitUntil("the reader's reload loaded") {
                evaluate(main, "window.__reloading === undefined && document.readyState === 'complete'") == true
            }
            val since = SystemClock.uptimeMillis()
            var y = 0.0
            while (SystemClock.uptimeMillis() - since < SETTLE_MS) {
                y = maxOf(y, (evaluate(main, "scrollY") as Number).toDouble(), scrollOf(main).toDouble())
                Thread.sleep(50)
            }
            record("sheet anew: the reader's reload, highest scrollY", y)
            assertEquals("the reload from the top of the page opened anew left at the top", 0.0, y, 1.0)
            assertEquals("no place put back on that reload", null, placedFor(main))
        }
        Log.i(TAG, "RESULT $found")
    }

    /** A share's page the app opened over the library (`showPage`), then Back: the library restored at its place. */
    @Test
    fun theLibraryComesBackAtItsPlaceFromASharePage() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val watch = Watch.on(main)
            library(main)
            evaluate(main, "(() => { const all = document.querySelectorAll('a.play[data-kind=\"sheet\"]'); all[all.length - 1].id = '$LAST_SHEET_ID'; return true; })()")
            evaluate(main, "document.getElementById('$LAST_SHEET_ID').scrollIntoView({block: 'center'}); true")
            // The page's scroll, and the WebView's view, which follows it a frame later: what the app notes as it goes.
            waitUntil("the library scrolled down") { (evaluate(main, "scrollY") as Number).toDouble() > 0 && scrollOf(main) > 0 }
            evaluate(main, WATCH_JS)
            val before = JSONObject(evaluate(main, "JSON.stringify({scrollY: scrollY, href: location.href})") as String)
            // The screen's onNewIntent, then showPage, as a share's or a notification's intent reaches it.
            val intent = Intent(context, MainActivity::class.java)
                .putExtra("io.github.danielhp95.caracole.PAGE", "/share?text=" + Uri.encode("Greensleeves Traditional"))
            var launched: Intent? = null
            main.onActivity { launched = it.intent }
            context.startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            waitUntil("the share page", 60_000) {
                url(main).contains("/share") && evaluate(main, "document.readyState") == "complete" && load(main).first
            }
            assertAlive(main, watch, "share", before)
            // onNewIntent keeps the new intent (setIntent), and the scenario finds its activity by the one it
            // launched: given back, so that its close finds the screen.
            main.onActivity { it.intent = launched }
        }
        Log.i(TAG, "RESULT $found")
    }

    /**
     * The device pass's share check: a share's page, its Cancel (the screen back where it was before the share, the
     * app sent behind the one that shared), then the library opened as a notification's tap opens it (an intent naming
     * the library alone), then Back: never a dead end, never the share page again (which a Cancel would leave once
     * more). What shows is recorded.
     */
    @Test
    fun aShareCancelledThenTheLibraryFromANotificationThenBackIsNoDeadEnd() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            library(main)
            var launched: Intent? = null
            main.onActivity { launched = it.intent }
            context.startActivity(Intent(context, MainActivity::class.java)
                .putExtra("io.github.danielhp95.caracole.PAGE", "/share?text=" + Uri.encode("Greensleeves Traditional"))
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            waitUntil("the share page", 60_000) {
                url(main).contains("/share") && evaluate(main, "document.readyState") == "complete" && load(main).first
            }
            record("share: history at the share page", history(main))
            Pages.tapLink(main, Pages.origin() + "/share/cancel")
            waitUntil("the share cancelled: the screen behind", 10_000) { resumed().none { it is MainActivity } }
            record("share: history after Cancel", history(main))
            context.startActivity(Intent(context, MainActivity::class.java).putExtra(LibraryAt.EXTRA, "library")
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            waitUntil("the library from the notification", 30_000) {
                resumed().any { it is MainActivity } && hasFocus(main) &&
                    url(main).substringBefore('#') == Pages.address("") && evaluate(main, "document.readyState") == "complete"
            }
            record("share: history at the library", history(main))
            val could = canGoBack(main)
            back()
            Thread.sleep(2_000)
            val inFront = resumed().any { it is MainActivity }
            val after = if (inFront) url(main) else "(the app left: Back at its first page)"
            record("share: after Back", JSONObject().put("canGoBack", could).put("inFront", inFront).put("url", after)
                .put("history", if (inFront) history(main) else JSONObject.NULL))
            assertFalse("Back led to the share page again: $after", inFront && SharedLink.isSharePage(after, Pages.origin()))
            if (inFront) waitUntil("a page shown after Back", 10_000) { evaluate(main, "document.readyState") == "complete" }
            main.onActivity { it.intent = launched }
        }
        Log.i(TAG, "RESULT $found")
    }

    /**
     * The device pass's removal check: Remove pressed on a song (the phone's own), then the app sent to the background
     * within the 5 s countdown (stopped: hidden, never left, so no `pagehide`), 8 s there, then brought back: the
     * removal was sent (the page's two asks of /remove, its question and its confirmation) and no "Not removed" shows.
     */
    @Test
    fun aRemovalCountingDownGoesOnWhileTheAppIsInTheBackground() {
        guitarFile()  // "Zz Synthetic Etude", a song of the phone's own library
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val watch = Watch.on(main)
            library(main)
            evaluate(main, WATCH_JS)
            val line = """[...document.querySelectorAll('[data-id]')].find((l) => (l.textContent || '').includes('Zz Synthetic Etude'))"""
            assertEquals("the phone's song on the library", true, evaluate(main, """(() => { const l = $line;
                if (!l) return false; l.scrollIntoView({block: 'center'}); l.querySelector('.line-more').click(); return true; })()"""))
            waitUntil("its Remove", 10_000) { evaluate(main, "!!document.querySelector('form.remove button')") == true }
            watch.clear()
            evaluate(main, "document.querySelector('form.remove button').click(); true")
            waitUntil("the countdown", 5_000) { evaluate(main, "document.body.innerText.includes('Removing in')") == true }
            main.moveToState(Lifecycle.State.CREATED)
            Thread.sleep(8_000)
            main.moveToState(Lifecycle.State.RESUMED)
            waitUntil("the main screen again") { resumed().any { it is MainActivity } && hasFocus(main) }
            Thread.sleep(SETTLE_MS)
            val removes = watch.asked("remove")
            val text = evaluate(main, "(() => { const l = $line; return l ? l.querySelector('.progress')?.textContent || '' : '(gone)'; })()")
            val events = evaluate(main, "JSON.stringify((window.__bf || {events: []}).events)")
            record("removal in the background", JSONObject().put("asks", JSONArray(removes)).put("line", text ?: JSONObject.NULL)
                .put("events", events ?: JSONObject.NULL))
            assertFalse("\"Not removed\" said: $text", evaluate(main, "document.body.innerText.includes('Not removed')") == true)
            assertEquals("the question and the removal sent: $removes", 2, removes.size)
        }
        Log.i(TAG, "RESULT $found")
    }

    /**
     * The device pass's ‹ check: a sheet and the Guitar Pro page (of a file the phone holds), each opened from the
     * library by its tile, then their ‹ (clicked by script, so the page's own handler runs and never the
     * system's edge gesture): the library restored alive at its place, as Back brings it. Then a songbook opened from
     * the library and a sheet opened from a share's page (the page an intent opens, `showPage`): their ‹ follows its
     * link (WebView's Chromium sends a songbook's back no referrer it can trust; a page opened with no library behind
     * it has nowhere to go back to), a library page loaded, never a dead end. Last, a harmonica tab of a song with a
     * sheet: its ‹ goes to that sheet (recorded).
     */
    @Test
    fun theArrowOfEachPageBringsTheLibraryBackOrFollowsItsLink() {
        val path = guitarFile()
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val watch = Watch.on(main)
            library(main)
            val arrow = { selector: String -> { ->
                assertEquals("a ‹ ($selector) on the page", true,
                             evaluate(main, "(() => { const a = document.querySelector('$selector'); if (!a) return false; a.click(); return true; })()"))
                instrumentation.waitForIdleSync()
            } }
            val before0 = leave(main, LAST_SHEET, "‹ sheet")
            assertAlive(main, watch, "‹ sheet", before0, arrow("a.back"))
            evaluate(main, """(() => { const a = [...document.querySelectorAll('a.play[data-kind="guitar"]')]
                .find((e) => new URL(e.href).searchParams.get('file') === ${JSONObject.quote(path)});
                if (a) a.id = '$GUITAR_TILE'; return !!a; })()""")
            val before = leave(main, "a.play[data-kind=\"guitar\"]#$GUITAR_TILE", "‹ guitar")
            assertAlive(main, watch, "‹ guitar", before, arrow("a.gp-back"))

            // A songbook's page, opened from the library: its ‹ follows its link to the library.
            val book = evaluate(main, "(() => { const a = [...document.querySelectorAll('a[href]')].find((e) => /songbook\\.html(?:[?#]|$)/.test(e.getAttribute('href'))); return a ? a.href : null; })()")
            record("‹ songbook: page", book ?: JSONObject.NULL)
            if (book is String) {
                evaluate(main, "location.assign(${JSONObject.quote(book)}); true")
                waitUntil("the songbook", 30_000) { url(main).contains("songbook") && evaluate(main, "document.readyState") == "complete" }
                arrow("a.back")()
                waitUntil("the library from the songbook's ‹", 30_000) {
                    LibraryAt.isLibrary(url(main), Pages.origin()) && evaluate(main, "document.readyState") == "complete"
                }
                record("‹ songbook: library", JSONObject().put("history", history(main)).put("state", state(main)))
            }

            // A sheet opened from a share's page (the page an intent opens, `showPage`): the library is not the page
            // behind it, so its ‹ follows its link.
            val sheet = evaluate(main, "document.querySelector('a.play[data-kind=\"sheet\"]').href") as String
            var launched: Intent? = null
            main.onActivity { launched = it.intent }
            context.startActivity(Intent(context, MainActivity::class.java)
                .putExtra("io.github.danielhp95.caracole.PAGE", "/share?text=" + Uri.encode("Greensleeves Traditional"))
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            waitUntil("the share page", 60_000) {
                url(main).contains("/share") && evaluate(main, "document.readyState") == "complete" && load(main).first
            }
            Thread.sleep(2_000)  // the share page settled (its own asks over)
            Pages.tapLink(main, sheet)  // a link of the share page's, tapped
            try {
                waitUntil("the sheet opened from the share page", 60_000) {
                    url(main).substringBefore('#').endsWith("/sheet.html") && evaluate(main, "document.readyState") == "complete"
                }
            } catch (e: AssertionError) {
                throw AssertionError("the share page's link to the sheet led to ${url(main)}: ${history(main)}", e)
            }
            val at = history(main)
            arrow("a.back")()
            try {
                waitUntil("the library from the share's sheet's ‹", 30_000) {
                    LibraryAt.isLibrary(url(main), Pages.origin()) && evaluate(main, "document.readyState") == "complete"
                }
            } catch (e: AssertionError) {
                throw AssertionError("the share's sheet's ‹ led to ${url(main)}: ${history(main)}", e)
            }
            val after = history(main)
            record("‹ share's sheet", JSONObject().put("at the sheet", at).put("after ‹", after).put("state", state(main)))
            assertTrue("the ‹ followed its link (a new entry), never went back: $at then $after",
                       after.getInt("index") > at.getInt("index"))
            // Last: a harmonica tab of a song with a sheet, whose ‹ is a link to that sheet (layers.js: a.back[data-sheet],
            // carrying the reader's choices), never the library; one of a song with none goes back as a sheet's does.
            waitUntil("the library's lines") { evaluate(main, "!!document.querySelector('a.play[data-kind=\"harmonica\"]')") == true }
            leave(main, HARMONICA, "‹ harmonica")
            val toSheet = evaluate(main, "(() => { const a = document.querySelector('a.back'); return a ? JSON.stringify({sheet: a.hasAttribute('data-sheet'), href: a.getAttribute('href')}) : null; })()") as String?
            record("‹ harmonica: its ‹", toSheet ?: JSONObject.NULL)
            if (toSheet != null && JSONObject(toSheet).getBoolean("sheet")) {
                arrow("a.back")()
                waitUntil("the harmonica tab's sheet", 30_000) {
                    url(main).substringBefore('#').endsWith("/sheet.html") && evaluate(main, "document.readyState") == "complete"
                }
                record("‹ harmonica: to", JSONObject().put("url", url(main)).put("history", history(main)))
            }
            main.onActivity { it.intent = launched }
        }
        Log.i(TAG, "RESULT $found")
    }

    /** The WebView's history now: each entry's address, and the current index. */
    private fun history(main: ActivityScenario<MainActivity>): JSONObject {
        val out = JSONObject()
        main.onActivity {
            val list = it.findViewById<WebView>(R.id.web).copyBackForwardList()
            out.put("index", list.currentIndex)
                .put("entries", JSONArray((0 until list.size).map { i -> list.getItemAtIndex(i)?.url ?: "" }))
        }
        return out
    }

    /** Back twice at once from two pages deep (the library, a sheet, a harmonica tab): the library at its place. */
    @Test
    fun twoQuickBacksFromTwoPagesDeepFindTheLibraryAtItsPlace() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            library(main)
            val harmonica = evaluate(main, "document.querySelector('a.play[data-kind=\"harmonica\"]').href") as String
            val before = leave(main, LAST_SHEET, "sheet")
            Pages.tapLink(main, harmonica)
            waitUntil("the harmonica tab") {
                url(main).substringBefore('#') == harmonica.substringBefore('#') &&
                    evaluate(main, "document.readyState") == "complete" && load(main).first
            }
            instrumentation.sendKeyDownUpSync(KeyEvent.KEYCODE_BACK)
            instrumentation.sendKeyDownUpSync(KeyEvent.KEYCODE_BACK)
            instrumentation.waitForIdleSync()
            // Where two Backs that quick land is the WebView's: a third goes on to the library if they took one step.
            try {
                waitUntil("the library", 5_000) { url(main).substringBefore('#') == Pages.address("") }
            } catch (e: AssertionError) {
                record("two backs: landed", url(main))
                back()
            }
            val after = backAtLibrary(main)
            record("two backs: back", after)
            placeKept(main, "two backs", before)
        }
        Log.i(TAG, "RESULT $found")
    }

    /**
     * The screen recreated with its saved state (as after Android let the process go with a sheet in front), then
     * Back: the library, a history entry the new WebView never held, at the reader's place. The WebView puts it there
     * itself, from the state it saved (as it did with the cache off), and the app, holding no place for it, does
     * nothing.
     */
    @Test
    fun theLibraryComesBackAtItsPlaceAfterTheScreenIsRecreated() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            library(main)
            val before = leave(main, LAST_SHEET, "sheet")
            val sheet = url(main)
            main.recreate()
            // Back only once the recreated screen can go back, or it would leave the app.
            waitUntil("the sheet again after the recreation, its history back", 60_000) {
                url(main).substringBefore('#') == sheet.substringBefore('#') && evaluate(main, "document.readyState") == "complete" &&
                    canGoBack(main) && hasFocus(main)
            }
            record("recreated: places held", JSONObject(placesHeld(main).mapKeys { it.key.toString() }))
            back()
            backAtLibrary(main)
            val settled = placeKept(main, "recreated", before)
            record("recreated: back", JSONObject().put("settled", settled).put("placed", placed(main)))
            assertEquals("recreated: the WebView's own place, the app putting none back", null, placedFor(main))
        }
        Log.i(TAG, "RESULT $found")
    }

    /** The restored library reloads itself as it is shown again, before its place is back: it ends at that place. */
    @Test
    fun aLibraryThatReloadsItselfAsItIsShownAgainComesBackAtItsPlace() = reloadsItself("reload at once", null)

    /**
     * The restored library reloads itself a second after it is shown again, its place back by then: it ends at that
     * place; and a reload the reader makes later from the top of it is left at the top.
     */
    @Test
    fun aLibraryThatReloadsItselfAfterItsPlaceIsBackStaysThereAndTheReadersReloadFromItsTopIsLeftThere() {
        reloadsItself("reload after", 1_000) { main ->
            evaluate(main, "window.scrollTo(0, 0); true")
            waitUntil("the reader at the library's top") { (evaluate(main, "scrollY") as Number).toDouble() == 0.0 && scrollOf(main) == 0 }
            evaluate(main, "window.__reloading = 1; true")
            main.onActivity { it.findViewById<WebView>(R.id.web).reload() }
            waitUntil("the reader's reload loaded") {
                evaluate(main, "window.__reloading === undefined && document.readyState === 'complete' && " +
                    "!!document.querySelector('a.play[data-kind=\"sheet\"]')") == true
            }
            val since = SystemClock.uptimeMillis()
            var y = 0.0
            while (SystemClock.uptimeMillis() - since < SETTLE_MS) {
                y = maxOf(y, (evaluate(main, "scrollY") as Number).toDouble(), scrollOf(main).toDouble())
                Thread.sleep(50)
            }
            record("reload after: the reader's reload, highest scrollY", y)
            assertEquals("the reader's reload from the top left at the top", 0.0, y, 1.0)
            assertEquals("no place put back on the reader's reload from the top", null, placedFor(main))
        }
    }

    /**
     * The library left for a sheet, with a script that reloads it once as a Back shows it restored ([afterMs] after
     * its `pageshow`, or in it when null), then Back: the library reloaded once, at the reader's place; then [then].
     */
    private fun reloadsItself(what: String, afterMs: Int?, then: (ActivityScenario<MainActivity>) -> Unit = {}) {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            library(main)
            val reload = "sessionStorage.setItem('bfReloads', String(Number(sessionStorage.getItem('bfReloads') || 0) + 1)); location.reload();"
            val later = if (afterMs == null) reload else "setTimeout(() => { $reload }, $afterMs);"
            evaluate(main, "sessionStorage.removeItem('bfReloads'); " +
                "addEventListener('pageshow', (e) => { if (e.persisted) { $later } }, {once: true}); true")
            val before = leave(main, LAST_SHEET, "sheet")
            back()
            waitUntil("the library reloaded", 30_000) {
                url(main).substringBefore('#') == Pages.address("") &&
                    evaluate(main, "document.readyState === 'complete' && sessionStorage.getItem('bfReloads') === '1' && " +
                        "performance.getEntriesByType('navigation')[0].type === 'reload' && " +
                        "!!document.querySelector('a.play[data-kind=\"sheet\"]')") == true
            }
            val settled = placeKept(main, what, before)
            record("$what: back", JSONObject().put("settled", settled).put("placed", placed(main)))
            assertEquals("$what: reloaded once", "1", evaluate(main, "sessionStorage.getItem('bfReloads')"))
            then(main)
        }
        Log.i(TAG, "RESULT $found")
    }

    /** The library's place [before] reached and kept: still there [SETTLE_MS] after it was. */
    private fun placeKept(main: ActivityScenario<MainActivity>, what: String, before: JSONObject): JSONObject {
        val y = before.getDouble("scrollY")
        try {
            waitUntil("$what: the reader's place", 5_000) { Math.abs((evaluate(main, "scrollY") as Number).toDouble() - y) <= 1.0 }
        } catch (e: AssertionError) {
            throw AssertionError("$what: the reader's place $y never reached: ${state(main)}", e)
        }
        Thread.sleep(SETTLE_MS)
        val settled = state(main)
        assertEquals("$what: the reader's place, ${SETTLE_MS / 1000} s on: $settled", y, settled.getDouble("scrollY"), 1.0)
        return settled
    }

    /** The library's place [before] reached and kept, as the song at the screen's middle: the same line, or one within
     * [ROWS] rows of it, and still so [SETTLE_MS] after. */
    private fun songKept(main: ActivityScenario<MainActivity>, what: String, before: JSONObject): JSONObject {
        val was = before.getJSONObject("mid")
        fun near(): Boolean {
            val now = middle(main) ?: return false
            return Math.abs(now.getInt("index") - was.getInt("index")) <= ROWS
        }
        try {
            waitUntil("$what: the reader's song at the middle", 6_000) { near() }
        } catch (e: AssertionError) {
            throw AssertionError("$what: the song ${was} never at the middle: ${middle(main)} ${state(main)} ${placed(main)}", e)
        }
        Thread.sleep(SETTLE_MS)
        val settled = state(main).put("mid", middle(main) ?: JSONObject.NULL)
        val after = settled.optJSONObject("mid")
        record("$what: song at the middle", JSONObject().put("before", was).put("after", settled.get("mid"))
            .put("rows", after?.let { it.getInt("index") - was.getInt("index") } ?: JSONObject.NULL)
            .put("scrollY", JSONObject().put("left", before.getDouble("scrollY")).put("back", settled.getDouble("scrollY"))))
        assertTrue("$what: the reader's song at the middle, ${SETTLE_MS / 1000} s on: $was against $settled", near())
        return settled
    }

    /** The song line at the screen's middle now: its id, its index among the page's lines and its height. */
    private fun middle(main: ActivityScenario<MainActivity>): JSONObject? =
        (evaluate(main, "JSON.stringify(($MID_JS)())") as String?)?.let { if (it == "null") null else JSONObject(it) }

    /**
     * The library, a tile ([selector]) pressed to the [what] page, then Back: the library restored, alive, at its
     * place, with no request, the bar ended and hidden.
     */
    private fun comesBackAlive(what: String, selector: String, mark: (ActivityScenario<MainActivity>) -> Unit = {},
                               away: (ActivityScenario<MainActivity>) -> Unit = {}) {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            var supported = false
            var enabled = false
            main.onActivity {
                supported = WebViewFeature.isFeatureSupported(WebViewFeature.BACK_FORWARD_CACHE)
                enabled = supported && WebSettingsCompat.getBackForwardCacheEnabled(it.findViewById<WebView>(R.id.web).settings)
            }
            record("cache", JSONObject().put("supported", supported).put("enabled", enabled))
            assertTrue("the WebView's back/forward cache, supported and on", enabled)
            val watch = Watch.on(main)
            library(main)
            mark(main)
            val before = leave(main, selector, what)
            away(main)
            assertAlive(main, watch, what, before)
        }
        Log.i(TAG, "RESULT $found")
    }

    /** Back from the page shown to the library left at [before]: restored, its place kept, no request, the bar done. */
    private fun assertAlive(main: ActivityScenario<MainActivity>, watch: Watch, what: String, before: JSONObject,
                            leaveBy: () -> Unit = ::back) {
        watch.clear()
        val key = SystemClock.uptimeMillis()
        leaveBy()
        val after = backAtLibrary(main)
        val seen = SystemClock.uptimeMillis() - key
        Thread.sleep(SETTLE_MS)
        val settled = state(main)
        record("$what: back", JSONObject().put("before", before).put("after", after).put("settled", settled)
            .put("seenMs", seen).put("requests", JSONArray(watch.requests())).put("placed", placed(main)))
        assertTrue("$what: the library restored, alive: $after", after.getBoolean("kept"))
        assertTrue("$what: pageshow persisted: $after", after.getJSONArray("shows").let {
            it.length() == 1 && it.getJSONObject(0).getBoolean("persisted") })
        assertEquals("$what: no request for the library: ${watch.requests()}", emptyList<String>(), watch.requests())
        val load = load(main)
        assertTrue("$what: the bar's load ended: $load", load.first)
        assertFalse("$what: the bar hidden", load.second)
        assertEquals("$what: the reader's place, ${SETTLE_MS / 1000} s on: $settled",
                     before.getDouble("scrollY"), settled.getDouble("scrollY"), 1.0)
        assertEquals("$what: put back as a restored page", "restored", placedFor(main))
        // The first frame painted after the restore is at the reader's place (within a row), never at the top, with
        // every put-back acting: library.js's pageshow handler and its frame run before this test's (registered at
        // load, first), so whether the WebView itself reset scrollY is not what this tells, only what the reader sees
        // first; and one ask of /jobs.json and of /requests.json for the showing, whichever of visibilitychange and pageshow
        // came first.
        val show = settled.getJSONArray("shows").getJSONObject(0)  // its frames' marks written by now
        val row = before.optJSONObject("mid")?.optInt("h", 0)?.takeIf { it > 0 } ?: 80
        val jobs = watch.asked("jobs.json")
        val requests = watch.asked("requests.json")
        record("$what: first frames", JSONObject().put("pageshow_y", show.opt("y")).put("frame1_y", show.opt("frame"))
            .put("frame2_y", show.opt("frame2")).put("runs_on_frame1", show.opt("runs")).put("row", row)
            .put("events", settled.getJSONArray("events")).put("jobs", JSONArray(jobs)).put("requests", JSONArray(requests))
            .put("placeConfirmed", placeConfirmedOf(main)).put("placeEnded", placeEndedOf(main)))
        assertEquals("$what: the first frame after the restore at the reader's place (within a row): $show",
                     before.getDouble("scrollY"), show.getDouble("frame"), row.toDouble())
        // The showing's ask carries page=1 (library.js's ``again``); a job's own poll would not.
        assertTrue("$what: one /jobs.json ask for the showing at most: $jobs", jobs.count { "page=1" in it } <= 1)
        assertTrue("$what: one /requests.json ask for the showing at most: $requests", requests.size <= 1)
    }

    private fun placeConfirmedOf(main: ActivityScenario<MainActivity>): Any {
        var v: String? = null
        main.onActivity { v = it.placeConfirmed }
        return v ?: JSONObject.NULL
    }

    private fun placeEndedOf(main: ActivityScenario<MainActivity>): Any {
        var v: String? = null
        main.onActivity { v = it.placeEnded }
        return v ?: JSONObject.NULL
    }

    /** The library page loaded, the opening screen gone and the window focused, the bar hidden. */
    private fun library(main: ActivityScenario<MainActivity>) {
        waitUntil("the library page", 60_000) {
            url(main).substringBefore('#') == Pages.address("") &&
                evaluate(main, "document.readyState === 'complete' && !!document.querySelector('a.play[data-kind=\"sheet\"]')") == true
        }
        waitUntil("the opening screen gone, the window focused") {
            var ready = false
            main.onActivity {
                ready = it.findViewById<View>(R.id.loading).visibility == View.GONE && it.hasWindowFocus() &&
                    !it.loadBarShowing
            }
            ready
        }
        Thread.sleep(500)
    }

    /**
     * On the library: its last tile of a kind named by [selector] marked, the page's token, its `pageshow`s and every
     * call that scrolls it noted ([WATCH_JS]), then [selector] pressed and the [what] page it opened loaded: the
     * library's place as it was left.
     */
    private fun leave(main: ActivityScenario<MainActivity>, selector: String, what: String): JSONObject {
        evaluate(main, """(() => { const all = document.querySelectorAll('a.play[data-kind="sheet"]');
            if (all.length) all[all.length - 1].id = '$LAST_SHEET_ID';
            const h = document.querySelectorAll('a.play[data-kind="harmonica"]');
            if (h.length) h[h.length - 1].id = '$HARMONICA_ID'; return true; })()""")
        val from = url(main).substringBefore('#')
        val q = JSONObject.quote(selector)
        assertEquals("a $what tile on the library", true, evaluate(main, "!!document.querySelector($q)"))
        evaluate(main, "document.querySelector($q).scrollIntoView({block: 'center'}); true")
        // The page's scroll, and the WebView's view, which follows it a frame later: what the app notes as it goes.
        waitUntil("the $what tile in view") { (evaluate(main, "scrollY") as Number).toDouble() > 0 && scrollOf(main) > 0 }
        evaluate(main, WATCH_JS)
        // Its place as it is left (the press scrolls its tile to the middle, where it is already).
        val before = JSONObject(evaluate(main, "JSON.stringify({scrollY: scrollY, href: location.href, mid: ($MID_JS)()})") as String)
        Pages.press(main, selector)
        waitUntil("the $what page", 60_000) {
            val now = url(main).substringBefore('#')
            now != from && now.isNotEmpty() && evaluate(main, "document.readyState") == "complete" &&
                load(main).let { (ended, showing) -> ended && !showing }
        }
        record("$what: left", before)
        assertTrue("the library left scrolled down, so its place is worth keeping: $before", before.getDouble("scrollY") > 0)
        return before
    }

    /** The library again, its document complete, as it is then. */
    private fun backAtLibrary(main: ActivityScenario<MainActivity>): JSONObject {
        waitUntil("the library again") {
            url(main).substringBefore('#') == Pages.address("") && evaluate(main, "document.readyState") == "complete" &&
                evaluate(main, "!!document.querySelector('a.play[data-kind=\"sheet\"]')") == true
        }
        return state(main)
    }

    private fun state(main: ActivityScenario<MainActivity>): JSONObject = JSONObject(evaluate(main, """(() => {
        const n = performance.getEntriesByType('navigation')[0];
        const w = window.__bf;
        return JSON.stringify({kept: !!w && w.token === '$TOKEN', shows: w ? w.shows : [], events: w ? w.events : [], scrollY: scrollY,
          type: n ? n.type : null, url: location.href});
        })()""") as String)

    private fun navigation(main: ActivityScenario<MainActivity>): JSONObject = JSONObject(evaluate(main, """(() => {
        const n = performance.getEntriesByType('navigation')[0];
        return JSON.stringify({type: n.type, transferSize: n.transferSize, encodedBodySize: n.encodedBodySize,
          decodedBodySize: n.decodedBodySize, responseStatus: n.responseStatus}); })()""") as String)

    /** The library's lines drawn. */
    private fun lines(main: ActivityScenario<MainActivity>): Int =
        (evaluate(main, "document.querySelectorAll('a.play[data-kind=\"sheet\"]').length") as Number).toInt()

    /** The words at the library page's foot now. */
    private fun said(main: ActivityScenario<MainActivity>): String? =
        evaluate(main, "(() => { const b = document.getElementById('say-box'); return b && !b.hidden ? document.getElementById('say-text').textContent : null; })()") as String?

    /** Whether the bar's last load ended, and whether the bar shows. */
    private fun load(main: ActivityScenario<MainActivity>): Pair<Boolean, Boolean> {
        var load: Pair<Boolean, Boolean>? = null
        main.onActivity { load = (it.loadEndedAt >= 0) to it.loadBarShowing }
        return load!!
    }

    private fun scrollOf(main: ActivityScenario<MainActivity>): Int {
        var y = -1
        main.onActivity { y = it.findViewById<WebView>(R.id.web).scrollY }
        return y
    }

    private fun placed(main: ActivityScenario<MainActivity>): String {
        var placed = ""
        main.onActivity { placed = "${it.placedFor} ${it.placeEnded} held=${it.placesHeld} commit=${it.committedAs} confirmed=${it.placeConfirmed}" }
        return placed
    }

    private fun placesHeld(main: ActivityScenario<MainActivity>): Map<Int, Int> {
        var held: Map<Int, Int> = emptyMap()
        main.onActivity { held = it.placesHeld }
        return held
    }

    private fun canGoBack(main: ActivityScenario<MainActivity>): Boolean {
        var can = false
        main.onActivity { can = it.findViewById<WebView>(R.id.web).canGoBack() }
        return can
    }

    private fun historyIndex(main: ActivityScenario<MainActivity>): Int {
        var index = -1
        main.onActivity { index = it.findViewById<WebView>(R.id.web).copyBackForwardList().currentIndex }
        return index
    }

    private fun committedAs(main: ActivityScenario<MainActivity>): String? {
        var commit: String? = null
        main.onActivity { commit = it.committedAs }
        return commit
    }

    private fun placedFor(main: ActivityScenario<MainActivity>): String? {
        var placed: String? = null
        main.onActivity { placed = it.placedFor }
        return placed
    }

    private fun hasFocus(main: ActivityScenario<MainActivity>): Boolean {
        var focused = false
        main.onActivity { focused = it.hasWindowFocus() }
        return focused
    }

    private fun textZoom(main: ActivityScenario<MainActivity>): Int {
        var zoom = 0
        main.onActivity { zoom = it.findViewById<WebView>(R.id.web).settings.textZoom }
        return zoom
    }

    /** A Guitar Pro file kept in the phone's own library, so its tile opens the phone's Guitar Pro page: its path. */
    private fun guitarFile(): String {
        val phone = Caracole.phone(context)
        val data = instrumentation.context.assets.open("fixtures/guitar/synthetic.gp").use { it.readBytes() }
        return phone.parts.database.writeBlocking { db ->
            val song = phone.parts.store.add(db, "Zz caracole tests", "Zz Synthetic Etude", now = STAMP)
            val version = Versions.upsert(db, "gtptabs", "12", song.id, "guitar", "guitar-pro", 4.0, 0, 1, null,
                                          "https://gtptabs.com/tabs/12.html", JsonObject(emptyMap()), STAMP)
            Kept.keepFile(db, phone.parts.store, song, version, "guitar-1.gp", data, 1, STAMP)
            db.one("SELECT path FROM files WHERE song_id = ? AND name = ?", song.id, "guitar-1.gp") { it.text(0)!! }!!
        }
    }

    private fun resumed(): List<android.app.Activity> {
        var list: List<android.app.Activity> = emptyList()
        instrumentation.runOnMainSync {
            list = ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED).toList()
        }
        return list
    }

    private fun back() {
        instrumentation.sendKeyDownUpSync(KeyEvent.KEYCODE_BACK)
        instrumentation.waitForIdleSync()
    }

    private fun record(what: String, value: Any) {
        found.put(what, value)
        Log.i(TAG, "$what: $value")
        instrumentation.sendStatus(2, Bundle().apply { putString("bfcache", "$what: $value") })
    }

    /**
     * The library screen's own WebViewClient, every callback MainActivity overrides passed on to it, each main-frame
     * request noted; [armed] run at each `doUpdateVisitedHistory`, after the screen's own.
     */
    private class Watch(private val inner: WebViewClient) : WebViewClient() {
        private val requests: MutableList<String> = Collections.synchronizedList(mutableListOf())
        private val asks: MutableList<String> = Collections.synchronizedList(mutableListOf())
        @Volatile var armed: ((String?) -> Unit)? = null
        @Volatile var offered: Boolean? = null

        fun clear() { requests.clear(); asks.clear() }
        fun requests(): List<String> = synchronized(requests) { requests.toList() }
        /** The page's own asks since [clear] (not the main frame's) whose path ends [name] ("jobs.json"). */
        fun asked(name: String): List<String> = synchronized(asks) { asks.filter { Uri.parse(it).path?.endsWith("/$name") == true } }

        override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? {
            if (request.isForMainFrame) requests.add(request.url.toString()) else asks.add(request.url.toString())
            return inner.shouldInterceptRequest(view, request)
        }

        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest) =
            inner.shouldOverrideUrlLoading(view, request)
        override fun onPageCommitVisible(view: WebView, url: String?) = inner.onPageCommitVisible(view, url)
        override fun onPageStarted(view: WebView, url: String?, favicon: Bitmap?) = inner.onPageStarted(view, url, favicon)
        override fun onPageFinished(view: WebView, url: String?) = inner.onPageFinished(view, url)
        override fun doUpdateVisitedHistory(view: WebView, url: String?, isReload: Boolean) {
            inner.doUpdateVisitedHistory(view, url, isReload)
            armed?.invoke(url)
        }
        override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) =
            inner.onReceivedError(view, request, error)
        override fun onReceivedHttpError(view: WebView, request: WebResourceRequest, response: WebResourceResponse) =
            inner.onReceivedHttpError(view, request, response)
        override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail) =
            inner.onRenderProcessGone(view, detail)

        companion object {
            fun on(main: ActivityScenario<MainActivity>): Watch {
                var watch: Watch? = null
                main.onActivity {
                    val web = it.findViewById<WebView>(R.id.web)
                    watch = Watch(web.webViewClient).also { w -> web.webViewClient = w }
                }
                return watch!!
            }
        }
    }

    private companion object {
        const val TAG = "CaracoleBackForwardCache"
        const val STAMP = "2026-10-01T00:00:00Z"
        const val TOKEN = "kept-alive"
        const val LAST_SHEET_ID = "bf-last-sheet"
        const val HARMONICA_ID = "bf-last-harmonica"
        const val GUITAR_TILE = "bf-guitar"
        const val LAST_SHEET = "a.play[data-kind=\"sheet\"]#$LAST_SHEET_ID"
        const val HARMONICA = "a.play[data-kind=\"harmonica\"]#$HARMONICA_ID"
        /** How long after the library came back its place is read again. */
        const val SETTLE_MS = 3_000L
        /** How many rows from the reader's song the song at the middle may be after a text size change. */
        const val ROWS = 1
        const val NEAR_TOP_ID = "bf-near-top"
        const val NEAR_TOP = "a.play[data-kind=\"sheet\"]#$NEAR_TOP_ID"

        /** The first sheet tile that, scrolled to the middle, leaves the page scrolled 30% of the view or more (and no
         * more than it scrolls), marked [NEAR_TOP_ID]: true, or false for none. */
        val NEAR_TOP_JS = """(() => {
            const most = document.scrollingElement.scrollHeight - innerHeight;
            for (const a of document.querySelectorAll('a.play[data-kind="sheet"]')) {
              const r = a.getBoundingClientRect(), y = r.top + scrollY + r.height / 2 - innerHeight / 2;
              if (y >= 0.3 * innerHeight && y <= most) { a.id = '$NEAR_TOP_ID'; return true; }
            }
            return false; })()"""

        /** The song line at the screen's middle: its id, its index among the page's lines, its height (px). */
        val MID_JS = """() => {
            const x = Math.round(innerWidth / 2), y0 = Math.round(innerHeight / 2);
            for (const dy of [0, 10, -10, 20, -20, 30, -30, 45, -45, 60, -60]) {
              const e = document.elementFromPoint(x, y0 + dy);
              const l = e && e.closest ? e.closest('[data-id]') : null;
              if (l) return {id: l.dataset.id, index: [...document.querySelectorAll('[data-id]')].indexOf(l),
                             h: Math.round(l.getBoundingClientRect().height)};
            }
            return null; }"""

        /** The page's token, which a page loaded again has not, and its `pageshow`s: its scroll then (`y`), and at the
         * first animation frame after it (`frame`: the place, or the top the WebView restored it at, drawn). */
        val WATCH_JS = """(() => {
            const w = window.__bf = {token: '$TOKEN', shows: [], events: []};
            const t0 = performance.now();
            const event = (e) => w.events.push({e: e, t: Math.round(performance.now() - t0), v: document.visibilityState});
            // The list's runs on the screen, and of them those held laid out (library.js's kept).
            const runs = () => {
              let on = 0, kept = 0;
              for (const cv of document.querySelectorAll('#list .cv')) {
                const b = cv.getBoundingClientRect();
                if (b.bottom > 0 && b.top < innerHeight) { on++; if (cv.classList.contains('kept')) kept++; }
              }
              return {on: on, kept: kept};
            };
            document.addEventListener('visibilitychange', () => event('visibilitychange'));
            addEventListener('pagehide', (e) => event(e.persisted ? 'pagehide persisted' : 'pagehide'));
            addEventListener('pageshow', (e) => {
              event(e.persisted ? 'pageshow persisted' : 'pageshow');
              const show = {persisted: e.persisted, y: scrollY};
              w.shows.push(show);
              requestAnimationFrame(() => {
                show.frame = scrollY;
                show.runs = runs();
                requestAnimationFrame(() => { show.frame2 = scrollY; });
              });
            });
            return true; })()"""
    }
}
