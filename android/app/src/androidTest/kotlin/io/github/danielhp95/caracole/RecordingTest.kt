package io.github.danielhp95.caracole

import android.app.UiAutomation
import android.graphics.drawable.ColorDrawable
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.os.ParcelFileDescriptor
import android.util.Log
import android.view.KeyEvent
import android.webkit.WebView
import androidx.lifecycle.Lifecycle
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.danielhp95.caracole.Pages.evaluate
import io.github.danielhp95.caracole.Pages.shot
import io.github.danielhp95.caracole.Pages.tapElement
import io.github.danielhp95.caracole.Pages.url
import io.github.danielhp95.caracole.Pages.waitUntil
import io.github.danielhp95.caracole.PlayedSheet.AUDIO
import io.github.danielhp95.caracole.PlayedSheet.RECORDING
import io.github.danielhp95.caracole.PlayedSheet.clock
import io.github.danielhp95.caracole.PlayedSheet.followed
import io.github.danielhp95.caracole.PlayedSheet.open
import io.github.danielhp95.caracole.PlayedSheet.opened
import io.github.danielhp95.caracole.PlayedSheet.play
import io.github.danielhp95.caracole.PlayedSheet.sounding
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

/**
 * A song's recording played on its sheet and on its card in the app, and what only a phone does to it, on a device or
 * an emulator, with a computer that has one (`tests/helpers/demo_library.py`: Shenandoah's, its beats uneven):
 *
 *     nix develop -c python -m tests.helpers.demo_library DIR
 *     android/scripts/device-test.sh RecordingTest=DIR
 *
 * Each test starts from the library synced with that computer and no recording on the phone. The sound is what the
 * page's own `<audio>` says of itself: that it isn't paused, and that its clock moves. The headphones' pulling out is
 * sent as Android sends it, which an app may not (`su 0 am broadcast`, on the rooted emulator): without a root the test
 * of it is skipped. What each measured is logged as `RESULT`. Without `server` they are skipped.
 */
