package io.github.danielhp95.caracole.viewer.handpan

import io.github.danielhp95.caracole.viewer.shapes.Instruments
import io.github.danielhp95.caracole.viewer.testing.replays.ShapesReplay
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/** viewer.handpan.Handpan answers as viewer/handpan.py: vectors/viewer/handpan.jsonl's static_data, byte for byte. */
class HandpanTest {
    @Test fun thePanIsHandpanPys() = ShapesReplay.handpan()

    @Test fun theHandpanIsDKurd10AndNamedForIt() {
        assertEquals(listOf("d-kurd-10"), Handpan.staticData().keys.toList())
        assertEquals("D Kurd 10", Handpan.name("d-kurd-10"))
        val fields = Handpan.staticData().getValue("d-kurd-10").jsonObject.getValue("fields").jsonArray
        assertEquals(9, fields.size)
        assertTrue('.' !in fields.toString())  // hundredths: no decimal
        assertEquals("Handpan D Kurd 10", Instruments.named(Instruments.INSTRUMENTS.getValue("handpan"), "d-kurd-9"))
    }
}
