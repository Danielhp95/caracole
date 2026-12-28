package io.github.danielhp95.caracole.server.jobs

import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.ug.UgLink
import io.github.danielhp95.caracole.core.ug.UgUrls
import kotlinx.serialization.json.JsonObject
import java.math.BigDecimal
import java.math.RoundingMode

/** One of a job's commands: its step's [label] and its command line after `caracole` ([args]), as web/jobs.py's Step
 * spells it (JobCommands' builders). */
data class Command(val label: String, val args: List<String>)

/** What runs a command line on the phone, in-process: it throws when the step failed ([CommandExit] for an exit
 * status of its own, else 1), as caracole exits non-zero, its message the command's `error:` line. */
fun interface CommandRunner {
    suspend fun run(args: List<String>, context: JobContext)
}

/** The phone's runners, by a command line's first word (`get`, `versions`, `lacuerda`, `harptabs`…). */
class Commands(val runners: Map<String, CommandRunner>) {
    fun runnerFor(args: List<String>): CommandRunner? = args.firstOrNull()?.let { runners[it] }
}

/** A command that ended as caracole exits with [code] (2 for a refusal, say), [message] its `error:` line; an empty
 * [message] writes none, as typer.Exit(code) with no words (the command said why itself, a warning, say). */
class CommandExit(val code: Int, message: String) : Exception(message)

/**
 * web/jobs.py's command lines and its rules over them, on the phone (vectors/web/queue.jsonl holds both to Python's
 * answers):
 *
 * - the step builders, each a job's commands spelled exactly as caracole serve spells them ([lookupSteps]: `get
 *   --progress … -- ARTIST TITLE`, [versionSteps], [lacuerdaSearchSteps]…);
 * - the stages a job's commands report ([stages]: get.py's [GET_STAGES] for a lookup, Keep it's, a search's, a sheet
 *   from YouTube's, a sync's), as caracole serve's queue makes them;
 * - what a job's commands ask for ([pick]: a lookup's `--ug`, `--tab`, `--lacuerda`, `--harptabs`, `--gametabs`, a
 *   versions' `--choose`, `--keep`, `--keep-more`, `--clear`), whether one looks its song up ([looksUp]), fetches it
 *   ([fetches]) or writes progress lines ([reports]);
 * - the job keys' prefixes, and two rules of the phone's own: [isLookup] (the jobs a long job lets go first,
 *   JobContext.yieldToQueued) and [kindOf] (a job read back from the history, which keeps no kind).
 */
object JobCommands {
    const val LOOKUP = "get"  // the command of a lookup
    const val VERSIONS = "versions"  // a song's version made the one, kept, its versions fetched, or its pin taken out
    const val PEER = "peer"  // a sync with another caracole: `caracole peer take` a push, `peer sync`

    /** get.py's STAGES: a lookup's stages, in order. */
    val GET_STAGES: List<Pair<String, String>> = listOf(
        "song" to "Find the song",
        "match" to "Match on UG's catalogue",
        "sheet" to "Sheet",
        "pdf" to "PDF",
        "lyrics" to "Lyrics",
        "ug" to "UG: versions scored, tab",
        "lacuerda" to "LaCuerda",
        "gtptabs" to "Guitar Pro file from gtptabs",
        "harptabs" to "Harmonica tab from harptabs",
        "gametabs" to "Game music tab from gametabs",
        "pages" to "The library page",
        "songbooks" to "Its songbooks",
    )

    /** Keep it's stages, as `caracole versions --keep --progress` reports them, and `--keep-more`'s. */
    val KEEP_STAGES: List<Pair<String, String>> = listOf(
        "song" to "Find the song",
        "version" to "Version from UG",
        "pdf" to "Version's page",
        "pages" to "The library page",
    )

    /** `caracole lacuerda --search --progress`'s one stage. */
    val SEARCH_STAGES: List<Pair<String, String>> = listOf("search" to "Search LaCuerda")

    /** `caracole youtube --search` and `--video`'s. */
    val YOUTUBE_SEARCH_STAGES: List<Pair<String, String>> = listOf("video" to "Search YouTube",
                                                                    "thumbnail" to "Thumbnail")

