package io.github.danielhp95.caracole.core.ireal

import io.github.danielhp95.caracole.core.ireal.internal.Charts
import io.github.danielhp95.caracole.core.ireal.internal.Links
import io.github.danielhp95.caracole.core.ireal.internal.Names
import io.github.danielhp95.caracole.core.ireal.internal.ThreadPages
import io.github.danielhp95.caracole.core.library.SongRow
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

/**
 * ireal.Tune: a tune of a chart link: its title, composer (last name first), style and key ("Bb", "G-" for G minor)
 * as the app writes them, its music as the link gave it (scrambled, for `irealb`), the link's scheme, its tempo (0:
 * the app's own) and the name of the playlist it came in ("" for a link of one tune).
 */
data class IRealTune(
    val title: String, val composer: String, val style: String, val key: String, val music: String,
    val scheme: String = "irealb", val tempo: Int = 0, val playlist: String = "",
) {
    /** Its key as a sheet names it: "Bb", "Gm". */
    val tonality: String get() = if (key.endsWith("-")) key.dropLast(1) + "m" else key

    /** Its first time signature ("4/4", "3/4"), 4/4 when the music names none; [IRealParseError] for music that
     * won't read ([chart]). */
    val time: String get() = Charts.time(this)

    /** The chart as a sheet in Ultimate Guitar's markup: a line of who wrote it, in what style and time, then its
     * bars, [IReal.BARS_A_LINE] a line, sections, endings and the coda as `[label]` lines, and a line of what its marks
     * say under the line they are in. [IRealParseError] for a tune whose music has no chord, or more than
     * [IReal.UNREAD_MOST] characters that read as nothing: the one error it raises, on any input. */
    fun chart(): String = Charts.chart(this)

    /** What a kept chart's version records of it (sheet.json keeps the music too), in Python's order. */
    fun raw(): JsonObject = JsonObject(linkedMapOf(
        "title" to JsonPrimitive(title), "composer" to JsonPrimitive(composer), "style" to JsonPrimitive(style),
        "key" to JsonPrimitive(key), "tonality_name" to JsonPrimitive(tonality), "playlist" to JsonPrimitive(playlist),
        "tempo" to JsonPrimitive(tempo),
    ))
}

/** ireal.Post: a post of a thread: its id and the tunes its charts hold, in their order (none quoted from another
 * post). */
data class IRealPost(val post: Long, val tunes: List<IRealTune> = emptyList())

/** A chart of a page, as ThreadPage.charts yields it: its post, its place in the post's (from 1), the tune. */
data class IRealChartAt(val post: IRealPost, val place: Int, val tune: IRealTune)

/** ireal.ThreadPage: a thread's first page: its path, its id, its title, its forum's path ("" when the page names
 * none) and its posts. */
data class IRealThreadPage(val path: String, val thread: Long, val title: String, val forum: String,
                           val posts: List<IRealPost>) {
    /** Each post's tunes, as (post, place, tune). */
    fun charts(): List<IRealChartAt> =
        posts.flatMap { post -> post.tunes.mapIndexed { i, tune -> IRealChartAt(post, i + 1, tune) } }
}

/** ireal.IndexRow: one thread of the sitemaps, as `ireal_index` keeps it: its path, its id, its slug and its slug's
 * key ([IReal.slugKeyOf]). */
data class IRealIndexRow(val path: String, val thread: Long, val slug: String, val key: String)

/**
 * ireal.py on the phone: iReal Pro's forum's addresses and names, a chart link read ([parseLink], [IRealTune]) and a
 * thread page parsed ([parseThreadPage], through core.html, lexbor's semantics). vectors/ireal/ holds Python's answers
 * (tests/test_conformance_ireal.py). The sitemaps' children and the forum's page (`sitemap_child`,
 * `parse_forum_page`) are the computer's passes, never the phone's: not ported.
 */
object IReal {
    const val PROVIDER = "ireal"
    const val HOST = "forums.irealpro.com"
    const val BASE_URL = "https://$HOST"
    const val SITEMAP_URL = "$BASE_URL/sitemap.php"

    /** What an `irealb://` tune's music starts with. */
    const val MAGIC = "1r34LbKcu7"

    /** The moderators' playlist of 1,460 standards. */
    const val JAZZ_1460 = "threads/jazz-1460-standards.12753/"

    /** The forums whose sticky threads are playlists the computer reads. */
    val PLAYLIST_FORUMS: List<String> = listOf("forums/jazz.6/")

    /** A sheet's line of a chart: four bars, as the app lays them out. */
    const val BARS_A_LINE = 4

    /** Characters of a tune's music that read as nothing it may hold: past them, it is garbled. */
    const val UNREAD_MOST = 3

