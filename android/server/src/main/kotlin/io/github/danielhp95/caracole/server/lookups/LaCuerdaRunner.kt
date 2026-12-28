package io.github.danielhp95.caracole.server.lookups

import io.github.danielhp95.caracole.core.lookup.sites.LaCuerdaCommands
import io.github.danielhp95.caracole.server.PhoneParts
import io.github.danielhp95.caracole.server.jobs.CommandExit
import io.github.danielhp95.caracole.server.jobs.CommandRunner
import io.github.danielhp95.caracole.server.jobs.JobContext

/**
 * `caracole lacuerda --artist=NAME` and `--search=QUERY [--progress]` on the phone (commands/lyrics.py), each a lookup
 * command (lane lacuerda-sheets' [LaCuerdaCommands]) run in one `database.writeBlocking` through LookupJobs.context,
 * its name or query with its whitespace folded, its last line said: an artist's page, and LaCuerda asked for what a
 * query wants, both at the lookup pace. Its listings (`--index`) and its bulk pass aren't on the phone. The `--auto`
 * of a search 1.8.0 or before queued, read back from the phone's own jobs, says nothing any more.
 */
class LaCuerdaRunner(val parts: PhoneParts) : CommandRunner {
    override suspend fun run(args: List<String>, context: JobContext) {
        val line = LookupJobs.line(args, setOf("--artist", "--search"))
        val o = line.options
        val artist = o["--artist"]
        val search = o["--search"]
        if (listOf("--index" in o, artist != null, search != null).count { it } > 1) {
            throw CommandExit(2, "--index reads every artist's listing, --artist one artist's page and --search one " +
                                 "query of LaCuerda's search: give one of them")
        }
        if ("--progress" in o && search == null) throw CommandExit(2, "--progress goes with --search")
        if (artist == null && search == null) {
            throw CommandExit(2, "caracole lacuerda reads LaCuerda's listings and sheets on the computer: on the phone, " +
                                 "give --artist or --search")
        }
        val now = LookupJobs.now(parts)
        parts.database.writeBlocking { db ->
            val (c, ask) = LookupJobs.context(parts, db, args, context, now)
            val said = try {
                if (search != null) LaCuerdaCommands.search(c, LookupJobs.folded(search))
                else LaCuerdaCommands.artist(c, LookupJobs.folded(artist!!), first = null)
            } finally {
                ask.close()
            }
            context.say(said)
        }
    }
}