    /** `caracole ug --link --progress`'s (jobs.UG_LINK_STAGES): a UG link pasted into the search box read, its tab
     * page, then its artist's page; an artist's link, the second alone. */
    val UG_LINK_STAGES: List<Pair<String, String>> = listOf("tab" to "Tab page", "artist" to "Artist page")

    /** youtube_sheet.py's STAGES, `caracole youtube --sheet --progress`'s (caracole serve's alone). */
    val YOUTUBE_SHEET_STAGES: List<Pair<String, String>> = listOf(
        "song" to "Find the song",
        "audio" to "Audio from YouTube",
        "lyrics" to "Lyrics",
        "vocals" to "Where the singing is",
        "words" to "Transcribing the lyrics",
        "chords" to "Chords from the audio",
        "pdf" to "PDF",
        "pages" to "The library page",
    )

    /** transcribe_job.py's STAGES, `caracole transcribe --progress`'s (caracole serve's alone). */
    val TRANSCRIBE_STAGES: List<Pair<String, String>> = listOf(
        "song" to "Find the song",
        "vocals" to "Where the singing is",
        "words" to "Transcribing the lyrics",
        "chords" to "Chords from the audio",
        "pdf" to "PDF",
        "pages" to "The library page",
    )

    /** audio_sheet.py's STAGES, `caracole audio --progress`'s (caracole serve's alone: the phone runs no models). */
    val AUDIO_SHEET_STAGES: List<Pair<String, String>> = listOf(
        "song" to "Find the song",
        "audio" to "Your audio file",
        "lyrics" to "Lyrics",
        "vocals" to "Where the singing is",
        "words" to "Transcribing the lyrics",
        "chords" to "Chords from the audio",
        "pdf" to "PDF",
        "pages" to "The library page",
    )

    /** `caracole peer take --progress`'s stages, a push another caracole sent taken here. */
    val PEER_TAKE_STAGES: List<Pair<String, String>> = listOf(
        "check" to "What changed since compared",
        "take" to "Taking what they wrote",
        "render" to "Rendering what was taken",
        "agree" to "Noting where the libraries agree",
    )

    /** `caracole peer sync --progress`'s. */
    val PEER_SYNC_STAGES: List<Pair<String, String>> = listOf(
        "compare" to "Comparing",
        "take" to "Taking what they wrote",
        "give" to "Giving what we wrote",
        "agree" to "Noting where the libraries agree",
        "index" to "Updating the site catalogues",
    )

    /** `caracole peer import --progress`'s (commands/peer.py's PEER_IMPORT_STAGES), a file staged by caracole serve
     * synced with. */
    val PEER_IMPORT_STAGES: List<Pair<String, String>> = listOf(
        "check" to "Reading the file",
        "take" to "Taking what they wrote",
        "render" to "Rendering what was taken",
        "agree" to "Noting where the libraries agree",
        "index" to "Merging the site catalogues",
    )

    /** `caracole index merge --delete --progress -- FILE`'s, the index pages another caracole's lookups read. */
    val INDEX_MERGE_COMMAND: List<String> = listOf("index", "merge")
    val INDEX_MERGE_STAGES: List<Pair<String, String>> = listOf("merge" to "Merging the other caracole's catalogue pages")

    /** lyrics_pick.py's STAGES, `caracole lyrics --record --progress`'s (caracole serve's alone: lyrics are searched
     * and picked on the computer, for now). */
    val LYRICS_PICK_STAGES: List<Pair<String, String>> = listOf(
        "song" to "Find the song",
        "lyrics" to "Lyrics",
        "chords" to "Chords from the audio",
        "pdf" to "PDF",
        "pages" to "The library page",
    )

