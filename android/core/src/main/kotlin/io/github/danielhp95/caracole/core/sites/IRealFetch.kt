package io.github.danielhp95.caracole.core.sites

import io.github.danielhp95.caracole.core.config.RankPolicy
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.http.Client
import io.github.danielhp95.caracole.core.ireal.IReal
import io.github.danielhp95.caracole.core.ireal.IRealTune
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.library.Overrides
import io.github.danielhp95.caracole.core.library.PassStats
import io.github.danielhp95.caracole.core.library.SharedFolder
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.sites.internal.ireal.Lookups
import java.time.Duration
import java.time.Instant

/** ireal_fetch.IRealStats: [sitemaps] the sitemap reads stored (none on the phone, whose lookups read no sitemap), the
 * charts [kept], the songs [missing] one, the songs a shared folder held back ([shared]); the songs tried, the errors
 * and the failures [PassStats]'. */
class IRealStats(var sitemaps: Int = 0, var kept: Int = 0, var missing: Int = 0,
                 val shared: MutableList<SharedFolder> = mutableListOf()) : PassStats()

/** ireal_fetch.Chart: a chart of a thread page: the page's path and thread id, its post, its place in the post, its
 * tune, and whether it is on a later page of its thread than the first ([later]). */
data class IRealChart(val page: String, val thread: Long, val post: Long, val place: Int, val tune: IRealTune,
                      val later: Boolean = false) {
    /** Its version's tab id, `<thread>/<post>/<place>`. */
    val tabId: String get() = "$thread/$post/$place"

    /** Its address: the first page's at its post, or for a later page's, its post's own (`…/post-N`), which the forum
     * sends to its page. */
    val url: String get() = IReal.pageUrl(page) + (if (later) "post-$post" else "#post-$post")
}

/**
 * ireal_fetch.py for a lookup's song (docs/superpowers/specs/2026-12-06-ireal-pro-on-the-phone.md): iReal Pro's
 * forum's chart as the sheet of a song the sheet sites left with none, from the index the computer's sync or the
 * published catalogues bring (the phone reads no sitemap and no playlist: `refresh_index=False` alone). Its candidates
 * ([CANDIDATES] thread pages at most: those read holding a chart that is the song's, from the cache with no request,
 * then the threads named for it), the chart that is the song's by the owner's rulings of 2026-11-18 (its title and a
 * composer who is one of its artists, the name a thread's slug gives after the title, or the Jazz 1460 Standards' by
 * its title alone), the best kept as `sheet.json` and `sheet.txt` under a version of provider `ireal`, kind `chords`,
 * each chart of the song a version; your pick (`[ireal]`) read alone, a post on a later page by its own address. kv
 * `ireal:checked:<id>` and `:pick`. Errors are never misses, and a song with no candidate asks nothing and marks
 * nothing. Each page read goes into the index ([IRealIndex.readThread]), noted for the computer. info.json is the
 * phone's pages' (PhoneRender). vectors/lookup/ireal.jsonl replays it (IRealLookupReplay).
 */
object IRealFetch {
    const val PROVIDER = IReal.PROVIDER
    const val CANDIDATES = 3
    val RECHECK_AFTER: Duration = Duration.ofDays(30)
    const val KIND = "chords"
    const val CHECKED_PREFIX = "ireal:checked:"
    const val PICKED = ":pick"

    /** ireal_sheets(conn, client, library_dir, rank, now, overrides=, only=, refresh_index=False): see the object's
     * docstring. ProviderBlocked propagates; a spent budget ends the pass (`budgetExhausted`); any other provider
     * error leaves the song in `failures`; a song whose sheet would go where another song keeps one in `shared`. */
    fun irealSheets(db: Db, client: Client, lib: LibraryStore, rank: RankPolicy, now: Instant, overrides: Overrides,
                    only: Set<Long>): IRealStats = Lookups.irealSheets(db, client, lib, rank, now, overrides, only)

    /** wants_a_chart: whether [irealSheets] would ask about the song now (one to try, with a pick or a candidate); no
     * request, nothing written but the charts' keys made current. */
    fun wantsAChart(db: Db, lib: LibraryStore, now: Instant, overrides: Overrides, song: SongRow): Boolean =
        Lookups.wantsAChart(db, lib, now, overrides, song)

    /** candidates: the thread pages to read for the song, in turn, [CANDIDATES] at most; never a request. */
    fun candidates(db: Db, song: SongRow): List<String> = Lookups.candidates(db, song)
}
