package io.github.danielhp95.caracole.youtube

import java.io.File
import java.nio.file.Files
import java.util.concurrent.TimeUnit
import java.util.zip.ZipFile
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.boolean
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/**
 * Chaquopy's archives as youtube/trim.json cut them (youtube/build.gradle.kts's `TrimPython`, the last action of
 * Chaquopy's own tasks: the very files the APKs carry, this variant's), held to what yt-dlp needs of them: the trace
 * (trim_trace.py, run by the shell's python3.13 with the archives cut as its whole path) builds YoutubeDL of each of
 * youtube.json's phone templates, finds YouTube's extractors for a watch address and a search and loads them, imports
 * every module of YouTube's extractor (its challenge solvers' providers among them) and yt-dlp-ejs's scripts, and
 * downloads a clip through the glue with the download template. A yt-dlp bump (android/scripts/bump-ytdlp.sh) that
 * needs a module the cut leaves out fails here: add it to trim.json.
 */
class YtDlpTrimTest {
    private val python = requireNotNull(System.getProperty("caracole.youtube.python"))
    private val trimFile = File(requireNotNull(System.getProperty("caracole.youtube.trim")))
    private val trim = Json.parseToJsonElement(trimFile.readText()).jsonObject
    private val assets = requireNotNull(System.getProperty("caracole.youtube.trimmed")).split(File.pathSeparator)
        .map { File(it, "chaquopy") }

    private fun list(name: String): List<String> = trim.getValue(name).jsonArray.map { it.jsonPrimitive.content }
    private fun archive(name: String): File = assets.map { File(it, name) }.single { it.isFile }
    private fun names(file: File): List<String> = ZipFile(file).use { zip -> zip.entries().toList().map { it.name } }

    @Test
    fun `the archives hold what trim_json keeps and nothing it leaves out`() {
        val requirements = names(archive("requirements-common.imy"))
        val extractors = requirements.filter { it.startsWith("yt_dlp/extractor/") && it != "yt_dlp/extractor/" }
            .map { it.removePrefix("yt_dlp/extractor/") }
        val modules = extractors.filter { '/' !in it }.map { it.removeSuffix(".pyc") }.toSet()
        assertEquals(list("extractor_modules").toSet(), modules)
        assertEquals(list("extractor_packages").toSet(), extractors.filter { '/' in it }.map { it.substringBefore('/') }.toSet())
        assertTrue(requirements.any { it.startsWith("yt_dlp_ejs/") }, "yt-dlp-ejs is kept whole")

        val stdlib = names(archive("stdlib-common.imy"))
            .map { if ('/' in it) it.substringBefore('/') else it.removeSuffix(".pyc") }.toSet()
        assertEquals(emptySet(), stdlib intersect list("stdlib").toSet())
        assertTrue("json" in stdlib && "encodings" in stdlib && "getpass" in stdlib, "$stdlib")

        val natives = assets.flatMap { dir -> dir.listFiles().orEmpty().filter { Regex("stdlib-.+\\.imy").matches(it.name) } }
            .filter { it.name != "stdlib-common.imy" }
        assertTrue(natives.isNotEmpty(), "no stdlib-<abi>.imy in $assets")
        for (file in natives) {
            val held = names(file).map { it.substringBefore('.') }.toSet()
            assertEquals(emptySet(), held intersect list("native").toSet(), file.name)
            // The owner kept the CJK codecs (2026-12-18): a page in GBK or Shift-JIS still decodes.
            assertTrue(held.containsAll(listOf("_codecs_cn", "_codecs_jp", "_multibytecodec", "_ssl")), "${file.name}: $held")
        }
    }

    @Test
    fun `yt-dlp runs what the phone asks of it from the archives cut`() {
        val dir = Files.createTempDirectory("caracole-trim-").toFile()
        try {
            val script = File(dir, "trim_trace.py")
            script.writeBytes(requireNotNull(javaClass.getResourceAsStream("/trim_trace.py")).readBytes())
            val args = File(dir, "args.json")
            val scratch = File(dir, "scratch").apply { mkdirs() }
            args.writeText(JsonObject(mapOf(
                "requirements" to archive("requirements-common.imy").absolutePath,
                "stdlib" to archive("stdlib-common.imy").absolutePath,
                "trim" to trimFile.absolutePath,
                "youtube_json" to File(requireNotNull(System.getProperty("caracole.youtube.data"))).absolutePath,
                "glue" to File(requireNotNull(System.getProperty("caracole.youtube.glue"))).absolutePath,
                "clip" to File(requireNotNull(System.getProperty("caracole.youtube.clip"))).absolutePath,
                "scratch" to scratch.absolutePath,
            ).mapValues { JsonPrimitive(it.value) }).toString())
            val process = ProcessBuilder(python, "-I", "-S", "-B", script.path, args.path)
                .directory(scratch).redirectError(File(dir, "python-stderr")).start()
            val said = process.inputStream.readBytes().decodeToString()
            assertTrue(process.waitFor(120, TimeUnit.SECONDS), "python3.13 didn't end")
            val stderr = File(dir, "python-stderr").readText()
            assertEquals(0, process.exitValue(), "$said\n$stderr")
            val trace = Json.parseToJsonElement(said.trim().lines().last()).jsonObject

            // A module some import asked for and found nowhere: yt-dlp's optional packages the phone never had
            // (pip installs no dependency) are fine; one trim.json leaves out is a cut too deep, unless trim.json
            // calls it optional to yt-dlp.
            val cut = list("stdlib").toSet() + list("native")
            val optional = list("optional").toSet()
            val tooDeep = (trace.getValue("missing") as JsonArray).map { it.jsonPrimitive.content }.filter { name ->
                name !in optional && (name.substringBefore('.') in cut || name.startsWith("yt_dlp"))
            }
            assertEquals(emptyList(), tooDeep, "modules the cut left out that yt-dlp asked for")

            val downloaded = trace.getValue("downloaded").jsonObject
            assertEquals(0, downloaded.getValue("status").jsonPrimitive.int, downloaded.getValue("err").jsonPrimitive.content)
            assertTrue(downloaded.getValue("same").jsonPrimitive.boolean, "the clip downloaded whole")
            assertTrue(downloaded.getValue("out").jsonPrimitive.content.contains("\"filepath\""), downloaded.toString())
        } finally {
            dir.deleteRecursively()
        }
    }
}
