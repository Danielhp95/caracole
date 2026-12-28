package io.github.danielhp95.caracole.core.backup

import io.github.danielhp95.caracole.core.backup.internal.BackupTables
import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.index.Stamps
import io.github.danielhp95.caracole.core.json.JsonText
import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.library.internal.LibraryFiles
import io.github.danielhp95.caracole.core.library.internal.LyricsFiles
import io.github.danielhp95.caracole.core.library.internal.writes.Place
import io.github.danielhp95.caracole.core.sync.file.SyncFiles
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.io.File
import java.io.FilterInputStream
import java.io.FilterOutputStream
import java.io.IOException
import java.io.InputStream
import java.io.OutputStream
import java.nio.ByteBuffer
import java.nio.channels.FileChannel
import java.nio.file.Files
import java.nio.file.LinkOption
import java.nio.file.Path
import java.nio.file.StandardCopyOption
import java.nio.file.StandardOpenOption
import java.security.MessageDigest
import java.security.SecureRandom
import java.time.Instant
import java.util.zip.ZipEntry
import java.util.zip.ZipInputStream
import java.util.zip.ZipOutputStream

/** backup.Backup: a copy in the folder, its file, when it was made (by its name), its label and size (the copy's and
 * the bytes of the library's files it keeps), and how many of the kept files it names it holds no bytes of
 * ([missing]: a copy of the tables alone, as M1–3's take made before a sync, or one of a file that no longer held its
 * row's bytes as it was made). A restore of one that misses any is refused unless the library's files still hold
 * them, and it can't be exported. Its [schema] is caracole's schema version it was made at (null for a copy that
 * can't be read): one older than this caracole's is brought through the migrations as it is restored, one newer is
 * refused. [kept] is each kept file it holds, by SHA-256, with its bytes: the backups share them, so what several take is
 * [Backups.takes]'s, never their sizes' sum. */
data class Backup(val file: File, val at: Instant, val label: String?, val size: Long, val missing: Int = 0,
                  val schema: Int? = null, val kept: Map<String, Long> = emptyMap())

/** What a restore did to the library's files: how many it wrote (a kept file from its blob, the lyrics of a row) and
 * removed (a file kept since the backup, lyrics a row no longer has); and the backup it made first of the library as
 * it was ([first]: null when it was asked for none, or there was no room for one, [undoable] false then). */
data class Restored(val written: Int, val removed: Int, val first: File? = null, val undoable: Boolean = true)

/** A restore refused before it changed anything: the backup holds no bytes of the kept files at [paths] its rows
 * name, and the library's files there no longer hold them either, so the restore would leave rows naming bytes no
 * file holds. */
class NotRestorable(val paths: List<String>) : IllegalStateException(
    "the backup doesn't hold ${Backups.count(paths.size)}, and the library no longer does: ${Backups.some(paths)}")

/** A restore whose tables came back (in one savepoint) but not all of whose files did: a file that couldn't be
 * written or deleted ([cause]). Restoring the same backup again finishes it. */
class PartlyRestored(cause: IOException) : IOException(
    "its tables came back but not all its files (${cause.message ?: cause.javaClass.simpleName}): restore it again",
    cause)

/** A saved copy (Save a copy's zip) refused as it was taken in ([Backups.takeIn]), in words: nothing changed. */
class NotABackupFile(message: String, cause: Throwable? = null) : IOException(message, cause)

/** What [Backups.delete] did: the backups it [deleted], those it left because an export or a restore [held] them, and
 * the [bytes] it freed (the copies and the kept files no backup names any more). */
data class Deleted(val deleted: List<File>, val held: List<File>, val bytes: Long)

/**
 * The phone's backups: the library's tables, as a whole openable database (BackupTables: caracole's schema and the
 * phone's, the index tables empty), and the library's kept files by their SHA-256 in `stateDir/backups/blobs/`, each
 * kept once however many backups hold it and gone with the last of them, so that a restore leaves no row naming bytes
 * that differ. Each is `stateDir/backups/<label>-<UTC time>.sqlite`, its label one of [LABELS] (made by hand, the
 * daily one, the one before a sync takes anything), the newest [KEEP] of each label kept. None is made without free
 * space of twice what it needs, and a copy takes no old one's place before SQLite's quick check of it says "ok".
 *
 * A restore puts the tables and the kept files back but keeps this side's own records as they are now ([OwnRecords]:
 * its cooldowns, its pace, the records that gate a request, its sync records, the computer's settings), so no cooldown
 * met since is forgotten and the restored library is the phone's own change, given to the computer at the next sync.
 * One that can't put back every kept file's bytes is refused whole ([NotRestorable]). Every method that reads or writes
 * the database is called inside Database.write (or, for [restore], takes it).
 *
 * A backup being exported ([exportTo]) or restored ([restore]) is never rotated out, nor are the blobs it names swept,
 * until its export or restore ends, whatever ends beside it (a take-in, another backup made).
 *
 * A saved copy (an export's zip, from this phone or another) is taken in as a backup of its own label, [FROM_FILE]
 * ([takeIn]), checked whole first, and then restored as any backup is.
 */
