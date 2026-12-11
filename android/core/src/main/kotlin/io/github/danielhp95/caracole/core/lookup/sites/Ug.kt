package io.github.danielhp95.caracole.core.lookup.sites

import io.github.danielhp95.caracole.core.http.Client
import io.github.danielhp95.caracole.core.library.SharedFolder
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.lookup.LookupWords
import io.github.danielhp95.caracole.core.lookup.SiteStage
import io.github.danielhp95.caracole.core.lookup.StageContext
import io.github.danielhp95.caracole.core.lookup.StageEnd
import io.github.danielhp95.caracole.core.ug.ArtistRoute
import io.github.danielhp95.caracole.core.ug.FetchContext
import io.github.danielhp95.caracole.core.ug.SongFetchOutcome
import io.github.danielhp95.caracole.core.ug.UgFetch

/**
 * get.py's sheet stage from Ultimate Guitar (`_sheet_from_ug`'s UG pass): the song's first pass, one versions page
 * read (`max_pages_per_group` 1), one sheet scored (`scored_sheets` 1), no version kept beside it and no tab, so the
 * sheet is readable soonest; its words [UgStages.sheetSaid]'s. The frame (LookupRun's `sheetFromUg`) says it asks
 * Ultimate Guitar (`_sheet_from`), asks LaCuerda when no sheet is kept after it, and then says it skipped.
 */
object UgSheetStage : SiteStage {
    /** `_ug_ready`'s way on for a song in review, after "not sure which UG song this is: ". */
    const val REVIEW_WAY = "pick it on the lookup page, or run caracole review"

    override fun run(ctx: StageContext): StageEnd {
        UgStages.notReady(ctx)?.let { return StageEnd("skipped", it) }
        return UgStages.ask(ctx, first = true, UgStages::sheetSaid)
    }
}

/**
 * get.py's ug stage: Ultimate Guitar again, as the nightly run would (the defaults: the top sheets scored, the
 * versions kept beside the one, the tab); its words [UgStages.restSaid]'s. The frame asks it through
 * `InteractiveAsk.afterTheSheet`, so it spends only what leaves `LookupWords.SHEETS_SHARE` of the hour's lookup
 * requests to Ultimate Guitar for sheets (`after_the_sheet`).
 */
object UgStage : SiteStage {
    override fun run(ctx: StageContext): StageEnd {
        UgStages.notReady(ctx)?.let { return StageEnd("skipped", it) }
        return UgStages.ask(ctx, first = false, UgStages::restSaid)
    }
}

/** What the two UG stages share: `_ug_ready`, `_fetch_context`, and get.py's words for what a pass did. */
internal object UgStages {
    /** `_ug_ready`'s words for a review of other UG songs. */
    const val REVIEW = "not sure which UG song this is: ${UgSheetStage.REVIEW_WAY}"

    /** get._FIRST_PAGES and _FIRST_SCORED: the first pass's versions pages and sheets fetched. */
    private const val FIRST_PAGES = 1
    private const val FIRST_SCORED = 1

    /**
     * `_ug_ready`: why Ultimate Guitar has nothing to fetch for the song, or null when it has: a song the index can't
     * settle is asked of UG when its artist's page can be found (`artist_is_known`), which may list it (A6).
     */
    fun notReady(ctx: StageContext): String? {
        val song = ctx.song
        if (song.matchDecision in setOf("accept", "pinned")) return null
        if (UgFetch.needsArtistPage(song) && ArtistRoute.artistIsKnown(ctx.db, song, ctx.overrides)) return null
        if (song.matchDecision == "review") return REVIEW
        return LookupWords.NOT_IN_INDEX
    }

    /** `_sheet_said`: the sheet stage's end for what its pass kept: "tab N from UG", or that it kept none; skipped
     * with [LookupWords.UG_PAGE_UNKNOWN] when it asked nothing, the artist's page unknown, and
     * [LookupWords.UG_PAGE_UNFOUND] when the tab pages read named none. */
    fun sheetSaid(out: SongFetchOutcome): StageEnd = when {
        out.sheet != null -> StageEnd("done", "tab ${out.sheet} from UG")
        out.artistPage == UgFetch.PAGE_UNKNOWN -> StageEnd("skipped", LookupWords.UG_PAGE_UNKNOWN)
        out.artistPage == UgFetch.PAGE_UNFOUND -> StageEnd("done", LookupWords.UG_PAGE_UNFOUND)
        else -> StageEnd("done", "UG has no sheet to keep")
    }

    /** `_rest_said`: the ug stage's end for what its pass kept: "sheet N · tab M · kept beside it: tab A, tab B";
     * with nothing kept, why when the artist's page wasn't read (as [sheetSaid]); and each pinned tab UG answered
     * gone (404), which pins nothing. */
    fun restSaid(out: SongFetchOutcome): StageEnd {
        val gone = out.gonePins.map { "pinned tab $it is gone from UG" }
        if (out.sheet == null && out.tab == null && out.keptVersions.isEmpty()) {
            if (out.artistPage == UgFetch.PAGE_UNKNOWN) {
                return StageEnd("skipped", (listOf(LookupWords.UG_PAGE_UNKNOWN) + gone).joinToString(" · "))
            }
            if (out.artistPage == UgFetch.PAGE_UNFOUND) {
                return StageEnd("done", (listOf(LookupWords.UG_PAGE_UNFOUND) + gone).joinToString(" · "))
            }
        }
        val parts = mutableListOf(if (out.sheet != null) "sheet ${out.sheet}" else "no UG sheet")
        if (out.tab != null) parts += "tab ${out.tab}"
        if (out.keptVersions.isNotEmpty()) parts += "kept beside it: " + out.keptVersions.joinToString(", ") { "tab $it" }
        return StageEnd("done", (parts + gone).joinToString(" · "))
    }

    /** `_fetch_context`: the first pass scores one sheet alone, and the versions kept beside it wait for the ug stage. */
    fun context(ctx: StageContext, client: Client, first: Boolean): FetchContext =
        if (first) {
            FetchContext(ctx.db, client, ctx.overrides, ctx.config.rank.copy(scoredSheets = FIRST_SCORED), ctx.library,
                         ctx.now, maxPagesPerGroup = FIRST_PAGES, versions = false)
        } else {
            FetchContext(ctx.db, client, ctx.overrides, ctx.config.rank, ctx.library, ctx.now)
        }

    /**
     * One pass of the song asked of Ultimate Guitar, as get.py's `asking` ends it: [said]'s words for what it kept, a
     * SharedFolder's words (nothing written over the other song's file: this one waits, as in the run), or
     * `LookupWords.end`'s for why it sent nothing more. The envelope marks a matched song whose pass a cooldown, a
     * block, a spent budget or an error cut short owed a fetch (`_owed`: InteractiveAsk's).
     */
    fun ask(ctx: StageContext, first: Boolean, said: (SongFetchOutcome) -> StageEnd): StageEnd {
        val song = Songs.byId(ctx.db, ctx.song.id) ?: ctx.song
        val asked = ctx.asking.ask(UgFetch.PROVIDER) { client ->
            try {
                said(UgFetch.processSong(context(ctx, client, first), song, guitar = !first))
            } catch (e: SharedFolder) {
                StageEnd("failed", LookupWords.sharedFolder(e))
            }
        }
        return LookupWords.end(ctx.config, UgFetch.PROVIDER, asked)
    }
}
