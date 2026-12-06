package io.github.danielhp95.caracole.core.http

/**
 * One request a client asked for (http.py's `Ask`), as a hearer hears it ([Asks]): sent (a redirect's hop each), with
 * the [status] its site answered or the kind of [error] it ended on (TransportError's kind) and how long it took
 * ([ms]); or an answer read from the cache ([cached], no time). Its address is the site's public page: no header,
 * cookie or token.
 */
data class Ask(val site: String, val method: String, val url: String, val status: Int?, val error: String?,
               val cached: Boolean, val ms: Long?)

/**
 * http.py's `watching` on the phone: who hears each request this thread's clients ask for (PoliteClient tells it as
 * http.py's `_log_request` does), the job that runs now (the queue's JobQueue sets it for each job's run, carried
 * across its coroutine's threads), whose request's debugging file lists them (server/jobs' DebugExport). None by
 * default: a client of no job tells nobody.
 */
object Asks {
    val hearer: ThreadLocal<((Ask) -> Unit)?> = ThreadLocal()

    /** [ask] to this thread's hearer, if any. */
    fun heard(ask: Ask) {
        hearer.get()?.invoke(ask)
    }
}
