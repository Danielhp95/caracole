package io.github.danielhp95.caracole

/**
 * What the app's title bar says for the page shown (the owner's pick 5.a of 2026-12-01,
 * docs/superpowers/specs/2026-12-01-streamlined-look.md): on the library page the library's name alone ("Tour D'Ær",
 * not "Phone · caracole · Tour D'Ær": the parts of its title after "caracole"), the app's name while it has none;
 * on any other page the page's own title, as before. The page's `<title>` keeps its words: a browser tab's.
 */
object BarTitle {
    /** The bar's words for the page at [url] titled [page], the phone's server at [origin]; [fallback], the app's name. */
    fun of(page: String?, url: String?, origin: String?, fallback: String): String {
        val title = page?.trim().orEmpty()
        if (title.isEmpty()) return fallback
        if (!LibraryAt.isLibrary(url, origin)) return title
        val parts = title.split(" · ")
        val at = parts.indexOf("caracole")
        if (at < 0) return title
        return parts.drop(at + 1).joinToString(" · ").ifEmpty { fallback }
    }
}
