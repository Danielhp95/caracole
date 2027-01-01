package io.github.danielhp95.caracole.server.routes.search

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.library.OverrideUrls
import io.github.danielhp95.caracole.core.ug.UgLinks
import io.github.danielhp95.caracole.core.ug.UgUrls
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.lacuerda.LaCuerda
import io.github.danielhp95.caracole.core.lacuerda.LaCuerdaSearch
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.names.SongNames
import io.github.danielhp95.caracole.core.search.DirectoryHit
import io.github.danielhp95.caracole.core.search.IndexFound
import io.github.danielhp95.caracole.core.search.IndexHit
import io.github.danielhp95.caracole.core.search.LibraryHit
import io.github.danielhp95.caracole.core.search.Search
import io.github.danielhp95.caracole.core.search.SearchLimits
import io.github.danielhp95.caracole.core.search.SiteArtist
import io.github.danielhp95.caracole.core.search.SiteHit
import io.github.danielhp95.caracole.core.search.ThreadHit
import io.github.danielhp95.caracole.core.sites.IRealSearch
import io.github.danielhp95.caracole.core.search.Suggest
import io.github.danielhp95.caracole.core.search.Suggestion
import io.github.danielhp95.caracole.core.sites.SiteSearch
import io.github.danielhp95.caracole.core.youtube.Videos
import io.github.danielhp95.caracole.core.youtube.SearchGate as YouTubeGate
import io.github.danielhp95.caracole.server.page.SongCards
import io.github.danielhp95.caracole.server.routes.SearchRoutes
import io.github.danielhp95.caracole.viewer.progressions.Progressions
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.io.File
import java.time.Instant

/** search_routes.LIBRARY_HITS, INDEX_HITS, SITE_HITS: your songs, the index's songs and each site's a search gives. */
internal const val LIBRARY_HITS = 5
internal const val INDEX_HITS = 8
internal const val SITE_HITS = 5

/**
 * What the offline indexes answer a query (search_routes.IndexAnswers), kept a while ([AnswerCache]): Ultimate
 * Guitar's (`find_index`'s, its songs and artists as JSON, the hint and what the pages say of an artist it may not
 * see), gtptabs.com's pages, harptabs.com's and LaCuerda's artists and songs, gametabs.net's tracks,
 * the artists UG's artist directory names whose page caracole hasn't read ([directory]), and the artists and songs
 * spelled close to the query ([close]: null until looked for, once a song of yours doesn't make it moot).
 */
internal class IndexAnswers(
    val indexFound: IndexFound, val index: List<JsonObject>, val artists: List<JsonObject>, val hint: String?,
    val unseen: JsonObject?, val gtptabs: List<SiteHit>,
    val harpArtists: List<SiteArtist>, val harptabs: List<SiteHit>, val lcArtists: List<SiteArtist>,
    val lacuerda: List<SiteHit>, val gametabs: List<SiteHit>, val directory: List<DirectoryHit> = emptyList(),
    val ireal: List<SiteHit> = emptyList(), val irealThreads: List<ThreadHit> = emptyList(),
) {
    @Volatile var close: List<Suggestion>? = null
}

/**
 * One search's answer, as search_routes._found_for makes it, over [db]: your songs, the artists the query names, the
 * index's songs, which leads, the row Enter may act on, each site's rows, the songs spelled close to it, where it
 * looked, whether LaCuerda may be asked for it (`lacuerda_search`: LaCuerdaSearch.gate under [config] at [now]; null
 * with [searchesLacuerda] false, as `WebApp(searches_lacuerda=False)` answers), and YouTube's first videos for
 * it (`youtube`, search_routes._youtube_videos: [youtube]'s gate, null with none, as `WebApp(searches_youtube=False)`
 * answers; `names` then read with the first one's title and channel); `progression` is the records' (Progressions, lane
 * library-cards's wiring). The artists UG's artist directory names whose page caracole hasn't read (`ug_directory`) each say whether
 * Read their page on UG may go now, UgLinks.known's state under [config] at [now], the phone's HTTP cache in
 * [cacheDir] (`stateDir/cache`) read with no request. [check] is called between two of its queries, and throws to stop
 * it ([Superseded]).
 */
