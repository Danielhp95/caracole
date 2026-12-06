package io.github.danielhp95.caracole.core.sites.internal.ireal

import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.py.PyRe
import io.github.danielhp95.caracole.core.py.PyRegex

/**
 * The few names of ireal.py that iReal Pro's index and search read on the phone ([IRealIndex], the search's rows):
 * its addresses, a title's and a slug's keys, a composer's name and words, the curated playlist and the playlist
 * forums. The index-and-search lane's own port, beside the chart reader's (`core.ireal`, ported at the same time),
 * which replaces it where the two meet: each function is held by the corpus records that run it (the index area's
 * re-keyed charts, the search area's iReal Pro rows), whichever port answers them.
 */
internal object IRealNames {
    /** ireal.BASE_URL. */
    const val BASE_URL = "https://forums.irealpro.com"

    /** ireal.JAZZ_1460: the moderators' playlist of 1,460 standards, the curated one. */
    const val JAZZ_1460 = "threads/jazz-1460-standards.12753/"

    /** ireal.PLAYLIST_FORUMS: the forums whose sticky threads are playlists caracole reads. */
    val PLAYLIST_FORUMS: List<String> = listOf("forums/jazz.6/")

    /** ireal._THREAD: a thread's path. */
    private val THREAD = PyRegex.compile("threads/([a-z0-9_-]{1,250})\\.([1-9][0-9]{0,9})/")

    /** ireal._TRAILING_ARTICLE, re.IGNORECASE: a title iReal Pro writes with its article last. */
    private val TRAILING_ARTICLE = PyRegex.compile("(?i)^(.*\\S)\\s*,\\s*(the|a|an)\\s*$")

    /** ireal._ARTICLES. */
    private val ARTICLES = listOf("the-", "a-", "an-")

    /** composer_words' split: anything but a lower-case ASCII letter or a digit. */
    private val NOT_WORD = PyRegex.compile("[^0-9a-z]+")

    /** ireal.page_url: a page's address from its path as the index keeps it. */
    fun pageUrl(path: String): String = "$BASE_URL/$path"

    /** ireal.thread_of: a thread page's id, from its path; null for another path. */
    fun threadOf(path: String): Long? = PyRe.fullmatch(THREAD, path)?.groupValues?.get(2)?.toLong()

    /** ireal._less_article: a key less a leading article ("the-", "a-", "an-") with something after it. */
    fun lessArticle(key: String): String {
        for (article in ARTICLES) {
            if (key.startsWith(article) && Py.len(key) > Py.len(article)) return Py.slice(key, Py.len(article), null)
        }
        return key
    }

    /** ireal.slug_key_of: a thread slug's key, as Ultimate Guitar's slugs are keyed, an underscore a hyphen, less a
     * leading article. */
    fun slugKeyOf(slug: String): String = lessArticle(Normalize.ugSlugKey(slug.replace("_", "-")))

    /** ireal.title_key: the key a song's title meets a chart's title and a thread's slug with: its version suffixes
     * gone (clean_title), and an article, written last ("Girl From Ipanema, The") or first. */
    fun titleKey(title: String): String {
        var cleaned = Normalize.cleanTitle(title)
        val m = PyRe.match(TRAILING_ARTICLE, cleaned)
        if (m != null) cleaned = "${m.groupValues[2]} ${m.groupValues[1]}"
        return lessArticle(Normalize.slugKey(cleaned))
    }

    /** ireal.begins_with: whether a slug's key begins with a title's key, whole words alone. */
    fun beginsWith(key: String, title: String): Boolean =
        key.isNotEmpty() && title.isNotEmpty() && (key == title || key.startsWith("$title-"))

    /** ireal.composer_name: one name of two words last name first ("Jones Thad") as people write it, anything else as
     * it is, its words by Python's whitespace. */
    fun composerName(composer: String): String {
        val words = Py.split(composer)
        if (words.size == 2 && " - " !in composer && "," !in composer) return "${words[1]} ${words[0]}"
        return words.joinToString(" ")
    }

    /** ireal.composer_words: the words of a composer's name, as keys word them, "and" aside. */
    fun composerWords(composer: String): Set<String> =
        PyRe.split(NOT_WORD, Normalize.fold(composer)).filterNotNull().filter { it.isNotEmpty() && it != "and" }.toSet()

    /** search._article_first: a title iReal Pro writes with its article last ("Girl From Ipanema, The"), as people
     * write it. */
    fun articleFirst(title: String): String {
        val m = PyRe.match(TRAILING_ARTICLE, title) ?: return title
        return "${m.groupValues[2]} ${m.groupValues[1]}"
    }
}
