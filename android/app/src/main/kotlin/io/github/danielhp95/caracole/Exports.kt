package io.github.danielhp95.caracole

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.Context
import android.content.Intent
import android.os.Handler
import android.os.Looper
import android.widget.Toast
import androidx.core.content.FileProvider
import io.github.danielhp95.caracole.core.py.PyUrl
import io.github.danielhp95.caracole.core.web.DownloadNames
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.lang.ref.WeakReference
import java.io.File
import java.io.IOException
import java.net.URI
import java.net.URISyntaxException
import java.security.SecureRandom

/**
 * The sync sheet's Export on the phone: the page makes the file (`POST /sync/export`), then follows a link with
 * `download` to `GET /api/sync/export?export=<id>`, which the phone's server sends once. That link never reaches
 * Android's DownloadManager, which carries no launch cookie: the WebView's download listener (and its request
 * interceptor, should the WebView ask the address itself first) hands it here ([isExport]), and the file is read from
 * the server in this process ([LocalFiles], as a file another app opens is), copied whole into the cache's
 * [FOLDER] under the name the server's attachment gives it ([nameOf]), then handed to Android's share sheet
 * ([share]: ACTION_SEND of [TYPE] through a chooser, the copy exposed by the FileProvider), to send it or save it to
 * Files. The copy runs in the app's own scope, so a screen closed meanwhile (the sheet's Done pressed at once) loses no
 * export, which the server sends once.
 *
 * The Journal's debugging files (`GET /api/journal/export?export=<id>`, [JOURNAL_PATH]) are exports too, shared as
 * [JSON] ([typeOf]).
 *
 * An export is read once ([copy]: a second ask of the same address is the copy made), and a copy a day old goes. A
 * large one ([readies]: one with the site indexes is hundreds of MB) says it is being got ready before its copy
 * begins ([readying]), so the screen isn't silent until the share sheet comes.
 */
object Exports {
    /** The cache's folder of the copies shared (res/xml/file_paths.xml's `exports`). */
    const val FOLDER = "exports"

    /** The type the share sheet is given: most apps take a zip (the redesign's Q9), and the name says `.caracole`. */
    const val TYPE = "application/zip"

    /** The export's route on the phone's server (the redesign's §3.4.2). */
    const val PATH = "/api/sync/export"

    /** The Journal's debugging files' route (JournalExportRoutes): an export too, shared as [JSON]. */
    const val JOURNAL_PATH = "/api/journal/export"

    /** A debugging file's type on the share sheet. */
    const val JSON = "application/json"

    /** The type the share sheet is given for the export at [url]: a debugging file's [JSON], else [TYPE]. */
    fun typeOf(url: String): String = if (parse(url)?.rawPath == JOURNAL_PATH) JSON else TYPE

    /** A file's name when the server's attachment names none (sync.js's own). */
    const val DEFAULT_NAME = "caracole.caracole"

    /** The size from which the copy before the share sheet is said ([readies]): 100 MB, about what an export with the
     * site indexes starts at (hundreds of MB, a copy of seconds); a library and its songbooks alone copy in a moment,
     * with nothing said. */
    const val READIES_FROM = 100_000_000L

    /** Whether an export of [length] bytes says it is being got ready before its copy. */
    fun readies(length: Long): Boolean = length >= READIES_FROM

    /** What [copy] tells as it begins: "Getting the file ready to share · 274 MB" in a toast, for an export that
     * [readies]; nothing for a smaller one. Called on any thread. */
    fun readying(context: Context): (Long) -> Unit = { length ->
        if (readies(length)) {
            Handler(Looper.getMainLooper()).post {
                toast(context, context.getString(R.string.export_readying, Syncs.size(context, length)))
            }
        }
    }

    private fun toast(context: Context, text: String) = Toast.makeText(context, text, Toast.LENGTH_LONG).show()

    private const val KEEP_MS = 24 * 60 * 60 * 1000L
    private const val PART = ".part"
    private const val MAX_NAME_BYTES = 255
    private val random = SecureRandom()

    /** What [copy] came to: the copy, with the attachment it was sent as; or the server's refusal. */
    sealed interface Copied {
        data class File(val file: java.io.File, val disposition: String) : Copied
        data class Refused(val status: Int, val message: String?) : Copied
    }

    private val lock = Any()
    private val copies = HashMap<String, Copied.File>()