    // The job keys' prefixes, what follows each a song's or a query's key.
    const val REMOVING = "remove:"  // a removal's: never joins the song's add or fetch
    const val EXPORTING = "export:"  // Make this my version's: the song's key and the version, then MINE
    const val MINE = ":mine"
    const val READING = "harmonica:"  // a harmonica tab's reading pinned: the song's key, the tab, the reading, MINE
    const val LACUERDA_ARTIST = "lacuerda-artist:"  // a LaCuerda artist page's read: the page's slug after it
    const val LACUERDA_SEARCH = "lacuerda-search:"  // a query of LaCuerda's search: the query's key after it
    const val HARPTABS_ARTIST = "harptabs-artist:"  // a harptabs.com artist page's read: the page's path after it
    const val YOUTUBE_SEARCH = "youtube-search:"  // a video suggested for a search
    const val UG_LINK = "ug-link:"  // a UG link pasted into the search box read: the page's address after it
    const val YOUTUBE_SHEET = "youtube:"  // a sheet from a YouTube video: the song's identity key after it
    const val TRANSCRIBE = "transcribe:"  // lyrics transcribed from a song's audio: the song's identity key after it
    const val AUDIO_SHEET = "audio:"  // a sheet from an audio file you gave: the song's identity key after it
    const val AUDIO_KEEP = "audio-keep:"  // a file kept as the song's recording, no sheet made: the song's key after it
    const val AUDIO_REMOVE = "audio-remove:"  // a song's recording let go of: the song's key after it
    const val LYRICS_SEARCH = "lyrics-search:"  // a song's lyrics searched under a name: the song's key after it
    const val LYRICS_PICK = "lyrics:"  // a record of a song's kept lyrics search picked: the song's key after it
    const val LYRICS_CLEAR = "lyrics-clear:"  // the record picked for a song's lyrics taken back: the song's key
                                              // after it
    const val INDEX_MERGE = "index-merge:"  // an index export's merge
    const val SYNCING = "sync:"  // a sync's (sync_routes.SYNCING): the address it syncs with after it
    const val IMPORTING = "import:"  // a file's import (sync_routes.IMPORTING): the staged file's id after it
    const val SONGBOOK = "songbook\u001f"  // a songbook's change (web/songbooks.py's KEY)

    /** What a site's index reads, a search's suggestion, and a song's lyrics searched: jobs of no song's. */
    val INDEX_READS: List<String> =
        listOf(LACUERDA_ARTIST, LACUERDA_SEARCH, HARPTABS_ARTIST, YOUTUBE_SEARCH, UG_LINK, LYRICS_SEARCH)

    // --- the builders -------------------------------------------------------------------------------------------

    /** `caracole add`, as you'd type it; `--` ends the options, so a name may start with "-". */
    fun addSteps(artist: String, title: String, album: String? = null, durationMs: Long? = null,
                 lacuerda: String? = null): List<Command> {
        val args = mutableListOf("add")
        if (!album.isNullOrEmpty()) args += "--album=$album"
        if (durationMs != null) args += "--duration=${formatDuration(durationMs)}"
        if (!lacuerda.isNullOrEmpty()) args += "--lacuerda=$lacuerda"
        return listOf(Command("Adding to the library", args + listOf("--", artist, title)))
    }

    /** Fetch one song now: match it (offline), fetch it from UG, render its PDF (offline). */
    fun fetchSteps(display: String): List<Command> = listOf(
        Command("Matching", listOf("match")),
        Command("Fetching from UG", listOf("fetch", "--song=$display")),
        Command("Making the PDF", listOf("render", "--song=$display")),
    )

    /** jobs.audio_sheet_steps: a song's auto sheet from an audio file uploaded now, `caracole audio --progress`, one
     * process for every stage (audio_sheet.py's STAGES); [upload] the staged upload's 16-hex id, never a path; null,
     * from the recording the song has (`--linked`). */
    fun audioSheetSteps(display: String, upload: String? = null): List<Command> {
        val of = if (upload != null) "--upload=$upload" else "--linked"
        return listOf(Command("Making the sheet", listOf("audio", "--progress", of, "--song=$display")))
    }

    /** jobs.audio_keep_steps: an uploaded audio file kept as the song's recording, no sheet made of it. */
    fun audioKeepSteps(display: String, upload: String): List<Command> =
        listOf(Command("Keeping the recording", listOf("audio", "--only-keep", "--upload=$upload", "--song=$display")))

    /** jobs.audio_remove_steps: the song's recording let go of. */
    fun audioRemoveSteps(display: String): List<Command> =
        listOf(Command("Removing the recording", listOf("audio", "--remove", "--song=$display")))

