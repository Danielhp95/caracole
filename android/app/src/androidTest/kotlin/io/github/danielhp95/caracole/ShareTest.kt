package io.github.danielhp95.caracole

import android.Manifest
import android.app.Notification
import android.app.NotificationManager
import android.content.ComponentName
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import androidx.core.content.FileProvider
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.danielhp95.caracole.core.library.Kept
import io.github.danielhp95.caracole.core.library.SongRow
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.server.Phone
import io.github.danielhp95.caracole.server.jobs.JobSpec
import io.github.danielhp95.caracole.server.lookups.InboxShare
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.After
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

/**
 * Files shared to caracole, in the app (no computer; CaracoleTestRunner: every site refused):
 *
 *     android/scripts/device-test.sh io.github.danielhp95.caracole.ShareTest
 *
 * A share as Android's share sheet sends it to ShareActivity (SEND or SEND_MULTIPLE of a stream, the file behind a
 * content URI of the app's own FileProvider): each file is filed as `_inbox/` files one, for the song its name is of,
 * and the toast says so in the Requests tab's words; one no song fits waits in `state/inbox/` and is filed once a song
 * that fits is added (the phone's afterJob); a file of a kind caracole keeps nothing of is never staged; a `file:`
 * address is never read (it could name caracole's own files); a MIDI file shared as audio is the inbox's (an audio
 * file's own page is ShareAudioTest's); and the share filters offer caracole for files, an audio file among them, and
 * for a share of mixed types (Android matches a wildcard type against any a filter names), never for a text or a VIEW.
 */
