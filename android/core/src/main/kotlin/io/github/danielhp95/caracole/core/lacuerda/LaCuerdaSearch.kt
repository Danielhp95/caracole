package io.github.danielhp95.caracole.core.lacuerda

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.health.Health
import io.github.danielhp95.caracole.core.http.Client
import io.github.danielhp95.caracole.core.index.Stamps
import io.github.danielhp95.caracole.core.lookup.Pace
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.search.LaCuerdaUnlisted
import io.github.danielhp95.caracole.core.search.Search
import io.github.danielhp95.caracole.core.search.SearchLimits
import io.github.danielhp95.caracole.core.search.SiteArtist
import io.github.danielhp95.caracole.core.search.SiteHit
import java.math.BigInteger
import java.time.Instant

/** lacuerda.LCArtist: an artist of a listing (or of a search that answers artists): the slug of their page, their
 * name as LaCuerda writes it, and how many songs it counts. */
data class LaCuerdaArtist(val slug: String, val name: String, val songs: Long)

/** lacuerda.LCSong: [types] one letter a version, version 1 first; [ranking] its versions' order; [lcd] the code
 * both were read from, as the page wrote it. */
data class LaCuerdaSong(val slug: String, val title: String, val types: String, val ranking: List<Int>, val lcd: String = "")

/** lacuerda.SearchSong: a song of an answer of LaCuerda's search, the slug of their artist's page and their name as
 * the row's link has them. */
data class LaCuerdaSearchSong(val artistSlug: String, val artist: String, val song: LaCuerdaSong) {
    val title: String get() = song.title
    val slug: String get() = song.slug

    /** The song's own page, which lists its versions. */
    val url: String get() = LaCuerdaUrls.songUrl(artistSlug, song.slug)

    /** The page of its best Letra y Acordes version; null for a song with none. */
    val sheetUrl: String? get() = LaCuerdaPages.bestAcordesVersion(song)?.let { LaCuerdaUrls.versionUrl(artistSlug, song.slug, it) }
}

/** lacuerda.SearchAnswer: what a page of LaCuerda's search answered, its songs or the artists in their place, in page
 * order, and how many results it counts ([stated], Python's int, of any size: the search keeps it in its kv). */
data class LaCuerdaSearchAnswer(val songs: List<LaCuerdaSearchSong> = emptyList(),
                                val artists: List<LaCuerdaArtist> = emptyList(), val stated: BigInteger = BigInteger.ZERO)

/**
 * lacuerda_search.py on the phone: LaCuerda asked for what a search wants, one query at a time, at the lookup pace.
 *
 * It is always asked, by itself, at every search, however lately the same one was (the owner's choices of 2026-12-28),
 * nothing for a query its index answers well already ([answersWell]); else for the page of an artist it lists whom the
 * query names, where caracole hasn't read it, for its search's songs, and for the page of a name its listings don't
 * reach yet ([wanted]; LaCuerdaCommands.search does the asking). A query is the words LaCuerda reads of it, in
 * alphabetical order ([queryKey]); nothing is asked while LaCuerda cools down or the hour's lookups are spent. [gate]
 * says, with no request, what asking would be; [search] sends the search, past the cache, and stores what it answers.
 * Every count is this side's own.
 * tests/conformance/vectors/lookup/lacuerda_gate.jsonl and lacuerda_search.jsonl hold it to Python's answers
 * (LaCuerdaSearchTest).
 */
object LaCuerdaSearch {
    const val PROVIDER = "lacuerda"
    val STATES: List<String> = listOf("auto", "spent")
    const val ANSWER_HITS = 5

    /** query_key: the query as LaCuerda's search reads it, its words sorted and hyphenated; "" for none. */
    fun queryKey(q: String): String = LaCuerdaPages.searchWords(q).sortedWith(Py.CODE_POINT_ORDER).joinToString("-")

