package io.github.danielhp95.caracole

import org.junit.Test
import kotlin.test.assertEquals

class TextZoomTest {
    @Test
    fun `a size is fitted to a step of five percent, from 50 to 250`() {
        assertEquals(100, TextZoom.fitted(100.0))
        assertEquals(110, TextZoom.fitted(112.4))
        assertEquals(115, TextZoom.fitted(112.5))
        assertEquals(95, TextZoom.fitted(96.0))
        assertEquals(50, TextZoom.fitted(50.0))
        assertEquals(50, TextZoom.fitted(10.0))
        assertEquals(50, TextZoom.fitted(-30.0))
        assertEquals(250, TextZoom.fitted(250.0))
        assertEquals(250, TextZoom.fitted(1000.0))
        assertEquals(250, TextZoom.fitted(Double.POSITIVE_INFINITY))
        assertEquals(100, TextZoom.fitted(Double.NaN))
        assertEquals(120, TextZoom.fitted(121))
        assertEquals(250, TextZoom.fitted(Int.MAX_VALUE))
    }

    @Test
    fun `Settings' plus and minus go to the next ten percent, and stop at the limits`() {
        assertEquals(110, TextZoom.pressed(100, larger = true))
        assertEquals(90, TextZoom.pressed(100, larger = false))
        assertEquals(120, TextZoom.pressed(115, larger = true))  // as a pinch left it
        assertEquals(110, TextZoom.pressed(115, larger = false))
        assertEquals(250, TextZoom.pressed(250, larger = true))
        assertEquals(50, TextZoom.pressed(50, larger = false))
        assertEquals(50, TextZoom.pressed(55, larger = false))
    }

    @Test
    fun `past a limit, the way back starts at once`() {
        val pinch = Pinched(200)
        pinch.begin()
        pinch.scale(3f)
        pinch.frame()
        assertEquals(250, pinch.zoom)
        // Twice as far apart as the limit needed counts for no more than the limit: fingers a little closer, smaller.
        pinch.scale(0.9f)
        pinch.frame()
        assertEquals(225, pinch.zoom)
        pinch.scale(0.01f)
        pinch.frame()
        assertEquals(50, pinch.zoom)
        pinch.scale(1.2f)
        pinch.frame()
        assertEquals(60, pinch.zoom)
    }

    @Test
    fun `the next pinch begins at the size the last one ended at`() {
        val pinch = Pinched(100)
        pinch.begin()
        pinch.scale(1.5f)
        pinch.frame()
        assertEquals(150, pinch.end())
        pinch.begin()
        pinch.scale(1.2f)
        pinch.frame()
        assertEquals(180, pinch.zoom)
        // Even when it begins before the last one's frame came: from where its fingers had come.
        pinch.scale(0.5f)
        pinch.end()
        pinch.begin()
        pinch.scale(2f)
        pinch.frame()
        assertEquals(180, pinch.zoom)
    }

    /** A [TextPinch] whose frames run when the test says so, recording each size applied. */
    private class Pinched(zoom: Int) {
        val applied = mutableListOf<Int>()
        val frames = ArrayDeque<() -> Unit>()
        private val pinch = TextPinch(zoom, frame = { frames.addLast(it) }, apply = { applied.add(it) })

        val zoom get() = pinch.zoom
        fun begin() = pinch.begin()
        fun scale(factor: Float) = pinch.scale(factor)
        fun end() = pinch.end()
        fun set(zoom: Int) = pinch.set(zoom)

        /** The next frame: the blocks asked for until now run. */
        fun frame() {
            val now = frames.toList()
            frames.clear()
            now.forEach { it() }
        }
    }
}