@RunWith(AndroidJUnit4::class)
class ShareTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context get() = instrumentation.targetContext
    private lateinit var phone: Phone

    private val manager get() = context.getSystemService(NotificationManager::class.java)

    @Before fun thePhone() {
        phone = Caracole.phone(context)
        if (Build.VERSION.SDK_INT >= 33) {
            instrumentation.uiAutomation.grantRuntimePermission(context.packageName, Manifest.permission.POST_NOTIFICATIONS)
        }
        manager.cancelAll()
    }

    @After fun forget() {
        closeScreen()
        manager.cancelAll()
    }

    /** The share's screen closed as its Close does, if it shows. */
    private fun closeScreen() {
        val screen = ShareActivity.current ?: return
        instrumentation.runOnMainSync { screen.close() }
        waitFor("the share's screen gone", 10) { if (ShareActivity.current == null) true else null }
    }

    /** A job that holds the queue's one worker until [gate] completes, so a share's filing waits behind it. */
    private fun holdTheQueue(gate: kotlinx.coroutines.CompletableDeferred<Unit>) {
        phone.queue.submit(JobSpec("Hold the queue", "share-test/hold", "add", emptyList()) { gate.await() })
    }

    /** The notifications of the shares posted now. */
    private fun shared() = manager.activeNotifications.filter { it.notification.channelId == Notifications.SHARES }

    private fun add(artist: String, title: String): SongRow =
        phone.parts.database.writeBlocking { db -> phone.parts.store.add(db, artist, title, now = "2026-11-10T00:00:00Z") }

    /** [name] with [data] behind a content URI of the app's FileProvider, as a file manager or a browser shares one. */
    private fun uri(name: String, data: ByteArray): Uri {
        val file = File(File(context.cacheDir, "handoff/share-test"), name).apply {
            parentFile!!.mkdirs()
            writeBytes(data)
        }
        return FileProvider.getUriForFile(context, "${context.packageName}.files", file)
    }

    /** A share of [uris] to ShareActivity, and its answers, a file each. */
    private fun share(type: String, vararg uris: Uri): List<ShareAnswer> {
        send(type, *uris)
        return waitFor("the share's answers") { ShareActivity.answered }
    }

    /** A share of [uris] sent to ShareActivity, its answers not awaited. */
    private fun send(type: String, vararg uris: Uri) {
        ShareActivity.answered = null
        ShareActivity.onScreen = null
        ShareActivity.route = null
        val intent = if (uris.size == 1) {
            Intent(Intent.ACTION_SEND).putExtra(Intent.EXTRA_STREAM, uris[0])
        } else {
            Intent(Intent.ACTION_SEND_MULTIPLE).putParcelableArrayListExtra(Intent.EXTRA_STREAM, ArrayList(uris.toList()))
        }
        context.startActivity(intent.setClass(context, ShareActivity::class.java).setType(type)
                                  .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_GRANT_READ_URI_PERMISSION))
    }

    private fun <T : Any> waitFor(what: String, seconds: Int = 60, value: () -> T?): T {
        val until = System.nanoTime() + seconds * 1_000_000_000L
        while (System.nanoTime() < until) {
            value()?.let { return it }
            Thread.sleep(50)
        }
        throw AssertionError("no $what in ${seconds}s")
    }

    private fun kept(song: SongRow): List<String> =
        phone.parts.database.read { db -> Kept.keptFiles(db, song.id) }.map { it.name }

    private fun waiting(): List<String> = InboxShare.folder(phone.parts).waiting()

    private val gp5 = byteArrayOf(24) + "FICHIER GUITAR PRO v5.00".toByteArray() + ByteArray(16)

    @Test fun aGuitarProFileSharedIsFiledForItsSong() {
        val song = add("Share Test", "A Song Filed")
        val said = share("application/octet-stream", uri("Share Test - A Song Filed.gp5", gp5))
        assertEquals(listOf(ShareAnswer("Filed in Share Test - A Song Filed", "Share Test - A Song Filed.gp5", song.id)),
                     said)
        // Its screen still up: said there, Open the song beside Close, and no notification.
        assertEquals(ShareRoute.SCREEN, ShareActivity.route)
        assertEquals(said.single(), ShareActivity.onScreen)
        assertEquals(emptyList<Any>(), shared())
        assertEquals(listOf("guitar-1.gp5"), kept(song))
        assertTrue(File(phone.parts.store.folderOf(song), "guitar-1.gp5").readBytes().contentEquals(gp5))
        assertFalse("Share Test - A Song Filed.gp5" in waiting())
        val job = phone.queue.snapshot().first { it.key == "inbox:Share Test - A Song Filed.gp5" }
        assertEquals(song.id, job.songId)
    }

    @Test fun filesSharedTogetherAreEachFiledOrWaitForASongThatFits() {
        val song = add("Share Test", "Two At Once")
        val said = share("*/*", uri("Share Test - Two At Once.pdf", "%PDF-1.4 score".toByteArray()),
                         uri("Share Test - Not Yet.mscz", "PK-mscz".toByteArray()))
        assertEquals(listOf(ShareAnswer("Filed in Share Test - Two At Once", "Share Test - Two At Once.pdf", song.id),
                            ShareAnswer("Waiting for its song", "Share Test - Not Yet.mscz", null)), said)
        assertEquals(listOf("score-1.pdf"), kept(song))
        assertEquals(listOf("Share Test - Not Yet.mscz"), waiting())
        // Said once, on its screen: how many came to each end, Open the Journal.
        assertEquals(ShareRoute.SCREEN, ShareActivity.route)
        assertEquals("1 filed · 1 waiting for its song", ShareActivity.onScreen!!.title)
        assertTrue(ShareActivity.onScreen!!.journal)
        closeScreen()
        // The song it is of added (an add, as the request form queues one): the file that waited is filed.
        val later = phone.queue.submit(JobSpec("Add Share Test - Not Yet", "share-test/not-yet", "add", emptyList(),
                                               run = {
            phone.parts.database.write { db -> phone.parts.store.add(db, "Share Test", "Not Yet", now = "2026-11-10T00:00:00Z") }
        })).first
        runBlocking { withTimeout(30_000) { phone.queue.await(later.id) } }
        val filed = waitFor("the waiting file filed") {
            phone.queue.snapshot().firstOrNull { it.spec.kind == "inbox" && it.key.endsWith("Not Yet.mscz") &&
                                                     it.state == "done" && it.songId != null }
        }
        val notYet = phone.parts.database.read { db -> Songs.byId(db, filed.songId!!)!! }
        assertEquals(listOf("score-1.mscz"), kept(notYet))
        assertEquals(emptyList<String>(), waiting())
    }

    @Test fun aFileOfAKindCaracoleKeepsNothingOfIsNeverStaged() {
        val said = share("application/octet-stream", uri("notes.txt", "just words".toByteArray()))
        assertEquals(listOf(ShareAnswer("Not filed", "caracole keeps Guitar Pro files and scores, and notes.txt is neither",
                                        null)), said)
        assertFalse("notes.txt" in waiting())
    }

    @Test fun aMidiFileSharedAsAudioIsTheInboxsNeverAnAudioFilesPage() {
        ShareActivity.opened = null
        val said = share("audio/*", uri("Share Test - A Midi Score.mid", "MThd".toByteArray() + ByteArray(10)))
        assertEquals(listOf(ShareAnswer("Waiting for its song", "Share Test - A Midi Score.mid", null)), said)
        assertTrue("Share Test - A Midi Score.mid" in waiting())
        assertEquals(null, ShareActivity.opened)
        InboxShare.folder(phone.parts).drop("Share Test - A Midi Score.mid")  // the tests of a class share the inbox
    }

    @Test fun aFileAddressIsNeverReadThoughItNamesASongsFile() {
        val song = add("Share Test", "A Private File")
        val private = File(context.filesDir, "Share Test - A Private File.gp5").apply { writeBytes(gp5) }
        try {
            val said = share("application/octet-stream", Uri.fromFile(private))
            assertEquals(listOf(ShareAnswer("Not filed", "caracole reads a shared file from the app that shares it alone, " +
                                            "never a file: address", null)), said)
            assertEquals(emptyList<String>(), kept(song))
            assertFalse(private.name in waiting())
        } finally {
            private.delete()
        }
    }

    @Test fun aShareWithNoFileSaysSo() {
        ShareActivity.answered = null
        context.startActivity(Intent(Intent.ACTION_SEND).setClass(context, ShareActivity::class.java)
                                  .setType("application/pdf").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        assertEquals(listOf(ShareAnswers.NOTHING), waitFor("the share's answers") { ShareActivity.answered })
    }

    /** The share's screen closed before the answer, the library screen not in front: a notification, its button Open
     * the song (the right to notify granted; refused, ShareRoute keeps it for the library page: ShareRouteTest). */
    @Test fun aShareClosedBeforeItsAnswerIsANotification() {
        val song = add("Share Test", "Closed Early")
        val gate = kotlinx.coroutines.CompletableDeferred<Unit>()
        holdTheQueue(gate)
        send("application/octet-stream", uri("Share Test - Closed Early.gp5", gp5))
        waitFor("the share's screen", 10) { ShareActivity.current }
        waitFor("the share queued", 10) { phone.queue.snapshot().firstOrNull { it.key == "inbox:Share Test - Closed Early.gp5" } }
        closeScreen()
        gate.complete(Unit)
        val said = waitFor("the share's answers") { ShareActivity.answered }
        assertEquals(listOf(ShareAnswer("Filed in Share Test - Closed Early", "Share Test - Closed Early.gp5", song.id)), said)
        assertEquals(ShareRoute.NOTIFICATION, ShareActivity.route)
        waitFor("the share's notification", 10) { shared().singleOrNull() }
        val posted = shared().single().notification
        assertEquals("Filed in Share Test - Closed Early", posted.extras.getCharSequence(Notification.EXTRA_TITLE).toString())
        assertEquals(listOf("Open the song"), posted.actions.orEmpty().map { it.title.toString() })
    }

    /** Closed before the answer on Android 13 or later without the right to notify, the screen asks for it; an answer
     * that comes while it asks waits for the owner, and their grant makes it the notification (never kept for the
     * library page as if notifications were refused). */
    @Test fun anAnswerThatCameWhileTheRightToNotifyWasAskedIsANotificationOnceGranted() {
        if (Build.VERSION.SDK_INT < 33) return
        val song = add("Share Test", "Asked First")
        val gate = kotlinx.coroutines.CompletableDeferred<Unit>()
        holdTheQueue(gate)
        try {
            revokeTheRightToNotify()
            send("application/octet-stream", uri("Share Test - Asked First.gp5", gp5))
            val screen = waitFor("the share's screen", 10) { ShareActivity.current }
            val key = "inbox:Share Test - Asked First.gp5"
            val job = waitFor("the share queued", 10) { phone.queue.snapshot().firstOrNull { it.key == key } }
            instrumentation.runOnMainSync { screen.close() }  // asks for the right to notify
            waitFor("the question", 20) { allow() }
            gate.complete(Unit)
            waitFor("the share filed", 20) { phone.queue.job(job.id)?.takeIf { it.state == "done" } }
            Thread.sleep(1_000)  // the answer, come while the question shows
            assertEquals("no answer said before the owner answers", null, ShareActivity.answered)
            assertTrue(allow()!!.performAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_CLICK))
            val said = waitFor("the share's answers") { ShareActivity.answered }
            assertEquals(listOf(ShareAnswer("Filed in Share Test - Asked First", "Share Test - Asked First.gp5", song.id)), said)
            assertEquals(ShareRoute.NOTIFICATION, ShareActivity.route)
            waitFor("the share's notification", 10) { shared().singleOrNull() }
            waitFor("the share's screen gone", 10) { if (ShareActivity.current == null) true else null }
        } finally {
            gate.complete(Unit)
            instrumentation.uiAutomation.grantRuntimePermission(context.packageName, Manifest.permission.POST_NOTIFICATIONS)
        }
    }

    /** The right to notify taken back without killing this process (which a plain revoke does), as CTS does it. */
    private fun revokeTheRightToNotify() {
        val manager = context.getSystemService("permission")!!  // Context.PERMISSION_SERVICE: PermissionManager, a system API
        instrumentation.uiAutomation.adoptShellPermissionIdentity()
        try {
            manager.javaClass
                .getMethod("revokePostNotificationPermissionWithoutKillForTest", String::class.java, Int::class.javaPrimitiveType)
                .invoke(manager, context.packageName, android.os.Process.myUid() / 100_000)
        } finally {
            instrumentation.uiAutomation.dropShellPermissionIdentity()
        }
        assertEquals(PackageManager.PERMISSION_DENIED, context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS))
    }

    /** The permission question's Allow, as the screen shows it now; null while it doesn't. */
    private fun allow(): android.view.accessibility.AccessibilityNodeInfo? {
        val root = instrumentation.uiAutomation.rootInActiveWindow ?: return null
        return listOf("com.android.permissioncontroller", "com.google.android.permissioncontroller").firstNotNullOfOrNull {
            root.findAccessibilityNodeInfosByViewId("$it:id/permission_allow_button").firstOrNull()
        }
    }

    /** With the library page in front, a file whose share's screen was closed before its answer is said by the page's
     * message at its foot (message.js's `#say`: its words, and Open to the song's card), and no notification is
     * posted. */
    @Test fun aShareWhileTheLibraryIsInFrontIsSaidOnThePage() {
        val song = add("Share Test", "Said On The Page")
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            Pages.waitUntil("the library page") {
                Pages.evaluate(scenario, "document.readyState === 'complete' && !!document.getElementById('q')") == true
            }
            // the message stays a minute, so that it is read before it leaves by itself
            Pages.evaluate(scenario, "window.caracoleMessage.leaveAfter(60000); true")
            val gate = kotlinx.coroutines.CompletableDeferred<Unit>()
            holdTheQueue(gate)
            send("application/octet-stream", uri("Share Test - Said On The Page.gp5", gp5))
            waitFor("the share's screen", 10) { ShareActivity.current }
            waitFor("the share queued", 10) {
                phone.queue.snapshot().firstOrNull { it.key == "inbox:Share Test - Said On The Page.gp5" }
            }
            closeScreen()
            gate.complete(Unit)
            val said = waitFor("the share's answers") { ShareActivity.answered }
            assertEquals(listOf(ShareAnswer("Filed in Share Test - Said On The Page", "Share Test - Said On The Page.gp5",
                                            song.id)), said)
            assertEquals(ShareRoute.PAGE, ShareActivity.route)
            Pages.waitUntil("the page's message") {
                Pages.evaluate(scenario, "(() => { const box = document.getElementById('say-box'); " +
                    "const go = document.getElementById('say-go'); if (!box || box.hidden) return null; " +
                    "return [document.getElementById('say-text').textContent, go.hidden ? '' : go.textContent, " +
                    "go.getAttribute('href') || ''].join('|'); })()") ==
                    "Filed in Share Test - Said On The Page|Open|#song=${song.id}"
            }
            assertEquals(emptyList<Any>(), shared())
        }
    }

    /** A share's Open the song, and the conflicts' Choose, take their notification away (Answered): Android does so
     * for a tap of its body alone. */
    @Test fun aNotificationsButtonPressedTakesItAway() {
        val song = add("Share Test", "Opened From The Shade")
        // The screen each button opens is the button's own task's: the scenario's may not close as it would alone,
        // which this test isn't about.
        val scenario = ActivityScenario.launch(MainActivity::class.java)
        try {
            Notifications.shared(context, Notifications.SHARED, ShareAnswer("Filed in Share Test - Opened From The Shade",
                                                                            "x.gp5", song.id))
            waitFor("the share's notification", 10) { shared().singleOrNull() }
            shared().single().notification.actions.single { it.title.toString() == "Open the song" }.actionIntent.send()
            waitFor("Open the song taking it away", 10) { if (shared().isEmpty()) true else null }
            Notifications.conflictsLeft(context, 1, true, listOf("Share Test - Opened From The Shade"))
            fun conflicts() = manager.activeNotifications.filter { it.id == Notifications.CONFLICTS }
            waitFor("the conflicts' notification", 10) { conflicts().singleOrNull() }
            conflicts().single().notification.actions.single { it.title.toString() == "Choose" }.actionIntent.send()
            waitFor("Choose taking it away", 10) { if (conflicts().isEmpty()) true else null }
        } finally {
            runCatching { scenario.close() }
        }
    }

    @Test fun caracoleIsOfferedForFilesAndMixedSharesNeverForATextOrAView() {
        val share = ComponentName(context, ShareActivity::class.java)
        fun offered(intent: Intent): Boolean = context.packageManager
            .queryIntentActivities(intent.setPackage(context.packageName), PackageManager.MATCH_DEFAULT_ONLY)
            .any { it.activityInfo.name == share.className }
        for (type in listOf("application/x-guitar-pro", "application/octet-stream", "application/pdf", "audio/midi",
                            "application/vnd.recordare.musicxml", "application/x-musescore")) {
            assertTrue(type, offered(Intent(Intent.ACTION_SEND).setType(type)))
            assertTrue(type, offered(Intent(Intent.ACTION_SEND_MULTIPLE).setType(type)))
            assertFalse(type, offered(Intent(Intent.ACTION_VIEW).setDataAndType(Uri.parse("content://x/y"), type)))
        }
        // An audio file, for its sheet (AudioShare.TYPES, the design's §8.2): SEND and SEND_MULTIPLE, never VIEW.
        for (type in AudioShare.TYPES) {
            assertTrue(type, offered(Intent(Intent.ACTION_SEND).setType(type)))
            assertTrue(type, offered(Intent(Intent.ACTION_SEND_MULTIPLE).setType(type)))
            assertFalse(type, offered(Intent(Intent.ACTION_VIEW).setDataAndType(Uri.parse("content://x/y"), type)))
        }
        assertFalse(offered(Intent(Intent.ACTION_SEND).setType("text/plain")))
        assertFalse(offered(Intent(Intent.ACTION_SEND).setType("image/png")))
        // A share of mixed types (a PDF with a photo, a .gp5 with a .txt) is one of any type, or any of a family: Android
        // offers every app that names a type of it, caracole too, which answers each file it keeps nothing of
        // "Not filed" (aFileOfAKindCaracoleKeepsNothingOfIsNeverStaged).
        for (type in listOf("*/*", "application/*", "audio/*")) {
            assertTrue(type, offered(Intent(Intent.ACTION_SEND).setType(type)))
            assertTrue(type, offered(Intent(Intent.ACTION_SEND_MULTIPLE).setType(type)))
        }
        assertFalse(offered(Intent(Intent.ACTION_SEND_MULTIPLE).setType("image/*")))
        assertFalse(offered(Intent(Intent.ACTION_SEND_MULTIPLE).setType("video/*")))
    }
}
