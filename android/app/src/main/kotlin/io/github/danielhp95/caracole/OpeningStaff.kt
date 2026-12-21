package io.github.danielhp95.caracole

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.drawable.Drawable
import android.util.AttributeSet
import android.view.View
import androidx.core.content.ContextCompat
import kotlin.math.min
import kotlin.math.roundToInt

/**
 * The opening screen's staff (activity_main's `opening_staff`, the owner's pick of 2026-12-21, "C3"): five lines as
 * wide as it is (at most [MOST_WIDE]), caracole's logo as its clef on the left (opening_clef.xml), poking above and
 * below the lines as a treble clef does, and a note head a step (OpeningSteps), ascending: the first in the bottom
 * space, the second on the middle line, the third in the top space. A step done is filled in the accent, the current
 * one outlined at [pulse]'s opacity (OpeningScreen pulses it), one to come outlined, faint. [notes] off: the lines and
 * the clef alone (what stopped the app from opening is said under them). Drawn, never announced: its content
 * description is the screen's.
 */
class OpeningStaff @JvmOverloads constructor(context: Context, attrs: AttributeSet? = null) : View(context, attrs) {
    private val dp = resources.displayMetrics.density
    private val clef: Drawable = ContextCompat.getDrawable(context, R.drawable.opening_clef)!!
    private val lines = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = LINE * dp
        color = ContextCompat.getColor(context, R.color.opening_staff)
    }
    private val accent = ContextCompat.getColor(context, R.color.accent)
    private val outline = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = NOTE_LINE * dp
        color = accent
    }
    private val fill = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.FILL
        color = accent
    }
    private val head = RectF()

    /** The current step's number (OpeningSteps.Step.number): those before it done, those after it to come. */
    var step: Int = 1
        set(value) { field = value; invalidate() }

    /** The current note's opacity, 0 to 1. */
    var pulse: Float = 1f
        set(value) { field = value; invalidate() }

    /** Whether the notes show: off once the app couldn't open (OpeningScreen.failed). */
    var notes: Boolean = true
        set(value) { field = value; invalidate() }

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val most = (MOST_WIDE * dp).roundToInt()
        val width = when (MeasureSpec.getMode(widthMeasureSpec)) {
            MeasureSpec.UNSPECIFIED -> most
            else -> min(MeasureSpec.getSize(widthMeasureSpec), most)
        }
        setMeasuredDimension(width, (CLEF_TALL * dp).roundToInt())
    }

    override fun onDraw(canvas: Canvas) {
        val top = CLEF_ABOVE * dp  // the top line: the clef reaches this far above it
        for (i in 0 until 5) {
            val y = top + i * GAP * dp
            canvas.drawLine(0f, y, width.toFloat(), y, lines)
        }
        val clefTall = CLEF_TALL * dp
        val clefWide = clefTall * clef.intrinsicWidth / clef.intrinsicHeight
        clef.setBounds((CLEF_LEFT * dp).roundToInt(), 0, (CLEF_LEFT * dp + clefWide).roundToInt(), clefTall.roundToInt())
        clef.draw(canvas)
        if (!notes) return
        NOTES.forEachIndexed { i, (x, y) ->
            val number = i + 1
            val cx = x * width
            val cy = top + y * GAP * dp
            head.set(cx - NOTE_WIDE * dp / 2, cy - NOTE_TALL * dp / 2, cx + NOTE_WIDE * dp / 2, cy + NOTE_TALL * dp / 2)
            val alpha = when {
                number < step -> 1f
                number == step -> pulse
                else -> TO_COME
            }
            canvas.save()
            canvas.rotate(TILT, cx, cy)
            if (number < step) canvas.drawOval(head, fill)
            outline.alpha = (alpha * 255).roundToInt()
            canvas.drawOval(head, outline)
            canvas.restore()
        }
    }

    private companion object {
        /** The mockup's sizes, in dp: lines 1.2 thick and 10 apart; the clef 96 tall, its top 28 above the top line,
         * 6 from the staff's start; a note head 14 by 10.4, tilted -20°, outlined 1.6 thick. */
        const val LINE = 1.2f
        const val GAP = 10f
        const val CLEF_TALL = 96f
        const val CLEF_ABOVE = 28f
        const val CLEF_LEFT = 6f
        const val NOTE_WIDE = 14f
        const val NOTE_TALL = 10.4f
        const val NOTE_LINE = 1.6f
        const val TILT = -20f
        const val TO_COME = 0.2f
        /** No wider on a tablet or in landscape. */
        const val MOST_WIDE = 420f

        /** Each note's place: across, a share of the staff's width (the mockup's 160, 235 and 310 of 358 dp); down,
         * in gaps under the top line (the bottom space, the middle line, the top space). */
        val NOTES = listOf(160f / 358 to 3.5f, 235f / 358 to 2f, 310f / 358 to 0.5f)
    }
}
