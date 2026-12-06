package io.github.danielhp95.caracole.core.ireal.internal


import io.github.danielhp95.caracole.core.ireal.IRealArtistNames
import io.github.danielhp95.caracole.core.ireal.IRealIndexRow
import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.py.PyRe
import io.github.danielhp95.caracole.core.py.PyRegex

/** ireal.py's addresses and names, and ireal_fetch.py's (`artist_names`, `names_an_artist`, `composer_surnames`), their
 * names kept. */
internal object Names {
    const val THREAD_PATTERN = """threads/([a-z0-9_-]{1,250})\.([1-9][0-9]{0,9})/"""
    private const val HOST = """forums\.irealpro\.com"""
    val THREAD: Regex by lazy { PyRegex.compile(THREAD_PATTERN) }
    private val PAGE by lazy { PyRegex.compile("""https://$HOST/($THREAD_PATTERN)""") }

    /** A thread's page as its address or its canonical link names it: its first, a later one, or a post's address. */
    val ANY_PAGE: Regex by lazy {
        PyRegex.compile("""https://$HOST/($THREAD_PATTERN)(?:page-[1-9][0-9]{0,5}|post-[1-9][0-9]{0,11})?""")
    }
    private val TRAILING_ARTICLE by lazy { PyRegex.compile("""(?i)^(.*\S)\s*,\s*(the|a|an)\s*$""") }
    private val ARTICLES = listOf("the-", "a-", "an-")
    private val NOT_WORD by lazy { PyRegex.compile("[^0-9a-z]+") }

    // What a line writes between the artists it names, as the ruling of 2026-11-18 lists them.
    private val BETWEEN_ARTISTS by lazy { PyRegex.compile("""(?i) (?:/|&|and|with|feat\.|ft\.) |, """) }
    private val SUFFIXES = setOf("jr", "sr", "ii", "iii", "iv")
    private val COMPOSERS by lazy { PyRegex.compile("""(?i) - |, | ?/ ?| & | and """) }

    fun slugKeyOf(slug: String): String = lessArticle(Normalize.ugSlugKey(slug.replace("_", "-")))

    fun parsePageUrl(url: String): IRealIndexRow? {
        val m = PyRe.fullmatch(PAGE, url) ?: return null
        val key = slugKeyOf(m.groupValues[2])
        return if (key.isNotEmpty()) IRealIndexRow(m.groupValues[1], m.groupValues[3].toLong(), m.groupValues[2], key)
        else null
    }

    fun threadOf(path: String): Long? = PyRe.fullmatch(THREAD, path)?.groupValues?.get(2)?.toLong()

    private fun lessArticle(key: String): String {
        for (article in ARTICLES) {
            if (key.startsWith(article) && key.length > article.length) return key.substring(article.length)
        }
        return key
    }

    fun titleKey(title: String): String {
        var cleaned = Normalize.cleanTitle(title)
        val m = PyRe.match(TRAILING_ARTICLE, cleaned)
        if (m != null) cleaned = "${m.groupValues[2]} ${m.groupValues[1]}"
        return lessArticle(Normalize.slugKey(cleaned))
    }

    fun composerName(composer: String): String {
        val words = Py.split(composer)
        if (words.size == 2 && " - " !in composer && "," !in composer) return "${words[1]} ${words[0]}"
        return words.joinToString(" ")
    }

    /** `re.split(r"[^0-9a-z]+", fold(text))`, its empty parts left out. */
    private fun foldedWords(text: String): List<String> =
        PyRe.split(NOT_WORD, Normalize.fold(text)).filterNotNull().filter { it.isNotEmpty() }

    fun composerWords(composer: String): Set<String> = foldedWords(composer).filter { it != "and" }.toSet()

    // --- ireal_fetch.py's ------------------------------------------------------------------------------------------

    private fun words(form: String): Set<String> = form.split("-").filter { it.isNotEmpty() }.toSet()

    /** `_names`: each artist whole by its forms' words, and of a line of several, each part of two words or more whole
     * and each of one a surname, never a suffix. */
    fun artistNames(artists: List<String>): IRealArtistNames {
        val whole = LinkedHashSet<Set<String>>()
        val surnames = LinkedHashSet<String>()
        for (artist in artists) {
            for (form in Normalize.nameForms(artist)) words(form).takeIf { it.isNotEmpty() }?.let { whole.add(it) }
            val parts = PyRe.split(BETWEEN_ARTISTS, artist).filterNotNull().filter { Py.strip(it).isNotEmpty() }
            if (parts.size < 2) continue
            for (part in parts) {
                for (form in Normalize.nameForms(part)) {
                    val words = words(form)
                    if (words.size > 1) whole.add(words)
                    else if (words.isNotEmpty() && !SUFFIXES.containsAll(words)) surnames.addAll(words)
                }
            }
        }
        return IRealArtistNames(whole.toList(), surnames)
    }

    fun namesAnArtist(names: IRealArtistNames, words: Collection<String>, surnames: Collection<String>): Boolean {
        val theirs = words.toSet()
        return theirs.isNotEmpty() &&
            (names.whole.any { theirs.containsAll(it) } || surnames.any { it in names.surnames })
    }

    fun composerSurnames(composer: String): Set<String> =
        PyRe.split(COMPOSERS, composer).filterNotNull().mapNotNull { foldedWords(it).firstOrNull() }.toSet()
}
