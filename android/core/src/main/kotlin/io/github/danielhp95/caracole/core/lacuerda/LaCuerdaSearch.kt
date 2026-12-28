package io.github.danielhp95.caracole.core.lacuerda

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.health.Health
import io.github.danielhp95.caracole.core.http.BudgetExhausted
import io.github.danielhp95.caracole.core.http.Client
import io.github.danielhp95.caracole.core.http.HttpRules
import io.github.danielhp95.caracole.core.http.LaCuerdaParseError
import io.github.danielhp95.caracole.core.index.Stamps
import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.lookup.Pace
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.search.IndexFound
import io.github.danielhp95.caracole.core.search.LaCuerdaUnlisted
import io.github.danielhp95.caracole.core.search.Search
import io.github.danielhp95.caracole.core.search.SearchLimits
import io.github.danielhp95.caracole.core.search.SiteArtist
import io.github.danielhp95.caracole.core.search.SiteHit
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.math.BigInteger
import java.time.Duration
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
 * It is always asked, by itself (the owner's choice of 2026-12-28), nothing for a query its index answers well already
 * ([answersWell]); else for the page of an artist it lists whom the query names, where caracole hasn't read it, for
 * its search's songs, and for the page of a name its listings don't reach yet ([wanted]; LaCuerdaCommands.search does
 * the asking). A query is the words LaCuerda reads of it, in alphabetical order ([queryKey]), asked at most once in 30
 * days (kv `lacuerda:search:<key>`, [asked]; its `page`, [recordPage]: an artist's page was asked for it too), and
 * nothing while LaCuerda cools down or the hour's lookups are spent. [gate] says, with no request, what asking would
 * be; [search] sends the search and stores what it answers in one savepoint. Every count is this side's own.
 * tests/conformance/vectors/lookup/lacuerda_gate.jsonl and lacuerda_search.jsonl hold it to Python's answers
 * (LaCuerdaSearchTest).
 */
object LaCuerdaSearch {
    const val PROVIDER = "lacuerda"
    val ASKED_FOR: Duration = Duration.ofDays(30)
    const val KV_PREFIX = "lacuerda:search:"
    val STATES: List<String> = listOf("auto", "asked", "spent")
    const val ANSWER_HITS = 5

    private val ASKED_FOR_US = ASKED_FOR.toMillis() * 1000

    /** query_key: the query as LaCuerda's search reads it, its words sorted and hyphenated; "" for none. */
    fun queryKey(q: String): String = LaCuerdaPages.searchWords(q).sortedWith(Py.CODE_POINT_ORDER).joinToString("-")

    /** asked: what LaCuerda answered the query of [key] when it was asked within 30 days, as json.loads reads kv
     * `lacuerda:search:<key>`; null when it wasn't. */
    fun asked(db: Db, key: String, now: Instant): JsonObject? {
        if (key.isEmpty()) return null
        val said = db.kvGet(KV_PREFIX + key)?.let { PyJson.loads(it) } as? JsonObject ?: return null
        return if (before(said["at"], Stamps.micros(now) - ASKED_FOR_US)) null else said
    }

    /** answers_well: a strong song of LaCuerda's index, or the artist the query names, whole, whose page caracole has
     * read. */
    fun answersWell(lcArtists: List<SiteArtist>, lcSongs: List<SiteHit>): Boolean =
        lcSongs.any { it.score >= SearchLimits.STRONG } ||
            lcArtists.any { it.score >= SearchLimits.STRONG && !it.part && it.known > 0 }

    /** lacuerda_search.Page: an artist's page a query wants read, by the slug of a page the index names ([listed]),
     * else by the name it may have one by. */
    data class Page(val artist: String, val listed: Boolean)

    /** page_wanted: whose page [q] wants read, by LaCuerda's index's answer: the name its listings don't reach yet
     * (LaCuerdaUnlisted, by Ultimate Guitar's answer [ug], searched here when it isn't given), else the first artist
     * the query names whole, alone or beside a title, whose page caracole hasn't read; none beside a strong song. */
    fun pageWanted(db: Db, q: String, lcArtists: List<SiteArtist>, lcSongs: List<SiteHit>, ug: IndexFound? = null): Page? {
        if (lcSongs.any { it.score >= SearchLimits.STRONG }) return null
        if (!LaCuerda.indexState(db).complete) {
            val index = ug ?: Search.findIndex(db, q)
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

    /** lacuerda_search.Gate: what asking LaCuerda for a query would be: its [state] ([STATES]), its [key], and what
     * LaCuerda answered it within 30 days ([asked]). */
    data class Gate(val state: String, val key: String, val asked: JsonObject? = null)

    /** gate: what asking for [q] would be, with no request; null for no word LaCuerda reads, its index answering it
     * well already ([strong], [answersWell]'s), or LaCuerda turned off. [page]: it wants an artist's page read
     * ([pageWanted]), which a search asked within 30 days doesn't stand for unless it asked for one too. */
    fun gate(cfg: PhoneConfig, db: Db, q: String, strong: Boolean, page: Boolean, now: Instant): Gate? {
        val key = queryKey(q)
        val p = cfg.provider(PROVIDER)
        if (key.isEmpty() || strong || !p.enabled) return null
        asked(db, key, now)?.takeIf { !page || pageAsked(it) }?.let { return Gate("asked", key, it) }
        if (Health.isCooling(db, PROVIDER, now) || p.lookupRequests < 1 ||
            Pace.lookupRequestsUsed(db, PROVIDER, now) >= p.lookupPerHour) {
            return Gate("spent", key)
        }
        return Gate("auto", key)
    }

    /** [gate] as asking for [q] reads it, LaCuerda's index searched now ([wanted]). */
    fun gate(cfg: PhoneConfig, db: Db, q: String, now: Instant): Gate? {
        val (answered, page) = wanted(db, q)
        return gate(cfg, db, q, answered, page != null, now)
    }

    /** Whether an artist's page was asked for the query of the kv record [said] too ([recordPage]). */
    fun pageAsked(said: JsonObject): Boolean = said["page"]?.let { !falsy(it) } ?: false

    /**
     * search: LaCuerda's search for the songs of [q] (one request, none while the cache holds an answer younger than
     * 30 days), its answer stored in the index and the query recorded asked, in one savepoint. A cached page that
     * won't parse is asked for once more, past the cache. Provider errors propagate (a page cut short among them) and
     * record nothing; a stale copy served because the budget is spent is [BudgetExhausted].
     * The rows stored are noted for the next push of the index (LaCuerda.storeSearch).
     */
    fun search(db: Db, client: Client, q: String, now: Instant): LaCuerdaSearchAnswer {
        val url = LaCuerdaPages.searchUrl(q)
        val resp = client.get(url, accept = setOf(200), maxAge = ASKED_FOR)
        if (HttpRules.stale(resp, now, ASKED_FOR)) throw BudgetExhausted(PROVIDER)
        val answer = HttpRules.readOnceMore(client, resp, url, { it is LaCuerdaParseError }, accept = setOf(200)) { r ->
            LaCuerdaPages.parseSearch(r.text, url = r.url)
        }
        db.savepoint("lacuerda_search") {
            LaCuerda.storeSearch(db, answer, Stamps.of(now))
            db.kvSetJson(KV_PREFIX + queryKey(q), JsonObject(linkedMapOf(
                "at" to JsonPrimitive(Stamps.of(now)), "songs" to JsonPrimitive(answer.songs.size),
                "artists" to JsonPrimitive(answer.artists.size), "stated" to JsonPrimitive(answer.stated),
            )))
        }
        return answer
    }

    /** record_page: beside what the search answered the query of [key], that an artist's page was asked for it too:
     * read, or one LaCuerda doesn't have. Nothing where no search is kept: its page read answers it. */
    fun recordPage(db: Db, key: String) {
        val said = db.kvGet(KV_PREFIX + key)?.let { PyJson.loads(it) } as? JsonObject ?: return
        db.savepoint("lacuerda_search") { db.kvSetJson(KV_PREFIX + key, JsonObject(said + ("page" to JsonPrimitive(true)))) }
    }

    /** stamps.before: a stored time older than [cutoff], or missing or unreadable (Stamps.parse of a value json.loads
     * made, a TypeError for a value that is no text). */
    private fun before(value: JsonElement?, cutoff: Long): Boolean {
        val at = Stamps.parse(value) ?: return true
        return at < cutoff
    }

    private fun falsy(e: JsonElement): Boolean = when (e) {
        is JsonObject -> e.isEmpty()
        is JsonArray -> e.isEmpty()
        is JsonPrimitive -> when {
            e.isString -> e.content.isEmpty()
            e.content == "null" || e.content == "false" -> true
            else -> e.content.toDoubleOrNull() == 0.0
        }
    }
}
