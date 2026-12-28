package io.github.danielhp95.caracole.viewer.harptab

import io.github.danielhp95.caracole.core.py.PyText
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.viewer.testing.replays.HarptabReplay
import org.junit.Test
import java.lang.management.ManagementFactory
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/** viewer.harptab lays a read tab out as viewer/harptab.py does: every record of vectors/viewer/harptab_layout.jsonl
 * (HarptabReplay); here a syllable's column in code points, a row that never takes long, and every row of the sampled
 * tabs placing each group once, in order. */
class LayoutTest {
    @Test fun everyLayoutRecordIsHarptabPys() = HarptabReplay.layout()

    private fun fixture(path: String): String = PyText.utf8(Corpus.fixture("harptabs/$path.txt"))!!

    private fun tab(stem: String): Tab = HarpTabs.parse(fixture("tabs/$stem"))

    /** A row's parts as the page shows them: each place's holes, and the words sung from there. */
    private fun holesOf(row: Row): List<Pair<List<String>, String>> =
        row.parts.map { (groups, text) -> groups.filter { it.holes.isNotEmpty() }.map { it.label() } to text }

    private fun row(holes: String, lyric: String): List<Pair<List<String>, String>> =
        holesOf(HarpTabs.align(Row(HarpTabs.scan(holes).groups, lyric)))

    private val sampled = listOf("10228_whammer-jammer", "124_heart-of-gold", "1278_house-of-the-rising-sun",
                                 "164_blowin-in-the-wind", "16_amazing-grace", "1786_simple-man", "1882_juke", "25_piano-man",
                                 "28841_isnt-she-lovely", "29910_knockin-on-heavens-door", "3489_wonderwall", "53_love-me-do",
                                 "588_hotel-california", "99_free-bird")

    @Test fun syllablesStartAtEachWordAndAfterAHyphenOrACommaInsideOne() {
        assertEquals(listOf(0, 4, 8, 12, 15), HarpTabs.syllableStarts("des-ert hea-vy,and"))
        // a code point is a column: 🎵 is two UTF-16 units and one column
        assertEquals(listOf(0, 2, 4), HarpTabs.syllableStarts("🎵 a-b"))
    }

    @Test fun aWordWithManyHolesInsideNeverTakesLong() {
        val spent = ManagementFactory.getThreadMXBean() // this thread's own: the computer may be busy
        val started = spent.currentThreadCpuTime
        val parts = row(List(30) { "4" }.joinToString(" "), "a" + "bcdefghijklmnopqrstuvwxyz".repeat(3))
        assertTrue(spent.currentThreadCpuTime - started < 2_000_000_000L)
        assertEquals(30, parts.sumOf { it.first.size })
    }

    @Test fun everyGroupOfARowIsPlacedOnceInItsOrder() {
        for (stem in sampled) for (r in tab(stem).rows()) {
            assertEquals(r.groups, r.parts.flatMap { it.first }, "$stem: ${r.lyric}")
            val lyric = r.lyric ?: continue
            val joined = r.parts.joinToString("") { it.second }
            val stripped = HarpTabText.rstrip(lyric)
            assertTrue(stripped.endsWith(joined) && stripped.dropLast(joined.length).isBlank(), "$stem: $lyric")
        }
    }
}