    /** Whether [url] is an export of the phone's server at [origin] (its scheme, host and port): [PATH] with an
     * `export` named. */
    fun isExport(url: String, origin: String?): Boolean {
        origin ?: return false
        val u = parse(url) ?: return false
        val o = parse(origin) ?: return false
        if (u.scheme?.lowercase() != o.scheme?.lowercase() || u.host?.lowercase() != o.host?.lowercase() ||
            port(u) != port(o) || u.rawUserInfo != null) return false
        if (u.rawPath != PATH && u.rawPath != JOURNAL_PATH) return false
        return exportOf(u.rawQuery).isNotEmpty()
    }

    /**
     * The file's name as [disposition] (a Content-Disposition, download_names.content_disposition's) names it:
     * `filename*` (RFC 5987, UTF-8 or Latin-1) read first, else `filename`; cut to its last part (no folder of a path
     * typed into it, either way's slash), with no control character; [DEFAULT_NAME] for none, `.` or `..`.
     */
    fun nameOf(disposition: String?): String {
        val params = params(disposition ?: return DEFAULT_NAME)
        val named = params["filename*"]?.let(::extended) ?: params["filename"]
        val last = named.orEmpty().split('/', '\\').last()
        val clean = buildString { for (c in last) append(if (c.code < 0x20 || c.code == 0x7f) '_' else c) }.trim()
        if (clean.isEmpty() || clean == "." || clean == ".." || clean.toByteArray().size > MAX_NAME_BYTES) return DEFAULT_NAME
        return clean
    }

    /**
     * The export at [url] read from the phone's server ([files], in this process) and copied into [root], in a folder
     * of its own, under its name ([nameOf] of the server's attachment, else of [disposition], the download listener's):
     * written under a temporary name and renamed whole, so one cut short leaves nothing. The same export again (by its
     * id, however its address is spelled: the request interceptor's and the download listener's may differ) is the
     * copy made (the server sends an export once). Copies a day old ([now]) go first. [starting] is told the file's
     * length once the server has answered it, before its copy begins.
     */
    fun copy(files: LocalFiles, url: String, root: File, disposition: String? = null,
             now: Long = System.currentTimeMillis(), starting: (Long) -> Unit = {}): Copied = synchronized(lock) {
        val key = parse(url)?.let { exportOf(it.rawQuery) }?.let { PyUrl.unquote(it) }?.ifEmpty { null } ?: url
        copies[key]?.takeIf { it.file.isFile }?.let { return it }
        root.mkdirs()
        root.listFiles()?.forEach { if (now - it.lastModified() > KEEP_MS) it.deleteRecursively() }
        val target = parse(url)?.let { u -> u.rawPath + (u.rawQuery?.let { "?$it" } ?: "") }
            ?: return Copied.Refused(400, null)
        when (val got = files.at(target)) {
            is Fetched.Refused -> Copied.Refused(got.status, got.message)
            is Fetched.File -> {
                val name = nameOf(got.disposition ?: disposition)
                starting(got.length)
                val dir = File(root, token())
                val part = File(dir, PART)
                try {
                    if (!dir.mkdirs()) throw IOException("can't make the folder ${dir.name}")
                    got.open().use { input -> part.outputStream().use { input.copyTo(it, 256 * 1024) } }
                    val file = File(dir, name)
                    if (!part.renameTo(file)) throw IOException("can't name the copy $name")
                    dir.setLastModified(now)
                    Copied.File(file, got.disposition ?: DownloadNames.contentDisposition(name)).also { copies[key] = it }
                } catch (e: IOException) {
                    dir.deleteRecursively()
                    throw e
                }
            }
        }
    }

    /**
     * The export at [url] to Android's share sheet: [copy] in the cache's [FOLDER], off the main thread, a large one
     * said first ("Getting the file ready to share · 274 MB"), then ACTION_SEND of [TYPE] with the copy's FileProvider
     * URI (read permission granted, through the chooser too); a refusal or a copy that failed said in a toast.
     * It runs in the app's own scope ([Caracole.background]), never [activity]'s: a screen closed as the copy runs
     * (the sheet's Done pressed at once, Back, a sheet's screen finished) loses no export, whose address the server
     * answers once; the share sheet then opens from the app, a task of its own, where [activity] is gone.
     */
    fun share(activity: Activity, files: LocalFiles, url: String, disposition: String?): Job {
        val app = activity.applicationContext
        val screen = WeakReference(activity)
        return Caracole.background.launch {
            val got = try {
                withContext(Dispatchers.IO) {
                    copy(files, url, File(app.cacheDir, FOLDER), disposition, starting = readying(app))
                }
            } catch (e: IOException) {
                withContext(Dispatchers.Main) {
                    toast(app, app.getString(R.string.export_failed, e.message ?: e.javaClass.simpleName))
                }
                return@launch
            }
            withContext(Dispatchers.Main) {
                val on: Context = screen.get()?.takeUnless { it.isFinishing || it.isDestroyed } ?: app
                when (got) {
                    is Copied.File -> send(on, got.file, typeOf(url))
                    is Copied.Refused -> toast(on, when {
                        got.status == 404 -> on.getString(R.string.export_gone)
                        got.message != null -> got.message
                        else -> on.getString(R.string.export_refused, got.status)
                    })
                }
            }
        }
    }

