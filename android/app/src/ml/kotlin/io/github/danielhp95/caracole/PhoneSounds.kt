package io.github.danielhp95.caracole

import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import android.media.MediaMuxer
import android.os.Build
import android.os.SystemClock
import io.github.danielhp95.caracole.autochords.frontend.Mp4
import io.github.danielhp95.caracole.core.library.AudioStore
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.nio.ByteBuffer
import java.nio.channels.WritableByteChannel

/**
 * The app's [AudioStore.Sounds] (its contract there), by Android's own MediaExtractor and MediaMuxer, which the
 * computer's ffmpeg has no part in: the first sound track's samples copied as they are, never decoded, so in seconds
 * and with nothing lost. AAC into an M4A, MP3 as its frames, Opus into an Ogg from Android 10 on (its muxer has none
 * before); any other codec, or one Android's extractor doesn't list, is refused in words ([CANT]), where the computer
 * makes a FLAC of it.
 *
 * - An `ftyp` file with no picture track (its boxes', [Mp4.hasPicture]: Android lists no track of a codec it doesn't
 *   know) whose brand is audio's is the M4A it is.
 * - The copy starts at the track's first sample. It may end a frame off the computer's.
 * - A file cut short is refused, as on the computer: its sound ends before its track says it does ([cutShort]).
 *   Matroska states when the whole file ends, where a sound that really ends before the picture is no damage: then
 *   another track has to reach that time.
 * - Its tags are the video's, as [PhoneExaminer] reads a file's: an MP4's alone, Android reading none of a MOV's, an
 *   MKV's or a WebM's, whose song the file's name gives.
 */
internal object PhoneSounds : AudioStore.Sounds {
    const val CANT = "This phone finds no sound it can take out of that video. Give it the sound as an audio file, " +
        "or make the sheet on a computer."
    private const val MOST_MS = 120_000L
    private const val SAMPLE = 1 shl 20  // bytes of one sample at most, where the track names no more

    override fun take(video: File, into: File, stop: () -> Boolean): Map<String, List<String>>? {
        val head = video.inputStream().use { read -> ByteArray(AudioStore.HEAD).let { it.copyOf(maxOf(0, read.read(it))) } }
        val mp4 = !MATROSKA.indices.all { head.getOrNull(it) == MATROSKA[it] }
        if (mp4 && AudioStore.sniff(head) != null && !Mp4.hasPicture(video)) return null
        val extractor = MediaExtractor()
        try {
            try {
                extractor.setDataSource(video.path)
            } catch (e: IOException) {  // no container Android opens
                throw AudioStore.refusal("unread_video")
            }
            val formats = (0 until extractor.trackCount).map(extractor::getTrackFormat)
            val track = formats.indexOfFirst { mime(it).startsWith("audio/") }
            if (track < 0) {
                throw if (mp4 && Mp4.audioTrack(video)?.sound == false) AudioStore.refusal("no_sound") else cant()
            }
            extractor.selectTrack(track)
            val times = copy(extractor, formats[track], into, stop)
            val stated = length(formats[track])
            val first = times?.first
            if (first != null && cutShort(first, times.last, stated, ends = !mp4)) {
                val others = formats.indices - track
                if (mp4 || others.isEmpty() ||
                    cutShort(first, last(extractor, track, others, stated!!) - first, stated, ends = true)) {
                    throw AudioStore.refusal("unread_video")
                }
            }
            return PhoneExaminer.tags(video)
        } finally {
            extractor.release()
        }
    }

    /** The selected track's samples written to [into]; their times, or null where the copy was ended at the store's limits, length or size, before the track's end. */
    private fun copy(extractor: MediaExtractor, format: MediaFormat, into: File, stop: () -> Boolean): Times? {
        val until = SystemClock.elapsedRealtime() + MOST_MS
        val buffer = ByteBuffer.allocateDirect(maxOf(SAMPLE, number(format, MediaFormat.KEY_MAX_INPUT_SIZE)?.toInt() ?: 0)
            .coerceAtMost(16 * SAMPLE))
        val out = writer(format, into)
        try {
            val times = Times()
            var written = 0L
            while (true) {
                if (stop()) throw AudioStore.refusal("gone")
                if (SystemClock.elapsedRealtime() > until) throw AudioStore.refusal("unread_video")
                buffer.clear()
                val size = extractor.readSampleData(buffer, 0)
                if (size < 0) break
                val at = times.at(extractor.sampleTime)
                if (at > (AudioStore.MAX_SECONDS + 1) * 1e6 || written > AudioStore.AUDIO_MAX) {
                    out.finish()
                    return null
                }
                buffer.position(0).limit(size)
                out.write(buffer, size, at)
                written += size
                extractor.advance()
            }
            if (written == 0L) throw AudioStore.refusal("unread_video")
            out.finish()
            return times
        } finally {
            out.close()
        }
    }