    /** jobs.youtube_search_steps: YouTube's first video for a query, suggested beside the search's results, `caracole
     * youtube --search=<query> --progress`, one yt-dlp run and its thumbnail. */
    fun youtubeSearchSteps(query: String): List<Command> =
        listOf(Command("Searching YouTube", listOf("youtube", "--search=$query", "--progress")))

    /** jobs.youtube_video_steps: a video pasted into the library page's search box read now, `caracole youtube
     * --video --progress`, one yt-dlp run with no download, and its thumbnail. */
    fun youtubeVideoSteps(videoId: String): List<Command> =
        listOf(Command("Reading the video", listOf("youtube", "--video=$videoId", "--progress")))

    /** jobs.youtube_sheet_steps: a song's auto sheet from a YouTube video now, `caracole youtube --sheet --progress`,
     * one process for every stage; [url] the video's plain address. */
    fun youtubeSheetSteps(display: String, url: String): List<Command> =
        listOf(Command("Making the sheet", listOf("youtube", "--sheet", "--progress", "--url=$url", "--song=$display")))

    /** Look one song up now: `caracole get --progress`, one process for every stage (get.py). */
    fun lookupSteps(artist: String, title: String, album: String? = null, durationMs: Long? = null,
                    ug: String? = null, tab: String? = null, lacuerda: String? = null, harptabs: String? = null,
                    gametabs: String? = null, songbooks: Boolean = true, ireal: String? = null): List<Command> {
        val args = mutableListOf(LOOKUP, "--progress")
        if (!songbooks) args += "--no-songbooks"  // Get the missing songs makes the songbook once, after them all
        if (!album.isNullOrEmpty()) args += "--album=$album"
        if (durationMs != null) args += "--duration=${formatDuration(durationMs)}"
        if (!ug.isNullOrEmpty()) args += "--ug=$ug"
        if (!tab.isNullOrEmpty()) args += "--tab=$tab"
        if (!lacuerda.isNullOrEmpty()) args += "--lacuerda=$lacuerda"
        if (!harptabs.isNullOrEmpty()) args += "--harptabs=$harptabs"
        if (!gametabs.isNullOrEmpty()) args += "--gametabs=$gametabs"
        if (!ireal.isNullOrEmpty()) args += "--ireal=$ireal"
        return listOf(Command("Fetching", args + listOf("--", artist, title)))
    }

    /** `caracole versions --progress`: the tab [choose] made the song's sheet (`--choose`, a lookup's stages), the tab
     * [keep] kept beside it, the versions not kept yet kept ([keepMore]), or, with none, the song's `[pin]` taken out
     * and the song looked up again (`--clear`). The song is its artist and title as two words. */
    fun versionSteps(artist: String, title: String, keep: String? = null, choose: String? = null,
                     keepMore: Boolean = false): List<Command> = listOf(when {
        choose != null -> Command("Making it the one",
                                  listOf(VERSIONS, "--choose=$choose", "--progress", "--", artist, title))
        keep != null -> Command("Fetching the version from UG",
                                listOf(VERSIONS, "--keep=$keep", "--progress", "--", artist, title))
        keepMore -> Command("Fetching versions from UG",
                            listOf(VERSIONS, "--keep-more", "--progress", "--", artist, title))
        else -> Command("Going back to our pick", listOf(VERSIONS, "--clear", "--progress", "--", artist, title))
    })

    /** Read a LaCuerda artist's page into its index now: `caracole lacuerda --artist`, one request. */
    fun lacuerdaArtistSteps(slug: String, name: String): List<Command> =
        listOf(Command("Reading $name's page on LaCuerda", listOf("lacuerda", "--artist=$slug")))

    /** Ask LaCuerda's search for a query's songs now: `caracole lacuerda --search --progress`, one request; [auto],
     * sent by the page by itself (`--auto`). */
    fun lacuerdaSearchSteps(query: String, auto: Boolean): List<Command> =
        listOf(Command("Searching LaCuerda",
                       listOf("lacuerda", "--search=$query", "--progress") + if (auto) listOf("--auto") else emptyList()))

