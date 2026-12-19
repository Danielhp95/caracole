package io.github.danielhp95.caracole

import android.content.Context
import android.content.res.ColorStateList
import android.util.AttributeSet
import android.view.Gravity
import android.view.LayoutInflater
import android.view.View
import android.view.accessibility.AccessibilityNodeInfo
import android.widget.Button
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.Switch
import android.widget.TextView
import androidx.core.content.withStyledAttributes
import androidx.core.view.ViewCompat
import androidx.core.view.children

/** A box of rows ([BoxRow]), as the pages' cards have them (card.css `.card-rows`): the surface, no border, a hairline
 * between two rows that show. Settings' and Backups'. */
class Box @JvmOverloads constructor(context: Context, attrs: AttributeSet? = null) : LinearLayout(context, attrs) {
    init {
        orientation = VERTICAL
        setBackgroundResource(R.drawable.box)
        clipToOutline = true  // a pressed row's ripple keeps to the box's corners
        dividerDrawable = context.getDrawable(R.drawable.box_line)
        showDividers = SHOW_DIVIDER_MIDDLE
    }
}

/**
 * A box's row (box_row.xml): its glyph (`android:icon`), its name (`android:title`), a short muted line under it
 * (`android:summary`), then what it offers. What a layout puts inside it goes where it belongs: a text (a TextView or an
 * EditText) under the name, anything else (a button, a switch) at the row's end. A row that holds a switch is pressed
 * whole, and a screen reader hears the two as one switch; one that opens something has a chevron ([goes], [unfolds]).
 */
class BoxRow @JvmOverloads constructor(context: Context, attrs: AttributeSet? = null) : LinearLayout(context, attrs) {
    private val words: LinearLayout
    private val chevron: ImageView
    private val title: TextView
    private val summary: TextView
    private var switch: Switch? = null

    /** The row's name; none hides it. */
    var name: CharSequence?
        get() = title.text
        set(value) = title.say(value)

    /** The muted line under the name; none hides it. */
    var line: CharSequence?
        get() = summary.text
        set(value) = summary.say(value)

    init {
        orientation = HORIZONTAL
        gravity = Gravity.CENTER_VERTICAL
        minimumHeight = dp(54)
        setPadding(dp(10), dp(5), dp(10), dp(5))
        val pressed = android.util.TypedValue()
        context.theme.resolveAttribute(android.R.attr.selectableItemBackground, pressed, true)
        setBackgroundResource(pressed.resourceId)
        LayoutInflater.from(context).inflate(R.layout.box_row, this, true)
        words = findViewById(R.id.row_words)
        chevron = findViewById(R.id.row_chevron)
        title = findViewById(R.id.row_title)
        summary = findViewById(R.id.row_summary)
        name = null
        line = null
        context.withStyledAttributes(attrs, R.styleable.BoxRow) {
            glyph(getResourceId(R.styleable.BoxRow_android_icon, 0))
            name = getText(R.styleable.BoxRow_android_title)
            line = getText(R.styleable.BoxRow_android_summary)
        }
    }

    override fun onFinishInflate() {
        super.onFinishInflate()
        // The layout's own children, after box_row.xml's three.
        for (child in children.drop(3).toList()) {
            if (child is TextView && child !is Button) {
                removeView(child)
                words.addView(child)
            }
        }
        switch = children.filterIsInstance<Switch>().firstOrNull()?.also { switch ->
            switch.isClickable = false
            switch.isFocusable = false
            switch.importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO
            setOnClickListener { if (switch.isEnabled) switch.toggle() }
        }
    }

    /** The row's glyph, its colour the accent unless [tint] is another's (R.color). */
    fun glyph(drawable: Int, tint: Int = R.color.accent) = findViewById<ImageView>(R.id.row_glyph).run {
        setImageResource(drawable)
        imageTintList = colour(tint)
    }

    /** The row that removes: its name and glyph in red. */
    fun removes() {
        title.setTextColor(colour(R.color.failed))
        findViewById<ImageView>(R.id.row_glyph).imageTintList = colour(R.color.failed)
    }

    /** A row that goes somewhere: its chevron to the side, [action] as it is pressed. */
    fun goes(action: () -> Unit) {
        chevron.visibility = VISIBLE
        chevron.rotation = -90f
        setOnClickListener { action() }
    }

    /** A row that unfolds the rows under it: its chevron down, up while [open]; null for one with nothing to unfold,
     * which can't be pressed. Its click listener is set before. */
    fun unfolds(open: Boolean?) {
        chevron.visibility = if (open == null) GONE else VISIBLE
        chevron.rotation = if (open == true) 180f else 0f
        isClickable = open != null
        isFocusable = open != null
        ViewCompat.setStateDescription(this, open?.let { context.getString(if (it) R.string.row_open else R.string.row_closed) })
    }

    override fun onInitializeAccessibilityNodeInfo(info: AccessibilityNodeInfo) {
        super.onInitializeAccessibilityNodeInfo(info)
        val switch = switch
        if (switch != null) {
            info.className = Switch::class.java.name
            info.isCheckable = true
            @Suppress("DEPRECATION")
            info.isChecked = switch.isChecked
            info.isEnabled = switch.isEnabled
        } else if (isClickable) {
            info.className = Button::class.java.name
        }
    }

    private fun colour(id: Int): ColorStateList = context.getColorStateList(id)

    private fun dp(value: Int) = (value * resources.displayMetrics.density).toInt()
}

/** [words] in this text, which shows only while it has some. */
internal fun TextView.say(words: CharSequence?) {
    text = words
    visibility = if (words.isNullOrEmpty()) View.GONE else View.VISIBLE
}
