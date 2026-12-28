package io.github.danielhp95.caracole.server.lookups

import io.github.danielhp95.caracole.core.catalogues.CatalogueError
import io.github.danielhp95.caracole.core.catalogues.CatalogueSource
import io.github.danielhp95.caracole.core.catalogues.Catalogues
import io.github.danielhp95.caracole.core.catalogues.Choice
import io.github.danielhp95.caracole.core.catalogues.Fetched
import io.github.danielhp95.caracole.core.catalogues.Limited
import io.github.danielhp95.caracole.core.catalogues.Names
import io.github.danielhp95.caracole.core.catalogues.choose
import io.github.danielhp95.caracole.core.catalogues.date
import io.github.danielhp95.caracole.core.catalogues.download
import io.github.danielhp95.caracole.core.catalogues.words
import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.db.isSqliteError
import io.github.danielhp95.caracole.core.index.IndexTransfer
import io.github.danielhp95.caracole.core.index.MergeProgress
import io.github.danielhp95.caracole.core.index.MergedIndexes
import io.github.danielhp95.caracole.core.index.Paced
import io.github.danielhp95.caracole.core.index.Sizes
import io.github.danielhp95.caracole.core.index.Stamps
import io.github.danielhp95.caracole.core.index.TransferError
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.mirror.Http
import io.github.danielhp95.caracole.server.PhoneParts
import io.github.danielhp95.caracole.server.jobs.CommandExit
import io.github.danielhp95.caracole.server.jobs.CommandRunner
import io.github.danielhp95.caracole.server.jobs.JobContext
import io.github.danielhp95.caracole.server.jobs.JobSpec
import io.github.danielhp95.caracole.server.jobs.PhoneKinds
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.io.File
import java.time.Duration
import java.time.Instant

/**
 * `caracole catalogues [--metered-ok]` (the phone's own command, PhoneKinds' catalogues kind): every site's index the
 * laptop publishes in GitHub's release (core.catalogues), this app's schema's newest file downloaded and merged. It
 * begins beside the queue's worker (JobSpec.beside), so that a redraw or a lookup asked for while it downloads runs
 * meanwhile; the merge has the queue to itself (JobContext.alone), so never beside a lookup's write or any other
 * job's. Its one stage, `catalogues`, says:
 *
 * 1. a time GitHub said to ask again after (kv [Catalogues.NOT_BEFORE]) still to come ([Catalogues.holdBack]): [Limited]'s
 *    words, a failure, with no request (a record that isn't a time is none);
 * 2. the release listed ([CatalogueSource.list]) and its file chosen ([choose]): none of this schema, the reason in
 *    [words] (a newer schema, an older one, none at all); the one imported last (kv [Catalogues.IMPORTED]), "Up to
 *    date: the catalogues of DATE" ([UP_TO_DATE]), done, nothing downloaded;
 * 3. on a metered network ([metered]) with no `--metered-ok`: "52 MB to download: waiting for your go-ahead in
 *    Settings (a metered network)" (the kind's second way to end, a wait: nothing starts it again on Wi-Fi by
 *    itself), nothing downloaded, the file's name and size kept in kv [ASKING] (`{"name", "bytes"}`) for the app's
 *    question; asked again with `--metered-ok` (the go-ahead, a job of its own key, [GO]), downloaded whatever the
 *    network;
 * 4. less room in `stateDir` than [Catalogues.ROOM_FACTOR] times the file ([free]): "The import needs about 1.2 GB
 *    free; the phone has 700 MB.", nothing downloaded;
 * 5. the file downloaded ([download]: unpacked and checked) into `stateDir/cache/catalogues/`, saying "Downloading ·
 *    31 of 52 MB" as it goes, and as numbers (JobContext.progress), the bar of the library page's row;
 * 6. "Downloaded · importing next" ([NEXT]) while another job runs, then, with the queue to itself, the lookups queued
 *    meanwhile let go first (JobContext.yieldToQueued) and, in one write, merged (IndexTransfer.merge, `notAfter` the
 *    clock and a day, as a sync's merge: no record dated later is newer than the phone's), saying each step of it
 *    (MergeProgress.words: "Comparing with the phone's index", "Importing · Ultimate Guitar · 600,000 of 1,521,145
 *    tabs", "Importing · harptabs.com", "Making the search index ready"), kv [Catalogues.IMPORTED] its name once the
 *    merge took it and what the file read of each site recorded in that write (MergedIndexes: the next sync with the
 *    computer asks it only for a site newer than the catalogues), and "Catalogues of DATE", with a sentence for the
 *    sites the file holds that this version doesn't know (caracole_export's `sites` as the merge read them,
 *    Merged.listed, against [IndexTransfer.SITES], [unknown]); once the merge has begun, whatever came of it, the WAL
 *    checkpointed ("Tidying the database") and the search's answers forgotten ([forget]). No lookup runs inside the
 *    merge's write.
 *
 * Its words while it runs come at most once a second of [ticks] within a step, each step's first and last at once
 * (Paced: the last before each yield and the end). [chunk] is IndexTransfer.merge's (a test's fewer rows a chunk).
 * Whatever came of it, the folder `stateDir/cache/catalogues/` is emptied, a file a killed job left among it, and
 * [sweep] empties it as the phone starts. Ended done (imported, or up to date), it forgets the weekly look's note of a
 * newer file (kv [CataloguesCheck.NEWER]). A [Limited] anywhere keeps its time in kv [Catalogues.NOT_BEFORE]. Failed,
 * its words are "Not imported: WHY" (its kind's), the command's exit 1.
 *
 * Each run asks GitHub with caracole's user agent as the phone's settings say it then (PhoneConfig.read: the
 * computer's once a sync brought it), through [source] made of that client (GitHub's API, the owner's choice);
 * [clock], [metered], [free] and [forget] are the app's (a test's).
 */