    /** Look a song's lyrics up now under [name] ("Artist - Title", the one typed): `caracole lyrics --song --as`,
     * no `--progress` and no stages, its line its last line (jobs.lyrics_search_steps). */
    fun lyricsSearchSteps(display: String, name: String): List<Command> =
        listOf(Command("Looking for lyrics under “$name”", listOf("lyrics", "--song=$display", "--as=$name")))

    /** Make a record of the song's kept lyrics search its lyrics now, and its auto sheet again over them: `caracole
     * lyrics --song --record --progress`, one process for every stage (jobs.lyrics_pick_steps). */
    fun lyricsPickSteps(display: String, record: String): List<Command> =
        listOf(Command("Taking the lyrics", listOf("lyrics", "--song=$display", "--record=$record", "--progress")))

    /** Take the record picked for a song's lyrics back now: `caracole lyrics --song --clear`, no request, no stages
     * (jobs.lyrics_clear_steps). */
    fun lyricsClearSteps(display: String): List<Command> =
        listOf(Command("Clearing the lyrics record you picked", listOf("lyrics", "--song=$display", "--clear")))

    /** Read a harptabs.com artist's page into its index now: `caracole harptabs --artist`, one request. */
    fun harptabsArtistSteps(path: String, name: String): List<Command> =
        listOf(Command("Reading $name's page on harptabs", listOf("harptabs", "--artist=$path")))

    /** Read a UG link pasted into the library page's search box now, its tab page then its artist's page:
     * `caracole ug --link --progress`, at the lookup pace (jobs.ug_link_steps). */
    fun ugLinkSteps(url: String): List<Command> =
        listOf(Command("Reading the page on Ultimate Guitar", listOf("ug", "--link=$url", "--progress")))

    /** `caracole remove --yes`: the page asked already, and showed what goes. */
    fun removeSteps(display: String): List<Command> =
        listOf(Command("Removing from the library", listOf("remove", "--yes", "--", display)))

    /** Answer a song's review as `caracole review` does, with no question: [pick] (a candidate's ARTIST/SONG), with
     * [drop] Drop the review (`[no_review]`), or, without either, none of the candidates [seen]. */
    fun reviewSteps(display: String, pick: String? = null, seen: List<String> = emptyList(),
                    drop: Boolean = false): List<Command> {
        val answer = when {
            drop -> listOf("--drop")
            pick != null -> listOf("--pick=$pick")
            else -> listOf("--none") + seen.map { "--seen=$it" }
        }
        return listOf(Command("Noting your answer in overrides.toml", listOf("review", "--song=$display") + answer))
    }

    /** get.py's PROGRESS_PREFIX: a line of `caracole get --progress` (and the other commands' `--progress`). */
    const val PROGRESS_PREFIX = "caracole-progress: "

    /** get.py's progress_line: a progress event as a line a command with `--progress` prints, `json.dumps(event,
     * ensure_ascii=False, separators=(",", ":"))` after [PROGRESS_PREFIX]. */
    fun progressLine(event: JsonObject): String = PROGRESS_PREFIX + PyJson.dumps(event, compact = true)

    /** `round(seconds, 3)`, Python's: the double's exact value rounded half to even at the third decimal, then the
     * double nearest that (a NaN or an infinity as it is). */
    fun round3(seconds: Double): Double =
        if (!seconds.isFinite()) seconds else BigDecimal(seconds).setScale(3, RoundingMode.HALF_EVEN).toDouble()

    /** wanted.py's format_duration: `m:ss`, or `h:mm:ss` from an hour up, rounded to the nearest second. */
    fun formatDuration(durationMs: Long): String {
        val seconds = Math.floorDiv(durationMs + 500L, 1000L)
        val hours = Math.floorDiv(seconds, 3600L)
        val rest = Math.floorMod(seconds, 3600L)
        val minutes = rest / 60
        val secs = rest % 60
        return if (hours != 0L) "$hours:${two(minutes)}:${two(secs)}" else "$minutes:${two(secs)}"
    }

    private fun two(n: Long): String = if (n < 10) "0$n" else "$n"

    // --- the rules ----------------------------------------------------------------------------------------------

    /** A command line's options: what comes before its `--`, if any. */
    fun options(args: List<String>): List<String> = args.indexOf("--").let { if (it >= 0) args.subList(0, it) else args }