object Backups {
    const val BY_HAND = "by-hand"
    const val DAILY = "daily"
    const val BEFORE_SYNC = "before-sync"

    /** The backup a restore makes first, of the library as it was, so that the restore can be undone ([restore]'s
     * `backupFirst`). */
    const val BEFORE_RESTORE = "before-restore"

    /** The labels a backup made on the phone may have. */
    val LABELS: List<String> = listOf(BY_HAND, DAILY, BEFORE_SYNC, BEFORE_RESTORE)

    /** The label of a saved copy taken in ([takeIn]): a backup in the folder as the others are, never one [make]s. */
    const val FROM_FILE = "from-a-file"

    /** The labels a backup in the folder may have. */
    private val NAMED: List<String> = LABELS + FROM_FILE

    /** How many backups of each label are kept. */
    const val KEEP = 3

    /** `stateDir/backups/`, and its folder of kept files. */
    const val FOLDER = "backups"
    const val BLOBS = "blobs"

    private const val SUFFIX = ".sqlite"
    private const val PART = ".part"

    /** The bytes free where a copy goes (a test gives less). */
    @Volatile
    var freeSpace: (File) -> Long = { it.usableSpace }

    /** The check a copy passes before it takes its place (a test makes it fail). */
    @Volatile
    internal var check: (File) -> Unit = BackupTables::quickCheck

    /** The most a saved copy taken in may hold in all, its members' bytes read (the Sync import's bound; a test
     * gives less). */
    @Volatile
    var takeInMax: Long = SyncFiles.IMPORT_MAX

    /** The most members a saved copy taken in may hold, its copy and its kept files (a test gives fewer). */
    @Volatile
    var takeInMembers: Int = 200_000

    /** The free space a take-in leaves the phone at least: checked as each member starts and every [ROOM_EVERY] bytes
     * staged, so a file whose size its provider doesn't say (or whose members inflate far past it) stops in words
     * before it fills the disk. */
    const val TAKE_IN_ROOM: Long = 128L shl 20
    private const val ROOM_EVERY: Long = 4L shl 20

    private val random = SecureRandom()

    /** What [rotate] and [sweep] check under, and the backups being exported or restored meanwhile (their absolute
     * paths, each with how many hold it), which neither deletes. */
    private val lock = Any()
    private val held = HashMap<String, Int>()

    /** How many backups are being made meanwhile: while any is, [sweep] deletes nothing, as the blobs a copy keeps (and
     * those it found kept already, which it keeps no copy of) are named by no backup until it takes its place. */
    private var making = 0

    /** The staging folders of the saved copies being taken in meanwhile (their names: [TAKING]...[PART]). */
    private val taking = HashSet<String>()
    private const val TAKING = ".take-"

    /** A backup of [db]'s library tables and of [lib]'s kept files, labelled [label], made [now]: its file, or null,
     * and none made, without free space of twice what it needs. IllegalArgumentException for a label not in
     * [LABELS]. */
    fun make(db: Db, lib: LibraryStore, stateDir: File, now: Instant, label: String): File? =
        makeAt(db, lib, stateDir, Stamps.of(now), label)

    /** [make] at [stamp] (a stored time): Take.backupBeforeSync's too. A blob that can't be written (no room, a write
     * that failed) is an IOException, and no backup is made: a file that can't be read, or no longer holds its row's
     * bytes, is one the backup doesn't hold ([Backup.missing]). [rotateNow] false leaves the older ones of its label
     * for its caller to rotate (a restore's, once it changed the library). */
    internal fun makeAt(db: Db, lib: LibraryStore, stateDir: File, stamp: String, label: String,
                        rotateNow: Boolean = true): File? {
        require(label in LABELS) { "no backup is labelled $label: a backup is ${LABELS.joinToString(", ")}" }
        val folder = File(stateDir, FOLDER)
        folder.mkdirs()
        folder.listFiles()?.filter { it.isFile && isCutShort(it.name) }?.forEach { it.delete() }
        synchronized(lock) {
            sweepTakes(folder)
            making++
        }
        var counted = true
        val target = File(folder, "$label-${Stamps.stampOf(stamp).replace(":", "")}$SUFFIX")
        val part = File(folder, "${target.name}.${hex(6)}$PART")
        val blobs = File(folder, BLOBS)
        try {
            val kept = keptRows(db)
            BackupTables.fresh(part)
            val fresh = kept.groupBy { it.second }.filterKeys { !File(blobs, it).isFile }
            val bytes = fresh.values.sumOf { rows -> rows.firstNotNullOfOrNull { size(lib, it.first) } ?: 0L }
            if (freeSpace(folder) < 2 * (part.length() + BackupTables.payload(db) + bytes)) return null
            BackupTables.copyInto(db, part)
            check(part)
            for ((sha, rows) in fresh) keepBlob(lib, blobs, sha, rows.map { it.first })
            Files.move(part.toPath(), target.toPath(), StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE)
        } catch (e: Throwable) {
            // The blobs this copy kept are named by no backup now.
            part.delete()
            synchronized(lock) {
                making--
                counted = false
                runCatching { sweep(folder) }
            }
            throw e
        } finally {
            part.delete()
            if (counted) synchronized(lock) { making-- }
        }
        synchronized(lock) {
            if (rotateNow) rotate(folder, label, target)
            sweep(folder)
        }
        return target
    }