internal class Found(
    private val db: Db, private val enabled: Set<String>, private val cards: SongCards, private val forms: SongForms,
    private val answers: AnswerCache<IndexAnswers>, private val check: () -> Unit,
    private val config: PhoneConfig = PhoneConfig.DEFAULTS, private val searchesLacuerda: Boolean = false,
    private val now: Instant = Instant.EPOCH, private val cacheDir: File = File("cache"),
    private val youtube: SearchRoutes.YouTubeAsked? = null,
) {
    fun answer(q: String): JsonObject {
        val mine = Search.searchLibrary(db, q, LIBRARY_HITS)
        check()
        // A song of yours by its title matches well: nothing to suggest, and no close spelling looked for.
        val yours = mine.any { it.score >= SearchLimits.STRONG && it.via != "artist" }
        val removed = Search.searchRemoved(db, q, LIBRARY_HITS)
        check()
        val looked = Looked(db, enabled)
        val (skipped, partial) = looked.skipped()
        val leftOut = skipped.mapTo(HashSet()) { it.source }
        val kept = indexAnswers(q, leftOut)
        val close = if (yours) emptyList() else suggested(q, kept, leftOut)
        check()
        val answer = Search.found(mine, kept.indexFound)
        val leads = LaCuerda.lacuerdaLeads(kept.indexFound, kept.lcArtists)
        val songs = Songs.list(db)
        check()
        val (progression, playing) = progression(q, mine.mapTo(HashSet()) { it.song.id })
        check()
        val rows = Rows(db, songs, cards, forms, enabled)
        val (library, hits, artists) = libraryAndIndexRows(rows, mine + playing, kept)
        check()
        // LaCuerda's group leads: Ultimate Guitar's artist a word names is no lead, and Enter opens LaCuerda's artist.
        val lead = if (leads && answer.lead == "artist") "song" else answer.lead
        // a link pasted (a UG page's, a YouTube video's) is no query: no hint, no unseen artist, no search sent for it
        val link = isLink(q)
        val youtube = if (link) null else youtubeVideos(q, mine, kept, songs)
        val video = (youtube?.get("videos") as? JsonArray)?.firstOrNull() as? JsonObject
        val names = SongNames.readNames(db, q, songs, video = video?.let { orEmpty(it["title"]) to orEmpty(it["channel"]) })
            ?.let { (artist, title) -> obj("artist" to artist, "title" to title) }
        check()
        val removedRows = removed.map { h ->
            obj("artist" to h.artist, "title" to h.title, "key" to h.key, "removed_at" to h.removedAt) with keyParts(h.key)
        }
        val gtptabs = rows.gtptabs(if ("gtptabs" !in leftOut) kept.gtptabs else emptyList())
        // harptabs.com's songs, a song's harmonica tabs by an artist whose page caracole read, else a tab by its title
        // alone, a possible match; and its artists, as LaCuerda's
        val harptabs = rows.harptabs(kept.harptabs)
        val harptabsArtists = kept.harpArtists.map { rows.harptabsArtist(it) }
        check()
        // gametabs.net's tracks of games, the game as the artist, each with its tabs
        val gametabs = rows.gametabs(kept.gametabs)
        val lacuerda = rows.lacuerda(kept.lacuerda)
        // the artists UG's listings name whose page caracole hasn't read: Read their page on UG (POST /ug/link)
        val directory = kept.directory.map { directoryJson(it) }
        check()
        val lacuerdaArtists = kept.lcArtists.map { a ->
            rows.lacuerdaArtist(a) with obj("gtptabs" to rows.gtptabsSongs(a.artist))
        }
        check()
        val suggest = close.map { suggestion(rows, it) }
        check()
        val gate = if (searchesLacuerda && !link) lacuerdaSearchGate(q, kept) else null
        check()
        // iReal Pro's forum's charts, the composer as the artist, then its threads known by their names alone (`read`
        // false), once its index holds anything (never before: no member, as its mark among looked)
        val ireal = if (Looked.irealRead(db)) obj("ireal" to rows.gtptabs(kept.ireal, page = true) +
                                                      rows.irealThreads(kept.irealThreads)) else obj()
        check()
        return obj(
            "query" to q, "library" to library, "index" to hits, "artists" to artists, "lead" to lead,
            "best" to best(answer.best), "hint" to (if (link) null else kept.hint), "progression" to progression,
            "unseen" to (if (link) null else kept.unseen),
            // the artist and the title the query names, which the request form is filled in with; null for none
            "names" to names, "removed" to removedRows, "gtptabs" to gtptabs,
            "harptabs" to harptabs, "harptabs_artists" to harptabsArtists, "gametabs" to gametabs, "lacuerda" to lacuerda,
            "ug_directory" to directory, "lacuerda_artists" to lacuerdaArtists, "lacuerda_leads" to leads,
            "lacuerda_search" to gate, "youtube" to youtube, "suggest" to suggest,
            "skipped" to skipped.map { it.json() }, "partial" to partial.map { it.json() },
            "looked" to looked.looked(skipped, partial),
        ) with ireal
    }

    /**
     * What the phone holds of the artist [name] names whole, however short ("U2"), for the page of an artist shared to
     * the app: your songs of theirs (`library`), and the catalogues' as an answer's rows (`index`: Ultimate Guitar's
     * [most] most tabbed; `lacuerda` and `harptabs`: all the index holds), each with its song of yours, `sites`, the
     * catalogues that hold any, `songs`, how many there are over all of them, and the search's `hint`. No rows for a
     * name no catalogue has.
     */
    fun theirs(name: String, most: Int = ARTIST_PAGE): JsonObject {
        val q = SearchQuery.of(name)
        val kept = if (Normalize.nameWords(q).isEmpty()) null else indexAnswers(q, Looked(db, enabled).skipped().first.mapTo(HashSet()) { it.source })
        val ug = kept?.indexFound?.artists?.firstOrNull { !it.part && it.score >= SearchLimits.STRONG }
        val mine = Songs.list(db)
        val rows = Rows(db, mine, cards, forms, enabled)
        fun songs(of: List<SiteArtist>?, theirs: (Db, String) -> List<SiteHit>): List<SiteHit> =
            of?.firstOrNull { !it.part && it.score >= SearchLimits.STRONG }?.let { theirs(db, it.slug) }.orEmpty()
        val lacuerda = songs(kept?.lcArtists) { d, slug -> LaCuerda.lacuerdaSongs(d, slug) }
        val harptabs = songs(kept?.harpArtists) { d, path -> SiteSearch.harptabsSongs(d, path) }
        check()
        val index = ug?.let { Search.artistSongs(db, it.artistKey, limit = most).first }.orEmpty()
        val held = HashSet(ug?.let { Search.artistSongKeys(db, it.artistKey) }.orEmpty())
        (lacuerda + harptabs).mapTo(held) { it.titleKey }
        val (library, tabbed) = rows.rows(
            Search.libraryByArtist(mine, q, ug?.artistKey).map { LibraryHit(it, 100.0, "artist") }, index.map { hitJson(db, it) })
        return obj(
            "library" to library, "index" to tabbed, "hint" to kept?.hint,
            "lacuerda" to rows.lacuerda(lacuerda), "harptabs" to rows.harptabs(harptabs), "songs" to held.size,
            "sites" to listOf("ug" to index, "lacuerda" to lacuerda, "harptabs" to harptabs)
                .filter { it.second.isNotEmpty() }.map { it.first },
        )
    }

    /** search_routes._progression: the progression the query types or names (Progressions.read), as the answer's
     * `progression` says it (its key, how it is said, its catalogue name, how many of your songs play it:
     * Progressions.songsWith, the records version-progressions' render keeps), and those songs the words didn't find
     * already ([mine]), the first [LIBRARY_HITS], as your songs read by it (`via` "progression"); null and none for a
     * query that is no progression. */
    private fun progression(q: String, mine: Set<Long>): Pair<JsonObject?, List<LibraryHit>> {
        val wanted = Progressions.read(q) ?: return null to emptyList()
        val playing = Progressions.songsWith(db, wanted)
        val said = obj("key" to wanted.key, "label" to wanted.label, "name" to wanted.name, "songs" to playing.size)
        return said to playing.filter { it.song.id !in mine }.map { LibraryHit(it.song, 100.0, "progression") }
            .take(LIBRARY_HITS)
    }

    /** search_routes._youtube_videos: what the answer says of YouTube's videos for [q] (SearchGate's gate and
     * suggestion, with no request): none for a query the answer reads as an artist's name (SearchGate.namesAnArtist
     * over your songs [mine] and the indexes' answers [kept]), where this phone makes no sheet from a video, or with
     * [youtube] null. Found, each video's `names`: the artist and the title the request form is filled in with once it
     * is picked (SongNames.videoNames, over your [songs]), null where neither it nor the query says both. */
    private fun youtubeVideos(q: String, mine: List<LibraryHit>, kept: IndexAnswers, songs: List<SongRow>): JsonObject? {
        val asked = youtube ?: return null
        val artist = YouTubeGate.namesAnArtist(mine, kept.indexFound, kept.lcArtists, kept.lacuerda)
        val said = YouTubeGate.suggestion(YouTubeGate.gate(config, db, q, artist, now, asked.routeWhy), q) ?: return null
        val videos = said["videos"] as? JsonArray ?: return said
        return said with obj("videos" to videos.map { v ->
            val video = v as JsonObject
            val named = SongNames.videoNames(db, q, orEmpty(video["title"]), orEmpty(video["channel"]), songs)
            video with obj("names" to named?.let { (artist, title) -> obj("artist" to artist, "title" to title) })
        })
    }

    /** Python's `str(v or "")` of a JSON value: a video's title or channel as _names_json hands it to read_names (the
     * suggestion's are strings already, "" for none: SearchGate.suggestion's). */
    private fun orEmpty(v: JsonElement?): String = when {
        v == null || v is JsonNull -> ""
        v is JsonPrimitive && v.isString -> v.content
        else -> Videos.shown(v)
    }

    /** search_routes._lacuerda_search_gate: what asking LaCuerda for [q] would be, with no request: null, or its
     * `state`, the `query` and its `key`. LaCuerda's index's answer, [kept], makes it none when it answers well already
     * (LaCuerdaSearch.answersWell). */
    private fun lacuerdaSearchGate(q: String, kept: IndexAnswers): JsonObject? {
        val strong = LaCuerdaSearch.answersWell(kept.lcArtists, kept.lacuerda)
        val said = LaCuerdaSearch.gate(config, db, q, strong, now) ?: return null
        return obj("state" to said.state, "query" to q, "key" to said.key)
    }

    /** search_routes._directory_json: an artist of UG's artist directory, as the pages draw them: their name, their
     * page (`url`, what `POST /ug/link` reads), UG's count of their tabs, the requests reading their page takes at most
     * (`requests`: a list a kind, then one more each further 100 tabs, within a lookup's), their group on the library
     * page (`group_key`), the key /api/artist lists their songs by once read (`artist_key`), and whether the read may go
     * now (`state`, `why`: UgLinks.known's, with no request). */
    private fun directoryJson(d: DirectoryHit): JsonObject {
        val link = UgUrls.readLink(d.url)
        val was = if (link != null) UgLinks.known(config, db, cacheDir, link, now) else null
        val lookup = config.provider("ug").lookupRequests.toLong()
        val requests = maxOf(1L, minOf(lookup, 2L + Math.floorDiv(d.tabs, 100L)))
        return obj(
            "artist_id" to d.artistId, "artist" to d.artist, "url" to d.url, "tabs" to d.tabs, "score" to d.score,
            "artist_key" to d.artistKey, "group_key" to groupKey(d.artist), "requests" to requests,
            "state" to (was?.state ?: "other"), "why" to (was?.why ?: ""),
        )
    }

    /** search_routes._index_answers: those kept, [AnswerCache.SECONDS] old at most, else made now and kept, none of a
     * site [leftOut] (nor of gametabs.net while it is turned off). The artists UG's listings name whose page caracole
     * hasn't read (Search.directoryArtists), never one of the index's artist rows: one such artist is no artist the
     * index can't see, so a search that finds one gives no hint and no `unseen`. */
    private fun indexAnswers(q: String, leftOut: Set<String>): IndexAnswers {
        answers.get(q)?.let { return it }
        val since = answers.era
        val ug = indexHits(q)
        check()
        val directory = Search.directoryArtists(db, q, shown = ug.found.artists.map { it.artistKey })
        check()
        val hint = if (directory.isEmpty()) ug.hint else null
        val unseen = if (directory.isEmpty()) ug.unseen else null
        val gtptabs = if ("gtptabs" !in leftOut) SiteSearch.searchGtptabs(db, q, SITE_HITS) else emptyList()
        check()
        val (harpArtists, harptabs) =
            if ("harptabs" !in leftOut) SiteSearch.searchHarptabs(db, q, songs = SITE_HITS) else emptyList<SiteArtist>() to emptyList()
        check()
        val (lcArtists, lacuerda) =
            if ("lacuerda" !in leftOut) LaCuerda.searchLacuerda(db, q, songs = SITE_HITS) else emptyList<SiteArtist>() to emptyList()
        check()
        val gametabs = if ("gametabs" in enabled) SiteSearch.searchGametabs(db, q, SITE_HITS) else emptyList()
        check()
        val ireal = if ("ireal" in enabled) IRealSearch.searchIreal(db, q, SITE_HITS) else emptyList()
        check()
        val threads = if ("ireal" in enabled) IRealSearch.searchIrealThreads(db, q, charts = ireal) else emptyList()
        check()
        return IndexAnswers(ug.found, ug.index, ug.artists, hint, unseen, gtptabs, harpArtists, harptabs,
                            lcArtists, lacuerda, gametabs, directory, ireal, threads).also { answers.put(q, it, since) }
    }

    private class UgHits(val found: IndexFound, val index: List<JsonObject>, val artists: List<JsonObject>,
                         val hint: String?, val unseen: JsonObject?)

    /** search_routes._index_hits: Ultimate Guitar's songs and artists, each artist with their most tabbed songs, as
     * the index's songs are, and the group the library page puts them in; the hint, and what the pages say of an
     * artist the index may not see. */
    private fun indexHits(q: String): UgHits {
        if (indexCount(db) == 0L) return UgHits(IndexFound(), emptyList(), emptyList(), Looked.UG_EMPTY, null)
        val answer = Search.findIndex(db, q, songs = INDEX_HITS)
        val artists = answer.artists.map { a ->
            obj(
                "artist_key" to a.artistKey, "artist" to a.artist, "score" to a.score, "songs" to a.songs,
                "tabs" to a.tabs, "part" to a.part, "group_key" to groupKey(a.artist),
                "top" to a.top.map { hitJson(db, it) },
            )
        }
        val index = answer.songs.map { hitJson(db, it) }
        val hits: List<Any> = answer.songs + answer.artists
        return UgHits(answer, index, artists, Search.bareIdHint(q, hits), Search.bareIdUnseen(q, hits))
    }

    /** search_routes._suggested: the artists and songs spelled close to [q] beside the indexes' answers, looked for
     * once and kept with them. */
    private fun suggested(q: String, kept: IndexAnswers, leftOut: Set<String>): List<Suggestion> {
        kept.close?.let { return it }
        val sites: List<Any> = kept.lcArtists + kept.lacuerda + kept.gtptabs + kept.harpArtists + kept.harptabs
        return Suggest.suggestions(
            db, q, kept.indexFound, sites, lacuerda = "lacuerda" !in leftOut, harptabs = "harptabs" !in leftOut,
            gtptabs = "gtptabs" !in leftOut,
        ).also { kept.close = it }
    }

    /** search_routes._library_and_index_rows: your songs' rows, the index's songs' and its artists': the artists' most
     * tabbed songs are the index's songs too, each with its song of yours, and an artist's songs on gtptabs.com
     * counted. */
    private fun libraryAndIndexRows(rows: Rows, mine: List<LibraryHit>, kept: IndexAnswers):
        Triple<List<JsonObject>, List<JsonObject>, List<JsonObject>> {
        val tops = kept.artists.flatMap { (it["top"] as JsonArray).map { t -> t as JsonObject } }
        val (library, all) = rows.rows(mine, kept.index + tops)
        val owned = all.subList(kept.index.size, all.size).iterator()
        val artists = kept.artists.map { a ->
            a with obj("top" to (a["top"] as JsonArray).map { owned.next() }, "gtptabs" to rows.gtptabsSongs(a.text("artist")))
        }
        return Triple(library, all.subList(0, kept.index.size), artists)
    }

    /** search_routes._best_json: a song of yours by its id, an Ultimate Guitar song by its keys; null for none. */
    private fun best(best: Any?): JsonObject? = when (best) {
        null -> null
        is LibraryHit -> obj("library" to best.song.id)
        is IndexHit -> obj("ug" to "${best.artistKey}/${best.songKey}")
        else -> throw IllegalArgumentException("not a hit: $best")
    }

    /** search_routes._suggestion_json: a suggestion as the pages draw it: the artist's band (their site, name, songs
     * there, group, and what /api/artist takes of them); a song's, its title too, the song on each index that has it
     * (`song`, each as the search's rows of that site are) and, for a song of yours, its row as your songs' are. */
    private fun suggestion(rows: Rows, s: Suggestion): JsonObject {
        val said = obj(
            "source" to s.source, "artist" to s.artist, (SUGGESTED_KEY[s.source] ?: "key") to s.key, "songs" to s.songs,
            "group_key" to groupKey(s.artist),
        )
        if (s.title.isEmpty()) return said
        val found = LinkedHashMap<String, JsonObject>()
        for (h in s.hits) {
            val source = if (h is IndexHit) "ug" else (h as SiteHit).source
            if (source in found) continue
            found[source] = when {
                h is IndexHit -> rows.rows(emptyList(), listOf(hitJson(db, h))).second[0]
                source == "lacuerda" -> rows.lacuerda(listOf(h as SiteHit))[0]
                source == "gtptabs" -> rows.gtptabs(listOf(h as SiteHit))[0]
                else -> rows.harptabs(listOf(h as SiteHit))[0]
            }
        }
        val yours = found.values.firstNotNullOfOrNull { songOf(it) }
        val song = rows.songs.firstOrNull { it.id == yours }
        val library = song?.let { rows.rows(listOf(LibraryHit(it, 100.0, "title")), emptyList()).first[0] }
        return said with obj("title" to s.title, "song" to found, "library" to (library ?: JsonNull))
    }

    private companion object {
        /** search_routes._is_link: a query that is a UG link (ug_urls.read_link) or a YouTube video's
         * (youtube_urls.video_id_from_url), which the pages read as no query. */
        fun isLink(q: String): Boolean = UgUrls.readLink(q) != null || OverrideUrls.videoIdFromUrl(q) != null

        /** search_routes.SUGGESTED_KEY: what /api/artist takes of each site's artist. */
        val SUGGESTED_KEY = mapOf("ug" to "artist_key", "lacuerda" to "slug", "harptabs" to "path")
    }
}
