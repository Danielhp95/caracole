package io.github.danielhp95.caracole

import android.graphics.Bitmap
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.Uri
import android.os.Bundle
import android.os.ParcelFileDescriptor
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
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.webkit.ScriptHandler
import androidx.webkit.WebSettingsCompat
import androidx.webkit.WebViewCompat
import androidx.webkit.WebViewFeature
import io.github.danielhp95.caracole.Pages.evaluate
import io.github.danielhp95.caracole.Pages.url
import io.github.danielhp95.caracole.Pages.waitUntil
import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.keys.SafeName
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.server.Phone
import io.github.danielhp95.caracole.server.page.MirrorPageData
import io.github.danielhp95.caracole.server.page.PageRoutes
import io.github.danielhp95.caracole.server.page.PhonePageData
import io.github.danielhp95.caracole.viewer.sheet.KeyMemo
import io.github.danielhp95.caracole.viewer.sheet.MusicKeys
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TestName
import org.junit.runner.RunWith
import java.io.File
import java.nio.file.Files
import java.time.Instant
import java.time.temporal.ChronoUnit
import java.util.Collections

/**
 * The page-transitions acceptance (docs/superpowers/specs/2026-12-11-page-transitions-design.md, "Acceptance"): what
 * the owner asked for, opening and leaving a sheet in the app no longer "feels stuck", measured on the emulator with
 * the copy synced in full from a computer of many songs first:
 *
 *     python -m tests.helpers.big_library build DIR
 *     android/scripts/device-test.sh TransitionsTest=DIR
 *
 * (big_library's 420 songs: a few minutes of sync, up to 25 on a busy machine, then the phone's own pages made, then
 * the moves; `--songs N` another size). Each move is made [RUNS] times by a real press or Back key, and the medians are
 * checked against the spec's targets. Those that grow with the library (a library not restored shown in 2.5 s, the
 * first page's 5,823 ms) are the spec's for [SPEC_SONGS] songs: asserted only on a library of that many or more, and
 * on a smaller one measured and reported with its song count, never as met or missed. The others are asserted at
 * any size:
 *
 * - the bar ([PageLoad]): drawn within 150 ms of the press's lift or the Back key, or the page painted before it was
 *   due (no bar needed); for ‹ going back by history, of `onPageStarted`;
 * - leaving a sheet, a harmonica tab and the Guitar Pro page, by Back and by ‹, the library restored (the WebView's
 *   back/forward cache on) and not (off, by its setting): the library shown in under 0.5 s restored (its commit) and
 *   2.5 s not (its first contentful paint), at the reader's place: `scrollY` as it was, and the song line at the
 *   middle of the screen the same, at `pageshow` and 100 ms, 500 ms and 2 s after it ([TRACK_JS], a script of the
 *   test's at each library document's start). The place is left near the list's top, in its middle and near its end;
 * - the app's first page after `Phone.forgetPages()` (the persisted key memo kept): its server time
 *   (`responseStart − requestStart`) at most 5,823 ms; and without the memo, and after a change (a song's row written),
 *   reported only;
 * - reported only: where the device's build of that page goes (the parts PageBuildBench times on the JVM, timed here in
 *   the app's own process), the first frames after a restore (how long the list's top shows before the place is back),
 *   a library not restored then reloaded (revalidated by the phone's 304) drawn whole, and the memory of the app and
 *   its renderer with the library kept alive under a sheet and with the cache off.
 *
 * It prints each measurement as it is taken (`TransitionsTest measured NAME: {json}`, a case's medians once its runs
 * are over, and a line of detail for each run), so a run killed midway loses none it took; then one line,
 * `TransitionsTest: {json}` (all of them, the targets met or not); then asserts every target this tree can meet. A
 * sheet's ‹, and the Guitar Pro page's opened from the library, go back in history from the pages' design
 * [ARROW_GOES_BACK_FROM] on (the pages lane's D3): before it, ‹ is a link that loads the library afresh (the sheet's
 * at its top, the Guitar Pro page's at the song's line), so their cases are measured and reported, never asserted
 * ([arrowGoesBack], read from the library's and the sheet's own pages). Left out of the device set (device-set.py's LEFT_OUT): without
 * `server` it is skipped.
 */
