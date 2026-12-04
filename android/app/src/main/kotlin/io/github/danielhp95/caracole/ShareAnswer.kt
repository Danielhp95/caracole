package io.github.danielhp95.caracole

import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.JobViews
import io.github.danielhp95.caracole.server.jobs.PhoneKinds

/**
 * What a file shared to the app came to, as the library page's message ([message]) or a notification
 * (Notifications.shared) says it: [title] what happened ("Filed in Greensleeves"), [text] the file or why, and the
 * song it was filed for ([songId]), which the message's Open and the notification's Open the song lead to.
 */
data class ShareAnswer(val title: String, val text: String, val songId: Long?) {
    /** The page's message: its title, and Open to the song's card where there is a song. */
    fun message(): PageMessage = PageMessage(title, if (songId != null) "Open" else null, songId?.let { "#song=$it" })
}

/** The answers to a share, one a file: from its filing job (PhoneKinds' inbox kind) or what was said of it before. */
object ShareAnswers {
    /** A share with no file in it. */
    val NOTHING = ShareAnswer("Not filed", "the app shared no file", null)

    private const val FILED = "Filed in "
    private const val NOT_FILED = "Not filed"
    private const val WAITING = "Waiting for its song"
    private const val FILING = "Filing "
    private const val JOURNAL_SAYS = "The Journal says when it's done"

    /**
     * The answer of [job], a file's filing as it stands when the share's wait ended: done with a song, "Filed in
     * {song}" and the file's name; waiting for a song that fits (the inbox kind's other end), "Waiting for its song";
     * failed, "Not filed" and why; still running, "Filing {name}", the Journal saying the rest. With no job, what was
     * [said] of the file before one was queued: "Not filed" and why, or "Waiting for its song" where the queue was
     * full.
     */
    fun of(job: Job?, said: String?): ShareAnswer {
        if (job == null) {
            val words = said.orEmpty()
            val waits = PhoneKinds.INBOX.otherwise!!.substringBefore('{')
            return if (words.startsWith(waits)) ShareAnswer(WAITING, words.removePrefix(waits), null)
            else ShareAnswer(NOT_FILED, words.removePrefix(NOT_FILED_PREFIX), null)
        }
        val line = JobViews.line(job).text
        return when {
            job.state == Job.DONE && job.songId != null ->
                ShareAnswer(FILED + (job.songDisplay ?: job.display), job.display, job.songId)
            job.state == Job.DONE && PhoneKinds.INBOX.waits(line) -> ShareAnswer(WAITING, job.display, null)
            job.active -> ShareAnswer(FILING + job.display, JOURNAL_SAYS, null)
            // Its failed stage's words, as the runner said them ("Not filed: why"), else the Journal's line.
            else -> ShareAnswer(NOT_FILED, (job.stages.firstOrNull { it.state == Job.FAILED }?.detail?.ifEmpty { null }
                                            ?: line).removePrefix(NOT_FILED_PREFIX), null)
        }
    }

    /** The inbox kind's failed line before its why: "Not filed: ". */
    private val NOT_FILED_PREFIX = PhoneKinds.INBOX.failed.substringBefore('{')
}