    /** answers_well: a strong song of LaCuerda's index, or the artist the query names, whole, whose page caracole has
     * read. */
    fun answersWell(lcArtists: List<SiteArtist>, lcSongs: List<SiteHit>): Boolean =
        lcSongs.any { it.score >= SearchLimits.STRONG } ||
            lcArtists.any { it.score >= SearchLimits.STRONG && !it.part && it.known > 0 }

    /** lacuerda_search.Page: an artist's page a query wants read, by the slug of a page the index names ([listed]),
     * else by the name it may have one by. */
    data class Page(val artist: String, val listed: Boolean)

    /** page_wanted: whose page [q] wants read, by LaCuerda's index's answer, which doesn't answer it well already
     * ([answersWell]): the name its listings don't reach yet (LaCuerdaUnlisted, by Ultimate Guitar's index's answer),
     * else the first artist the query names whole, alone or beside a title, whose page caracole hasn't read. */
    fun pageWanted(db: Db, q: String, lcArtists: List<SiteArtist>, lcSongs: List<SiteHit>): Page? {
        if (!LaCuerda.indexState(db).complete) {
            val index = Search.findIndex(db, q)
            LaCuerdaUnlisted.of(db, q, index.artists, index.songs, index.lead, lacuerdaArtists = lcArtists,
                                lacuerdaSongs = lcSongs)?.let { (name, _) -> return Page(name, listed = false) }
        }
        return lcArtists.firstOrNull { a ->
            a.known == 0 && if (a.via == "both") a.score >= LaCuerdaFind.NAMED else a.score >= SearchLimits.STRONG && !a.part
        }?.let { Page(it.slug, listed = true) }
    }

    /** wanted: whether LaCuerda's index, searched now, answers [q] well already, and else whose page it wants read. */
    fun wanted(db: Db, q: String): Pair<Boolean, Page?> {
        val (artists, songs) = LaCuerda.searchLacuerda(db, q, songs = ANSWER_HITS)
        return if (answersWell(artists, songs)) true to null else false to pageWanted(db, q, artists, songs)
    }

    /** lacuerda_search.Gate: what asking LaCuerda for a query would be: its [state] ([STATES]) and its [key]. */
    data class Gate(val state: String, val key: String)

    /** gate: what asking for [q] would be, with no request; null for no word LaCuerda reads, its index answering it
     * well already ([strong], [answersWell]'s), or LaCuerda turned off. */
    fun gate(cfg: PhoneConfig, db: Db, q: String, strong: Boolean, now: Instant): Gate? {
        val key = queryKey(q)
        val p = cfg.provider(PROVIDER)
        if (key.isEmpty() || strong || !p.enabled) return null
        if (Health.isCooling(db, PROVIDER, now) || p.lookupRequests < 1 ||
            Pace.lookupRequestsUsed(db, PROVIDER, now) >= p.lookupPerHour) {
            return Gate("spent", key)
        }
        return Gate("auto", key)
    }

    /** [gate] as asking for [q] reads it, LaCuerda's index searched now. */
    fun gate(cfg: PhoneConfig, db: Db, q: String, now: Instant): Gate? {
        val (artists, songs) = LaCuerda.searchLacuerda(db, q, songs = ANSWER_HITS)
        return gate(cfg, db, q, answersWell(artists, songs), now)
    }

    /**
     * search: LaCuerda's search for the songs of [q] (one request, past the cache), its answer stored in the index.
     * Provider errors propagate (a page cut short among them) and store nothing.
     * The rows stored are noted for the next push of the index (LaCuerda.storeSearch).
     */
    fun search(db: Db, client: Client, q: String, now: Instant): LaCuerdaSearchAnswer {
        val resp = client.get(LaCuerdaPages.searchUrl(q), accept = setOf(200), cache = false)
        val answer = LaCuerdaPages.parseSearch(resp.text, url = resp.url)
        LaCuerda.storeSearch(db, answer, Stamps.of(now))
        return answer
    }
}