    /** The address of a page, from its path as the index keeps it. */
    fun pageUrl(path: String): String = "$BASE_URL/$path"

    /** A thread slug's key: as Ultimate Guitar's slugs are keyed, an underscore a hyphen, less a leading article. */
    fun slugKeyOf(slug: String): String = Names.slugKeyOf(slug)

    /** The index row of a thread's page; null for any other URL, or a slug without a key. */
    fun parsePageUrl(url: String): IRealIndexRow? = Names.parsePageUrl(url)

    /** A thread page's id, from its path; null for another path. */
    fun threadOf(path: String): Long? = Names.threadOf(path)

    /** The key a song's title meets a chart's title and a thread's slug with (clean_title, an article first or last
     * dropped). */
    fun titleKey(title: String): String = Names.titleKey(title)

    /** Whether a slug's key begins with a title's key, whole words alone. */
    fun beginsWith(key: String, title: String): Boolean =
        key.isNotEmpty() && title.isNotEmpty() && (key == title || key.startsWith("$title-"))

    /** A composer as people write them: one name of two words, last name first, turned round. */
    fun composerName(composer: String): String = Names.composerName(composer)

    /** The words of a composer's name, as keys word them ("and" left out). */
    fun composerWords(composer: String): Set<String> = Names.composerWords(composer)

    /** A chord as iReal Pro writes it, named as sheets name it ("C^7" Cmaj7, "Bh7" Bm7b5, "C*-^*" Cmmaj7). */
    fun chordName(token: String): String = Charts.chordName(token)

    /** An `irealb://` tune's music, less its magic, unscrambled (blocks of 50 code points). Its own inverse. */
    fun unscramble(music: String): String = Charts.unscramble(music)

    /** A tune's music as it reads: unscrambled when it is scrambled, the app's three abbreviations written out. */
    fun decoded(music: String, scheme: String = "irealb"): String = Charts.decoded(music, scheme)

    /** The tunes of a chart link, in its order; none for a link that holds no tune, or no chart link. */
    fun parseLink(href: String): List<IRealTune> = Links.parseLink(href)

    /** A thread page's title, forum and posts, each with the tunes of its charts; [IRealParseError] for a page
     * without a title, a thread's address or a post. [html] is the answer's bytes, read as UTF-8 with replacement. */
    fun parseThreadPage(html: ByteArray, url: String? = null): IRealThreadPage = ThreadPages.parse(html, url)

    /** [parseThreadPage] of a page's text. */
    fun parseThreadPage(html: String, url: String? = null): IRealThreadPage = ThreadPages.parse(html, url)
}

/** ireal_fetch.ArtistNames: a song's artists as [IRealNames.namesAnArtist] meets them: names whole ([whole], the
 * words of each, in their order) and surnames alone. */
data class IRealArtistNames(val whole: List<Set<String>>, val surnames: Set<String>)

/**
 * ireal_fetch.py's names, which a lookup and the search compare a song's artists with a chart's composer and a
 * thread's slug by (the owner's ruling of 2026-11-18). vectors/ireal/reader.jsonl holds Python's answers.
 */
object IRealNames {
    /** artist_names: each artist a name whole by its forms' words; of a line naming several, each part of two words a
     * name whole and each of one word a surname alone, never a suffix ("Jr."). */
    fun artistNames(artists: List<String>, artist: String): IRealArtistNames =
        Names.artistNames(artists.ifEmpty { listOf(artist) })

    fun artistNames(song: SongRow): IRealArtistNames = artistNames(song.artists, song.artist)

    /** names_an_artist: every word of one of the song's artists' whole names among [words], or one of its surnames
     * among [surnames]. */
    fun namesAnArtist(song: SongRow, words: Collection<String>, surnames: Collection<String> = emptyList()): Boolean =
        namesAnArtist(song.artists, song.artist, words, surnames)

    fun namesAnArtist(artists: List<String>, artist: String, words: Collection<String>,
                      surnames: Collection<String> = emptyList()): Boolean =
        Names.namesAnArtist(artistNames(artists, artist), words, surnames)

    /** composer_surnames: the first word of each composer a chart names (iReal Pro writes them last name first). */
    fun composerSurnames(composer: String): Set<String> = Names.composerSurnames(composer)

    /** composer_fits: whether a chart's composer is one of the song's artists. */
    fun composerFits(song: SongRow, composer: String): Boolean = composerFits(song.artists, song.artist, composer)

    fun composerFits(artists: List<String>, artist: String, composer: String): Boolean =
        namesAnArtist(artists, artist, IReal.composerWords(composer), composerSurnames(composer))
}