@RunWith(AndroidJUnit4::class)
class RecordingTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context get() = instrumentation.targetContext
    private val args = InstrumentationRegistry.getArguments()
    private val server: String? = args.getString("server")
    private val hold: Long = args.getString("shots")?.toLongOrNull() ?: 0L
    private val found = JSONObject()
    private val kept get() = context.filesDir.resolve("state/cache/recordings")

    @Before
    fun setUp() {
        assumeTrue("needs -e server http://10.0.2.2:<port> (device-test.sh RecordingTest=DIR)", server != null)
        SyncDevice.mayNotify()
        kept.deleteRecursively()
        Settings(context).server = server!!
        val synced = runBlocking { Syncs.run(context, probe = false) }!!
        assertTrue(synced.text, synced.ok)
    }

    @After
    fun tearDown() {
        instrumentation.uiAutomation.setRotation(UiAutomation.ROTATION_UNFREEZE)
        shell("cmd uimode night no")
        Log.i(TAG, "RESULT $found")
    }

    @Test
    fun theComputersRecordingComesAtTheFirstPlayIsFollowedAndPlaysOnWithoutTheComputer() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            open(main, SHEET)
            found.put("the page answered in ms", evaluate(main,
                "(() => { const n = performance.getEntriesByType('navigation')[0]; return Math.round(n.responseEnd - n.requestStart); })()"))
            assertEquals("the page says whose it is", "Computer", evaluate(main, "$RECORDING.from"))
            assertTrue("nothing of it on the phone before Play", kept.listFiles().orEmpty().isEmpty())
            val pressed = System.currentTimeMillis()
            play(main)
            found.put("sounds after ms", System.currentTimeMillis() - pressed)
            assertEquals("kept on the phone", 1, kept.listFiles().orEmpty().size)
            waitUntil("the screen kept on") { "MainActivity" in shell("dumpsys window").lines().single { "mHoldScreenWindow" in it } }
            found.put("the light", followed(main))
            shot("recording-playing", hold)
        }
        Settings(context).server = "http://10.0.2.2:9"  // the same computer at another address, where nothing answers
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            open(main, SHEET)
            assertEquals("on the phone now", null, evaluate(main, "$RECORDING.from || null"))
            play(main)
            kept.deleteRecursively()
            open(main, "")
            open(main, SHEET)
            tapElement(main, "#play")
            waitUntil("it says whom it can't be got from") {
                evaluate(main, "document.getElementById('player').dataset.state") == "paused" &&
                    "Computer" in evaluate(main, "document.getElementById('player-said').textContent") as String
            }
        }
    }

    @Test
    fun itPausesAsTheAppIsLeftAndGoesOnFromThere() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            open(main, SHEET)
            play(main)
            main.moveToState(Lifecycle.State.STARTED)  // seen but not in front: a shade pulled down, a split screen
            Thread.sleep(1_000)
            assertTrue("it plays on while the app is seen", sounding(main))
            main.moveToState(Lifecycle.State.CREATED)
            waitUntil("paused, the app left", 5_000) { evaluate(main, "$AUDIO.paused") == true }
            val at = clock(main)
            main.moveToState(Lifecycle.State.RESUMED)
            Thread.sleep(1_000)
            assertEquals("still paused where it was", at, clock(main), 0.05)
            tapElement(main, "#player-go")
            waitUntil("it goes on") { sounding(main) && clock(main) > at }
        }
    }

    @Test
    fun theHeadphonesPulledOutPauseIt() {
        assumeTrue("needs a rooted emulator", "uid=0" in shell("su 0 id"))
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            open(main, SHEET)
            play(main)
            shell("su 0 am broadcast -a ${AudioManager.ACTION_AUDIO_BECOMING_NOISY}")
            waitUntil("paused, the headphones gone", 10_000) { evaluate(main, "$AUDIO.paused") == true }
            assertEquals("its button says Play", "Play", evaluate(main, "document.getElementById('player-go').getAttribute('aria-label')"))
        }
    }

    @Test
    fun anotherAppsSoundPausesIt() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            open(main, SHEET)
            play(main)
            val sound = context.getSystemService(AudioManager::class.java)
            val taken = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN).setOnAudioFocusChangeListener { }
                .setAudioAttributes(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).build()).build()
            assertEquals(AudioManager.AUDIOFOCUS_REQUEST_GRANTED, sound.requestAudioFocus(taken))
            try {
                waitUntil("paused, another sound begun", 10_000) { evaluate(main, "$AUDIO.paused") == true }
            } finally {
                sound.abandonAudioFocusRequest(taken)
            }
        }
    }

    @Test
    fun turnedItPlaysOnItsBeatsInSight() {
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            open(main, SHEET)
            play(main)
            instrumentation.uiAutomation.setRotation(UiAutomation.ROTATION_FREEZE_90)
            waitUntil("the page on its side") { evaluate(main, "innerWidth > innerHeight") == true }
            assertTrue("it plays on", sounding(main))
            found.put("the light, on its side", followed(main))
            val row = JSONObject(evaluate(main, """(() => { const r = document.querySelector('#beats [aria-current]')
                .getBoundingClientRect(); return JSON.stringify({ top: r.top, bottom: innerHeight - r.bottom, left: r.left,
                right: innerWidth - r.right }); })()""") as String)
            assertTrue("the beat lit is in sight: $row", listOf("top", "bottom", "left", "right").all { row.getDouble(it) >= 0 })
            shot("recording-on-its-side", hold)
        }
    }

    /** As battery saver does by itself: the page turns dark, the strip above it too, and the sound goes on. */
    @Test
    fun switchedToDarkItPlaysOn() {
        shell("cmd uimode night no")
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            open(main, SHEET)
            play(main)
            val dark = "matchMedia('(prefers-color-scheme: dark)').matches"
            assertEquals(false, evaluate(main, dark))
            fun strip(): Int {
                var color = 0
                main.onActivity { color = (it.window.decorView.background as ColorDrawable).color }
                return color
            }
            val light = strip()
            shell("cmd uimode night yes")
            waitUntil("the page dark", 10_000) { evaluate(main, dark) == true }
            assertTrue("it plays on", sounding(main))
            waitUntil("the strip above it dark", 10_000) { strip() != light }
            open(main, "")
            assertEquals("the next page dark too", true, evaluate(main, dark))
        }
    }

    @Test
    fun theCardPlaysItAndAPageLeftIsSilent() {
        val sound = context.getSystemService(AudioManager::class.java)
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            open(main, "")
            waitUntil("the library drawn") { evaluate(main, "document.querySelectorAll('article.line .line-more').length > 3") == true }
            evaluate(main, """(() => { const line = [...document.querySelectorAll('article.line')]
                .find((l) => (l.querySelector('h3') || {}).textContent === 'Shenandoah');
                line.querySelector('.line-more').click(); return true; })()""")
            val says = "document.querySelector('$TILE .tile-from').textContent"
            waitUntil("the card open") { evaluate(main, "!!document.querySelector('$TILE')") == true }
            assertTrue("where it is: ${evaluate(main, says)}", "Computer" in evaluate(main, says) as String)
            shot("recording-tile", hold)
            tapElement(main, "$TILE .tile-open")
            waitUntil("the recording sounding", 60_000) { sounding(main) }
            assertTrue("on the phone now: ${evaluate(main, says)}", "Computer" !in evaluate(main, says) as String)

            // The library page is kept alive under the sheet a tile opens: it must not play on under it.
            tapElement(main, "a.tile-open[href*='Shenandoah/sheet.html']")
            opened(main, SHEET)
            waitUntil("silence once the page is left") { !sound.isMusicActive }
            play(main)
            assertTrue(sound.isMusicActive)
            instrumentation.sendKeyDownUpSync(KeyEvent.KEYCODE_BACK)
            waitUntil("the library again", 60_000) { evaluate(main, "!!document.querySelector('$TILE')") == true }
            waitUntil("silence once the sheet is left") { !sound.isMusicActive }
        }
    }

    private fun shell(command: String): String =
        ParcelFileDescriptor.AutoCloseInputStream(instrumentation.uiAutomation.executeShellCommand(command))
            .use { it.readBytes().toString(Charsets.UTF_8) }

    private companion object {
        const val TAG = "CaracoleRecordingTest"
        const val SHEET = "Traditional/Shenandoah/sheet.html"
        const val TILE = ".tile-recording"
    }
}

