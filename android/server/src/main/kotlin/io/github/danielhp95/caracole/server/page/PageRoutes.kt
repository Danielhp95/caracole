package io.github.danielhp95.caracole.server.page

import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.library.OverridesError
import io.github.danielhp95.caracole.server.http.App
import io.github.danielhp95.caracole.server.http.Body
import io.github.danielhp95.caracole.server.http.GetAnswer
import io.github.danielhp95.caracole.server.http.PageIcon
import io.github.danielhp95.caracole.server.http.Refused
import io.github.danielhp95.caracole.server.http.Response
import io.github.danielhp95.caracole.server.http.Route
import io.github.danielhp95.caracole.server.http.RouteModule
import kotlinx.serialization.json.JsonObject
import java.time.Instant
import java.time.temporal.ChronoUnit
import java.util.logging.Level
import java.util.logging.Logger

/**
 * library_routes.py's pages on the phone:
 *
 *     GET  /             the library page, built for this request from [data] and the server's [controls]
 *     GET  /index.html   the same
 *     GET  /favicon.ico  the mark every page carries inline, for a browser that asks for it anyway
 *
 * The page's own policy is in its meta tag; its header's is `frame-ancestors 'none'` alone, as caracole serve's
 * (a header policy would apply on top of the tag's), and the App adds every answer's others (App.finish). The icon,
 * an SVG, opened as a page of its own may load and run nothing. Its data is read in one Database.read: a route never
 * writes. The page names the library [libraryName] gives for each request, AppConfig's (the computer's name, as
 * the last sync gave it; none before the first), with the phone's badge (LibraryName.phone). Its Songbooks tab's data
 * is the phone's own songbooks ([songbooks]: SongbookSection's, as `/jobs.json` gives them again once a job is over),
 * in place of the mirror's, so a songbook the phone made or changed shows as it is when the page loads; the data's own
 * while that reads none (the keys a KEY_VERSION behind). After each page built, [afterBuild] (the phone's: the keys
 * its cards estimated saved for the next start, KeyMemo.save), whose errors never fail the page; a page refused, or
 * answered from the kept data, calls nothing.
 *
 * The page's data but its `server` member is kept between requests ([kept], KeptPage: library_routes.py's
 * library_kept.py) under [keeping]'s fingerprint (what the data is read from, as it is now: the Phone's, its table in
 * android/AGENTS.md), taken before the build, and built again once it moves; each song's `fetchable` is kept with it,
 * read through [keeping]'s `held` (the songs a review must come first for) in the build's read. Each request's
 * `server` member is its own, of [controls] read for it: the requests of now. With no [keeping] (a test's page),
 * nothing is kept: each request builds, its `fetchable` of the controls' `held`. An error after a build is logged
 * (`caracole.page`, a warning) and the page built answered.
 *
 * The page alone may be kept by the browser (library_routes.py's headers): it is sent `Cache-Control:
 * private, no-cache` (App.LIBRARY_CACHE), which lets the WebView's back/forward cache restore it after a sheet
 * (`no-store` never did) and a Back show it from the HTTP cache, and App gives it its ETag and answers a page asked
 * again unchanged 304 (App.keptByBrowser). With a [keeping], the page says its token, `server.page` ([token]:
 * KeptPage.token of the fingerprint it was served under and the queue's [changes], read before the [controls]), which
 * `/jobs.json?page=1` says as it is now (JobsRoutes): a page shown from a cache with no request can tell it is behind.
 * The token is of what the page shows (KeptPage.Kept.basis): a build that found the library the data kept before it
 * showed keeps its token (KeptPage.sameLibrary: its time and its Sites tab aside).
 *
 * Across the app's starts, KeptPage writes the data to its file (the Phone's) under [keeping]'s stamp, and a start's
 * first page is answered from it when the stamp holds, building nothing. Such a page, and any served while the phone's
 * start goes on, says `server.check` (true; absent otherwise, and never on caracole serve's page): once drawn, the page
 * asks `/jobs.json?page=1` as a page shown again does, whose [token] waits for the start, builds the data once to vouch
 * for it, and moves when it found other data, so the page loads again, once (library.js's reloadOnce).
 */