    private fun send(context: Context, file: File, type: String) {
        val uri = FileProvider.getUriForFile(context, "${context.packageName}.files", file)
        val send = Intent(Intent.ACTION_SEND)
            .setType(type)
            .putExtra(Intent.EXTRA_STREAM, uri)
            .putExtra(Intent.EXTRA_TITLE, file.name)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        send.clipData = ClipData.newRawUri(file.name, uri)
        val chooser = Intent.createChooser(send, file.name)
        if (context !is Activity) chooser.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)  // the screen gone: from the app
        try {
            context.startActivity(chooser)
        } catch (e: ActivityNotFoundException) {
            toast(context, context.getString(R.string.no_app, file.name, type))
        }
    }

    /** A query's `export` (its first), "" for none. */
    private fun exportOf(query: String?): String =
        query.orEmpty().split('&').firstOrNull { it.startsWith("export=") }?.removePrefix("export=").orEmpty()

    /** A Content-Disposition's parameters by lowercase name: `name=token` or `name="quoted \" string"`. */
    private fun params(header: String): Map<String, String> {
        val found = HashMap<String, String>()
        var i = header.indexOf(';').takeIf { it >= 0 } ?: return found
        while (i < header.length) {
            i++ // the ';'
            while (i < header.length && header[i] == ' ') i++
            val eq = header.indexOf('=', i)
            if (eq < 0) break
            val semi = header.indexOf(';', i)
            if (semi in 0 until eq) { // a parameter with no value
                i = semi
                continue
            }
            val name = header.substring(i, eq).trim().lowercase()
            i = eq + 1
            val value = StringBuilder()
            if (i < header.length && header[i] == '"') {
                i++
                while (i < header.length && header[i] != '"') {
                    if (header[i] == '\\' && i + 1 < header.length) i++
                    value.append(header[i++])
                }
                i++ // the closing quote
                while (i < header.length && header[i] != ';') i++
                found.putIfAbsent(name, value.toString())
            } else {
                while (i < header.length && header[i] != ';') value.append(header[i++])
                found.putIfAbsent(name, value.toString().trim())
            }
        }
        return found
    }

    /** RFC 5987's `charset'language'percent-encoded`: UTF-8 (or Latin-1) decoded; null for one that isn't. */
    private fun extended(value: String): String? {
        val parts = value.split('\'', limit = 3)
        if (parts.size != 3) return null
        return when (parts[0].trim().lowercase()) {
            "utf-8" -> PyUrl.unquote(parts[2])
            "iso-8859-1" -> String(percentBytes(parts[2]), Charsets.ISO_8859_1)
            else -> null
        }
    }

    /** [text]'s bytes, each `%XX` the byte it names, anything else its own (ASCII) byte. */
    private fun percentBytes(text: String): ByteArray {
        val out = java.io.ByteArrayOutputStream()
        var i = 0
        while (i < text.length) {
            val hex = if (text[i] == '%' && i + 2 < text.length) text.substring(i + 1, i + 3) else null
            val byte = hex?.takeIf { h -> h.all { it in '0'..'9' || it in 'a'..'f' || it in 'A'..'F' } }?.toInt(16)
            if (byte != null) {
                out.write(byte)
                i += 3
            } else {
                out.write(text[i].code and 0xff)
                i++
            }
        }
        return out.toByteArray()
    }

    private fun parse(url: String): URI? = try {
        URI(url)
    } catch (e: URISyntaxException) {
        null
    }

    private fun port(uri: URI): Int = if (uri.port != -1) uri.port else if (uri.scheme?.lowercase() == "https") 443 else 80

    private fun token(): String = ByteArray(8).also { random.nextBytes(it) }.joinToString("") { "%02x".format(it) }
}
