package io.github.danielhp95.caracole.core.lookup.sites

import io.github.danielhp95.caracole.core.library.OverrideUrls
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.lookup.LookupWords
import io.github.danielhp95.caracole.core.lookup.SiteStage
import io.github.danielhp95.caracole.core.lookup.StageContext
import io.github.danielhp95.caracole.core.lookup.StageEnd
import io.github.danielhp95.caracole.core.lyrics.AzLyrics
import io.github.danielhp95.caracole.core.lyrics.Lyrics

/**
 * get.py's `_azlyrics`, the lyrics stage's last site: AZLyrics' plain lyrics for a song the sites before it left
 * without any ([AzLyrics.azlyricsLyrics], `[azlyrics]`'s page and `[lyrics]` from the overrides), "lyrics from AZLyrics"
 * or "AZLyrics has none" (its asking by `[lyrics]`' `as` told the frame; a page `[azlyrics]` names while one holds
 * said so, [Lyrics.PAGE_NAMED]), a record you picked said as kept or gone;
 * nothing to ask ([LyricsStages.NOTHING_TO_ASK]) when AZLyrics is off or the song isn't one it asks about; not asked
 * ([LookupWords.AZ_NO_ADDRESS]) when it would be, but the name gives no address of the artist's page.
 */
object AzLyricsStage : SiteStage {
    override fun run(ctx: StageContext): StageEnd {
        val only = setOf(ctx.song.id)
        val picks = ctx.overrides.azlyrics
        val lyrics = ctx.overrides.lyrics
        if (!ctx.config.provider(AzLyrics.PROVIDER).enabled) return LyricsStages.NOTHING_TO_ASK
        if (AzLyrics.songsToAsk(ctx.db, ctx.now, picks, only = only, lyrics = lyrics).isEmpty()) {
            // nothing asked is no miss: a name with no address is said as not asked, never as AZLyrics' none
            val song = Songs.byId(ctx.db, ctx.song.id) ?: ctx.song
            return if (AzLyrics.unaddressed(ctx.db, song, ctx.now, picks, lyrics = lyrics)) {
                StageEnd("done", LookupWords.AZ_NO_ADDRESS)
            } else {
                LyricsStages.NOTHING_TO_ASK
            }
        }
        val record = Lyrics.pickedRecord(ctx.song, lyrics)
        val paged = OverrideUrls.overrideKey(ctx.song.display) in picks // an [azlyrics] page: asked for it, not by name
        val hasName = record == null && Lyrics.askedName(ctx.song, lyrics) != null
        val asked = ctx.asking.ask(AzLyrics.PROVIDER) { client ->
            val stats = AzLyrics.azlyricsLyrics(ctx.db, client, ctx.library, ctx.now, ctx.overrides, only)
            if (hasName && !paged && stats.tried > 0) ctx.askedUnderName()
            val s = LyricsStages.ended(AzLyrics.PROVIDER, stats)
            if (record != null) {
                Lyrics.pickedSaid(record, kept = s.found > 0, gone = s.missing > 0)
            } else {
                val said = if (s.found > 0) "lyrics from AZLyrics" else "AZLyrics has none"
                if (hasName && paged && s.tried > 0) said + Lyrics.PAGE_NAMED else said
            }
        }
        return LyricsStages.end(ctx, AzLyrics.PROVIDER, asked)
    }
}