    /** Whether a backup of caracole's [schema] (its `user_version`) can be restored here: one of this caracole's
     * schema or an older one's (brought through the migrations); never a newer one's, nor one of none (0). The
     * restore's refusal, the Backups screen's line and its Restore all ask this. */
    fun restorable(schema: Long): Boolean = schema in 1..Database.SCHEMA_VERSION.toLong()

    /** Whether [name] in the backups folder is what a copy cut short left: a `.part` (a backup's, or the copy a
     * restore of an older backup migrates) or the SQLite files beside one (`.part-journal`, `-wal`, `-shm`). */
    internal fun isCutShort(name: String): Boolean = PART_FILES.any { name.endsWith(it) }

    private val PART_FILES = listOf(PART, "$PART-journal", "$PART-wal", "$PART-shm")

    /** The backups in [stateDir], newest first. */
    fun list(stateDir: File): List<Backup> =
        (File(stateDir, FOLDER).listFiles()?.mapNotNull { of(it) } ?: emptyList())
            .sortedWith(compareByDescending<Backup> { it.at }.thenByDescending { it.file.name })

    /** The backup [file] is, by its name (a label of [LABELS], then its UTC time); null for a file that is none. */
    fun of(file: File): Backup? {
        if (!file.isFile) return null
        val (label, at) = named(file.name) ?: return null
        val blobs = File(file.parentFile, BLOBS)
        val shas = BackupTables.shasOf(file)
        val held = shas.mapNotNull { sha -> File(blobs, sha).takeIf { it.isFile }?.let { sha to it.length() } }.toMap()
        return Backup(file, at, label, file.length() + held.values.sum(), shas.size - held.size, BackupTables.schemaOf(file), held)
    }

    /** The bytes [backups], of one folder, take on the phone: each one's copy, and a kept file once however many of them
     * hold it; without those [beside] hold too, what deleting them frees. */
    fun takes(backups: List<Backup>, beside: List<Backup> = emptyList()): Long {
        val kept = HashMap<String, Long>()
        for (backup in backups) kept.putAll(backup.kept)
        for (backup in beside) kept.keys.removeAll(backup.kept.keys)
        return backups.sumOf { it.size - it.kept.values.sum() } + kept.values.sum()
    }

    /** The name an exported [backup] is offered under: `caracole-<label>-<UTC time>.zip`. */
    fun exportName(backup: Backup): String = "caracole-${backup.file.name.removeSuffix(SUFFIX)}.zip"

    /**
     * The backup [file] written to [out] as one zip: the copy under its own name, then each kept file it names, as
     * `blobs/<sha256>`, by SHA-256; an IOException naming them, and nothing written, for a backup that doesn't hold
     * every one ([Backup.missing]). Meanwhile the backup is never rotated out nor its blobs swept (a backup made
     * beside it, the daily one or a sync's). [out] is left open for its caller to close.
     */
    fun exportTo(file: File, out: OutputStream): Unit = holding(file, { require(of(file) != null) { "no backup at $file" } }) {
        val blobs = File(file.parentFile, BLOBS)
        val kept = BackupTables.keptOf(file)
        val lacking = kept.filter { !File(blobs, it.second).isFile }.map { it.first }
        if (lacking.isNotEmpty()) throw IOException("the backup doesn't hold ${count(lacking.size)}: ${some(lacking)}")
        // Its Deflater's memory freed as it ends, [out] left open for its caller.
        ZipOutputStream(unclosed(out)).use { zip ->
            zip.putNextEntry(ZipEntry(file.name))
            file.inputStream().use { it.copyTo(zip) }
            zip.closeEntry()
            for (sha in kept.mapTo(sortedSetOf()) { it.second }) {
                zip.putNextEntry(ZipEntry("$BLOBS/$sha"))
                File(blobs, sha).inputStream().use { it.copyTo(zip) }
                zip.closeEntry()
            }
            zip.finish()
        }
    }