/** A sheet's page in the app and the recording on it, for the tests that play one ([RecordingTest], and a sheet the
 * phone made itself: ChordsEndToEndTest). */
internal object PlayedSheet {
    const val AUDIO = "document.querySelector('audio')"
    const val RECORDING = "JSON.parse(document.getElementById('recording').textContent)"

    /** The page at [path] of the phone's library, loaded whole. */
    fun open(main: ActivityScenario<MainActivity>, path: String) {
        waitUntil("the library page") { url(main).startsWith(Pages.origin()) }
        main.onActivity { it.findViewById<WebView>(R.id.web).loadUrl(Pages.address(path)) }
        opened(main, path)
    }

    /** The page at [path] in the WebView, its script run: asked of the page itself, as the WebView names the new
     * address while the page left still answers. */
    fun opened(main: ActivityScenario<MainActivity>, path: String) {
        val address = JSONObject.quote(Pages.address(path))
        waitUntil("$path open", 60_000) {
            evaluate(main, "location.href.split('#')[0] === $address && document.readyState === 'complete'") == true
        }
    }

    /** Play pressed on the sheet shown, until its recording sounds. */
    fun play(main: ActivityScenario<MainActivity>) {
        tapElement(main, "#play")
        waitUntil("the recording sounding", 60_000) { sounding(main) }
    }

    /** Whether the page's `<audio>` plays, its clock moving. */
    fun sounding(main: ActivityScenario<MainActivity>): Boolean {
        if (evaluate(main, "!!$AUDIO && !$AUDIO.paused && !$AUDIO.error") != true) return false
        val at = clock(main)
        Thread.sleep(300)
        return clock(main) > at
    }

    fun clock(main: ActivityScenario<MainActivity>): Double = (evaluate(main, "$AUDIO.currentTime") as Number).toDouble()

    /**
     * The light against the sound's own clock, a look a frame for four seconds: how many frames, how many beats went
     * by, and for how long at most the beat lit was another than the one sounding, which must stay under a tenth of a
     * second.
     */
    fun followed(main: ActivityScenario<MainActivity>): JSONObject {
        evaluate(main, """(() => { const audio = $AUDIO, beats = $RECORDING.beats, seen = new Set(), from = performance.now();
            const out = window.__followed = { frames: 0, late: 0, worst: 0, done: false };
            let since = null;
            const look = (at) => {
              const ms = audio.currentTime * 1000, lit = document.querySelector('#beats [aria-current]');
              let beat = -1;
              while (beat + 1 < beats.length && beats[beat + 1] <= ms) beat++;
              seen.add(beat);
              out.frames++;
              if (lit && Number(lit.dataset.beat) === beat) since = null;
              else {
                if (since === null) since = at;
                out.late++;
                out.worst = Math.max(out.worst, at - since);
              }
              out.beats = seen.size;
              if (at - from < 4000) requestAnimationFrame(look);
              else out.done = true;
            };
            requestAnimationFrame(look); return true; })()""")
        waitUntil("four seconds followed") { evaluate(main, "window.__followed.done") == true }
        val out = JSONObject(evaluate(main, "JSON.stringify(window.__followed)") as String)
        assertTrue("the beats went by: $out", out.getInt("beats") >= 4)
        assertTrue("the light keeps to the sound: $out", out.getDouble("worst") < 100)
        return out
    }
}
