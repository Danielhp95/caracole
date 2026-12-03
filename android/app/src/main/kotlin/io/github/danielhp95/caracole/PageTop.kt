package io.github.danielhp95.caracole

/**
 * The status bar's strip over the page shown (no title bar: the page starts under the status bar, whose area takes
 * the page's own colour, so a sheet in its own Dark theme in a light system gets a dark strip and light icons): the
 * page's background read from the WebView ([READ], after each load and each tap), and the icons that read over it.
 */
object PageTop {
    /** What the WebView is asked: the page's own background, as CSS computes it ("rgb(246, 245, 241)"). */
    const val READ = "getComputedStyle(document.body).backgroundColor"

    private val RGB = Regex("""^rgba?\(\s*(\d{1,3}),\s*(\d{1,3}),\s*(\d{1,3})(?:,\s*([0-9.]+))?\s*\)$""")

    /** The colour (ARGB) in [css], the JSON string `evaluateJavascript` answers with; null for anything else, or for
     * one that isn't opaque (a page with no background of its own). */
    fun of(css: String?): Int? {
        val quoted = css?.trim() ?: return null
        if (quoted.length < 2 || !quoted.startsWith('"') || !quoted.endsWith('"')) return null
        val match = RGB.matchEntire(quoted.substring(1, quoted.length - 1)) ?: return null
        val (r, g, b) = match.groupValues.drop(1).take(3).map { it.toInt() }
        if (r > 255 || g > 255 || b > 255) return null
        val alpha = match.groups[4]?.value?.toDoubleOrNull()
        if (match.groups[4] != null && (alpha == null || alpha < 1.0)) return null
        return (0xFF shl 24) or (r shl 16) or (g shl 8) or b
    }

    /** Whether the status bar's icons are drawn dark ("light status bars") over [color]: its relative luminance (WCAG)
     * is at least 0.5. */
    fun lightIcons(color: Int): Boolean {
        fun channel(c: Int): Double {
            val v = c / 255.0
            return if (v <= 0.04045) v / 12.92 else Math.pow((v + 0.055) / 1.055, 2.4)
        }
        val luminance = 0.2126 * channel(color shr 16 and 0xFF) + 0.7152 * channel(color shr 8 and 0xFF) +
            0.0722 * channel(color and 0xFF)
        return luminance >= 0.5
    }
}