    private fun first(args: List<String>): String? = args.firstOrNull()

    /** Whether a command is a lookup of its song: `caracole get`, or `caracole versions --choose` or `--clear`, which
     * run one. */
    fun looksUp(args: List<String>): Boolean = first(args) == LOOKUP ||
        (first(args) == VERSIONS && options(args).any { it == "--clear" || it.startsWith("--choose=") })

    /** Whether a job of [commands] looks its song up or fetches it (`caracole fetch`): Keep it and Fetch them do
     * neither. */
    fun fetches(commands: List<List<String>>): Boolean = commands.any { looksUp(it) || first(it) == "fetch" }

    /** Whether a command writes `caracole get --progress` lines: a lookup, `caracole versions --progress`, `lacuerda
     * --search --progress`, `youtube … --progress`, `peer … --progress` or `index merge --progress`. */
    fun reports(args: List<String>): Boolean = first(args) == LOOKUP ||
        (first(args) in listOf(VERSIONS, "lacuerda", "youtube", PEER, "ug", "transcribe", "audio", "lyrics") &&
         "--progress" in options(args)) ||
        (args.take(2) == INDEX_MERGE_COMMAND && "--progress" in options(args))

    /** Whether a command is a query of LaCuerda's search. */
    fun searches(args: List<String>): Boolean = first(args) == "lacuerda" && args.any { it.startsWith("--search=") }

    /** Whether a command reads a UG link (`caracole ug --link`). */
    fun readsUgLink(args: List<String>): Boolean = first(args) == "ug" && args.any { it.startsWith("--link=") }

    /** Whether a command makes a song's sheet from a YouTube video (`caracole youtube --sheet`). */
    fun sheetsFromYoutube(args: List<String>): Boolean = first(args) == "youtube" && "--sheet" in args

    /** The video a sheet from YouTube among [commands] was given (`youtube --sheet --url=<video>`), null for none. */
    fun video(commands: List<List<String>>): String? =
        commands.filter(::sheetsFromYoutube).firstNotNullOfOrNull { args ->
            options(args).firstOrNull { it.startsWith("--url=") }?.removePrefix("--url=")
        }

    /** Whether [commands] make a sheet from YouTube with no video named: the phone's automatic pass's job
     * (YouTubeAuto.spec), or Try again of one. The computer queues none (every `youtube --sheet` of caracole serve's
     * names its video), so this is the phone's rule alone: a video the owner gives is never answered by such a job
     * (JobQueue.submitLocked). */
    fun namesNoVideo(commands: List<List<String>>): Boolean =
        commands.any { sheetsFromYoutube(it) && video(listOf(it)) == null }

    /** Whether a command transcribes a song's lyrics from its audio (`caracole transcribe`). */
    fun transcribes(args: List<String>): Boolean = first(args) == "transcribe"

    /** Whether a command makes a song's sheet from its audio (`caracole audio`, neither `--only-keep` nor
     * `--remove`). */
    fun sheetsFromAudio(args: List<String>): Boolean =
        first(args) == "audio" && "--only-keep" !in args && "--remove" !in args

    /** jobs.uploads_named: the staged uploads (AudioStore's ids) the waiting and running jobs of [jobs] name
     * (`--upload=`), which an upload never lets go of. */
    fun uploadsNamed(jobs: List<Job>): Set<String> = jobs.filter { it.active }.flatMap { it.steps }
        .filter { first(it.args) == "audio" }.flatMap { it.args }.filter { it.startsWith("--upload=") }
        .mapTo(HashSet()) { it.removePrefix("--upload=") }

    /** jobs._picks_lyrics: whether a command makes a record of a song's kept lyrics search its lyrics (`caracole
     * lyrics --pick` or `--record`). */
    fun picksLyrics(args: List<String>): Boolean =
        first(args) == "lyrics" && options(args).any { it.startsWith("--pick=") || it.startsWith("--record=") }

    /** Whether a command searches a song's lyrics under a name (`caracole lyrics --as`): a lookup, the lane's on the
     * computer (jobs._in_the_lane). */
    private fun searchesLyrics(args: List<String>): Boolean =
        first(args) == "lyrics" && options(args).any { it.startsWith("--as=") }

