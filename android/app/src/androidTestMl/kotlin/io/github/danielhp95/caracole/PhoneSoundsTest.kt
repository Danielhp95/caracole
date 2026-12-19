package io.github.danielhp95.caracole

import android.os.Build
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.danielhp95.caracole.core.library.AudioStore
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assume
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

/**
 * The sound the app takes out of each container of tests/fixtures/video/ (its make.sh says what each is), staged by
 * the app's own store as the upload route stages it:
 *
 *     android/scripts/device-test.sh --models PhoneSoundsTest
 */
@RunWith(AndroidJUnit4::class)
class PhoneSoundsTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val state = File(instrumentation.targetContext.cacheDir, "sounds-test").apply { deleteRecursively() }
    private val store = AudioStore(state, PhoneExaminer, sounds = PhoneSounds)

    private fun stage(name: String): AudioStore.Staged =
        instrumentation.context.assets.open("fixtures/$name").use { store.stage(it, name.substringAfterLast('/'), emptySet()) }

    private fun refused(name: String): String =
        assertThrows(name, AudioStore.AudioError::class.java) { stage(name) }.message.orEmpty()

    private fun taken(name: String, format: String, seconds: Double = 3.0, tagged: Boolean = false) {
        val up = stage(name)
        assertEquals(name, format, up.format)
        assertEquals("$name's length", seconds, up.durationS, 0.1)  // a frame or two off the computer's
        // Android reads an MP4's tags alone: a song from any other video is named by its file's name.
        assertEquals(name, if (tagged) "Nick Cani" else null, up.tags["artist"])
        assertEquals(name, if (tagged) "Vikingos veganos" else null, up.tags["title"])
        assertEquals(name, up.size, up.file.length())
        assertEquals(emptyList<String>(), store.root.list().orEmpty().filter { it.endsWith(".part") })
    }

    @Test fun anMp4sSound() = taken("video/aac.mp4", "M4A", tagged = true)
    @Test fun aMovsSound() = taken("video/aac.mov", "M4A")
    @Test fun anMkvsAac() = taken("video/aac.mkv", "M4A")
    @Test fun anMkvsMp3() = taken("video/mp3.mkv", "MP3")
    @Test fun aSoundShorterThanThePicture() = taken("video/short.mkv", "M4A", seconds = 1.0)

    @Test fun aSoundThatStartsAfterThePicture() = taken("video/late.mkv", "M4A")
    @Test fun aSoundAloneThatStartsLate() = taken("video/late.mka", "M4A")

    @Test fun aWebmsOpus() {
        Assume.assumeTrue("no Ogg muxer before Android 10", Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q)
        taken("video/opus.webm", "Ogg")
    }

    @Test fun whatItCantTakeIsRefusedInWords() {
        assertEquals(AudioStore.WORDS["no_sound"], refused("video/silent.mp4"))
        assertEquals(PhoneSounds.CANT, refused("video/ac3.mkv"))
        assertEquals(AudioStore.WORDS["unread_video"], refused("video/cut.mkv"))
        assertEquals(emptyList<String>(), store.root.list().orEmpty().toList())
    }

    @Test fun anM4aIsTheFileItIs() {
        val file = File(state, "tone.m4a").apply { parentFile!!.mkdirs() }
        instrumentation.context.assets.open("fixtures/audio/tone.m4a").use { it.copyTo(file.outputStream()) }
        assertNull(PhoneSounds.take(file, File(state, "into")) { false })
    }
}
