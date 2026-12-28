package io.github.danielhp95.caracole.server.files

import java.io.File
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.channels.FileChannel

/**
 * An MP3 as a sheet's player gets it (web/mp3.py, the same to the byte: vectors/web/mp3.jsonl): its own frames after an
 * MP4's head ([headOf]), which names every frame's place. An MP3 names none, so after a jump a browser guesses where it
 * landed, and its clock, by which the beats light, stays wrong by its guess's error. Nothing is decoded, nothing written.
 */
object Mp3 {
    /** The MP4's [head], and where in the MP3 the bytes [begin][begins] that follow it, to the file's end. */
    class Headed(val head: ByteArray, val begins: Long)

    @Volatile private var last: Pair<String, Headed?>? = null

    /** mp3.head_of: null for a file with no layer III frames whose lengths can be told. The last file's is kept: a player
     * asks for a recording piece by piece. An IOException for a file that can't be read. */
    fun headOf(file: File): Headed? {
        val now = listOf(file.path, file.lastModified(), file.length()).joinToString("\u0000")
        last?.takeIf { it.first == now }?.let { return it.second }
        val data = RandomAccessFile(file, "r").use { it.channel.map(FileChannel.MapMode.READ_ONLY, 0, it.length()) }
        return head(data).also { last = now to it }
    }

    private fun head(data: ByteBuffer): Headed? {
        val frames = Frames(data)
        val first = frames.places.firstOrNull() ?: return null
        fun mp4(length: Int) = mp4(frames, IntArray(frames.places.size) { frames.places[it] - first + length }, data.limit() - first)
        return Headed(mp4(mp4(0).size), first.toLong())
    }

    private val KBPS_1 = intArrayOf(32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)  // MPEG 1's, by the header's bits less 1
    private val KBPS_2 = intArrayOf(8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)  // MPEG 2's and 2.5's
    private val HZ = mapOf(3 to intArrayOf(44100, 48000, 32000), 2 to intArrayOf(22050, 24000, 16000), 0 to intArrayOf(11025, 12000, 8000))
    private val NO_SOUND = listOf("Xing", "Info", "VBRI")  // in a first frame that says how the rest was made

    /** A frame's [length], and its MPEG [version]'s and sample rate's bits ([hz]). */
    private class Frame(val length: Int, val version: Int, val hz: Int) {
        fun like(other: Frame?) = other != null && other.version == version && other.hz == hz
    }

    /** mp3._frames: where each frame begins ([places]), its length ([sizes]), and what they are. */
    private class Frames(private val data: ByteBuffer) {
        var places: List<Int> = emptyList()
        var sizes: List<Int> = emptyList()
        var hz = 0
        var samples = 0
        var channels = 0

        init {
            var at = 0
            while (at + 10 <= data.limit() && byte(at) == 'I'.code && byte(at + 1) == 'D'.code && byte(at + 2) == '3'.code) {
                at += 10 + (byte(at + 6) shl 21 or (byte(at + 7) shl 14) or (byte(at + 8) shl 7) or byte(at + 9)) +
                    (byte(at + 5) shr 4 and 1) * 10
            }
            val places = ArrayList<Int>()
            val sizes = ArrayList<Int>()
            var kind: Frame? = null
            var inside = false
            while (at < data.limit()) {
                val found = frame(at)
                val after = at + (found?.length ?: 0)
                inside = found != null && (kind == null || found.like(kind)) && after <= data.limit() &&
                    (inside || after == data.limit() || found.like(frame(after)))
                if (inside) {
                    kind = found
                    places.add(at)
                    sizes.add(found!!.length)
                    at = after
                } else {
                    do at++ while (at < data.limit() && byte(at) != 0xFF)
                }
            }
            if (kind != null) {
                val begins = String(ByteArray(minOf(40, data.limit() - places[0])) { byte(places[0] + it).toByte() }, Charsets.ISO_8859_1)
                val skip = if (NO_SOUND.any { it in begins }) 2 else 0
                this.places = places.drop(skip)
                this.sizes = sizes.drop(skip)
                hz = HZ.getValue(kind.version)[kind.hz]
                samples = if (kind.version == 3) 1152 else 576
                channels = if (begins[3].code shr 6 == 3) 1 else 2
            }
        }

        private fun byte(at: Int): Int = data.get(at).toInt() and 0xFF

        private fun frame(at: Int): Frame? {
            if (at + 4 > data.limit() || byte(at) != 0xFF || byte(at + 1) and 0xE6 != 0xE2) return null  // layer III's sync
            val version = byte(at + 1) shr 3 and 3
            val kbps = byte(at + 2) shr 4
            val hz = byte(at + 2) shr 2 and 3
            if (version == 1 || kbps == 0 || kbps == 15 || hz == 3) return null
            val rate = (if (version == 3) KBPS_1 else KBPS_2)[kbps - 1] * 1000
            return Frame((if (version == 3) 144 else 72) * rate / HZ.getValue(version)[hz] + (byte(at + 2) shr 1 and 1), version, hz)
        }
    }

    private fun box(kind: String, vararg parts: ByteArray): ByteArray {
        val size = 8 + parts.sumOf { it.size }
        return ByteBuffer.allocate(size).putInt(size).put(bytes(kind)).also { box -> parts.forEach { box.put(it) } }.array()
    }

    private fun bytes(text: String): ByteArray = text.toByteArray(Charsets.ISO_8859_1)
    private fun n(vararg numbers: Int): ByteArray = ByteBuffer.allocate(4 * numbers.size).also { all -> numbers.forEach { all.putInt(it) } }.array()

    /** mp3._mp4: the head for [frames] at [places] in the MP4, up to its [sound] bytes' beginning. */
    private fun mp4(frames: Frames, places: IntArray, sound: Int): ByteArray {
        val count = places.size
        val length = count * frames.samples
        val matrix = n(0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000)
        val config = bytes("\u0004\u000d" + (if (frames.samples == 1152) "\u006b" else "\u0069") + "\u0015") + ByteArray(11)  // MPEG 1's audio, or 2's
        val esds = box("esds", n(0), bytes("\u0003\u0015\u0000\u0001\u0000"), config, bytes("\u0006\u0001\u0002"))
        val entry = box("mp4a", ByteArray(6), bytes("\u0000\u0001"), ByteArray(8), n(frames.channels shl 16 or 16), ByteArray(4),
                        n(frames.hz shl 16), esds)
        val table = box("stbl", box("stsd", n(0, 1), entry), box("stts", n(0, 1, count, frames.samples)), box("stsc", n(0, 1, 1, 1, 1)),
                        box("stsz", n(0, 0, count, *frames.sizes.toIntArray())), box("stco", n(0, count, *places)))
        val media = box("mdia", box("mdhd", n(0, 0, 0, frames.hz, length), n(0x55C40000)), box("hdlr", n(0, 0), bytes("soun"), ByteArray(13)),
                        box("minf", box("smhd", n(0, 0)), box("dinf", box("dref", n(0, 1), box("url ", n(1)))), table))
        val track = box("trak", box("tkhd", n(7, 0, 0, 1, 0, length, 0, 0, 0, 0x01000000), matrix, n(0, 0)), media)
        val movie = box("mvhd", n(0, 0, 0, frames.hz, length, 0x10000, 0x01000000, 0, 0), matrix, ByteArray(24), n(2))
        return box("ftyp", bytes("isom"), n(512), bytes("isommp41")) + box("moov", movie, track) + n(8 + sound) + bytes("mdat")
    }
}
