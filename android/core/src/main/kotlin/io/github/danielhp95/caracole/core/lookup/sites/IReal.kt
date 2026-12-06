package io.github.danielhp95.caracole.core.lookup.sites

import io.github.danielhp95.caracole.core.http.BudgetExhausted
import io.github.danielhp95.caracole.core.library.SharedFolder
import io.github.danielhp95.caracole.core.lookup.Asked
import io.github.danielhp95.caracole.core.lookup.LookupWords
import io.github.danielhp95.caracole.core.lookup.SiteStage
import io.github.danielhp95.caracole.core.lookup.StageContext
import io.github.danielhp95.caracole.core.lookup.StageEnd
import io.github.danielhp95.caracole.core.sites.IRealFetch

/**
 * get.py's `_ireal`, iReal Pro's forum's part of the sheet stage: [LookupWords.NOTHING_TO_ASK] (get.py's None) when
 * the song wants no chart or the phone's index of the forum has no candidate for it ([IRealFetch.wantsAChart]: no
 * client made, no request, no mark); else [IRealFetch.irealSheets] for the song alone through the stage's asking, its
 * spent budget, its first failure and a shared folder raised again inside it as get.py's `ask` raises them:
 * [LookupWords.IREAL_KEPT], else skipped, [LookupWords.IREAL_NONE] for a pick, [LookupWords.IREAL_NO_CHART] for the
 * candidates; what the asking came to otherwise in get.py's `_usable` and `asking` words ([LookupWords.end]). The
 * frame (LookupRun's sheet stage) asks it as get.py's `sheet` and `_sheet_from_ug` do.
 */
object IRealStage : SiteStage {
    override fun run(ctx: StageContext): StageEnd {
        if (!IRealFetch.wantsAChart(ctx.db, ctx.library, ctx.now, ctx.overrides, ctx.song)) return LookupWords.NOTHING_TO_ASK
        val asked = try {
            ask(ctx)
        } catch (e: SharedFolder) {  // get.py's `asking`: nothing written over the other song's file, the song waits
            return StageEnd("failed", LookupWords.sharedFolder(e))
        }
        return LookupWords.end(ctx.config, IRealFetch.PROVIDER, asked)
    }

    private fun ask(ctx: StageContext): Asked<StageEnd> = ctx.asking.ask(IRealFetch.PROVIDER) { client ->
        val s = IRealFetch.irealSheets(ctx.db, client, ctx.library, ctx.config.rank, ctx.now, ctx.overrides,
                                       setOf(ctx.song.id))
        if (s.budgetExhausted) throw BudgetExhausted(IRealFetch.PROVIDER)
        s.failures.firstOrNull()?.let { throw it.second }
        s.shared.firstOrNull()?.let { throw it }
        when {
            s.kept > 0 -> StageEnd("done", LookupWords.IREAL_KEPT)
            ctx.overrides.ireal[ctx.song.key] != null ->
                StageEnd("skipped", LookupWords.IREAL_NONE.replace("{title}", ctx.song.title))
            else -> StageEnd("skipped", LookupWords.IREAL_NO_CHART)
        }
    }
}