class PageRoutes(val database: Database, val page: LibraryPage, val data: PageData, val controls: () -> ServerControls,
                 val libraryName: () -> String = { "" },
                 val songbooks: ((Db) -> JsonObject?)? = songbooksOf(data),
                 val keeping: Keeping? = null,
                 val kept: KeptPage = KeptPage(),
                 val afterBuild: () -> Unit = {},
                 val changes: () -> Long = { 0L }) : RouteModule {
    override val routes: List<Route> = listOf(
        Route("GET", "/", "the library page", get = GetAnswer { library() }),
        Route("GET", "/index.html", "the library page", get = GetAnswer { library() }),
        Route("GET", "/favicon.ico", "the page's mark, for a browser that asks for it", get = GetAnswer { icon() }),
    )

    /** The library page, as the phone serves it now; overrides that can't be read refused (503) in caracole serve's
     * words (library_routes.library's `app.overrides(" Fix it, then reload this page.")`). */
    fun library(): Response {
        // The queue's changes before its requests are read: the token never says a newer count than the page shows.
        val changes = changes()
        val controls = controls()
        // The fingerprint before the build: a write during it is read by it, and builds the next page again.
        val keep = keeping
        val seen = keep?.fingerprint?.invoke()
        var builds = false
        val payload = try {
            // no keeping: a fingerprint no other equals, built each time
            val made = kept.kept(seen ?: listOf(Any()), seen?.let { keep?.stamp?.invoke(it) }) {
                builds = true
                build(controls.held)
            }
            // The page's token, of what it shows; and its check, while no build of this process vouched for its data
            // (read from the file a start before kept) or the phone's start goes on (its render job, say, not queued).
            val served = if (keep != null && seen != null) {
                controls.copy(page = KeptPage.token(made.basis, changes), check = !made.vouched || keep.starting())
            } else controls
            KeptPage.payload(made, page.serverMember(served))
        } catch (e: OverridesError) {
            throw Refused(503, "Can't read overrides.toml", "Can't read overrides.toml: ${e.message}. $FIX_IT")
        }
        val html = page.served(payload, controls, libraryName())
        if (builds) built()
        return Response(200, Body.Bytes(html.toByteArray()), mutableListOf(
            "Content-Type" to HTML, "Content-Security-Policy" to App.FRAMES, "Cache-Control" to App.LIBRARY_CACHE))
    }

    /** The page's data but its `server`, built now: [held] the songs a review must come first for, where no
     * [keeping] reads them. */
    private fun build(held: Set<Long>): JsonObject {
        val now = Instant.now().truncatedTo(ChronoUnit.SECONDS).toString()
        return database.read { db ->
            val built = withSongbooks(db, data.data(db, now))
            page.withFetchable(built, keeping?.held?.invoke(db) ?: held)
        }
    }

    /** What follows a build: [afterBuild], whose errors never fail what was built. */
    private fun built() {
        try {
            afterBuild()
        } catch (e: Exception) {
            // what follows a build is no part of the page: whatever it meets, the page built is answered
            log.log(Level.WARNING, "caracole: what follows the library page's build failed (${e.message}); " +
                        "the page built is answered", e)
        }
    }

    /**
     * The page's token as it is now (`/jobs.json?page=1`'s): the queue's [changes], then [keeping]'s fingerprint, as
     * [library] takes them; null with no [keeping] (a test's page, which says none). It is the kept data's
     * ([KeptPage.Kept.basis]), vouched for under the fingerprint of now (KeptPage.vouch: data read from the file of a
     * start before, or kept under a fingerprint a write moved since, built once to see whether the library it shows is
     * still the library's: a write of nothing it shows, the app's own kv record as the first page is drawn, say, keeps
     * the token); the fingerprint's own when nothing is kept. Asked by a page's check (`server.check`), it first waits
     * for the phone's start to be over ([Keeping.awaitStart]). A build that fails keeps nothing, and the token then
     * says the page is behind, so it loads again and is told why.
     */
    fun token(): String? {
        val keep = keeping ?: return null
        if (keep.starting()) keep.awaitStart()
        val changes = changes()
        val seen = keep.fingerprint()
        var builds = false
        val current = try {
            kept.vouch(seen, keep.stamp?.invoke(seen)) {
                builds = true
                build(emptySet())
            }
        } catch (e: Exception) {
            log.log(Level.WARNING, "caracole: the library page's kept data couldn't be vouched for (${e.message})", e)
            null
        }
        if (builds) built()
        val basis = current?.takeIf { it.fingerprint == seen }?.basis ?: seen
        return KeptPage.token(basis, changes)
    }

    /** Drop the page's data kept: the next request builds it (Phone.forgetPages). */
    fun forget() = kept.forget()

    /** [built] with the phone's songbooks in place of its own, where it has them. */
    private fun withSongbooks(db: Db, built: JsonObject): JsonObject {
        if ("songbooks" !in built) return built
        val section = songbooks?.invoke(db) ?: return built
        return JsonObject(built.mapValues { (name, value) -> if (name == "songbooks") section else value })
    }

    private fun icon(): Response = Response(
        200, Body.Bytes(PageIcon.svg.toByteArray()),
        mutableListOf("Content-Type" to "image/svg+xml", "Content-Security-Policy" to "default-src 'none'; ${App.FRAMES}"),
    )

    /**
     * What the page's data is kept under and with, given together so a kept page never has the one without the other
     * (its `fetchable` would be the first request's): [fingerprint], what the data is read from as it is now (no
     * database read of its own: the Phone's `pageFingerprint`), and [held], the songs a review must come first for,
     * read in the build's read; [stamp], what survives a process of a [fingerprint] (the Phone's `pageStamp`), under
     * which the kept data is written to disk and read by the next start's first page (KeptPage.file); [starting],
     * whether the phone's start goes on (its start-time jobs not yet queued: Phone.startLater), which the page's check
     * waits for ([awaitStart]).
     */
    class Keeping(val fingerprint: () -> List<Any?>, val held: (Db) -> Set<Long>,
                  val stamp: ((List<Any?>) -> String)? = null, val starting: () -> Boolean = { false },
                  val awaitStart: () -> Unit = {})

    companion object {
        const val HTML = "text/html; charset=utf-8"

        private val log: Logger = Logger.getLogger("caracole.page")

        /** What library_routes.library says after what is wrong with the overrides. */
        const val FIX_IT = "Fix it, then reload this page."

        /** The Songbooks tab's data of the phone's library [data] makes the page of (its store, its mirror and its
         * cards: SongbookSection.data, `/jobs.json`'s), or null for a page of other data (a test's). */
        fun songbooksOf(data: PageData): ((Db) -> JsonObject?)? = (data as? PhonePageData)?.let { phone ->
            { db -> SongbookSection.data(db, phone.store, phone.mirror.mirror, phone) }
        }
    }
}
