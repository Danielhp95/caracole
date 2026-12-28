package io.github.danielhp95.caracole.viewer.follow

import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.lyrics.Lyrics
import io.github.danielhp95.caracole.core.lyrics.lyricsFromJson
import io.github.danielhp95.caracole.core.web.Inline
import io.github.danielhp95.caracole.viewer.autochords.SheetHalf
import io.github.danielhp95.caracole.viewer.pages.internal.PageConstants
import io.github.danielhp95.caracole.viewer.render.internal.Sources
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlin.math.abs

/**
 * web/recording.py over what the phone keeps of a song, its files and its server apart (:server's Recordings): what a
 * sheet's page is told of its song's recording ([of]), and the page with it in its empty place ([filled]).
 */
object Recorded {
    private val PLACE = PageConstants.RECORDING_PLACE

    /** recording.filled: the [page] caracole wrote with [block]'s data in its empty place; the page itself where it has
     * no such place (an older caracole's) or [block], asked only where it has, gives none. */
    fun filled(page: ByteArray, block: () -> Map<String, JsonElement>?): ByteArray {
        val text = String(page, Charsets.ISO_8859_1)  // a character a byte
        val at = text.indexOf(PLACE)
        if (at < 0 || text.indexOf(PLACE, at + 1) >= 0) return page
        val data = block() ?: return page
        return page.copyOfRange(0, at) + Inline.jsonBlock("recording", JsonObject(data)).toByteArray() +
            page.copyOfRange(at + PLACE.length, page.size)
    }

    /** recording.recording_of, past the sound itself: the recording's `seconds` ([length]'s where the hearing names
     * none), then what [page] follows it by ([Follow.following]). [raw]: what the [song]'s auto version keeps, where
     * that was heard in this very recording, else null; [auto]: the page is that version's own sheet. */
    fun of(song: SongRow, raw: JsonObject?, page: ByteArray, auto: Boolean, length: () -> Double?): Map<String, JsonElement> {
        val heard = raw?.let(Sources::heardOf)
        val seconds = heard?.duration?.takeIf { it != 0.0 } ?: length()
        val out = linkedMapOf("seconds" to (seconds?.let(PyJson::float) ?: JsonNull))
        val drawn = Follow.drawnOf(page) ?: return out
        val written = if (auto) raw?.let(Sources::transcriptTimed) else null
        val shift = when {
            !auto -> shift(song, raw.takeIf { heard != null }, seconds)
            heard != null -> Sources.shiftOf(raw)
            else -> null
        }
        return out + Follow.following(drawn, heard, written ?: Sources.timedLyrics(song), shift, auto)
    }

    /** recording._shift: the seconds the song's timed lyrics are to be moved to the recording's clock, as the hearing
     * placed them ([raw], null for none) while they are the ones it was laid over, or none where the record they were
     * timed for is as long as the recording; null where they aren't known to be of it. */
    private fun shift(song: SongRow, raw: JsonObject?, seconds: Double?): Double? {
        val lyrics: Lyrics = try {
            SheetHalf.sung(lyricsFromJson(song.lyricsJson)) ?: return null
        } catch (_: IllegalArgumentException) {
            return null
        }
        if (raw != null && SheetHalf.text(raw, "lyrics") == "synced" &&
            SheetHalf.text(raw, "lyrics_source") != SheetHalf.LYRICS_SOURCE &&
            SheetHalf.text(raw, "synced_lyrics").let { it != null && it == SheetHalf.syncedKey(lyrics) }) {
            return Sources.shiftOf(raw)
        }
        val timed = lyrics.duration ?: return null
        return if (seconds != null && abs(seconds - timed) <= SheetHalf.SYNC_TOLERANCE_S) 0.0 else null
    }
}
