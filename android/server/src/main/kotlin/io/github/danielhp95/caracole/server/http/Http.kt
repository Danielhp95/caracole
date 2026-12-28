package io.github.danielhp95.caracole.server.http

import kotlinx.serialization.json.JsonObject
import java.io.File
import java.io.FileInputStream
import java.io.InputStream

// web/app.py's shapes on the phone (lane server-shell).

/** A request as it came: the raw target as sent, headers by lowercase name, the body read up to the route's limit;
 * for a route that spools its body ([Route.spool]), [stream], the body as it comes, unread (LocalServer's), its
 * [body] then empty; a request made whole (a test's) has none, its body given as bytes. */
data class Request(val method: String, val target: String, val headers: Map<String, String>, val body: ByteArray,
                   val stream: InputStream? = null)

/** An answer's body: none, bytes, or a file streamed. */
sealed interface Body {
    data object Empty : Body
    class Bytes(val bytes: ByteArray) : Body

    /** [file]'s [length] bytes, streamed from [open]; [once], a file sent once (an export,
     * web/sync_file_routes.py's): its name deleted as it is opened, the bytes read through the stream opened. */
    class FromFile(val file: File, val length: Long, val once: Boolean = false) : Body {
        /** The file opened to be sent, its name then deleted when it is sent [once]. */
        fun open(): InputStream {
            val stream = FileInputStream(file)
            if (once) file.delete()
            return stream
        }
    }
}

/** An answer. [data], a script's JSON, is what a 303 answers to a page's fetch instead (web/app.py's). */
class Response(
    var status: Int,
    var body: Body = Body.Empty,
    val headers: MutableList<Pair<String, String>> = mutableListOf(),
    var data: JsonObject? = null,
)

/** A route's refusal, which App answers as the message page, or as JSON to the page's script; [link], an address and its
 * words, a better place to go than the library. */
class Refused(val status: Int, val title: String, message: String, val reload: Boolean = false,
              val link: Pair<String, String>? = null) : Exception(message)

fun interface GetAnswer {
    fun answer(request: Request): Response
}

fun interface PostAnswer {
    fun answer(request: Request, form: Map<String, String>): Response
}

/** A `json` or a `bytes` route's answer (web/app.py's `Route.body`): [document], its body read as JSON (PyJson.loads,
 * a JsonElement), or its bytes (a ByteArray), or for a route that spools its body ([Route.spool]) an InputStream of
 * them, unread, which the route reads as it needs and closes. */
fun interface DocumentAnswer {
    fun answer(request: Request, document: Any): Response
}

/** One route: a method and a path ([under]: every path below it), what it is ([doc]), whether only the page's script
 * reads it ([scriptOnly]: the token header), the page its refusals name, its body's limit in bytes, and its answer: a
 * POST's [body] a form ([post]), or, a page's script's alone, a JSON document or bytes ([document]), each with the
 * form token in its header (web/app.py's `BODIES`). [spool], a `bytes` route's alone: its body is never held whole in
 * the heap (128 MiB passes most apps' heap limit), but handed to its answer as a stream as it comes (the design's
 * §8.2, POST /audio/upload's), the server refusing it unread past [limit] by its Content-Length. [keyed], a GET's alone:
 * whether its address (the target as sent) holds the right key of its own, by which it is read without the launch's
 * cookie (App.handle): a sheet runs in a sandbox, an origin of its own, and sends none (Recordings.knows). */
data class Route(
    val method: String, val path: String, val doc: String, val under: Boolean = false, val scriptOnly: Boolean = false,
    val page: String = "the library", val limit: Int = 16_384, val get: GetAnswer? = null, val post: PostAnswer? = null,
    val body: String = FORM, val document: DocumentAnswer? = null, val spool: Boolean = false,
    val keyed: ((String) -> Boolean)? = null,
) {
    companion object {
        /** A POST's kinds of body (web/app.py's BODIES), each read as its content type says (BODY_TYPES). */
        const val FORM = "form"
        const val JSON = "json"
        const val BYTES = "bytes"
        val BODY_TYPES = mapOf(FORM to "application/x-www-form-urlencoded", JSON to "application/json",
                               BYTES to "application/octet-stream")
    }
}

/** An area's routes, as each of web/'s *_routes.py modules gives its ROUTES. */
interface RouteModule {
    val routes: List<Route>
}