    /**
     * A saved copy, the zip [exportTo] writes (from this phone or another), read from [input] and taken in as a backup
     * labelled [FROM_FILE] and named by the copy's own time (`from-a-file-<UTC time>.sqlite`), the newest [KEEP] of
     * them kept: its file, to restore as any backup is. [input] is left open for its caller to close.
     *
     * Read whole into a staging folder of its own before anything is placed: its members must be one copy named as a
     * backup is and `blobs/<sha256>` alone (no other name, folder or path, nor one twice; a member's name is never used
     * as a path), each blob its name's bytes by SHA-256, the copy one SQLite's quick check passes, of a schema this
     * caracole restores, whose kept files are exactly those blobs; at most [takeInMax] read in all and
     * [takeInMembers] members, none taken without free space of twice its [size] where it is known, and none staged
     * past leaving [TAKE_IN_ROOM] free. Otherwise a [NotABackupFile] in words, and the
     * backups folder as it was. A write that fails (the disk full, say) is its IOException, nothing placed either.
     */
    fun takeIn(input: InputStream, stateDir: File, size: Long?): File {
        val folder = File(stateDir, FOLDER)
        folder.mkdirs()
        if (size != null && size > takeInMax) throw NotABackupFile("it is more than a saved copy can be (${said(takeInMax)})")
        if (size != null && freeSpace(folder) < 2 * size) throw NotABackupFile("there isn't room for it on the phone")
        val stage = File(folder, "$TAKING${hex(6)}$PART")
        synchronized(lock) {
            sweepTakes(folder)
            taking += stage.name
        }
        try {
            if (!stage.mkdir()) throw IOException("$stage couldn't be made")
            // Its Inflater's memory freed as it ends, [input] left open for its caller.
            val (name, shas) = ZipInputStream(unclosed(input)).use { staged(it, stage) }
            val copy = File(stage, COPY)
            checkCopy(copy, shas)
            val stamp = name.substring(named(name)!!.first.length + 1, name.length - SUFFIX.length)
            val target = File(folder, "$FROM_FILE-$stamp$SUFFIX")
            val blobs = File(folder, BLOBS)
            synchronized(lock) {
                blobs.mkdirs()
                for (sha in shas) {
                    val to = File(blobs, sha)
                    if (!to.isFile) Files.move(File(File(stage, BLOBS), sha).toPath(), to.toPath(), StandardCopyOption.ATOMIC_MOVE)
                }
                Files.move(copy.toPath(), target.toPath(), StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE)
                rotate(folder, FROM_FILE, target)
                sweep(folder)
            }
            return target
        } finally {
            stage.deleteRecursively()
            synchronized(lock) { taking -= stage.name }
        }
    }

    /** [input], whose close does nothing: a zip stream over it is closed, freeing its native memory, and [input] is
     * left for its caller. */
    private fun unclosed(input: InputStream): InputStream = object : FilterInputStream(input) {
        override fun close() {}
    }

    /** [out], whose close only flushes it: as [unclosed], for a zip written to it. */
    private fun unclosed(out: OutputStream): OutputStream = object : FilterOutputStream(out) {
        override fun write(b: ByteArray, off: Int, len: Int) = out.write(b, off, len)
        override fun close() = out.flush()
    }

    /** In a staging folder: the copy taken in, and its blobs under [BLOBS]. */
    private const val COPY = "copy.sqlite"

    private val SHA256 = Regex("[0-9a-f]{64}")

    /** The members of [zip] written into [stage] ([COPY], `blobs/<sha256>`), each blob checked by its SHA-256 as it is
     * written: the copy's name and the blobs' SHA-256s; a [NotABackupFile] for anything else (see [takeIn]). */
    private fun staged(zip: ZipInputStream, stage: File): Pair<String, Set<String>> {
        val blobs = File(stage, BLOBS).also { it.mkdir() }
        var copy: String? = null
        val shas = LinkedHashSet<String>()
        var read = 0L
        var members = 0
        var roomAt = 0L
        fun room() {
            if (freeSpace(stage) < TAKE_IN_ROOM) throw NotABackupFile("there isn't room for it on the phone")
            roomAt = read
        }
        while (true) {
            val entry = try {
                zip.nextEntry
            } catch (e: IOException) {
                throw NotABackupFile("it isn't a whole zip (${e.message ?: e.javaClass.simpleName})", e)
            } ?: break
            if (++members > takeInMembers) {
                throw NotABackupFile("it holds more files than a saved copy can ($takeInMembers)")
            }
            room()
            val name = entry.name
            val sha = name.removePrefix("$BLOBS/").takeIf { name.startsWith("$BLOBS/") && SHA256.matches(it) }
            val to = when {
                sha != null -> {
                    if (!shas.add(sha)) throw NotABackupFile("it holds the file $sha twice")
                    File(blobs, sha)
                }
                !entry.isDirectory && '/' !in name && '\\' !in name && named(name) != null -> {
                    if (copy != null) throw NotABackupFile("it holds two copies of a library, $copy and $name")
                    copy = name
                    File(stage, COPY)
                }
                else -> throw NotABackupFile("it holds ${shown(name)}, which no saved copy of caracole's holds")
            }
            val digest = MessageDigest.getInstance("SHA-256")
            to.outputStream().use { out ->
                val buffer = ByteArray(1 shl 16)
                while (true) {
                    val n = try {
                        zip.read(buffer)
                    } catch (e: IOException) {
                        throw NotABackupFile("it isn't a whole zip (${e.message ?: e.javaClass.simpleName})", e)
                    }
                    if (n < 0) break
                    read += n
                    if (read > takeInMax) throw NotABackupFile("it holds more than a saved copy can (${said(takeInMax)})")
                    if (read - roomAt >= ROOM_EVERY) room()
                    digest.update(buffer, 0, n)
                    out.write(buffer, 0, n)
                }
                out.fd.sync()
            }
            if (sha != null && JsonText.hex(digest.digest()) != sha) {
                throw NotABackupFile("its file ${sha.take(12)}… isn't the bytes it is named by")
            }
        }
        return (copy ?: throw NotABackupFile("it holds no copy of a library: it isn't a saved copy of caracole's")) to shas
    }