    private fun peerStages(args: List<String>): List<Pair<String, String>> {
        if (args.take(2) == INDEX_MERGE_COMMAND && "--progress" in options(args)) return INDEX_MERGE_STAGES
        if (first(args) != PEER || "--progress" !in options(args)) return emptyList()
        return when (args.getOrNull(1)) {
            "take" -> PEER_TAKE_STAGES
            "sync" -> PEER_SYNC_STAGES
            "import" -> PEER_IMPORT_STAGES
            else -> emptyList()
        }
    }

    /** jobs._ug_link_stages: a command's stages when it reads a UG link (`caracole ug --link`): a tab's both, an
     * artist's its lists alone. */
    private fun ugLinkStages(args: List<String>): List<Pair<String, String>> {
        if (first(args) != "ug") return emptyList()
        val link = args.firstOrNull { it.startsWith("--link=") }?.let { UgUrls.readLink(it.removePrefix("--link=")) }
            ?: return emptyList()
        return if (link.kind == UgLink.TAB) UG_LINK_STAGES else UG_LINK_STAGES.drop(1)
    }

    /** The song's identity key in a job's key: a removal's, a sheet from YouTube's, a transcription's, a sheet from
     * an audio file's, a recording's kept or removed, a lyrics pick's and a lyrics clear's have theirs after a prefix;
     * a lyrics search's is kept whole, a job of no song's (jobs.song_key_of). */
    fun songKeyOf(jobKey: String): String =
        listOf(REMOVING, YOUTUBE_SHEET, TRANSCRIBE, AUDIO_SHEET, AUDIO_KEEP, AUDIO_REMOVE, LYRICS_PICK, LYRICS_CLEAR)
            .fold(jobKey, String::removePrefix)

    /** The song a job is about, as the lane sees it (jobs.song_of_job): [songKeyOf]'s, and the song's own changes,
     * Make this my version's and a harmonica tab's reading's, their song's identity key after their prefix up to its
     * first ":", and a lyrics search's; any other job's key whole (no song's). A yield passes over a lookup of the
     * running job's song by it (JobQueue): a song never has two jobs running. */
    fun songOfJob(jobKey: String): String {
        for (prefix in listOf(EXPORTING, READING)) {
            if (jobKey.startsWith(prefix)) return jobKey.removePrefix(prefix).substringBefore(':')
        }
        return songKeyOf(jobKey.removePrefix(LYRICS_SEARCH))
    }

    private val PICKED_BY_LOOKUP = listOf("--ug=", "--tab=", "--lacuerda=", "--harptabs=", "--gametabs=", "--ireal=")

    /** The Ultimate Guitar song and tab, the LaCuerda song, the harptabs.com tab and the gametabs.net tab a lookup was
     * given, and what a `caracole versions` does (`--choose`, `--keep`, `--keep-more`, `--clear`), if any. */
    fun pick(commands: List<List<String>>): List<String> {
        val picked = mutableListOf<String>()
        for (args in commands) {
            val options = options(args)
            if (first(args) == LOOKUP) {
                picked += options.filter { arg -> PICKED_BY_LOOKUP.any { arg.startsWith(it) } }
            } else if (first(args) == VERSIONS) {
                picked += options.filter {
                    it.startsWith("--choose=") || it.startsWith("--keep=") || it == "--clear" || it == "--keep-more"
                }
            }
        }
        return picked
    }

