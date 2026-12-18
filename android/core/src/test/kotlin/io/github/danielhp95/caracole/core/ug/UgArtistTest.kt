package io.github.danielhp95.caracole.core.ug

import io.github.danielhp95.caracole.core.testing.replays.UgPagesReplay
import org.junit.Test
import kotlin.test.assertEquals

/** ug/artist.py's artist pages against Python's answers (vectors/sites/ug_artist.jsonl), and a list's
 * address by hand. */
class UgArtistTest {
    private val soda = "https://www.ultimate-guitar.com/artist/soda_stereo_2946"

    @Test fun everyRecordAnswersAsPythonDid() = UgPagesReplay.artists()

    @Test fun aListsAddressNamesItsKindAndItsPageAlone() {
        assertEquals(soda, UgArtist.pageUrl(soda))
        assertEquals("$soda?filter=chords&page=2", UgArtist.pageUrl(soda, "chords", 2))
        assertEquals("$soda?page=4", UgArtist.pageUrl(soda, null, 4))
        assertEquals("$soda?filter=chords", UgArtist.pageUrl("$soda/?filter=tabs&page=4#x", "chords"))
    }
}
