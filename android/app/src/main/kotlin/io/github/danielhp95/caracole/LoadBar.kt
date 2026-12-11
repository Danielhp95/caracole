package io.github.danielhp95.caracole

import android.animation.ValueAnimator
import android.view.View
import android.view.ViewGroup
import android.view.animation.AccelerateDecelerateInterpolator

/**
 * The thin bar at the top of the page area while a page is on its way (activity_main's `page_load`, [PageLoad] says
 * when): a segment in the accent, [SEGMENT] of the bar's width, sliding across it as the opening screen's shine does
 * ([OpeningScreen]), faded in over [PageLoad.FADE_MS]; with animations off (Remove animations), the segment still at
 * the bar's start and shown at once. Hidden, it is invisible (laid out still, so its width is known as it shows). On
 * the UI thread alone.
 */
class LoadBar(private val view: View) {
    private val segment: View = (view as ViewGroup).getChildAt(0)
    private var slide: ValueAnimator? = null

    /** Whether it shows now (a device test's). */
    val showing: Boolean get() = view.visibility == View.VISIBLE

    fun show() {
        view.animate().cancel()
        slide?.cancel()
        slide = null
        segment.layoutParams = segment.layoutParams.apply { width = (view.width * SEGMENT).toInt().coerceAtLeast(1) }
        segment.translationX = 0f
        view.visibility = View.VISIBLE
        if (!ValueAnimator.areAnimatorsEnabled()) {
            view.alpha = 1f
            return
        }
        view.alpha = 0f
        view.animate().alpha(1f).setDuration(PageLoad.FADE_MS)
        slide = ValueAnimator.ofFloat(0f, 1f).apply {
            duration = SLIDE_MS
            repeatCount = ValueAnimator.INFINITE
            interpolator = AccelerateDecelerateInterpolator()
            addUpdateListener {
                val width = segment.width.toFloat()
                segment.translationX = -width + (view.width + width) * (it.animatedValue as Float)
            }
            start()
        }
    }

    fun hide() {
        view.animate().cancel()
        slide?.cancel()
        slide = null
        view.visibility = View.INVISIBLE
    }

    companion object {
        /** The segment's share of the bar's width. */
        private const val SEGMENT = 0.3f
        /** One slide across the bar: the opening screen's shine's pace. */
        private const val SLIDE_MS = 1_000L
    }
}