    /** The copy taken in checked (see [takeIn]): a [NotABackupFile] unless it is whole, of a schema restored here, and
     * its kept files are exactly [shas]. */
    private fun checkCopy(copy: File, shas: Set<String>) {
        try {
            check(copy)
        } catch (e: Exception) {
            throw NotABackupFile("its copy of the library is damaged (${e.message ?: e.javaClass.simpleName})", e)
        }
        val schema = BackupTables.schemaOf(copy) ?: throw NotABackupFile("its copy of the library isn't a database")
        if (schema > Database.SCHEMA_VERSION) {
            throw NotABackupFile("it is a newer caracole's (schema $schema): update caracole on this phone first")
        }
        if (!restorable(schema.toLong())) throw NotABackupFile("its copy is no library of caracole's (schema $schema)")
        val named = try {
            BackupTables.keptOf(copy).mapTo(HashSet()) { it.second }
        } catch (e: Exception) {
            throw NotABackupFile("its copy holds no library of caracole's (${e.message ?: e.javaClass.simpleName})", e)
        }
        val lacking = named - shas
        if (lacking.isNotEmpty()) throw NotABackupFile("it doesn't hold ${count(lacking.size)}")
        val extra = shas - named
        if (extra.isNotEmpty()) throw NotABackupFile("it holds ${extra.size} files its copy of the library doesn't name")
    }

    /** A member's name for a line: at most 60 characters, its control characters as `?`. */
    private fun shown(name: String): String {
        val clean = name.map { if (it < ' ' || it == '\u007f') '?' else it }.joinToString("")
        return if (clean.length > 60) clean.take(60) + "…" else clean
    }

    /** A bound for a line: "8 GiB", "512 MiB", else its bytes. */
    private fun said(bytes: Long): String = when {
        bytes >= (1L shl 30) && bytes % (1L shl 30) == 0L -> "${bytes shr 30} GiB"
        bytes >= (1L shl 20) && bytes % (1L shl 20) == 0L -> "${bytes shr 20} MiB"
        else -> "$bytes bytes"
    }

    /** The staging folders a take-in killed midway left, none being taken in now (under [lock]). */
    private fun sweepTakes(folder: File) {
        folder.listFiles()?.filter {
            it.isDirectory && it.name.startsWith(TAKING) && it.name.endsWith(PART) && it.name !in taking
        }?.forEach { it.deleteRecursively() }
    }

    /**
     * [file]'s library back into [database], in one write: this side's own records read ([keep]), the library's
     * tables put back as the backup has them (BackupTables.restore: a file that is no backup of this caracole's is
     * refused and nothing changes) and those records written over them ([putBack]), in one savepoint; then the
     * library's files made the rows': each kept file whose bytes its file doesn't hold written from its blob, each
     * kept file of the rows before that the backup doesn't name deleted while it holds its row's bytes, and each
     * song's lyrics files written as its row has them.
     *
     * Refused whole, before anything changes, when it couldn't put back every kept file's bytes ([NotRestorable]: one
     * the backup holds no blob of, checked by its SHA-256, whose file no longer holds them either) or a path of the
     * rows, the backup's or the library's now, is no place in the library (an IOException: a link on it, say). A write
     * that fails after the tables came back is a [PartlyRestored]: restoring again finishes it.
     *
     * Given [backupFirst], a backup labelled [BEFORE_RESTORE] of the library as it is is made at that time first, in
     * the same write, so the restore can be undone by restoring it; with no room for one (the owner's choice of
     * 2026-12-20), the restore goes on with no way back, [Restored.undoable] false. It is made only once the
     * restore's checks pass (one refused makes none), takes an older one's place only once the tables came back, and
     * is deleted again when the restore fails before changing anything, so refused or failed restores never rotate
     * out the way back; a restore run again after a [PartlyRestored] makes none (its first run's undoes it). A blob that can't be written is
     * an IOException and nothing is restored. From its start to its end [file] is never rotated out nor its blobs
     * swept, by the backup made first (a [BEFORE_RESTORE] backup restored itself among them) or by a take-in or backup
     * that ends meanwhile.
     */
    fun restore(database: Database, lib: LibraryStore, file: File,
                keep: (Db) -> JsonObject = OwnRecords::document,
                putBack: (Db, JsonObject) -> Unit = OwnRecords::putBack,
                backupFirst: Instant? = null): Restored = database.writeBlocking { db ->
        holding(file) { restoreHeld(db, lib, file, keep, putBack, backupFirst) }
    }

