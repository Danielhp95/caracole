package io.github.danielhp95.caracole

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.content.ContentResolver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.OpenableColumns
import android.util.Log
import android.view.View
import io.github.danielhp95.caracole.core.library.AudioStore
import io.github.danielhp95.caracole.server.Phone
import io.github.danielhp95.caracole.server.http.Refused
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.PhoneKinds
import io.github.danielhp95.caracole.server.lookups.InboxShare
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import java.io.IOException

/**
 * Files shared to caracole: ACTION_SEND and SEND_MULTIPLE of the stream types the manifest names (a Guitar Pro file,
 * MusicXML, a PDF, MIDI, MuseScore; never VIEW or text/plain: a music app's link is ShareLinkActivity's). A share of
 * mixed types (any type at all, or any of `application` or `audio`) offers caracole too, as Android matches a wildcard
 * type against any type a filter names: each file of a kind caracole keeps nothing of is answered "Not filed". Each
 * file is read from its EXTRA_STREAM (or the share's ClipData), one at a time, while the activity holds the share's
 * read grant, with its display name and type, and only from a `content:` address ([refused]: a `file:` one could name
 * caracole's own files, its database among them, which its process may open); the phone stages it in `state/inbox/`
 * and queues its filing as the inbox runner's job (server's InboxShare, PhoneKinds' inbox kind), as `_inbox/` files a
 * file on the computer, while the activity is still in front (so the queue's foreground service may start); then it
 * finishes. An audio file (AudioShare.isAudio: an audio type but MIDI's, or an audio extension under a type that says
 * nothing), the one audio file of its share, is staged as an upload instead, read once from its stream into
 * `state/audio/` (never held whole: AudioRoutes.stageShared), and the library screen opens its page
 * (`/share/audio?upload=ID`: the guess, Make sheet, Cancel), the share's other files the inbox's; each audio file of
 * a share of several audio files is answered [ONE_AT_A_TIME].
 * Once each job is over (or [WAIT_MS] on), each file is answered ([ShareAnswers]: "Filed in Oasis - Wonderwall",
 * "Waiting for its song" (tried again after each sync and lookup, for 30 days), "Not filed", "Filing …"), where
 * [ShareRoute] says: on this screen's own dialog while it shows ("Filing Oasis - Wonderwall.gp5" until then, Close,
 * and the answer with Open the song or Open the Journal); closed before the answer, on the library page in front, else
 * a notification (Notifications.shared), else, notifications refused, kept for the library page's next showing
 * (PageMessages.keep). Closed before the answer on Android 13 or later without the right to notify, it asks for it
 * first, since the notification is then the answer. A recreation (the process brought back) takes no share again.
 */
class ShareActivity : Activity() {
    /** The share's dialog: "Filing …" until the answer, then the answer. */
    private var dialog: AlertDialog? = null

    /** Whether the dialog shows, so that the answer goes there (main thread alone). */
    private var showing = false

    /** Whether the answer was said on the dialog: closed after it, nothing more to ask. */
    private var answeredHere = false

    /** Whether the right to notify is being asked for (Close before the answer, [close]): an answer that comes
     * meanwhile is [held] until the owner answers, so that a grant makes it a notification (main thread alone). */
    private var asking = false

    /** The share's answers that came while [asking], routed once the owner answered (or the screen went). */
    private var held: List<ShareAnswer>? = null

