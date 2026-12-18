package io.github.danielhp95.caracole.autochords.frontend

import io.github.danielhp95.caracole.autochords.testing.AutochordsReplay
import io.github.danielhp95.caracole.autochords.testing.FrontendRecords
import io.github.danielhp95.caracole.core.testing.Misses
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertTrue

/** [Cqt] against btc.py's log-CQT of the committed clips and excerpts (vectors/autochords/frontend.jsonl), the
 * design's B1 feature gate; and how it refuses short audio and cuts a chunk's tail. */
class CqtTest {
    @Test
    fun `every clip's and excerpt's log-CQT meets the feature gate`() {
        val gate = FrontendRecords.gate
        val sources = FrontendRecords.sources
        assertEquals(4 + 3, sources.size, "the four clips and three excerpts")
        for (source in sources) {
            val score = FrontendRecords.cqt(source)
            println("CqtTest: $score")
            assertTrue(score.passes(gate), "$score")
        }
    }

    @Test
    fun `the area replays whole`() {
        val misses = Misses(AutochordsReplay.area)
        AutochordsReplay.report = {}
        try {
            AutochordsReplay.replay(misses)
        } finally {
            AutochordsReplay.report = { println(it) }
        }
        misses.assertNone()
    }

    @Test
    fun `audio shorter than one hop is refused, as btc_py refuses it`() {
        assertFailsWith<IllegalArgumentException> { Cqt.logFeatures(FloatArray(Cqt.MIN_AUDIO - 1)) }
        assertEquals(2 * Cqt.BINS, Cqt.logFeatures(FloatArray(Cqt.MIN_AUDIO)).size)
    }

    @Test
    fun `a tail under a hop after the last whole chunk is left out, and a hop's is a chunk of its own`() {
        val long = FrontendRecords.sources.first { it.name == "long" }.samples
        val chunk = Cqt.CHUNK
        val whole = Cqt.logFeatures(long.copyOfRange(0, chunk))
        assertContentEquals(whole, Cqt.logFeatures(long.copyOfRange(0, chunk + Cqt.MIN_AUDIO - 1)))
        val tail = Cqt.logFeatures(long.copyOfRange(chunk, chunk + Cqt.MIN_AUDIO))
        assertContentEquals(whole + tail, Cqt.logFeatures(long.copyOfRange(0, chunk + Cqt.MIN_AUDIO)))
    }
}