    /** [block] run with [file] among the backups [rotate] never deletes, nor [sweep] the blobs of (a take-in or a
     * backup made beside it, the daily one or a sync's, may rotate and sweep meanwhile). */
    private fun <T> holding(file: File, first: () -> Unit = {}, block: () -> T): T {
        val key = keyOf(file)
        synchronized(lock) {
            first()
            held.merge(key, 1, Int::plus)
        }
        try {
            return block()
        } finally {
            synchronized(lock) { held.compute(key) { _, n -> if (n == null || n <= 1) null else n - 1 } }
        }
    }

    private fun keyOf(file: File): String = file.toPath().toAbsolutePath().normalize().toString()

    private fun restoreHeld(db: Db, lib: LibraryStore, file: File, keep: (Db) -> JsonObject,
                            putBack: (Db, JsonObject) -> Unit, backupFirst: Instant?): Restored {
        // The kept files of before, and those of a restore before this one that its files never caught up with (a
        // PartlyRestored's, [RESTORING] beside the backups): its tables came back, so they are no rows here any more.
        val owed = File(file.parentFile, RESTORING)
        val again = owed.isFile
        val pending = pending(owed)
        val before = (keptRows(db) + pending).distinct().sortedBy { it.first }
        val blobs = File(file.parentFile, BLOBS)
        val folder = file.parentFile
        // None made again on a restore run again: the library is half restored, and the first run's is its way back.
        val first = if (backupFirst == null || again) null else {
            refuseBeforeChanging(lib, file, blobs, before)
            makeAt(db, lib, folder.parentFile, Stamps.of(backupFirst), BEFORE_RESTORE, rotateNow = false)
        }
        writeOwed(owed, before)
        try {
            BackupTables.restore(db, file) { copy ->
                refuseUnlessWhole(lib, blobs, BackupTables.keptInCopy(db), before)
                val own = keep(db)
                copy()
                putBack(db, own)
            }
        } catch (e: Throwable) {
            if (pending.isEmpty()) owed.delete() else writeOwed(owed, pending)  // nothing changed: as it was
            // Nor is the backup made first anything to undo: gone, so no way back is rotated out for it.
            if (first != null) synchronized(lock) {
                first.delete()
                sweep(folder)
            }
            throw e
        }
        if (first != null) synchronized(lock) {
            rotate(folder, BEFORE_RESTORE, first)
            sweep(folder)
        }
        val done = try {
            putFiles(db, lib, blobs, before)
        } catch (e: IOException) {
            throw PartlyRestored(e)
        }
        owed.delete()
        return done.copy(first = first, undoable = backupFirst == null || first != null || again)
    }

    /** What the restore of [file] refuses before it changes anything, checked before a backup is made first, so a
     * refused one makes none: no backup there, one of a schema not restored here, or one that couldn't put back every
     * kept file's bytes ([refuseUnlessWhole]). A copy whose kept files can't be read is left for the restore to say
     * why. */
    private fun refuseBeforeChanging(lib: LibraryStore, file: File, blobs: File, before: List<Pair<String, String>>) {
        require(file.isFile) { "no backup at $file" }
        val schema = BackupTables.schemaOf(file)?.toLong() ?: 0L
        require(restorable(schema)) { "$file is no backup of this caracole's (schema $schema, not ${Database.SCHEMA_VERSION})" }
        val rows = try {
            BackupTables.keptOf(file)
        } catch (_: Exception) {
            return
        }
        refuseUnlessWhole(lib, blobs, rows, before)
    }

    /** Beside the backups: the kept files (path, SHA-256) before a restore whose files are not made its rows' yet,
     * `[path, sha]` each, which a restore run again deletes as the first would have. Never a backup's own name. */
    internal const val RESTORING = "restoring.json"

    private fun pending(owed: File): List<Pair<String, String>> = try {
        if (!owed.isFile) emptyList()
        else (PyJson.loads(owed.readText()) as? JsonArray).orEmpty().mapNotNull { row ->
            val pair = row as? JsonArray ?: return@mapNotNull null
            val rel = (pair.getOrNull(0) as? JsonPrimitive)?.takeIf { it.isString }?.content
            val sha = (pair.getOrNull(1) as? JsonPrimitive)?.takeIf { it.isString }?.content
            if (rel != null && sha != null) rel to sha else null
        }
    } catch (_: Exception) {
        emptyList()
    }

    /** [rows] written whole over [owed]: a temporary file, synced, then renamed. */
    private fun writeOwed(owed: File, rows: List<Pair<String, String>>) {
        val text = PyJson.dumps(JsonArray(rows.map { (rel, sha) -> JsonArray(listOf(JsonPrimitive(rel), JsonPrimitive(sha))) }))
        Place.writeAtomic(owed.toPath(), text.toByteArray(Charsets.UTF_8))
    }

    /** "1 of its files", "3 of its files". */
    internal fun count(n: Int): String = if (n == 1) "1 of its files" else "$n of its files"

    /** The first few of [paths], for a line. */
    internal fun some(paths: List<String>): String =
        paths.take(3).joinToString(", ") + if (paths.size > 3) ", …" else ""

    // --- the kept files ---------------------------------------------------------------------------------------------

