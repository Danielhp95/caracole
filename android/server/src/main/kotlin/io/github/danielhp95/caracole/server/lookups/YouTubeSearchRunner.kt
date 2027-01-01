package io.github.danielhp95.caracole.server.lookups

import io.github.danielhp95.caracole.core.index.Stamps
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.youtube.Records
import io.github.danielhp95.caracole.core.youtube.SearchGate
import io.github.danielhp95.caracole.core.youtube.Videos
import io.github.danielhp95.caracole.core.youtube.YouTubeData
import io.github.danielhp95.caracole.core.youtube.YouTubeEngine
import io.github.danielhp95.caracole.server.PhoneParts
import io.github.danielhp95.caracole.server.jobs.CommandExit
import io.github.danielhp95.caracole.server.jobs.CommandRunner
import io.github.danielhp95.caracole.server.jobs.JobContext
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

/**
 * `caracole youtube --search=QUERY [--progress]` on the phone (commands/youtube.py's `_search` and `_thumbnails`,
 * youtube_search.py's `gate`, `search` and `fetch_thumbnail`): YouTube's first videos for a query of the library page's
 * search (youtube.json's `search.results`) and their thumbnails, a job of no song's the page follows, then searches
 * again (a row fills the request form and sends nothing). Its stages `video` and `thumbnail` (with `--progress`), its
 * words youtube.json's `search_cmd` and `video_cmd` (the computer's constants), a line a video found, then its last
 * line beginning "Searched: ", "Nothing found: " or "Not searched: ".
 *
 * - The query's words joined by one space; one of no word, or a phone that makes no sheet from a video ([routeWhy]:
 *   Phone.youtubeProblem, its own words), is not searched, nothing asked.
 * - The gate first ([SearchGate.gate], with no request): searched within 30 days (`found`, or `none`), said with
 *   nothing asked; else not searched while YouTube cools down, the hour's 20 (shared with the pasted videos' reads)
 *   are spent, or it or three searches failed within the hour. It goes on any network: it was asked for now.
 * - One yt-dlp run ([YouTubeAsk.ask]: a budget of 1, its run named `youtube-search:<time>` so the hour's 20 count it,
 *   the ladder of errors `--video`'s shares): its videos that aren't live, recorded under `youtube-search:<key>` with
 *   the query (or none: nothing found), the key's failure of the hour forgotten.
 * - Their thumbnails, right after ([YouTubeAsk.thumbnails]), noted on the query's record.
 *
 * It exits 0 but for a caller that lets a phone with no yt-dlp through (exit 1, the sheet's words).
 * vectors/youtube/search_cmd.jsonl holds it to the computer's (YouTubeSearchReplay).
 */
class YouTubeSearchRunner(
    val parts: PhoneParts,
    private val engine: YouTubeEngine?,
    private val routeWhy: () -> String? = { if (engine == null) YouTubeSheetRunner.NO_YTDLP else engine.ready() },
) : CommandRunner {
    override suspend fun run(args: List<String>, context: JobContext) {
        val line = LookupJobs.line(args, setOf("--search"))
        for (name in line.options.keys) {
            if (name !in KNOWN) throw CommandExit(2, "No such option: $name")
        }
        val query = line.options["--search"] ?: throw CommandExit(2, "Missing option '--search'.")
        Job(context, "--progress" in line.options, Py.split(query).joinToString(" ")).run()
    }

    private inner class Job(val context: JobContext, progress: Boolean, val query: String) {
        val key = SearchGate.queryKey(query)
        val asking = YouTubeAsk(parts, context, progress, LookupJobs.now(parts))
        val shown = YouTubeData.fillAll(words("quoted"), mapOf("query" to query))

        fun run() {
            if (key.isEmpty()) return asking.end(NOT_SEARCHED + fill("no_word", "query" to shown))
            routeWhy()?.let { return asking.end(NOT_SEARCHED + fill("no_sheets_here", "problem" to it)) }
            asking.say(YouTubeAsk.VIDEO_STAGE, "running", YouTubeAsk.words("asking"))
            val config = parts.config()
            val now = asking.now
            val said = parts.database.read { db -> SearchGate.gate(config, db, query, false, now) }
            said?.asked?.let { asked ->
                val videos = SearchGate.videosOf(asked)
                if (videos.isEmpty()) return asking.end(fill("none_lately", "query" to shown), "done")
                asking.say(YouTubeAsk.VIDEO_STAGE, "done", count(videos.size))
                return said(videos)
            }
            if (said == null || said.state != AUTO) {
                return asking.end(NOT_SEARCHED + YouTubeAsk.fill("try_later", "why" to (said?.why ?: words("nothing_to_search"))))
            }
            // The gate's routeWhy says a phone with no yt-dlp makes none: a caller that gave another is refused here.
            val engine = engine ?: throw CommandExit(1, YouTubeSheetRunner.NO_SHEET.replace("{problem}", YouTubeSheetRunner.NO_YTDLP))
            val runId = SearchGate.run + Stamps.of(now)
            val asked = asking.ask(engine, config.provider(YOUTUBE), key, runId) { runner ->
                val videos = runner.search(query, YouTubeData.read().suggestResults).filter { !it.live }
                parts.database.writeBlocking { db ->
                    asking.keep(db, key, JsonObject(linkedMapOf("at" to JsonPrimitive(Stamps.of(now)), "query" to JsonPrimitive(query),
                        "videos" to JsonArray(videos.map(YouTubeAsk::kept)))))
                }
                videos
            } ?: return
            val found = asked.value.orEmpty()
            if (found.isEmpty()) return asking.end(fill("none_now", "query" to shown), "done")
            asking.say(YouTubeAsk.VIDEO_STAGE, "done", count(found.size))
            asking.thumbnails(found.map { it.id }, key, runId)
            said(found.map(Records::videoJson))
        }

        /** The job's lines: one a video of [videos], then how many YouTube had. */
        private fun said(videos: List<JsonObject>) {
            for (v in videos) {
                context.say(fill("found_line", "title" to Videos.shown(v["title"]), "channel" to Videos.shown(v["channel"]),
                                 "url" to Videos.shown(v["url"])))
            }
            context.say(fill("searched", "videos" to count(videos.size), "query" to shown))
        }

        /** videos_word: "1 video", "3 videos". */
        private fun count(n: Int): String = fill(if (n == 1) "video_one" else "video_many", "n" to n.toString())
    }

    companion object {
        private const val YOUTUBE = "youtube"
        private const val AUTO = "auto"
        private val KNOWN = setOf("--search", "--progress")

        private val NOT_SEARCHED: String get() = YouTubeAsk.words("not_searched")

        private val data: JsonObject by lazy { YouTubeData.read().json.getValue("search_cmd").jsonObject }

        /** One of commands/youtube.py's words for `--search` (youtube.json's `search_cmd`). */
        private fun words(name: String): String = data.getValue(name).jsonPrimitive.content

        /** [name]'s words with each `{placeholder}` filled in one pass. */
        internal fun fill(name: String, vararg values: Pair<String, String>): String =
            YouTubeData.fillAll(words(name), mapOf(*values))

        /** Whether a `caracole youtube` command line is `--search`'s, which this runner runs. */
        fun isSearch(args: List<String>): Boolean = args.any { it == "--search" || it.startsWith("--search=") }
    }
}