    /** A job's stages, all waiting, as (name, label): a lookup's, then Keep it's it hasn't, a search of LaCuerda's, a
     * sheet from a YouTube video's, a sync's with another caracole and a UG link's read; none for other commands. */
    fun stages(commands: List<List<String>>): List<Pair<String, String>> {
        val names = LinkedHashMap<String, String>()  // as Python's dict: an update keeps a name where it was
        if (commands.any(::looksUp)) GET_STAGES.forEach { (name, label) -> names[name] = label }
        if (commands.any(::searches)) SEARCH_STAGES.forEach { (name, label) -> names[name] = label }
        if (commands.any { args -> first(args) == "youtube" &&
                               args.any { it.startsWith("--search=") || it.startsWith("--video=") } }) {
            YOUTUBE_SEARCH_STAGES.forEach { (name, label) -> names[name] = label }
        }
        if (commands.any { first(it) == VERSIONS && !looksUp(it) }) {
            KEEP_STAGES.forEach { (name, label) -> names.putIfAbsent(name, label) }
        }
        if (commands.any(::sheetsFromYoutube)) YOUTUBE_SHEET_STAGES.forEach { (name, label) -> names.putIfAbsent(name, label) }
        if (commands.any(::transcribes)) TRANSCRIBE_STAGES.forEach { (name, label) -> names.putIfAbsent(name, label) }
        if (commands.any(::sheetsFromAudio)) AUDIO_SHEET_STAGES.forEach { (name, label) -> names.putIfAbsent(name, label) }
        if (commands.any(::picksLyrics)) LYRICS_PICK_STAGES.forEach { (name, label) -> names.putIfAbsent(name, label) }
        for (args in commands) {
            peerStages(args).forEach { (name, label) -> names.putIfAbsent(name, label) }
            ugLinkStages(args).forEach { (name, label) -> names.putIfAbsent(name, label) }
        }
        return names.map { (name, label) -> name to label }
    }

    /**
     * Whether a command is an interactive lookup (AGENTS.md's): `caracole get`, `versions` (keep, keep more, choose,
     * clear), `lacuerda --artist` or `--search`, `harptabs --artist`, `ug --link`, `lyrics --as`: the jobs of the
     * lookup kinds (song, versions, lacuerda-artist, lacuerda-search, harptabs-artist, ug-link, lyrics-search) a long
     * job of the phone's own lets go first (JobContext.yieldToQueued).
     */
    fun isLookup(args: List<String>): Boolean = when (first(args)) {
        LOOKUP, VERSIONS -> true
        "lacuerda" -> args.any { it.startsWith("--artist=") || it.startsWith("--search=") }
        "harptabs" -> args.any { it.startsWith("--artist=") }
        "ug" -> readsUgLink(args)
        "lyrics" -> searchesLyrics(args)
        else -> false
    }

    /**
     * The kind (JobSpec.kind) of a job read back from the history, which keeps none (history.py's format 1) for a job
     * of commands: by its key, as jobs_routes.view tells them apart (a removal, an export, a songbook's change, a
     * site's index read, a lyrics search, a sync), or a kind of the phone's own by its key's prefix ([phoneKinds], each
     * prefix's kind, PhoneKinds': the render job's `render:`…), else by its first command (`versions`, `review`); an
     * add the phone ran itself (no command, an `add` stage) is "add"; any other a song's ("song"), a lyrics pick's too.
     */
    fun kindOf(key: String, commands: List<List<String>>, stageNames: List<String>,
               phoneKinds: Map<String, String> = PhoneKinds.ALL.values.associate { it.key to it.kind }): String = when {
        key.startsWith(REMOVING) -> "remove"
        key.startsWith(EXPORTING) -> "export"
        key.startsWith(READING) -> "harmonica"
        key.startsWith(SONGBOOK) -> "songbook"
        key.startsWith(LACUERDA_SEARCH) -> "lacuerda-search"
        key.startsWith(LACUERDA_ARTIST) -> "lacuerda-artist"
        key.startsWith(HARPTABS_ARTIST) -> "harptabs-artist"
        key.startsWith(YOUTUBE_SEARCH) -> "youtube-search"
        key.startsWith(UG_LINK) -> "ug-link"
        key.startsWith(LYRICS_SEARCH) -> "lyrics-search"  // no song's, as the other index reads; a pick is a song's
        key.startsWith(YOUTUBE_SHEET) -> "youtube"
        key.startsWith(INDEX_MERGE) -> "index-merge"
        key.startsWith(SYNCING) || key.startsWith(IMPORTING) -> "sync"
        key == "index" -> "index"
        phoneKinds.keys.any { key.startsWith(it) } -> phoneKinds.entries.first { key.startsWith(it.key) }.value
        commands.isEmpty() && "add" in stageNames -> "add"
        commands.firstOrNull()?.firstOrNull() == VERSIONS -> "versions"
        commands.firstOrNull()?.firstOrNull() == "review" -> "review"
        else -> "song"
    }
}