    /** Whether an audio file's page opened in the library screen: this screen goes, its page says the rest. */
    @Volatile private var openedPage = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (savedInstanceState != null) {  // brought back after its process went: the share was taken once
            finish()
            return
        }
        val streams = streams(intent)
        val app = applicationContext
        current = this
        filing(streams.size)
        if (streams.isEmpty()) {
            Caracole.background.launch { answer(app, listOf(ShareAnswers.NOTHING), this@ShareActivity) }
            return
        }
        val type = intent?.type
        Caracole.background.launch(Dispatchers.IO) {
            // Read while the share's grant holds, and queued while the activity is in front, so the phone's queue
            // may start its foreground service and keep the process going. One file at a time, each read, staged and
            // queued apart: one file in memory, and one that fails says so on its own line. An audio file shared
            // alone is staged as an upload (streamed, never held whole) and its page opened, this screen gone.
            val phone = runCatching { Caracole.phone(app) }
            val abouts = streams.map { it to about(it, type) }
            withContext(Dispatchers.Main) { filingName(abouts) }
            val audios = abouts.count { (_, about) -> AudioShare.isAudio(about.type, about.name) }
            val queued = abouts.map { (uri, about) ->
                when {
                    !AudioShare.isAudio(about.type, about.name) -> queue(uri, about, phone)
                    audios > 1 -> Queued(ONE_AT_A_TIME)
                    else -> audio(uri, about, phone)
                }
            }
            if (openedPage) withContext(Dispatchers.Main) { leave() }
            val answers = queued.mapNotNull { q ->
                val job = q.job ?: return@mapNotNull q.said?.let { ShareAnswers.of(null, it) }
                val phone = q.phone!!
                val over = withTimeoutOrNull(WAIT_MS) { phone.queue.await(job.id) }
                ShareAnswers.of(over ?: phone.queue.job(job.id) ?: job, null)
            }
            answer(app, answers, this@ShareActivity)
        }
    }

    /** The dialog as the share begins: "Filing 2 files" (a name once read, [filingName]), what comes, and Close. */
    private fun filing(files: Int) {
        val made = AlertDialog.Builder(this)
            .setTitle(resources.getQuantityString(R.plurals.share_filing_files, maxOf(files, 1), maxOf(files, 1)))
            .setMessage(R.string.share_filing_text)
            .setPositiveButton(R.string.open_song, null)
            .setNegativeButton(R.string.close) { _, _ -> close() }
            .setOnCancelListener { close() }
            .create()
        made.setCanceledOnTouchOutside(false)
        made.show()
        made.getButton(AlertDialog.BUTTON_POSITIVE).visibility = View.GONE
        dialog = made
        showing = true
    }

    /** One file's name, once read: "Filing Oasis - Wonderwall.gp5". */
    private fun filingName(abouts: List<Pair<Uri, About>>) {
        val name = abouts.singleOrNull()?.second?.name ?: return
        if (showing && !answeredHere) dialog?.setTitle(getString(R.string.share_filing, name))
    }

    /** [answer] said on the dialog, while it shows (ShareRoute's first way): its title and text, Open the song or Open
     * the Journal where there is one to open, Close. False once it is closed. */
    private fun sayHere(answer: ShareAnswer): Boolean {
        val shown = dialog
        if (!showing || shown == null || isFinishing || isDestroyed) return false
        answeredHere = true
        shown.setTitle(answer.title)
        shown.setMessage(answer.text)
        val open = shown.getButton(AlertDialog.BUTTON_POSITIVE)
        val at = when {
            answer.journal -> "journal"
            answer.songId != null -> "song:${answer.songId}"
            else -> null
        }
        if (at != null) {
            open.setText(if (answer.journal) R.string.open_journal else R.string.open_song)
            open.visibility = View.VISIBLE
            open.setOnClickListener {
                startActivity(Intent(this, MainActivity::class.java).putExtra(LibraryAt.EXTRA, at)
                                  .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP))
                leave()
            }
        }
        onScreen = answer
        return true
    }

    /**
     * Close (or Back): the dialog gone. Before the answer, on Android 13 or later without the right to notify, that
     * right asked for first (the notification is then the answer; refused, the library page says it next time,
     * ShareRoute), then the screen finished.
     */
    internal fun close() {
        if (!showing) return
        showing = false
        dialog?.setOnCancelListener(null)
        dialog?.dismiss()
        if (!answeredHere && Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            asking = true
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), NOTIFY)
            return  // finished once answered
        }
        finish()
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode != NOTIFY) return
        letGo()
        finish()
    }

    /** The question answered (or the screen gone first): an answer [held] meanwhile routed now, as the right to
     * notify stands. */
    private fun letGo() {
        asking = false
        val answers = held ?: return
        held = null
        say(applicationContext, answers, this)
    }

    /** The screen gone with no question: an audio file's page opened, or Open pressed. */
    private fun leave() {
        showing = false
        dialog?.setOnCancelListener(null)
        dialog?.dismiss()
        finish()
    }

    override fun onStart() {
        super.onStart()
        if (dialog?.isShowing == true) showing = true  // in sight again: the answer goes on its dialog
    }

    override fun onStop() {
        showing = false  // Home, or another app over it: the answer goes elsewhere, never on a dialog nobody sees
        super.onStop()
    }

    override fun onDestroy() {
        showing = false  // Home, or another app over it (noHistory): the answer goes elsewhere
        letGo()
        dialog?.setOnCancelListener(null)
        dialog?.dismiss()
        dialog = null
        if (current === this) current = null
        super.onDestroy()
    }

    /**
     * The audio file at [uri], its share's one: staged through the phone's audio routes (AudioRoutes.stageShared, its
     * stream read once, a chunk at a time), then the library screen opened at its page (`/share/audio?upload=ID`);
     * where the phone makes no sheet, nothing read and the page of its name, which says why; what is said of it
     * where the store refuses it (the store's words) or it can't be read; and, this screen closed or left meanwhile, no
     * page over what the owner went on to: that it is to be shared again, its upload let go with the next one.
     */
    private suspend fun audio(uri: Uri, about: About, phone: Result<Phone>): Queued {
        val name = about.name ?: "the file"
        refused(uri)?.let { return Queued(notFiled(it)) }
        if (about.size != null && about.size > AudioStore.AUDIO_MAX) return Queued(AudioStore.WORDS.getValue("too_big"))
        val page = try {
            val routes = phone.getOrThrow().audioRoutes
            val input = contentResolver.openInputStream(uri) ?: throw IOException("its app gave nothing to read")
            SharedLink.audioPage(input.use { routes.stageShared(it, name) }.id)
        } catch (e: Refused) {  // no sheet is made here: the page says why
            SharedLink.audioPageOf(name)
        } catch (e: AudioStore.AudioError) {
            return Queued(e.message.orEmpty())
        } catch (e: Exception) {
            Log.w(TAG, "a shared audio file not read: $uri", e)
            return Queued("$name couldn't be read (${e.message ?: e::class.java.simpleName})")
        }
        val here = withContext(Dispatchers.Main) {
            if (showing) startActivity(Intent(this@ShareActivity, MainActivity::class.java).putExtra(SharedLink.PAGE, page))
            showing
        }
        if (!here) return Queued("$name was still being read. Share it again to make a sheet from it.")
        opened = page
        openedPage = true
        return Queued(null)
    }

    /** The file at [uri] read, staged and its filing queued on [phone]'s queue; what is said of it if it can't be. */
    private fun queue(uri: Uri, about: About, phone: Result<Phone>): Queued = try {
        val file = read(uri, about)
        if (file.data == null) {
            Queued(notFiled(file.why!!))
        } else {
            val shared = InboxShare.share(phone.getOrThrow().parts, file.name, file.type, file.data)
            shared.job?.let { Queued(job = it, phone = phone.getOrThrow()) } ?: Queued(shared.said!!)
        }
    } catch (e: Exception) {
        Log.w(TAG, "a shared file not filed: $uri", e)
        Queued(notFiled(e.message ?: e::class.java.simpleName))
    } catch (e: OutOfMemoryError) {  // staging it found no room: said, never a crash
        Log.w(TAG, "a shared file not filed: $uri", e)
        Queued(notFiled("no room to hold it on this phone now"))
    }

    /** A file shared, queued: its [job] on [phone]'s queue, or what is [said] of it. */
    private class Queued(val said: String? = null, val job: Job? = null, val phone: Phone? = null)

    /** A file shared: its display name, its type, and its bytes, or why there are none. */
    private class SharedFile(val name: String?, val type: String?, val data: ByteArray?, val why: String?)

    /** A file shared, before a byte of it is read: its display name (its provider's, else its address's last part),
     * its type (its provider's, else the share's) and the size its provider says, if it says one. */
    private class About(val name: String?, val type: String?, val size: Long?)

    private fun about(uri: Uri, shareType: String?): About {
        if (refused(uri) != null) return About(uri.lastPathSegment, shareType, null)
        val name = runCatching {
            contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
                if (c.moveToFirst() && !c.isNull(0)) c.getString(0) else null
            }
        }.getOrNull() ?: uri.lastPathSegment
        val type = runCatching { contentResolver.getType(uri) }.getOrNull() ?: shareType
        val size = runCatching {
            contentResolver.query(uri, arrayOf(OpenableColumns.SIZE), null, null, null)?.use { c ->
                if (c.moveToFirst() && !c.isNull(0)) c.getLong(0) else null
            }
        }.getOrNull()
        return About(name, type, size)
    }

    /** The file at [uri], read whole (at most InboxShare.MAX_BYTES: one its provider says is larger refused unread,
     * one that proves larger refused one byte past the limit, [SharedBytes]). */
    private fun read(uri: Uri, about: About): SharedFile {
        val name = about.name
        val type = about.type
        refused(uri)?.let { return SharedFile(name, type, null, it) }
        val tooBig = "${name ?: "the file"} is over ${InboxShare.MAX_BYTES shr 20} MiB"
        if (about.size != null && about.size > InboxShare.MAX_BYTES) return SharedFile(name, type, null, tooBig)
        return try {
            val input = contentResolver.openInputStream(uri) ?: throw IOException("its app gave nothing to read")
            val data = input.use { SharedBytes.readAtMost(it, InboxShare.MAX_BYTES) }
                ?: return SharedFile(name, type, null, tooBig)
            SharedFile(name, type, data, null)
        } catch (e: Exception) {  // a provider's refusal (SecurityException), a file gone, a read that failed
            Log.w(TAG, "a shared file not read: $uri", e)
            SharedFile(name, type, null, "${name ?: "the file"} couldn't be read (${e.message ?: e::class.java.simpleName})")
        } catch (e: OutOfMemoryError) {  // no room for it beside what the app holds: said, never a crash
            Log.w(TAG, "a shared file too big to hold: $uri", e)
            SharedFile(name, type, null, "${name ?: "the file"} is too big to read on this phone now")
        }
    }

    companion object {
        private const val TAG = "caracole-share"

        private const val NOTIFY = 3

        /** The share screen showing now (ShareTest closes it), the answer it said last, and where the last answer
         * went. */
        @Volatile var current: ShareActivity? = null
        @Volatile var onScreen: ShareAnswer? = null
        @Volatile var route: ShareRoute? = null

        /** How long the toast waits for the files' jobs: a sync before them may take longer, and the Requests tab
         * says the rest. */
        const val WAIT_MS = 60_000L

        /** What each audio file of a share of several says: one is staged at a time (§8.2). */
        const val ONE_AT_A_TIME = "Share one audio file at a time."

        /** The page the last audio file shared opened (ShareAudioTest reads it). */
        @Volatile var opened: String? = null


        /**
         * Why the file at [uri] is never read: an address that isn't a content provider's (a `file:` path, which
         * caracole's own process could open, its database and settings among them, whatever app named it); null for
         * a `content:` one, read with the grant its app gave. (caracole's own FileProvider shares only the cache's
         * `handoff/`, the copies of the library's files it handed to other apps.)
         */
        fun refused(uri: Uri): String? = when (val scheme = uri.scheme) {
            ContentResolver.SCHEME_CONTENT -> null
            null -> "caracole reads a shared file from the app that shares it alone, never an address with no scheme"
            else -> "caracole reads a shared file from the app that shares it alone, never a $scheme: address"
        }

        /** PhoneKinds' line for a file not filed, and [why]. */
        private fun notFiled(why: String): String = PhoneKinds.fill(PhoneKinds.INBOX.failed, "why" to why)

        /** The last share's answers, a file each, set once each is said (ShareTest reads them). */
        @Volatile var answered: List<ShareAnswer>? = null

        /** Each file of a SEND (EXTRA_STREAM) or SEND_MULTIPLE (its EXTRA_STREAM list), else the share's ClipData. */
        fun streams(intent: Intent?): List<Uri> {
            intent ?: return emptyList()
            val found = LinkedHashSet<Uri>()
            when (intent.action) {
                Intent.ACTION_SEND -> stream(intent)?.let(found::add)
                Intent.ACTION_SEND_MULTIPLE -> found += streamList(intent)
                else -> return emptyList()
            }
            if (found.isEmpty()) {
                val clip = intent.clipData
                if (clip != null) for (i in 0 until clip.itemCount) clip.getItemAt(i).uri?.let(found::add)
            }
            return found.toList()
        }

        @Suppress("DEPRECATION")
        private fun stream(intent: Intent): Uri? =
            if (Build.VERSION.SDK_INT >= 33) intent.getParcelableExtra(Intent.EXTRA_STREAM, Uri::class.java)
            else intent.getParcelableExtra(Intent.EXTRA_STREAM) as? Uri

        @Suppress("DEPRECATION")
        private fun streamList(intent: Intent): List<Uri> =
            (if (Build.VERSION.SDK_INT >= 33) intent.getParcelableArrayListExtra(Intent.EXTRA_STREAM, Uri::class.java)
             else intent.getParcelableArrayListExtra<Uri>(Intent.EXTRA_STREAM)).orEmpty().filterNotNull()

        /** [answers] said once ([ShareAnswers.together]: a file's own answer, or how many of several came to each
         * end) where [ShareRoute] says: on [screen]'s dialog while it shows, else the library page in front, else the
         * share's own notification, else kept for the library page (an audio file whose page opened has none: its
         * page says the rest). */
        private suspend fun answer(context: Context, answers: List<ShareAnswer>, screen: ShareActivity) {
            withContext(Dispatchers.Main) {
                // While the right to notify is asked for, held: a grant makes it the notification ([letGo]).
                if (answers.isNotEmpty() && screen.asking) screen.held = answers else say(context, answers, screen)
            }
        }

        /** [answers] said now (main thread), [answer]'s way. */
        private fun say(context: Context, answers: List<ShareAnswer>, screen: ShareActivity) {
            if (answers.isNotEmpty()) {
                val answer = ShareAnswers.together(answers)
                route = ShareRoute.of(answer, onScreen = screen::sayHere, onPage = PageMessages::offer,
                                      notify = { Notifications.shared(context, Notifications.nextShare(), it) })
            } else if (screen.showing) {
                screen.leave()
            }
            answered = answers  // once they are said
        }
    }
}
