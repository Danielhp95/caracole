package io.github.danielhp95.caracole.viewer.shapes

import io.github.danielhp95.caracole.viewer.testing.replays.ShapesReplay
import io.github.danielhp95.caracole.viewer.theory.Chord
import io.github.danielhp95.caracole.viewer.theory.Theory
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertTrue

/** viewer.shapes.Instruments answers as viewer/instruments.py: every record of vectors/viewer/instruments.jsonl
 * (ShapesReplay); here its frozen table of instruments, every piano position in its window, and that what it keeps
 * no caller can change. */
class InstrumentsTest {
    @Test fun everyRecordIsInstrumentsPys() = ShapesReplay.instruments()

    private fun ch(name: String) = Theory.parseChord(name)!!

    @Test fun theInstrumentsTheViewerOffersInItsMenusOrder() {
        val all = Instruments.INSTRUMENTS.values.toList()
        assertEquals(listOf("guitar", "ukulele", "ukulele-low-g", "baritone", "piano", "harmonica", "flute", "recorder",
                            "whistle", "low-whistle", "handpan"), all.map { it.id })
        assertEquals(listOf(40, 45, 50, 55, 59, 64), Instruments.GUITAR.tuning)
        assertEquals(listOf(67, 60, 64, 69), Instruments.UKULELE.tuning)
        assertEquals(listOf(55, 60, 64, 69), Instruments.UKULELE_LOW_G.tuning)
        assertEquals(listOf(50, 55, 59, 64), Instruments.BARITONE.tuning)
        assertEquals(List(4) { true } + List(all.size - 4) { false }, all.map { it.capo })
        assertEquals(List(7) { 0 } + 12 + List(all.size - 8) { 0 }, all.map { it.sounds })
        assertEquals(listOf("reed", "flute", "recorder", "whistle", "low-whistle", "handpan"), all.drop(5).map { it.voice })
        assertEquals("ukulele:", Instruments.BARITONE.shapes)
        assertEquals(5, Instruments.BARITONE.offset)
    }

    @Test fun everyPianoPositionPlaysItsChordInTheWindow() {
        for (quality in Theory.QUALITIES.keys) for (root in 0 until 12) for (bass in listOf(null, (root + 4) % 12, (root + 10) % 12)) {
            val chord = Chord(root, quality, bass)
            val positions = Instruments.pianoPositions(chord)
            assertEquals(minOf(3, chord.intervals.size), positions.size, chord.toString())
            val own = chord.intervals.map { (root + it) % 12 }.toSet()
            for (notes in positions) {
                assertEquals(notes.sorted().distinct(), notes)
                assertTrue(notes.first() >= 60 && notes.last() <= 83, "$chord $notes")
                val pcs = notes.map { it % 12 }.toSet()
                assertTrue(pcs == own || (bass != null && pcs == own + bass), "$chord $notes")
                if (bass != null && bass !in own && bass in pcs) assertEquals(bass, notes[0] % 12)
            }
        }
    }

    @Test fun anAnswerKeptIsHandedOutAsACopy() {
        @Suppress("UNCHECKED_CAST")
        val table = Instruments.pianoTable(ch("C")) as MutableList<MutableList<MutableList<Int>>>
        table[0][0].add(99)
        table[1].clear()
        assertEquals(listOf(60, 64, 67), Instruments.pianoTable(ch("C"))[0][0])
        assertEquals(Instruments.pianoPositions(ch("Db")), Instruments.pianoTable(ch("C"))[1])
    }

    @Test fun theEasyKeysCantBeChanged() {
        val (majors, minors) = Instruments.EASY.values.first()
        assertFailsWith<UnsupportedOperationException> { (majors as MutableList<Int>).add(1) }
        assertFailsWith<UnsupportedOperationException> { (minors as MutableList<Int>).clear() }
    }
}