    /** Each kept file's path and SHA-256, in path order. */
    private fun keptRows(db: Db): List<Pair<String, String>> =
        db.query("SELECT path, sha256 FROM files ORDER BY path") { it.text(0)!! to it.text(1)!! }

    /** The library's file at [rel] (a `files.path`), no component a link, ".." or empty: IOException otherwise. */
    private fun place(lib: LibraryStore, rel: String): Path {
        val parts = rel.split('/')
        if (parts.any { it.isEmpty() || it == "." || it == ".." || '\u0000' in it || '\\' in it }) {
            throw IOException("$rel is no place in the library")
        }
        var at = lib.libraryDir.toPath()
        for ((i, part) in parts.withIndex()) {
            at = at.resolve(part)
            val attrs = LibraryFiles.entry(at) ?: return parts.drop(i + 1).fold(at) { p, rest -> p.resolve(rest) }
            if (attrs.isSymbolicLink || (i < parts.size - 1 && !attrs.isDirectory)) {
                throw IOException("${parts.take(i + 1).joinToString("/")} is " +
                                  (if (attrs.isSymbolicLink) LibraryFiles.LINK else "not a folder"))
            }
        }
        return at
    }

    /** The size of the regular file at [rel], or null. */
    private fun size(lib: LibraryStore, rel: String): Long? = try {
        LibraryFiles.entry(place(lib, rel))?.takeIf { it.isRegularFile }?.size()
    } catch (_: IOException) {
        null
    }

    /**
     * The bytes of [sha] kept as `blobs/<sha>` from the first of [paths] whose file holds them, read once and checked
     * as they are copied: true; false, and none kept, when no file holds them any more (gone, a link, unreadable, other
     * bytes). A blob that can't be written is an IOException.
     */
    private fun keepBlob(lib: LibraryStore, blobs: File, sha: String, paths: List<String>): Boolean {
        for (rel in paths) {
            val source = try {
                place(lib, rel)
            } catch (_: IOException) {
                continue
            }
            if (LibraryFiles.entry(source)?.isRegularFile != true) continue
            val from = try {
                FileChannel.open(source, StandardOpenOption.READ, LinkOption.NOFOLLOW_LINKS)
            } catch (_: IOException) {
                continue // This file can't be read: another of the same bytes may be.
            }
            blobs.mkdirs()
            val tmp = File(blobs, ".$sha.${hex(4)}$PART").toPath()
            try {
                val held = from.use { copied(it, tmp, sha) }
                if (held) {
                    Files.move(tmp, File(blobs, sha).toPath(), StandardCopyOption.ATOMIC_MOVE)
                    return true
                }
            } finally {
                Files.deleteIfExists(tmp)
            }
        }
        return false
    }

    /** [from] copied into the new file [to], synced: whether what it read was the bytes of [sha]. A read that fails
     * is false (the file is one the backup doesn't hold); a write that fails, an IOException. */
    private fun copied(from: FileChannel, to: Path, sha: String): Boolean {
        val digest = MessageDigest.getInstance("SHA-256")
        FileChannel.open(to, StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE).use { out ->
            val buffer = ByteBuffer.allocate(1 shl 16)
            while (true) {
                val n = try {
                    from.read(buffer)
                } catch (_: IOException) {
                    return false
                }
                if (n < 0) break
                buffer.flip()
                digest.update(buffer.duplicate())
                while (buffer.hasRemaining()) out.write(buffer)
                buffer.clear()
            }
            out.force(true)
        }
        return JsonText.hex(digest.digest()) == sha
    }

    /** [NotRestorable] unless each of the backup's kept files [rows] is held by its file now or by its blob (checked
     * by its SHA-256); an IOException for a path of [rows] or [before] that is no place in the library. */
    private fun refuseUnlessWhole(lib: LibraryStore, blobs: File, rows: List<Pair<String, String>>,
                                  before: List<Pair<String, String>>) {
        for ((rel, _) in before) place(lib, rel)
        val lacking = rows.filter { (rel, sha) ->
            !Place.holds(place(lib, rel), sha, null) && !Place.holds(File(blobs, sha).toPath(), sha, null)
        }.map { it.first }
        if (lacking.isNotEmpty()) throw NotRestorable(lacking)
    }

    /** The library's files made the restored rows' (see [restore]). */
    private fun putFiles(db: Db, lib: LibraryStore, blobs: File, before: List<Pair<String, String>>): Restored {
        var written = 0
        var removed = 0
        val after = keptRows(db)
        for ((rel, sha) in after) {
            val path = place(lib, rel)
            if (Place.holds(path, sha, null)) continue
            val bytes = File(blobs, sha).readBytes()
            if (JsonText.hex(MessageDigest.getInstance("SHA-256").digest(bytes)) != sha) {
                throw IOException("the backup's copy of $rel is no longer its bytes")
            }
            Place.writeAtomic(path, bytes)
            written++
        }
        val named = after.map { it.first }.toSet()
        for ((rel, sha) in before) {
            if (rel in named) continue
            val path = place(lib, rel)
            if (Place.holds(path, sha, null)) {
                Files.delete(path)
                removed++
            }
        }
        // Each song's lyrics as its row has them now, a name holding anything but a regular file left alone.
        for (song in Songs.list(db)) {
            val (folder, _) = Place.folder(lib, song)
            for ((name, data) in LyricsFiles.of(song.lyricsJson)) {
                val path = try {
                    place(lib, "$folder/$name")
                } catch (_: IOException) {
                    continue
                }
                val attrs = LibraryFiles.entry(path)
                if (attrs != null && !attrs.isRegularFile) continue
                val there = if (attrs == null) null else LibraryFiles.regularBytes(path)
                if (data == null) {
                    if (attrs != null) {
                        Files.delete(path)
                        removed++
                    }
                } else if (there == null || !there.contentEquals(data)) {
                    Place.writeAtomic(path, data)
                    written++
                }
            }
        }
        return Restored(written, removed)
    }