    /** The time the last sample of the [others] starts at (us), read from the ones before [stated] on. */
    private fun last(extractor: MediaExtractor, sound: Int, others: List<Int>, stated: Long): Long {
        extractor.unselectTrack(sound)
        others.forEach(extractor::selectTrack)
        extractor.seekTo(stated, MediaExtractor.SEEK_TO_PREVIOUS_SYNC)
        var at = 0L
        while (extractor.sampleTime >= 0) {
            at = maxOf(at, extractor.sampleTime)
            if (!extractor.advance()) break
        }
        return at
    }

    /** A track's samples timed (us) from its [first], whose own time may be below 0 (a codec's delay), never back;
     * [last] the last one's. */
    internal class Times {
        var first: Long? = null
            private set
        var last = 0L
            private set

        fun at(time: Long): Long {
            val from = first ?: time.also { first = it }
            last = maxOf(last, time - from)
            return last
        }
    }

    /** Whether a track whose samples start at [first] (us), the last of them [last] after it, stops clearly before the
     * [stated] length (video.py's allowance, and a sample's own length): the time it [ends] at, as Matroska states it,
     * or the track's own length. Never where none is stated. */
    internal fun cutShort(first: Long, last: Long, stated: Long?, ends: Boolean): Boolean {
        if (stated == null) return false
        val most = minOf(if (ends) stated - first else stated, ((AudioStore.MAX_SECONDS + 1) * 1e6).toLong())
        return most - last > maxOf(700_000L, most / 50)
    }

    private interface Writer {
        fun write(sample: ByteBuffer, size: Int, at: Long)
        fun finish()
        fun close()
    }

    private fun writer(format: MediaFormat, into: File): Writer = when {
        mime(format) == MediaFormat.MIMETYPE_AUDIO_MPEG -> Frames(into)
        mime(format) == MediaFormat.MIMETYPE_AUDIO_AAC ->
            Muxed(into, format, MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4)
        mime(format) == MediaFormat.MIMETYPE_AUDIO_OPUS && Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q ->
            Muxed(into, format, MediaMuxer.OutputFormat.MUXER_OUTPUT_OGG)
        else -> throw cant()
    }

    private class Frames(into: File) : Writer {
        private val out = FileOutputStream(into)
        private val channel: WritableByteChannel = out.channel
        override fun write(sample: ByteBuffer, size: Int, at: Long) {
            while (sample.hasRemaining()) channel.write(sample)
        }
        override fun finish() = Unit
        override fun close() = out.close()
    }

    private class Muxed(into: File, format: MediaFormat, kind: Int) : Writer {
        private val muxer = MediaMuxer(into.path, kind)
        private val info = MediaCodec.BufferInfo()
        private val track = try {
            muxer.addTrack(format).also { muxer.start() }
        } catch (e: RuntimeException) {
            muxer.release()
            throw e
        }
        override fun write(sample: ByteBuffer, size: Int, at: Long) {
            info.set(0, size, at, MediaCodec.BUFFER_FLAG_KEY_FRAME)
            muxer.writeSampleData(track, sample, info)
        }
        override fun finish() = muxer.stop()
        override fun close() = try {
            muxer.release()
        } catch (e: IllegalStateException) {  // one given up before its end: the file goes with the refusal
        }
    }

    private fun cant() = AudioStore.AudioError(CANT, 415)

    private fun mime(format: MediaFormat): String = format.getString(MediaFormat.KEY_MIME).orEmpty()

    private fun length(format: MediaFormat): Long? = number(format, MediaFormat.KEY_DURATION)?.takeIf { it > 0 }

    private fun number(format: MediaFormat, key: String): Long? = if (!format.containsKey(key)) null else try {
        format.getLong(key)
    } catch (e: ClassCastException) {
        format.getInteger(key).toLong()
    }

    private val MATROSKA = byteArrayOf(0x1A, 0x45, 0xDF.toByte(), 0xA3.toByte())
}
