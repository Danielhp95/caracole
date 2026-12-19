package io.github.danielhp95.caracole

import io.github.danielhp95.caracole.core.library.AudioStore
import java.io.File

/** A build without :ml takes no sound out of a video (src/ml's does): its routes refuse every file before one is read,
 * as it makes no sheet from audio (PhoneExaminer). */
internal object PhoneSounds : AudioStore.Sounds {
    override fun take(video: File, into: File, stop: () -> Boolean): Map<String, List<String>>? = null
}