    // --- the folder -------------------------------------------------------------------------------------------------

    /**
     * The backups named [names] in `stateDir/backups/` deleted, at the owner's ask (the Backups screen's Delete and
     * Delete all), then the kept files no backup left names any more ([sweep]): what it deleted, the backups it left
     * because an export or a restore holds them now, and the bytes it freed (the copies and the blobs swept).
     * Only what caracole made as a backup goes: a name of the folder alone (no folder, nor `..`), a backup's name
     * ([named]), a regular file, never a link (nor what it points to); any other name deletes nothing. A sweep while a
     * backup is being made deletes no blob ([making]): the next backup's sweep does. While a library is partly restored
     * ([RESTORING]: a [PartlyRestored], which a restore run again finishes), nothing is deleted: each asked is held.
     */
    fun delete(stateDir: File, names: Collection<String>): Deleted {
        val folder = File(stateDir, FOLDER)
        val asked = names.filter { it.isNotEmpty() && '/' !in it && '\\' !in it && !it.startsWith(".") && named(it) != null }
            .distinct().map { File(folder, it) }
            .filter { Files.isRegularFile(it.toPath(), LinkOption.NOFOLLOW_LINKS) }
        if (asked.isEmpty()) return Deleted(emptyList(), emptyList(), 0)
        val deleted = mutableListOf<File>()
        val left = mutableListOf<File>()
        var bytes = 0L
        synchronized(lock) {
            // A library partly restored ([RESTORING]) needs its backup and the kept files it names to finish: every
            // backup left, as held, and nothing swept, until a restore run again finishes it.
            if (File(folder, RESTORING).isFile) return Deleted(emptyList(), asked, 0)
            for (file in asked) {
                if (keyOf(file) in held) {
                    left += file
                    continue
                }
                val size = file.length()
                if (Files.deleteIfExists(file.toPath())) {
                    deleted += file
                    bytes += size
                }
            }
            val blobs = File(folder, BLOBS)
            val before = blobs.listFiles()?.filter { it.isFile }?.associate { it.name to it.length() } ?: emptyMap()
            sweep(folder)
            bytes += before.filterKeys { !File(blobs, it).exists() }.values.sum()
        }
        return Deleted(deleted, left, bytes)
    }

    /** A backup's label (of [NAMED]) and time by its name, `<label>-<yyyy-mm-ddTHHMMSSZ>.sqlite`; null for any other
     * name. */
    private fun named(name: String): Pair<String, Instant>? {
        if (!name.endsWith(SUFFIX)) return null
        val label = NAMED.firstOrNull { name.startsWith("$it-") } ?: return null
        val stamp = name.substring(label.length + 1, name.length - SUFFIX.length)
        if (stamp.length != 18 || stamp[10] != 'T' || stamp[17] != 'Z') return null
        val iso = "${stamp.substring(0, 13)}:${stamp.substring(13, 15)}:${stamp.substring(15, 17)}Z"
        return try {
            label to Instant.parse(iso)
        } catch (_: Exception) {
            null
        }
    }

    /** The copies of [label] beyond its newest [KEEP] deleted, oldest first, never [made] nor one being exported or
     * restored (under [lock]). */
    private fun rotate(folder: File, label: String, made: File) {
        val copies = folder.listFiles()?.filter { it.isFile && named(it.name)?.first == label }
            ?.sortedBy { it.name } ?: return
        copies.filter { it != made && keyOf(it) !in held }
            .take(maxOf(0, copies.size - KEEP))
            .forEach { it.delete() }
    }

    /** Each kept file's bytes no backup names any more deleted, with what a copy left half made (under [lock]); nothing
     * while a backup is being made ([making]): the next sweep deletes them. */
    private fun sweep(folder: File) {
        if (making > 0) return
        val blobs = File(folder, BLOBS)
        val held = blobs.listFiles() ?: return
        val named = folder.listFiles()?.filter { it.isFile && named(it.name) != null }
            ?.flatMap { BackupTables.shasOf(it) }?.toSet() ?: emptySet()
        for (blob in held) if (blob.isFile && (blob.name.endsWith(PART) || blob.name !in named)) blob.delete()
    }

    private fun hex(n: Int): String = JsonText.hex(ByteArray(n).also { random.nextBytes(it) })
}