class CataloguesRunner(
    val parts: PhoneParts,
    val source: (Http) -> CatalogueSource = { CatalogueSource.Api(it) },
    private val clock: () -> Instant = Instant::now,
    private val metered: () -> Boolean = { false },
    private val forget: () -> Unit = {},
    private val free: (File) -> Long = File::getUsableSpace,
    private val ticks: () -> Long = System::nanoTime,
    private val chunk: Int = IndexTransfer.UG_CHUNK,
) : CommandRunner {
    /** The file a job killed in its middle left in `stateDir/cache/catalogues/` (up to the whole unpacked index)
     * deleted: called as the phone starts, while no job runs. */
    fun sweep() = empty(File(parts.stateDir, CACHE))

    /** The job the app queues (Settings, the first start): one at a time, a request while one waits or runs answered
     * by that one; with [meteredOk], the owner's go-ahead to download on a metered network, a job of its own key
     * ([GO]), so that a plain job waiting never answers it. */
    fun spec(meteredOk: Boolean): JobSpec {
        val kind = PhoneKinds.CATALOGUES
        val args = if (meteredOk) listOf(COMMAND, METERED_OK) else listOf(COMMAND)
        return JobSpec(title = kind.title, key = kind.key + (if (meteredOk) GO else ""), kind = kind.kind,
                       stages = listOf(kind.stage), display = kind.display, join = false, beside = true,
                       run = { context -> run(args, context) })
    }

    override suspend fun run(args: List<String>, context: JobContext) {
        val meteredOk = when (args) {
            listOf(COMMAND) -> false
            listOf(COMMAND, METERED_OK) -> true
            else -> throw CommandExit(2, "Usage: caracole catalogues [$METERED_OK]")
        }
        val cache = File(parts.stateDir, CACHE)
        try {
            withContext(Dispatchers.IO) { import(meteredOk, cache, context) }
        } catch (e: Limited) {
            quietly { parts.database.write { db -> db.kvSet(Catalogues.NOT_BEFORE, Stamps.of(e.until)) } }
            fail(context, e.message.orEmpty())
        } catch (e: Stopped) {
            context.stage(STAGE, "done", PhoneKinds.STOPPED)  // the file deleted (download's own, then the folder's)
        } catch (e: CatalogueError) {
            fail(context, e.message.orEmpty())
        } finally {
            context.stoppable(false)
            empty(cache)
        }
    }

    private suspend fun import(meteredOk: Boolean, cache: File, context: JobContext) {
        val kind = PhoneKinds.CATALOGUES
        val paced = Paced({ words -> context.stage(STAGE, "running", PhoneKinds.fill(kind.running, "doing" to words)) },
                          ticks = ticks)
        fun doing(words: String, step: Any = words) = paced.say(words, step)
        context.stage(STAGE, "running")
        val (until, imported, agent) = parts.database.read { db ->
            Triple(Catalogues.notBefore(db, Catalogues.NOT_BEFORE), db.kvGet(Catalogues.IMPORTED), PhoneConfig.read(db).userAgent)
        }
        Catalogues.holdBack(until, clock())
        empty(cache)  // what a killed job left
        val http = Http(userAgent = agent)
        val source = source(http)
        doing(LISTING)
        val take = when (val choice = choose(source.list(), Database.SCHEMA_VERSION, imported)) {
            is Choice.Take -> choice
            is Choice.UpToDate -> {
                parts.database.write { db ->
                    db.kvDelete(ASKING)
                    db.kvDelete(CataloguesCheck.NEWER)  // the weekly look's note, as any download that ends
                }
                val day = Names.read(choice.name)?.let { date(it, clock()) } ?: choice.name
                context.stage(STAGE, "done", PhoneKinds.fill(UP_TO_DATE, "date" to day))
                return
            }
            else -> throw CatalogueError(words(choice)!!)
        }
        val bytes = take.file.bytes
        // What the listing said of the file chosen, kept so that Settings says its size before the next tap, with no
        // request of its own (SiteCatalogues.sizeBefore).
        parts.database.write { db ->
            db.kvSetJson(LISTED, JsonObject(linkedMapOf("name" to JsonPrimitive(take.file.name),
                                                        "bytes" to JsonPrimitive(bytes))))
        }
        if (metered() && !meteredOk) {
            parts.database.write { db ->
                db.kvSetJson(ASKING, JsonObject(linkedMapOf("name" to JsonPrimitive(take.file.name),
                                                            "bytes" to JsonPrimitive(bytes))))
            }
            context.stage(STAGE, "done", PhoneKinds.fill(kind.otherwise!!, "size" to size(bytes)))
            return
        }
        val room = free(parts.stateDir)
        val needs = Catalogues.ROOM_FACTOR.toLong() * bytes
        if (room < needs) {
            throw CatalogueError(PhoneKinds.fill(NO_ROOM, "needs" to size(needs), "has" to size(room)))
        }
        if (!cache.isDirectory && !cache.mkdirs()) throw CatalogueError("The phone's storage failed: no ${cache.name} folder.")
        val to = File(cache, take.file.name.removeSuffix(".gz"))
        doing(downloading(0, bytes), DOWNLOADING)
        context.stoppable(true)  // a Stop ends the download at its next chunk: the file deleted, nothing merged
        val fetched = download(http, take.file, to, source.redirects) { got ->
            if (context.stopAsked) throw Stopped()
            context.progress(STAGE, got, bytes)
            doing(downloading(got, bytes), DOWNLOADING)
        }
        paced.flush()  // "Downloading · 52 of 52 MB", its last count, before it waits or the lookups go
        val unknown = context.alone(waits = { doing(NEXT) }) {
            context.yieldToQueued()  // the lookups queued as the file came, before the merge's write takes a minute
            context.stoppable(false)  // the merge is one write: whole or nothing, never stopped in its middle
            if (context.stopAsked) throw Stopped()  // asked as the last bytes came, or while the lookups ran
            merged(take, fetched, context, paced)
        } ?: throw Stopped()  // asked while it waited for its turn
        context.stage(STAGE, "done", PhoneKinds.fill(kind.done, "date" to date(take.named, clock())) +
            (if (unknown.isEmpty()) "" else "." + unknown(unknown)))
    }

    /** The file [fetched] merged in one write and recorded, each step said ([paced]); the sites it holds that this
     * version doesn't know. A failure of the merge, or of the database, in its words. */
    private suspend fun merged(take: Choice.Take, fetched: Fetched, context: JobContext, paced: Paced): List<String> =
        try {
            parts.database.write { db ->
                val merged = IndexTransfer.merge(db, fetched.file, Stamps.of(clock()), notAfter = notAfter(),
                                                 chunk = chunk, progress = {
                                                     val tabs = it.action == MergeProgress.TAB  // a share of UG's rows
                                                     context.progress(STAGE, if (tabs) it.done else null,
                                                                      if (tabs) it.total else null)
                                                     paced.say(it.words(), it.step)
                                                 })
                MergedIndexes.record(db, merged)  // what the file read: a sync asks the computer only for newer
                db.kvSet(Catalogues.IMPORTED, take.file.name)
                db.kvDelete(ASKING)
                db.kvDelete(CataloguesCheck.NEWER)  // the weekly look's note of a newer file
                // As the merge read the file's META, its guard on: the file is never attached again after it.
                merged.listed.filter { it !in IndexTransfer.SITES }
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: TransferError) {
            throw CatalogueError(Py.strip(e.message.orEmpty().replace(fetched.file.path, THE_FILE)).let(::capital))
        } catch (e: Exception) {
            if (!e.isSqliteError()) throw e
            throw CatalogueError("The phone's database failed: ${e.message ?: e::class.simpleName}.", e)
        } finally {
            // The merge began: whatever it took, the WAL it grew given back and the search's answers forgotten.
            paced.say(MergeProgress.TIDYING)
            quietly { parts.database.checkpoint() }
            forget()
        }

    /** The latest time a merged record may say it was read at (IndexTransfer.merge's `notAfter`): the clock and a day
     * more, for the laptop's clock ahead of the phone's, as a sync's merge (SyncEngine). */
    private fun notAfter(): Long = Stamps.micros(clock().plus(Duration.ofDays(1)))

    /** [block] run, a failure of it passed over, but a cancellation's. */
    private inline fun quietly(block: () -> Unit) {
        try {
            block()
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            // nothing more to do: what it was for is a nicety
        }
    }

    /** The job's stage failed with the kind's words for [why], and the command with them. */
    private fun fail(context: JobContext, why: String): Nothing {
        val line = PhoneKinds.fill(PhoneKinds.CATALOGUES.failed, "why" to why)
        context.stage(STAGE, "failed", line)
        throw CommandExit(1, line)
    }

    /** Every file in [cache] deleted (the folder kept). */
    private fun empty(cache: File) {
        cache.listFiles()?.forEach { it.deleteRecursively() }
    }

    /** A Stop asked of the download (JobContext.stopAsked), thrown from its progress: Download deletes its file. */
    private class Stopped : Exception("stopped")

    /** [text] with its first letter, an ASCII one, a capital. */
    private fun capital(text: String): String =
        if (text.isNotEmpty() && text[0] in 'a'..'z') (text[0] - 32) + text.substring(1) else text

    companion object {
        const val COMMAND = "catalogues"
        const val METERED_OK = "--metered-ok"

        /** kv: the file a metered network left waiting for the owner's go-ahead, `{"name": …, "bytes": …}`. */
        const val ASKING = "catalogues:asking"

        /** kv: the file the last run chose from the release's listing, `{"name": …, "bytes": …}`: its size said
         * before the next tap (Settings), never asked for on its own. */
        const val LISTED = "catalogues:listed"

        /** Where a file is downloaded to, under `stateDir`, and gone after. */
        const val CACHE = "cache/catalogues"

        private const val STAGE = "catalogues"
        private const val THE_FILE = "the file"
        private const val LISTING = "Asking GitHub for the catalogues"

        /** What it says while the file is in and another job runs. */
        private const val NEXT = "Downloaded · importing next"

        /** The download's step, whatever its count says (Paced). */
        private const val DOWNLOADING = "downloading"

        /** The go-ahead's key after the kind's (`catalogues:go`). */
        const val GO = "go"

        /** The line of a release whose file is the one imported last, its {date}. */
        const val UP_TO_DATE = "Up to date: the catalogues of {date}"

        /** Why not, when the phone has less room than the import needs: {needs} and {has}. */
        const val NO_ROOM = "The import needs about {needs} free; the phone has {has}."

        /** The sentence after the done line for the sites a file holds that this version doesn't know ("" for none):
         * "It also holds ireal's, which this version doesn't read. Update the app to search it.", each by its name in
         * the file, several joined with ", " and " and ". */
        fun unknown(sites: List<String>): String {
            if (sites.isEmpty()) return ""
            val named = sites.map { "$it's" }
            val list = if (named.size == 1) named[0] else named.dropLast(1).joinToString(", ") + " and " + named.last()
            return " It also holds $list, which this version doesn't read. Update the app to search " +
                (if (sites.size == 1) "it." else "them.")
        }

        /** "Downloading · 31 of 52 MB": [got] of [total] bytes, in the unit and the precision [size] says [total] in. */
        fun downloading(got: Long, total: Long): String = "Downloading · " + Sizes.of(got, total)

        /** A size as the pages say one (sync-words.js's `size`): 0.4 MB, 3.4 MB, 207 MB, 1.2 GB (core.index.Sizes). */
        fun size(bytes: Long): String = Sizes.size(bytes)
    }
}
