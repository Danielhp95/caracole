package io.github.danielhp95.caracole.autochords

import io.github.danielhp95.caracole.autochords.testing.LabelsRecords
import io.github.danielhp95.caracole.core.testing.Misses
import kotlin.test.Test
import kotlin.test.assertEquals

/** [Labels] against btc.py (vectors/autochords/labels.jsonl), and Python's round(x, 3)
 * of a time whose binary value isn't its decimal one. */
class LabelsTest {
    @Test
    fun `every record is btc_py's answer`() {
        val misses = Misses("autochords/labels.jsonl")
        LabelsRecords.replay(misses)
        misses.assertNone()
    }

    @Test
    fun `frames become segments, their times rounded as Python's round(x, 3)`() {
        assertEquals(listOf(ChordSegment(0.0, 1.0, "C"), ChordSegment(1.0, 2.5, "A:min"), ChordSegment(2.5, 3.0, "N")),
                     Labels.framesToSegments(intArrayOf(0, 0, 19, 19, 19, 24), 0.5, Labels.vocabulary(25)))
        assertEquals(emptyList(), Labels.framesToSegments(IntArray(0), Labels.FRAME_SECONDS, Labels.vocabulary(170)))
        // 0.0925925… s a frame: frame 27 is 2.5 s exactly; 2.6851851… rounds to 2.685.
        assertEquals(2.5, Labels.time(27, Labels.FRAME_SECONDS))
        assertEquals(2.685, Labels.time(29, Labels.FRAME_SECONDS))
        // 1.0005 is 1.000499999… in binary, 2.0005 2.000500000…: Python rounds the exact value, 1.0 and 2.001.
        assertEquals(1.0, Labels.time(1, 1.0005))
        assertEquals(2.001, Labels.time(1, 2.0005))
    }
}