@RunWith(AndroidJUnit4::class)
class TransitionsTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context get() = instrumentation.targetContext
    private val server: String? = InstrumentationRegistry.getArguments().getString("server")
    private val summary = JSONObject()
    private val targets = JSONObject()
    private val misses = mutableListOf<String>()
    private var syncSeconds = 0.0
    /** The library's songs: the size-dependent targets are asserted only from [SPEC_SONGS]. */
    private var songs = 0
    private val specSized get() = songs >= SPEC_SONGS

    @get:Rule
    val testName = TestName()

    /** Whether a sheet's ‹ goes back in history here: its page's design is the pages lane's or later. */
    private var arrowGoesBack = false

    @Before
    fun setUp() {
        assumeTrue("needs -e server http://10.0.2.2:<port>", server != null)
        // The sync-only method is the by-hand check's alone: in a device-test.sh run it would sync a second time.
        assumeTrue("run by hand alone: -e byHand 1", testName.methodName != BY_HAND ||
            InstrumentationRegistry.getArguments().getString("byHand") == "1")
        SyncDevice.mayNotify()
        Settings(context).server = server!!
        val phone = Caracole.phone(context)
        if (phone.parts.database.read { db -> Songs.list(db).size } == 0) {
            val start = SystemClock.uptimeMillis()
            val agreed = withoutWifi { runBlocking { withTimeout(SYNC_MOST_MS) { Syncs.run(context, probe = false) } } }
            syncSeconds = (SystemClock.uptimeMillis() - start) / 1000.0
            assertTrue("the sync with the computer: ${agreed?.text}", agreed?.ok == true)
            Caracole.started()?.search?.invalidate()
        }
        idle(phone)
    }

    @Test
    fun movingBetweenPagesOnTheLibrary() {
        val phone = Caracole.phone(context)
        songs = phone.parts.database.read { db -> Songs.list(db).size }
        measured("songs", songs)
        measured("sync_s", syncSeconds)
        measured("webview", WebViewCompat.getCurrentWebViewPackage(context)?.versionName ?: JSONObject.NULL)

        // The first page the app shows after the sync: every key estimated (no keys.json yet), the page built afresh.
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            library(main)
            measured("first_page", navigation(main))
            arrowGoesBack = pagesVersion(main) >= ARROW_GOES_BACK_FROM
            measured("arrow_goes_back", arrowGoesBack)
        }

        // Each move, RUNS times, in a screen of its own.
        val cases = listOf(
            Case("sheet", "back", cache = true, places = PLACES),
            Case("sheet", "back", cache = false, places = PLACES),
            Case("sheet", "arrow", cache = true),
            Case("sheet", "arrow", cache = false),
            Case("harmonica", "back", cache = true),
            Case("harmonica", "back", cache = false),
            Case("guitar", "back", cache = true),
            Case("guitar", "back", cache = false),
            Case("guitar", "arrow", cache = true),
            Case("guitar", "arrow", cache = false),
        )
        val moves = JSONObject()
        for (case in cases) moves.put(case.name, moves(case).also { say("TransitionsTest measured ${case.name}: $it") })
        summary.put("moves", moves)  // each case said as it was measured

        firstPages(phone)
        measured("build", breakdown(phone))
        measured("memory", memory())
        summary.put("targets", targets)  // checked of what was said above
        val line = "TransitionsTest: $summary"
        Log.i(TAG, line)
        say(line)
        assertTrue("targets not met:\n" + misses.joinToString("\n"), misses.isEmpty())
    }

    /**
     * The copy synced in full and the phone's requests done, nothing else: run by hand with `am instrument -e byHand 1`
     * (skipped otherwise, so a device-test.sh run syncs once) (which,
     * unlike device-test.sh, clears no data after it), it leaves a synced phone for a check that needs the app's
     * process killed for real (`am kill` with a sheet open in the background), which no test in that process can make.
     */
    @Test
    fun aCopySyncedForAProcessDeathByHand() {
        measured("songs", Caracole.phone(context).parts.database.read { db -> Songs.list(db).size })
        say("TransitionsTest synced: $summary")
    }

    /** What a case moves: from the library to a page of [kind] by its tile, and back by [how] ("back": the key;
     * "arrow": the page's ‹), the back/forward cache on or off ([cache]), the place left at each run's [places]. */
    private data class Case(val kind: String, val how: String, val cache: Boolean,
                            val places: List<String> = List(RUNS) { "middle" }) {
        val name = "$kind $how ${if (cache) "cache on" else "cache off"}"
    }

    /** [case]'s runs, in one screen: each run's numbers, their medians, and the targets checked of them. */
    private fun moves(case: Case): JSONObject {
        val runs = JSONArray()
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            val stamps = Stamps.on(main)
            val script = track(main)
            try {
                library(main)
                main.onActivity {
                    WebSettingsCompat.setBackForwardCacheEnabled(it.findViewById<WebView>(R.id.web).settings, case.cache)
                }
                for ((n, place) in case.places.withIndex()) {
                    val run = try {
                        move(main, stamps, case, place, n)
                    } catch (e: Throwable) {
                        JSONObject().put("error", e.toString())
                    }
                    runs.put(run)
                    say("TransitionsTest ${case.name} run ${n + 1}: $run")
                    backToLibrary(main)
                }
                if (!case.cache && case.how == "back" && case.kind == "sheet") measured("revalidated", revalidated(main))
            } finally {
                main.onActivity { script?.remove() }  // the WebView's own thread
            }
        }
        return judged(case, runs)
    }

    /**
     * One run: the library at [place], a tile of [Case.kind] pressed near the middle of the screen, its page loaded,
     * then left by [Case.how]: when the library showed, how its bar went, where it was put, and what the page reports.
     */
    private fun move(main: ActivityScenario<MainActivity>, stamps: Stamps, case: Case, place: String, n: Int): JSONObject {
        val tile = tile(main, case.kind, place)
        val token = "run-${case.name}-$n"
        evaluate(main, "window.__trToken = ${JSONObject.quote(token)}; true")
        val showsBefore = (evaluate(main, "window.__tr.shows.length") as Number).toInt()
        val eventsBefore = (evaluate(main, "window.__tr.events.length") as Number).toInt()
        val before = snap(main)
        stamps.clear()
        val press = Pages.press(main, "#$TILE")
        waitUntil("the ${case.kind} page", 90_000) {
            val now = url(main)
            !isLibrary(now) && now.isNotEmpty() && evaluate(main, "document.readyState") == "complete"
        }
        val opened = JSONObject().put("bar", load(main).from(press))
            .put("fcp_ms", (evaluate(main, FCP_JS) as? Number)?.let { it.toLong() - epoch(press) } ?: JSONObject.NULL)
        if (case.kind == "sheet") arrowGoesBack = pagesVersion(main) >= ARROW_GOES_BACK_FROM
        Thread.sleep(if (case.kind == "guitar") 2_000 else 1_000)

        stamps.clear()
        val left: Long
        if (case.how == "back") {
            left = SystemClock.uptimeMillis()
            instrumentation.sendKeyDownUpSync(KeyEvent.KEYCODE_BACK)
        } else {
            left = pressClearOfTheEdge(main, if (case.kind == "guitar") "a.gp-back" else "a.back")
        }
        waitUntil("the library again", 60_000) { isLibrary(url(main)) && evaluate(main, DRAWN_JS) == true }
        val restored = evaluate(main, "window.__trToken === ${JSONObject.quote(token)}") == true
        // The page's own record of its place, 2 s after this coming back's pageshow (a restored document's shows go on
        // from those it had; a new one's start again).
        val shows = if (restored) showsBefore + 1 else 1
        waitUntil("the library's place read 2 s after it showed", 15_000) {
            evaluate(main, "!!window.__tr && window.__tr.shows.length >= $shows && !!window.__tr.shows[$shows - 1].later['2000']") == true
        }
        Thread.sleep(300)
        val tracked = JSONObject(evaluate(main, "JSON.stringify(window.__tr)") as String)
        val nav = navigation(main)
        val show = tracked.getJSONArray("shows").getJSONObject(shows - 1)
        val commit = stamps.first("commit")
        val started = stamps.first("started")
        val shownMs: Long? = if (restored) commit?.let { it - left } else nav.optLong("fcp_epoch", -1).takeIf { it > 0 }?.let { it - epoch(left) }
        // The bar's clock starts at the press or the key, or, for ‹ going back by history, at onPageStarted.
        val barFrom = if (case.how == "arrow" && arrowGoesBack && started != null) started else left
        val after = JSONObject().put("pageshow", show.getJSONObject("at"))
        val later = show.getJSONObject("later")
        for (ms in listOf("100", "500", "2000")) after.put("+$ms", later.optJSONObject(ms) ?: JSONObject.NULL)
        val settled = later.getJSONObject("2000")
        return JSONObject()
            .put("place", place).put("tile", tile)
            .put("open", opened)
            .put("restored", restored)
            .put("shown_ms", shownMs ?: JSONObject.NULL)
            .put("commit_ms", commit?.let { it - left } ?: JSONObject.NULL)
            .put("started_ms", started?.let { it - left } ?: JSONObject.NULL)
            .put("bar", load(main).from(barFrom))
            .put("nav", if (restored) JSONObject.NULL else nav)  // a restored page's is the load it was first shown by
            .put("before", before)
            .put("y_kept", Math.abs(settled.getDouble("y") - before.getDouble("y")) <= 1.0)
            .put("line_kept", lineOf(settled) != null && lineOf(settled) == lineOf(before))
            .put("lines", lineTrail(before, after))
            .put("top", topFrames(restored, show, tracked, before))
            .put("placed", placed(main))
            // The page's own events, in the order it had them, from its leaving (a restored document) or its start.
            .put("events", tracked.getJSONArray("events").let { all ->
                JSONArray(((if (restored) eventsBefore else 0) until all.length()).map { all.getJSONObject(it).getString("e") }) })
            .put("view_scrolls", JSONArray(stamps.scrolls()))
    }

    /** The case's runs, their medians, and its targets checked (restored or not as each run came). */
    private fun judged(case: Case, runs: JSONArray): JSONObject {
        val good = (0 until runs.length()).map { runs.getJSONObject(it) }.filter { !it.has("error") }
        val out = JSONObject().put("runs", good.size).put("errors", JSONArray(
            (0 until runs.length()).map { runs.getJSONObject(it) }.filter { it.has("error") }.map { it.getString("error") }))
        if (good.isEmpty()) {
            miss(case.name, "no run of it ended", "no run")
            return out
        }
        val restored = good.count { it.getBoolean("restored") }
        out.put("restored", restored)
        out.put("shown_ms", median(good.mapNotNull { it.optLongOrNull("shown_ms") }))
        // A restored page's navigation is the one it was first loaded by: the server's time is a new load's alone.
        out.put("server_ms", median(good.filter { !it.getBoolean("restored") }.mapNotNull { it.optJSONObject("nav")?.optLongOrNull("server_ms") }))
        out.put("restored_shown_ms", median(good.filter { it.getBoolean("restored") }.mapNotNull { it.optLongOrNull("shown_ms") }))
        out.put("fresh_shown_ms", median(good.filter { !it.getBoolean("restored") }.mapNotNull { it.optLongOrNull("shown_ms") }))
        out.put("open_bar", barSummary(good.map { it.getJSONObject("open").getJSONObject("bar") }))
        out.put("open_fcp_ms", median(good.mapNotNull { it.getJSONObject("open").optLongOrNull("fcp_ms") }))
        out.put("bar", barSummary(good.map { it.getJSONObject("bar") }))
        out.put("events", JSONArray(good.map { it.getJSONArray("events").join(" > ").replace("\"", "") }.distinct()))
        out.put("y_kept", good.count { it.getBoolean("y_kept") })
        out.put("line_kept", good.count { it.getBoolean("line_kept") })
        out.put("places", JSONArray(good.map { run ->
            JSONObject().put("place", run.getString("place")).put("restored", run.getBoolean("restored"))
                .put("lines", run.getJSONArray("lines")).put("y_before", run.getJSONObject("before").getDouble("y"))
                .put("y_after", run.getJSONArray("lines").let { it.getJSONObject(it.length() - 1) }.getDouble("y"))
                .put("top", run.get("top"))
        }))

        // The targets: asserted where this tree can meet them (a ‹ going back in history needs the pages lane's ‹).
        val asserted = case.how == "back" || arrowGoesBack
        val wantRestored = case.cache && (case.how == "back" || arrowGoesBack)
        val shown = out.optLong("shown_ms", -1)
        if (wantRestored) {
            check(case.name, "the library shown in under $RESTORED_MS ms (median)", shown in 0 until RESTORED_MS, shown, asserted)
        } else if (specSized) {
            check(case.name, "the library shown in under $FRESH_MS ms (median, $songs songs)", shown in 0 until FRESH_MS,
                  shown, asserted)
        } else {
            check(case.name, "the library shown, measured on $songs songs (the spec's $FRESH_MS ms is for $SPEC_SONGS)",
                  shown >= 0, shown, false)
        }
        if (wantRestored) check(case.name, "restored by the back/forward cache, every run", restored == good.size,
                                "$restored of ${good.size}", asserted)
        run {
            // Before ‹ goes back in history, the Guitar Pro page's opens the song's line (`/#song=`), a place of its
            // own: not asserted then, as no ‹ case is.
            check(case.name, "the reader's place kept, scrollY as it was, every run", good.all { it.getBoolean("y_kept") },
                  "${out.getInt("y_kept")} of ${good.size}", asserted)
            check(case.name, "the reader's place kept, the same line at the screen's middle 2 s on, every run",
                  good.all { it.getBoolean("line_kept") }, "${out.getInt("line_kept")} of ${good.size}", asserted)
        }
        val bar = out.getJSONObject("bar")
        check(case.name, "the bar within $BAR_MS ms of the key, the press or onPageStarted (median), or the page painted first",
              bar.getBoolean("in_time"), bar, asserted)
        check("${case.kind} opened", "the bar within $BAR_MS ms of the tile's press (median), or the page painted first",
              out.getJSONObject("open_bar").getBoolean("in_time"), out.getJSONObject("open_bar"), true)
        return out
    }

    /** The bar's medians from the press ([runs]' `bar`): started, shown (a run that showed none: painted first). */
    private fun barSummary(runs: List<JSONObject>): JSONObject {
        val shown = runs.mapNotNull { it.optLongOrNull("shown") }
        val ended = runs.mapNotNull { it.optLongOrNull("ended") }
        // Each run's answer: its bar shown, or, with none, the page painted (the load ended) before one was due.
        val firstShown = runs.map { r -> r.optLongOrNull("shown") ?: r.optLongOrNull("ended") ?: Long.MAX_VALUE }
        val each = firstShown.map { it <= BAR_MS }
        return JSONObject().put("started_ms", median(runs.mapNotNull { it.optLongOrNull("started") }))
            .put("shown_ms", median(shown)).put("shown_runs", shown.size).put("ended_ms", median(ended))
            .put("in_time", median(firstShown).let { it != null && it <= BAR_MS }).put("each_in_time", JSONArray(each))
    }

    private fun check(case: String, target: String, met: Boolean, value: Any?, asserted: Boolean) {
        // A target only measured (the size-dependent ones on a smaller library) carries no verdict: its header's
        // "never as met or missed".
        targets.put("$case: $target", JSONObject().put("met", if (asserted) met else JSONObject.NULL)
            .put("value", value ?: JSONObject.NULL).put("asserted", asserted))
        if (!met && asserted) misses.add("$case: $target: $value")
    }

    private fun miss(case: String, target: String, value: Any) = check(case, target, false, value, true)

    /**
     * The app's first page with its caches dropped ([Phone.forgetPages]: the kept page, the mirror's pages parsed and
     * the Sites tab's counts, the key memo read again from keys.json), [RUNS] times: its server time, checked against the
     * spec's 5,823 ms on [SPEC_SONGS] songs or more (reported alone on fewer); then with the key memo emptied too (a
     * start with no keys.json), and after a change (a write to a song's row: the fingerprint moves, the memo kept),
     * reported.
     */
    private fun firstPages(phone: Phone) {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            library(main)
            val forgot = List(RUNS) { reloaded(main) { phone.forgetPages() } }
            val noMemo = List(NO_MEMO_RUNS) { reloaded(main) { phone.forgetPages(); KeyMemo.clear() } }
            val changed = List(RUNS) {
                reloaded(main) {
                    phone.parts.database.writeBlocking { db ->
                        db.execute("UPDATE songs SET status = status WHERE id = (SELECT MIN(id) FROM songs)")
                    }
                }
            }
            val kept = List(RUNS) { reloaded(main) {} }
            val csrf = evaluate(main, "JSON.parse(document.getElementById('songs').textContent).server.csrf") as? String
            val jobs = List(RUNS) { fetched(path = "jobs.json?page=1", token = csrf) }
            measured("jobs_page_token", JSONObject()
                .put("first_byte_ms", median(jobs.mapNotNull { it.optLongOrNull("first_byte_ms") }))
                .put("runs", JSONArray(jobs)))
            fun of(runs: List<JSONObject>) = JSONObject()
                .put("server_ms", median(runs.mapNotNull { it.optLongOrNull("server_ms") }))
                .put("fcp_ms", median(runs.mapNotNull { it.optLongOrNull("fcp_ms") }))
                .put("runs", JSONArray(runs))
            measured("first_page_after_forget", of(forgot))
            measured("first_page_no_memo", of(noMemo))
            measured("first_page_after_change", of(changed))
            measured("page_kept", of(kept))
            val server = median(forgot.mapNotNull { it.optLongOrNull("server_ms") })
            if (specSized) {
                check("first page after forgetPages", "server time at most $FIRST_PAGE_MS ms (median, $songs songs)",
                      server != null && server <= FIRST_PAGE_MS, server, true)
            } else {
                check("first page after forgetPages",
                      "server time, measured on $songs songs (the spec's $FIRST_PAGE_MS ms is for $SPEC_SONGS)",
                      server != null, server, false)
            }
        }
    }

    /** The library loaded again after [before] (a reload: the phone builds, or answers from its kept page): its
     * navigation's timing. */
    private fun reloaded(main: ActivityScenario<MainActivity>, before: () -> Unit): JSONObject {
        evaluate(main, "window.__trToken = 'reload'; true")
        before()
        main.onActivity { it.findViewById<WebView>(R.id.web).reload() }
        waitUntil("the library loaded again", 120_000) {
            evaluate(main, "window.__trToken === undefined") == true && evaluate(main, DRAWN_JS) == true
        }
        Thread.sleep(500)
        return navigation(main)
    }

    /**
     * Where the device's build of the library page goes, its parts timed apart in the app's own process through the
     * calls PageBuildBench times on the JVM (each the median of 3 but the cold ones): the whole build after
     * `forgetPages` (the memo read from keys.json) and with the memo emptied; the keys over every song with the memo
     * and without; the song folders listed; the mirror's page data, cold and kept; the page's data; its JSON written;
     * the page's text assembled around it; the fingerprint.
     */
    private fun breakdown(phone: Phone): JSONObject {
        val routes = phone.modules.filterIsInstance<PageRoutes>().single()
        val data = routes.data as PhonePageData
        val database = phone.parts.database
        val libraryDir = phone.parts.store.libraryDir
        val now = Instant.now().truncatedTo(ChronoUnit.SECONDS).toString()
        val songs = database.read { db -> Songs.list(db) }

        phone.forgetPages()
        val buildForgot = millis { routes.library() }
        val build = median3 { phone.forgetPages(); routes.library() }
        phone.forgetPages(); KeyMemo.clear()
        val buildNoMemo = millis { routes.library() }
        val again = median3 { routes.library() }
        val fingerprint = median3 { routes.keeping!!.fingerprint() }
        phone.forgetPages()
        val keysMemo = median3 { database.read { db -> songs.forEach { MusicKeys.songKey(db, libraryDir, it.id) } } }
        KeyMemo.clear()
        val keysNoMemo = millis { database.read { db -> songs.forEach { MusicKeys.songKey(db, libraryDir, it.id) } } }
        phone.forgetPages()
        val dataCold = millis { database.read { db -> data.data(db, now) } }
        val dataMs = median3 { database.read { db -> data.data(db, now) } }
        val fresh = MirrorPageData(Caracole.mirror(context))
        val mirroredCold = millis { database.read { db -> fresh.mirrored(db, now) } }
        val mirrored = median3 { database.read { db -> fresh.mirrored(db, now) } }
        val folders = median3 { songs.forEach { song -> folderNames(libraryDir, song.artist, song.title) } }
        val built = database.read { db -> data.data(db, now) }
        var json = ""
        val dumps = median3 { json = PyJson.dumps(built, compact = true) }
        val controls = routes.controls()
        val name = routes.libraryName()
        var html = ""
        val served = median3 { html = routes.page.served(routes.page.withServer(built, controls), controls, name) }
        val controlsMs = median3 { routes.controls() }
        // The same page asked over the phone's own server, as the WebView asks it: its first byte and its last.
        phone.forgetPages()
        val httpForgot = fetched()
        val httpKept = List(3) { fetched() }.sortedBy { it.optLong("first_byte_ms") }[1]
        val etag = httpKept.optString("etag")
        val http304 = List(3) { fetched(etag) }.sortedBy { it.optLong("first_byte_ms") }[1]
        return JSONObject()
            .put("http_after_forget", httpForgot).put("http_kept", httpKept).put("http_304", http304)
            .put("build_after_forget_ms", buildForgot).put("build_ms", build).put("build_no_memo_ms", buildNoMemo)
            .put("again_ms", again).put("fingerprint_ms", fingerprint)
            .put("keys_memo_ms", keysMemo).put("keys_no_memo_ms", keysNoMemo)
            .put("data_cold_ms", dataCold).put("data_ms", dataMs)
            .put("mirrored_cold_ms", mirroredCold).put("mirrored_ms", mirrored)
            .put("folders_ms", folders).put("dumps_ms", dumps).put("served_ms", served).put("controls_ms", controlsMs)
            .put("json_bytes", json.length).put("html_bytes", html.toByteArray().size)
            .put("keys_share", if (dataMs > 0) Math.round(keysMemo.toDouble() / dataMs * 1000) / 1000.0 else JSONObject.NULL)
            .put("keys_json_bytes", File(phone.parts.stateDir, Phone.KEY_MEMO).length())
    }

    /** GET / of the phone's own server ([etag]: asked again with it), timed in this process: to its first byte, and
     * to its last, with its status and length. */
    private fun fetched(etag: String? = null, path: String = "", token: String? = null): JSONObject {
        val start = System.nanoTime()
        val connection = java.net.URL(Pages.origin() + "/" + path).openConnection() as java.net.HttpURLConnection
        return try {
            if (!etag.isNullOrEmpty()) connection.setRequestProperty("If-None-Match", etag)
            if (token != null) connection.setRequestProperty("X-Caracole-Form-Token", token)
            val status = connection.responseCode
            val first = (System.nanoTime() - start) / 1_000_000
            val bytes = (if (status < 400) connection.inputStream else connection.errorStream)?.use { it.readBytes().size } ?: 0
            JSONObject().put("status", status).put("first_byte_ms", first)
                .put("last_byte_ms", (System.nanoTime() - start) / 1_000_000).put("bytes", bytes)
                .put("etag", connection.getHeaderField("ETag") ?: JSONObject.NULL)
        } catch (e: java.io.IOException) {
            JSONObject().put("error", e.toString())
        } finally {
            connection.disconnect()
        }
    }

    /**
     * The library page not restored (the cache off) and then reloaded: the phone answers the WebView's revalidation
     * 304, and the page is drawn whole from what the WebView kept, its data and lines as before.
     */
    private fun revalidated(main: ActivityScenario<MainActivity>): JSONObject {
        val before = JSONObject(evaluate(main, WHOLE_JS) as String)
        val nav = reloaded(main) {}
        val after = JSONObject(evaluate(main, WHOLE_JS) as String)
        val whole = before.getInt("songs") == after.getInt("songs") && after.getInt("songs") > 0
        val notModified = nav.optLong("transfer", 0) in 1 until nav.optLong("encoded", 0)
        check("a reloaded library", "revalidated (a 304: headers alone came) and drawn whole",
              whole && notModified, JSONObject().put("before", before).put("after", after).put("nav", nav), true)
        return JSONObject().put("before", before).put("after", after).put("nav", nav).put("whole", whole)
            .put("not_modified", notModified)
    }

    /**
     * The app's and its renderer's memory (dumpsys meminfo: PSS and RSS, KB), a sheet open over the library, the library
     * kept alive under it (the cache on) and not (off).
     */
    private fun memory(): JSONObject {
        val out = JSONObject()
        for (cache in listOf(true, false)) {
            ActivityScenario.launch(MainActivity::class.java).use { main ->
                library(main)
                main.onActivity {
                    WebSettingsCompat.setBackForwardCacheEnabled(it.findViewById<WebView>(R.id.web).settings, cache)
                }
                tile(main, "sheet", "middle")
                Pages.press(main, "#$TILE")
                waitUntil("the sheet", 60_000) { !isLibrary(url(main)) && evaluate(main, "document.readyState") == "complete" }
                Thread.sleep(MEMORY_SETTLE_MS)
                out.put(if (cache) "library_alive" else "cache_off", JSONObject()
                    .put("app", meminfo(context.packageName)).put("renderers", renderers()))
            }
        }
        return out
    }

    private fun meminfo(of: String): JSONObject {
        val text = shell("dumpsys meminfo $of")
        fun total(what: String) = Regex("TOTAL $what:\\s+(\\d+)").find(text)?.groupValues?.get(1)?.toLong()
        return JSONObject().put("pss_kb", total("PSS") ?: JSONObject.NULL).put("rss_kb", total("RSS") ?: JSONObject.NULL)
    }

    /** Each WebView renderer running (a sandboxed process), its name and memory. */
    private fun renderers(): JSONArray = JSONArray(shell("ps -A -o PID,NAME").lines().filter { "sandboxed_process" in it }
        .mapNotNull { line ->
            val parts = line.trim().split(Regex("\\s+"))
            parts.getOrNull(0)?.toIntOrNull()?.let { pid -> meminfo(pid.toString()).put("pid", pid).put("name", parts.getOrElse(1) { "" }) }
        })

    private fun shell(command: String): String =
        ParcelFileDescriptor.AutoCloseInputStream(instrumentation.uiAutomation.executeShellCommand(command)).use {
            it.readBytes().toString(Charsets.UTF_8)
        }

    /**
     * On the library: scrolled to [place] ("top": a screen and a half down; "middle"; "end": its last screen), the tile
     * of [kind] nearest the screen's middle marked ([TILE]) and put at the middle: its address.
     */
    private fun tile(main: ActivityScenario<MainActivity>, kind: String, place: String): String {
        val at = when (place) { "top" -> "Math.min(m, innerHeight * 1.5)"; "end" -> "m"; else -> "m / 2" }
        evaluate(main, "(() => { const m = document.documentElement.scrollHeight - innerHeight; scrollTo(0, Math.round($at)); return true; })()")
        Thread.sleep(600)  // the stand-ins drawn where the list now is
        val guitar = if (kind == "guitar") " && (a.getAttribute('href') || '').startsWith('guitar?')" else ""
        val href = evaluate(main, """(() => { document.querySelectorAll('#$TILE').forEach((e) => e.removeAttribute('id'));
            const all = [...document.querySelectorAll('a.play[data-kind="$kind"]')].filter((a) => a.getClientRects().length$guitar);
            let best = null, d = Infinity;
            for (const a of all) { const r = a.getBoundingClientRect(); const dd = Math.abs(r.top + r.height / 2 - innerHeight / 2); if (dd < d) { d = dd; best = a; } }
            if (!best) return null; best.id = '$TILE'; best.scrollIntoView({block: 'center'}); return best.getAttribute('href'); })()""")
        check(href is String) { "no $kind tile on the library near its $place" }
        Thread.sleep(500)
        waitUntil("the view at the page's place") { (evaluate(main, "scrollY") as Number).toDouble() <= 0.5 || scrollOf(main) > 0 }
        return href as String
    }

    /**
     * [selector] pressed as [Pages.press] presses, but three quarters of the way into its box: the ‹ sits at the
     * screen's left edge, where a press a quarter in is taken by the system's Back gesture (seen on the 2,000-song
     * run: "edge-swipe is stealing input gesture", and a Back in the link's place). The lift's uptime.
     */
    private fun pressClearOfTheEdge(main: ActivityScenario<MainActivity>, selector: String): Long {
        val q = JSONObject.quote(selector)
        val box = JSONObject(evaluate(main, """(() => { const e = document.querySelector($q); if (!e) return JSON.stringify({});
            const r = e.getBoundingClientRect(); const x = r.left + r.width * 0.75, y = r.top + r.height * 0.5;
            const at = document.elementFromPoint(x, y); return JSON.stringify({x: x, y: y, w: innerWidth, hit: !!at && e.contains(at)}); })()""") as String)
        check(box.has("x") && box.getBoolean("hit")) { "no $selector to press: $box" }
        val origin = IntArray(2)
        var width = 0
        main.onActivity { val web = it.findViewById<WebView>(R.id.web); web.getLocationOnScreen(origin); width = web.width }
        val ratio = width / box.getDouble("w").toFloat()
        val x = origin[0] + box.getDouble("x").toFloat() * ratio
        val y = origin[1] + box.getDouble("y").toFloat() * ratio
        val down = SystemClock.uptimeMillis()
        fun send(action: Int, at: Long) {
            val event = android.view.MotionEvent.obtain(down, at, action, x, y, 0).apply { source = android.view.InputDevice.SOURCE_TOUCHSCREEN }
            check(instrumentation.uiAutomation.injectInputEvent(event, true)) { "the press wasn't taken" }
            event.recycle()
        }
        send(android.view.MotionEvent.ACTION_DOWN, down)
        Thread.sleep(50)
        val up = SystemClock.uptimeMillis()
        send(android.view.MotionEvent.ACTION_UP, up)
        return up
    }

    /** The library page as it is now: its place, height and the song line at the screen's middle ([TRACK_JS]'s). */
    private fun snap(main: ActivityScenario<MainActivity>): JSONObject = JSONObject(evaluate(main, "JSON.stringify(window.__tr.snap())") as String)

    private fun lineOf(snap: JSONObject): String? = snap.optJSONObject("line")?.optString("id")

    /** The middle line at each moment after the library showed, against the one left. */
    private fun lineTrail(before: JSONObject, after: JSONObject): JSONArray {
        val out = JSONArray()
        fun of(at: String, s: JSONObject) = JSONObject().put("at", at).put("id", lineOf(s) ?: JSONObject.NULL)
            .put("y", s.getDouble("y")).put("h", s.getDouble("h"))
            .put("top", s.optJSONObject("line")?.optInt("top") ?: JSONObject.NULL)
            .put("title", s.optJSONObject("line")?.optString("title") ?: JSONObject.NULL)
        out.put(of("left", before))
        for (key in listOf("pageshow", "+100", "+500", "+2000")) after.optJSONObject(key)?.let { out.put(of(key, it)) }
        return out
    }

    /**
     * The first frames after the library showed: how many and how long it showed above the reader's place (the list's
     * top) before it was put back, by the frames' times ([TRACK_JS]: a restore's frames from its `pageshow`, a load's
     * from its document's start, from the first one drawn).
     */
    private fun topFrames(restored: Boolean, show: JSONObject, tracked: JSONObject, before: JSONObject): JSONObject {
        val y = before.getDouble("y")
        val frames = if (restored) show.getJSONArray("frames") else tracked.getJSONArray("frames")
        val list = (0 until frames.length()).map { frames.getJSONObject(it) }.filter { restored || !it.optBoolean("drawing", true) }
        if (list.isEmpty()) return JSONObject().put("frames", 0)
        val first = list.first().getLong("t")
        val placedAt = list.firstOrNull { Math.abs(it.getDouble("y") - y) <= 1.0 }
        val above = list.takeWhile { Math.abs(it.getDouble("y") - y) > 1.0 }
        return JSONObject().put("frames_off_place", above.size)
            .put("off_place_ms", placedAt?.let { it.getLong("t") - first } ?: JSONObject.NULL)
            .put("first_y", list.first().getDouble("y")).put("frames", list.size)
    }

    /** The library page loaded, its list drawn, the opening screen gone and the window focused, the bar hidden. */
    private fun library(main: ActivityScenario<MainActivity>) {
        waitUntil("the library page", 120_000) { isLibrary(url(main)) && evaluate(main, DRAWN_JS) == true }
        waitUntil("the opening screen gone, the window focused", 60_000) {
            var ready = false
            main.onActivity {
                ready = it.findViewById<View>(R.id.loading).visibility == View.GONE && it.hasWindowFocus() && !it.loadBarShowing
            }
            ready
        }
        evaluate(main, TRACK_JS)  // the library shown before the script was added to every library document's start
        Thread.sleep(500)
    }

    /** Back on the library after a run, as it is: else Back until it is (a run that failed half way). */
    private fun backToLibrary(main: ActivityScenario<MainActivity>) {
        repeat(3) {
            if (isLibrary(url(main))) return@repeat
            instrumentation.sendKeyDownUpSync(KeyEvent.KEYCODE_BACK)
            Thread.sleep(2_000)
        }
        waitUntil("the library page after a run", 60_000) { isLibrary(url(main)) && evaluate(main, DRAWN_JS) == true }
        evaluate(main, TRACK_JS)
        Thread.sleep(500)
    }

    /** [TRACK_JS] at the start of every library document the screen loads from now on, until removed. */
    private fun track(main: ActivityScenario<MainActivity>): ScriptHandler? {
        if (!WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT)) {
            measured("document_start_script", false)
            return null
        }
        var handler: ScriptHandler? = null
        main.onActivity {
            handler = WebViewCompat.addDocumentStartJavaScript(it.findViewById(R.id.web), TRACK_JS, setOf(Pages.origin()))
        }
        return handler
    }

    /** The navigation of the page shown: its type, status, sizes, server time and first contentful paint. */
    private fun navigation(main: ActivityScenario<MainActivity>): JSONObject = JSONObject(evaluate(main, NAV_JS) as String).also {
        if (it.has("fcp_epoch") && it.has("start_epoch")) it.put("fcp_ms", it.getLong("fcp_epoch") - it.getLong("start_epoch"))
    }

    /** The pages' design the page shown says (`<meta name="caracole-pages">`), 0 for none. */
    private fun pagesVersion(main: ActivityScenario<MainActivity>): Int = (evaluate(main,
        "(() => { const m = document.querySelector('meta[name=\"caracole-pages\"]'); return m ? Number(m.content) : 0; })()") as? Number)?.toInt() ?: 0

    private fun isLibrary(url: String): Boolean {
        if (!url.startsWith(Pages.origin())) return false
        val path = Uri.parse(url).path.orEmpty()
        return path == "" || path == "/" || path == "/index.html"
    }

    /** The screen's last load from [at] (the bar's PageLoad, SystemClock.uptimeMillis; null: not yet). */
    private fun load(main: ActivityScenario<MainActivity>): Load {
        var load: Load? = null
        main.onActivity { load = Load(it.loadStartedAt, it.loadShownAt, it.loadEndedAt) }
        return load!!
    }

    private data class Load(val started: Long, val shown: Long, val ended: Long) {
        fun from(at: Long): JSONObject = JSONObject().put("started", if (started < 0) JSONObject.NULL else started - at)
            .put("shown", if (shown < 0 || shown < started) JSONObject.NULL else shown - at)
            .put("ended", if (ended < 0 || ended < started) JSONObject.NULL else ended - at)
    }

    private fun scrollOf(main: ActivityScenario<MainActivity>): Int {
        var y = -1
        main.onActivity { y = it.findViewById<WebView>(R.id.web).scrollY }
        return y
    }

    private fun placed(main: ActivityScenario<MainActivity>): String {
        var placed = ""
        main.onActivity { placed = "${it.placedFor} ${it.placeEnded}" }
        return placed
    }

    /**
     * [block] with the emulator's Wi-Fi off, its traffic to the computer on the emulated cellular link, and Wi-Fi on
     * again after it. The emulator's Wi-Fi (netsim) costs each new connection to 10.0.2.2 about a second once it has
     * validated a second time, some 20 s after boot (2026-12-11, emulator 37.2.4: about 1,000 ms a request from
     * `nc` in the emulator's shell against 10 ms with Wi-Fi off), and the sync opens one for each unit and each kept
     * file: 420 songs then passed the 20-minute bound. A real phone's Wi-Fi has no such cost.
     */
    private fun <T> withoutWifi(block: () -> T): T {
        shell("svc wifi disable")
        try {
            val connectivity = context.getSystemService(ConnectivityManager::class.java)
            waitUntil("a network other than Wi-Fi", 60_000) {
                val now = connectivity.getNetworkCapabilities(connectivity.activeNetwork)
                now != null && !now.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) &&
                    now.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)
            }
            return block()
        } finally {
            shell("svc wifi enable")
        }
    }

    /** The phone's queue with nothing waiting or running (the sync's pages made), for 5 s on end. */
    private fun idle(phone: Phone) {
        var quietSince = -1L
        waitUntil("the phone's requests done", IDLE_MOST_MS) {
            val busy = phone.queue.snapshot().any { it.state == "queued" || it.state == "running" }
            val now = SystemClock.uptimeMillis()
            if (busy) quietSince = -1L else if (quietSince < 0) quietSince = now
            quietSince >= 0 && now - quietSince >= 5_000
        }
    }

    /** The names of the files in a song's folder, as Cards.folderNames reads them (PageBuildBench's). */
    private fun folderNames(libraryDir: File, artist: String, title: String): Set<String> {
        val (a, t) = SafeName.songFolder(artist, title)
        val folder = File(File(libraryDir, a), t).toPath()
        return try {
            Files.newDirectoryStream(folder).use { entries ->
                entries.filter { !it.fileName.toString().startsWith(".") && Files.isRegularFile(it) }
                    .mapTo(HashSet()) { it.fileName.toString() }
            }
        } catch (_: java.io.IOException) {
            emptySet()
        } catch (_: java.nio.file.DirectoryIteratorException) {
            emptySet()
        }
    }

    private fun epoch(uptime: Long): Long = uptime + (System.currentTimeMillis() - SystemClock.uptimeMillis())

    private fun millis(block: () -> Unit): Long {
        val start = System.nanoTime()
        block()
        return (System.nanoTime() - start) / 1_000_000
    }

    private fun median3(block: () -> Unit): Long = List(3) { millis(block) }.sorted()[1]

    private fun median(values: List<Long>): Long? = values.sorted().let { if (it.isEmpty()) null else it[it.size / 2] }

    private fun JSONObject.optLongOrNull(name: String): Long? = if (isNull(name) || !has(name)) null else optLong(name)

    /** A measurement in the summary, and said at once, so a run killed before its end loses none taken. */
    private fun measured(name: String, value: Any) {
        summary.put(name, value)
        say("TransitionsTest measured $name: $value")
    }

    private fun say(line: String) {
        Log.i(TAG, line)
        instrumentation.sendStatus(0, Bundle().apply { putString("stream", "$line\n") })
    }

    /**
     * The screen's own WebViewClient, every callback MainActivity overrides passed on to it, each page callback's
     * time (SystemClock.uptimeMillis) noted, and the WebView's own scroll with its time.
     */
    private class Stamps(private val inner: WebViewClient) : WebViewClient() {
        private val stamps: MutableList<Pair<String, Long>> = Collections.synchronizedList(mutableListOf())
        private val scrolls: MutableList<String> = Collections.synchronizedList(mutableListOf())

        fun clear() { stamps.clear(); scrolls.clear() }
        fun first(what: String): Long? = synchronized(stamps) { stamps.firstOrNull { it.first == what }?.second }
        fun scrolls(): List<String> = synchronized(scrolls) { scrolls.toList() }
        private fun note(what: String) { stamps.add(what to SystemClock.uptimeMillis()) }

        override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? =
            inner.shouldInterceptRequest(view, request)
        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest) =
            inner.shouldOverrideUrlLoading(view, request)
        override fun onPageCommitVisible(view: WebView, url: String?) { note("commit"); inner.onPageCommitVisible(view, url) }
        override fun onPageStarted(view: WebView, url: String?, favicon: Bitmap?) { note("started"); inner.onPageStarted(view, url, favicon) }
        override fun onPageFinished(view: WebView, url: String?) { note("finished"); inner.onPageFinished(view, url) }
        override fun doUpdateVisitedHistory(view: WebView, url: String?, isReload: Boolean) =
            inner.doUpdateVisitedHistory(view, url, isReload)
        override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) =
            inner.onReceivedError(view, request, error)
        override fun onReceivedHttpError(view: WebView, request: WebResourceRequest, response: WebResourceResponse) =
            inner.onReceivedHttpError(view, request, response)
        override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail) =
            inner.onRenderProcessGone(view, detail)

        companion object {
            fun on(main: ActivityScenario<MainActivity>): Stamps {
                var stamps: Stamps? = null
                main.onActivity {
                    val web = it.findViewById<WebView>(R.id.web)
                    val s = Stamps(web.webViewClient)
                    web.webViewClient = s
                    web.setOnScrollChangeListener { _, _, y, _, oldY ->
                        if (s.scrolls.size < 40) s.scrolls.add("${SystemClock.uptimeMillis()} $oldY->$y")
                    }
                    stamps = s
                }
                return stamps!!
            }
        }
    }

    private companion object {
        const val TAG = "CaracoleTransitions"
        /** Each move's runs, and so each median's. */
        const val RUNS = 5
        const val NO_MEMO_RUNS = 3
        /** The method run by hand alone (`-e byHand 1`). */
        const val BY_HAND = "aCopySyncedForAProcessDeathByHand"
        /** The sync and the phone's pages after it, each given at most this long, so a stuck one fails the run. */
        const val SYNC_MOST_MS = 20 * 60_000L
        const val IDLE_MOST_MS = 15 * 60_000L
        /** The places of the five runs of the sheet's Back: near the list's top, in its middle, near its end. */
        val PLACES = listOf("top", "middle", "end", "middle", "top")
        /** The pages' design (PAGES_VERSION) from which a sheet's ‹ goes back in history where the library is behind it
         * (the pages lane's D3, its Task P1): the ‹ cases are asserted from it on. */
        const val ARROW_GOES_BACK_FROM = 11
        /** The spec's targets. */
        const val BAR_MS = 150L
        const val RESTORED_MS = 500L
        const val FRESH_MS = 2_500L
        const val FIRST_PAGE_MS = 5_823L
        /** The library the spec's size-dependent targets ([FRESH_MS], [FIRST_PAGE_MS]) are stated for. */
        const val SPEC_SONGS = 2_000
        const val MEMORY_SETTLE_MS = 3_000L
        /** The tile a run presses. */
        const val TILE = "tr-tile"

        /** The library drawn: its document complete, drawn.js done, a song line on it. */
        const val DRAWN_JS = "document.readyState === 'complete' && !!document.body && " +
            "!document.body.classList.contains('drawing') && !!document.querySelector('[data-id]')"

        /** The page's first contentful paint, epoch ms, or null. */
        const val FCP_JS = "(() => { const p = performance.getEntriesByName('first-contentful-paint')[0]; " +
            "return p ? Math.round(performance.timeOrigin + p.startTime) : null; })()"

        val NAV_JS = """(() => {
            const n = performance.getEntriesByType('navigation')[0];
            if (!n) return JSON.stringify({});
            const p = performance.getEntriesByName('first-contentful-paint')[0];
            const o = {type: n.type, status: n.responseStatus, transfer: n.transferSize, encoded: n.encodedBodySize,
              decoded: n.decodedBodySize, server_ms: Math.round(n.responseStart - n.requestStart),
              response_ms: Math.round(n.responseEnd - n.responseStart), dom_ms: Math.round(n.domInteractive),
              load_ms: Math.round(n.loadEventEnd), start_epoch: Math.round(performance.timeOrigin)};
            if (p) { o.fcp_epoch = Math.round(performance.timeOrigin + p.startTime); }
            try { if (n.notRestoredReasons) o.not_restored = JSON.parse(JSON.stringify(n.notRestoredReasons)); } catch (e) {}
            return JSON.stringify(o); })()"""

        /** The page's data's songs and the lines drawn, as the page is now. */
        const val WHOLE_JS = "JSON.stringify({songs: (() => { try { return JSON.parse(document.getElementById('songs').textContent).songs.length; } catch (e) { return -1; } })(), " +
            "lines: document.querySelectorAll('[data-id]').length, h: document.documentElement.scrollHeight})"

        /**
         * A library document's record of its place (`window.__tr`): `snap()`, its place (`y`), height (`h`) and the song
         * line at the screen's middle (`line`: its `data-id`, its title and its top), at each `pageshow` and 100 ms,
         * 500 ms and 2 s after it (`shows`); its first frames from its start (`frames`: each frame's time, epoch ms, place,
         * and whether drawn.js still hides it) and a restore's from its `pageshow`. Of the library alone; once a document.
         */
        val TRACK_JS = """(() => {
            const p = location.pathname;
            if (window.__tr || (p !== '/' && p !== '/index.html')) return true;
            const T = window.__tr = {shows: [], frames: [], events: []};
            const epoch = () => Math.round(performance.timeOrigin + performance.now());
            const mid = () => {
              if (!document.body) return null;
              const x = Math.round(innerWidth / 2), y0 = Math.round(innerHeight / 2);
              for (const dy of [0, 10, -10, 20, -20, 30, -30, 45, -45, 60, -60, 90, -90]) {
                const e = document.elementFromPoint(x, y0 + dy);
                const l = e && e.closest ? e.closest('[data-id]') : null;
                if (l) { const t = l.querySelector('.line-title');
                  return {id: l.dataset.id, title: (t ? t.textContent : l.textContent).trim().slice(0, 50), top: Math.round(l.getBoundingClientRect().top)}; }
              }
              return null;
            };
            T.snap = () => ({t: epoch(), y: Math.round(scrollY * 10) / 10,
              h: document.documentElement ? document.documentElement.scrollHeight : 0, line: mid()});
            const frames = (into, ms) => {
              const end = performance.now() + ms;
              const f = () => {
                if (into.length < 300) into.push({t: epoch(), y: Math.round(scrollY * 10) / 10,
                  drawing: !document.body || document.body.classList.contains('drawing')});
                if (performance.now() < end) requestAnimationFrame(f);
              };
              requestAnimationFrame(f);
            };
            frames(T.frames, 4000);
            const event = (what) => { if (T.events.length < 200) T.events.push({e: what, t: epoch(), v: document.visibilityState}); };
            document.addEventListener('visibilitychange', () => event('visibilitychange'));
            addEventListener('pagehide', (e) => event(e.persisted ? 'pagehide persisted' : 'pagehide'));
            addEventListener('pageshow', (e) => {
              event(e.persisted ? 'pageshow persisted' : 'pageshow');
              const show = {persisted: e.persisted, at: T.snap(), later: {}, frames: []};
              T.shows.push(show);
              if (e.persisted) frames(show.frames, 1000);
              for (const ms of [100, 500, 2000]) setTimeout(() => { show.later[ms] = T.snap(); }, ms);
            });
            return true; })()"""
    }
}
