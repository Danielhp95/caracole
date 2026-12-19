// youtube: yt-dlp under Chaquopy's Python (the phone-youtube design's §3.1 and §3.5), an Android library linked into
// both builds of the app (stage Y5.1; the release's for arm64-v8a alone, app/build.gradle.kts), with its notices. Every
// piece is youtube/pins.json's: Chaquopy's plugin (settings.gradle.kts) and its Python, and the two pure wheels, yt-dlp
// and yt-dlp-ejs, which android/flake.nix fetches by URL and SHA-256 into CARACOLE_YTDLP_WHEELS and pip installs from
// there alone, `--no-index --no-deps`. Its device tests (YtDlpVersionTest, QjsTest, YtDlpServiceTest, KillTest) are run
// by `android/scripts/device-test.sh --youtube`; PinsTest, GlueTest and GlueRefusalTest, on the JVM, are in `gradle
// test`.
import groovy.json.JsonSlurper
import java.util.zip.ZipEntry
import java.util.zip.ZipFile
import java.util.zip.ZipOutputStream
import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    id("com.android.library")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}

val pinsFile: File = file("pins.json")
val pins = JsonSlurper().parse(pinsFile) as Map<*, *>
fun pin(name: String): Map<*, *> = pins[name] as Map<*, *>

/** What this module's tasks need from android/flake.nix's shell and is missing, each in words naming it; checked by
 * [checkEngine], which every task of this module that reads them runs first, so a build without them fails there,
 * naming them, and a build of another module (`gradle :core:test`), or this one's help and clean, runs without them. */
val missing = mutableListOf<String>()

/** The folder of the two wheels, android/flake.nix's CARACOLE_YTDLP_WHEELS. */
val wheels: File = System.getenv("CARACOLE_YTDLP_WHEELS")?.takeIf { it.isNotBlank() }?.let(::File)
    ?: File("CARACOLE_YTDLP_WHEELS-unset").also {
        missing += "CARACOLE_YTDLP_WHEELS is unset: run Gradle in android/flake.nix's shell " +
            "(`nix develop ./android -c gradle …`), which fetches youtube/pins.json's wheels into it"
    }
/** A pinned wheel's file in [wheels], by its URL's name. */
fun wheel(name: String): File = File(wheels, (pin(name)["url"] as String).substringAfterLast('/'))

/** QuickJS-NG's source, android/flake.nix's CARACOLE_QUICKJS_SRC: pins.json's tag's tree, which native/CMakeLists.txt
 * builds into `libqjs.so`. */
val quickjsSrc: File = System.getenv("CARACOLE_QUICKJS_SRC")?.takeIf { it.isNotBlank() }?.let(::File)
    ?: File("CARACOLE_QUICKJS_SRC-unset").also {
        missing += "CARACOLE_QUICKJS_SRC is unset: run Gradle in android/flake.nix's shell " +
            "(`nix develop ./android -c gradle …`), which fetches youtube/pins.json's QuickJS-NG source into it"
    }

/** Chaquopy's buildPython, which must be the app's Python's minor version (pins.json's `python`): `python3.13` on PATH,
 * android/flake.nix's, never another Python found by chance. */
val pythonVersion = pins["python"] as String
val buildPythonPath: String = System.getenv("PATH").orEmpty().split(File.pathSeparator)
    .map { File(it, "python$pythonVersion") }.firstOrNull { it.canExecute() }?.absolutePath
    ?: "python$pythonVersion".also {
        missing += "python$pythonVersion is not on PATH: Chaquopy's buildPython must be Python $pythonVersion, " +
            "android/flake.nix's shell's (`nix develop ./android -c gradle …`)"
    }

val checkEngine by tasks.registering {
    description = "Fails, naming it, when android/flake.nix's shell's wheels, QuickJS-NG or python3.13 are missing."
    val said = missing.toList()
    doLast { if (said.isNotEmpty()) throw GradleException(said.joinToString("\n")) }
}
// The tasks that read them, Chaquopy's (`…Python…`), CMake's and the JVM's tests; never help or clean.
tasks.configureEach {
    if (name.contains("Python") || name.contains("CMake") || this is Test) dependsOn(checkEngine)
}

android {
    namespace = "io.github.danielhp95.caracole.youtube"
    compileSdk = 36
    buildToolsVersion = "36.0.0"
    // r28c, android/flake.nix's ndkVersion: its llvm-strip strips the native libraries this module's test APK packages.
    ndkVersion = "28.2.13676358"

    defaultConfig {
        minSdk = 26
        testInstrumentationRunner = "io.github.danielhp95.caracole.youtube.YoutubeTestRunner"
        // The app's two ABIs (app/build.gradle.kts): Chaquopy's Python 3.12 and later is 64-bit alone.
        ndk { abiFilters += listOf("arm64-v8a", "x86_64") }
    }

    // QuickJS-NG's qjs as `libqjs.so`, for the two ABIs, by android/flake.nix's CMake (native/CMakeLists.txt, its
    // reproducibility flags autochords/native/'s), from CARACOLE_QUICKJS_SRC.
    defaultConfig.externalNativeBuild.cmake {
        arguments += "-DQUICKJS_SRC=${quickjsSrc.absolutePath}"
        targets += "qjs"
    }
    externalNativeBuild {
        cmake {
            path = file("native/CMakeLists.txt")
            version = "3.31.6"
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

}

/** pins.json, as the device test's asset (youtube/pins.json), so YtDlpVersionTest holds the running Python to it. */
abstract class CopyPins : DefaultTask() {
    @get:InputFile abstract val pins: RegularFileProperty
    @get:OutputDirectory abstract val out: DirectoryProperty

    @TaskAction
    fun copy() {
        val dir = out.get().asFile.apply { deleteRecursively() }.resolve("youtube").apply { mkdirs() }
        pins.get().asFile.copyTo(dir.resolve("pins.json"))
    }
}
val copyPins by tasks.registering(CopyPins::class) {
    pins.set(pinsFile)
    out.set(layout.buildDirectory.dir("generated/pinsAssets"))
}
// The variant API's generated folder, which carries the task's dependency (the sourceSets' srcDir of the task
// provider didn't: a clean build's mergeDebugAndroidTestAssets ran without copyPins).
androidComponents.onVariants { variant ->
    variant.deviceTests.values.forEach {
        it.sources.assets?.addGeneratedSourceDirectory(copyPins, CopyPins::out)
        // The test APK's libqjs.so extracted to its native library folder, where QjsTest runs it, as the debug app's
        // (app/build.gradle.kts).
        it.packaging.jniLibs.useLegacyPackaging.set(true)
    }
}

/**
 * The notices of what this module ships (the phone-youtube design's §3.6), as the APK's assets `licenses/youtube/` (as
 * the chord models' are `chords/licenses/`, ml/build.gradle.kts): licenses/'s own texts (CPython's, Chaquopy's,
 * OpenSSL's, libffi's, bzip2's, xz's, certifi's and the README, each that project's own at the version Chaquopy's
 * Python carries); the pinned wheels' LICENSEs, yt-dlp's and yt-dlp-ejs's; the notice yt-dlp-ejs's lib.min.js begins
 * with (its bundled meriyah's and astring's), verbatim; QuickJS-NG's LICENSE from its pinned source. The app's
 * NoticesTest holds each to its source, and the APKs to the folder.
 */
abstract class CopyLicences : DefaultTask() {
    @get:InputDirectory abstract val committed: DirectoryProperty
    @get:InputFile abstract val ytdlp: RegularFileProperty
    @get:InputFile abstract val ejs: RegularFileProperty
    @get:InputFile abstract val quickjs: RegularFileProperty
    @get:OutputDirectory abstract val out: DirectoryProperty

    @TaskAction
    fun copy() {
        val dir = out.get().asFile.apply { deleteRecursively() }.resolve("licenses/youtube").apply { mkdirs() }
        committed.get().asFile.listFiles().orEmpty().filter { it.isFile }.forEach { it.copyTo(dir.resolve(it.name)) }
        fun entry(wheel: File, matches: (String) -> Boolean): ByteArray = ZipFile(wheel).use { zip ->
            val found = zip.entries().toList().filter { matches(it.name) }
            check(found.size == 1) { "$wheel: one entry expected, found ${found.map { it.name }}" }
            zip.getInputStream(found.single()).readBytes()
        }
        val licence: (String) -> Boolean = { it.endsWith(".dist-info/licenses/LICENSE") }
        dir.resolve("yt-dlp-LICENSE").writeBytes(entry(ytdlp.get().asFile, licence))
        dir.resolve("yt-dlp-ejs-LICENSE").writeBytes(entry(ejs.get().asFile, licence))
        val js = String(entry(ejs.get().asFile) { it.endsWith("/solver/lib.min.js") }, Charsets.UTF_8)
        val start = js.indexOf("/*!")
        val end = js.indexOf("*/", start)
        check(start >= 0 && end > start) { "yt-dlp-ejs's lib.min.js begins with no /*! notice */" }
        dir.resolve("yt-dlp-ejs-BUNDLED").writeText(js.substring(start, end + 2) + "\n")
        quickjs.get().asFile.copyTo(dir.resolve("quickjs-ng-LICENSE"))
    }
}
val copyLicences by tasks.registering(CopyLicences::class) {
    dependsOn(checkEngine)
    committed.set(layout.projectDirectory.dir("licenses"))
    ytdlp.set(wheel("ytdlp"))
    ejs.set(wheel("ejs"))
    quickjs.set(File(quickjsSrc, "LICENSE"))
    out.set(layout.buildDirectory.dir("generated/licenceAssets"))
}
// A folder, and the tasks that read this module's assets made to wait for it (ml/build.gradle.kts's pattern: srcDir of
// a task carries no dependency on AGP's legacy source sets).
android.sourceSets.getByName("main").assets.srcDir(layout.buildDirectory.dir("generated/licenceAssets"))
tasks.matching {
    it.name != "copyLicences" && (it.name.endsWith("Assets") || it.name.contains("Lint") || it.name.startsWith("lint"))
}.configureEach { dependsOn(copyLicences) }

chaquopy {
    defaultConfig {
        version = pythonVersion
        buildPython(buildPythonPath)
        pip {
            // The two wheels alone, from the Nix folder: no index, no dependency (yt-dlp[default]'s brotli,
            // pycryptodomex, websockets and curl_cffi are native packages the phone doesn't need: §3.1).
            options("--no-index", "--no-deps")
            install(wheel("ytdlp").absolutePath)
            install(wheel("ejs").absolutePath)
        }
        // Our own code as source; the wheels and the standard library compiled (§3.4's trimming). The standard
        // library's other trimming, the modules yt-dlp never imports (tkinter, idlelib, test, ensurepip, lib2to3,
        // pydoc_data), is Chaquopy's own: it packages none of them (and 3.13 has no lib2to3), which YtDlpVersionTest
        // checks; Chaquopy has no setting to leave out more.
        pyc {
            src = false
        }
    }
}

/**
 * youtube/trim.json's cut of what Chaquopy packages, as the last action of its own tasks, so that its build.json hashes
 * the archives cut, and both builds (and this module's test APK) carry them so:
 * - `requirements-common.imy`: yt-dlp's extractors of YouTube alone (`yt_dlp/extractor/youtube/`) and the few modules
 *   beside them it loads (`extractor_modules`); every other site's, some 940 modules, left out. yt-dlp's
 *   lazy_extractors imports a site's module only when a URL is that site's, and the phone gives it YouTube's alone.
 * - `stdlib-common.imy`: the standard library's modules nothing of the app's imports (`stdlib`: debuggers, test
 *   frameworks, mail and FTP clients, profilers, Python's sqlite3), each a top-level module or package.
 * - `stdlib-<abi>.imy`: their native modules (`native`: _sqlite3, the test modules, the subinterpreters'), the CJK
 *   codecs kept. yt-dlp's sqlite3 is optional, for browsers' cookies, which the phone's argv never reads. Python's own
 *   SQLite library stays: Chaquopy's AndroidPlatform loads libsqlite3_python.so and libsqlite3_chaquopy.so by name as
 *   Python starts, whether _sqlite3 is there or not.
 * Every archive kept is written again in its own order, each entry as it was (its name, its times, its method),
 * deflated by the build's JDK: the same input gives the same bytes. YtDlpTrimTest runs yt-dlp from the archives cut.
 */
val trimFile: File = file("trim.json")

class TrimPython(private val rules: File, private val outputs: FileCollection) : Action<Task> {
    override fun execute(task: Task) {
        @Suppress("UNCHECKED_CAST")
        val trim = JsonSlurper().parse(rules) as Map<String, List<String>>
        val modules = trim.getValue("extractor_modules").toSet()
        val packages = trim.getValue("extractor_packages").toSet()
        val stdlib = trim.getValue("stdlib").toSet()
        val native = trim.getValue("native").toSet()
        fun requirement(name: String): Boolean {
            val rest = name.removePrefix("yt_dlp/extractor/").takeIf { it != name && it.isNotEmpty() } ?: return true
            return if ('/' in rest) rest.substringBefore('/') in packages else rest.removeSuffix(".pyc") in modules
        }
        fun standard(name: String) = (if ('/' in name) name.substringBefore('/') else name.removeSuffix(".pyc")) !in stdlib
        fun nativeModule(name: String) = name.substringBefore('.') !in native
        for (dir in outputs.files) {
            dir.walkTopDown().filter { it.isFile }.sortedBy { it.path }.forEach { file ->
                when {
                    file.name == "requirements-common.imy" -> rezip(file, ::requirement)
                    file.name == "stdlib-common.imy" -> rezip(file, ::standard)
                    file.name.startsWith("stdlib-") && file.name.endsWith(".imy") -> rezip(file, ::nativeModule)
                }
            }
        }
    }

    private fun rezip(file: File, keep: (String) -> Boolean) {
        val cut = File(file.path + ".cut")
        ZipFile(file).use { zip ->
            ZipOutputStream(cut.outputStream().buffered()).use { out ->
                for (entry in zip.entries()) {
                    if (!keep(entry.name)) continue
                    out.putNextEntry(ZipEntry(entry).apply { compressedSize = -1 })
                    zip.getInputStream(entry).use { it.copyTo(out) }
                    out.closeEntry()
                }
            }
        }
        check(cut.renameTo(file)) { "can't replace $file" }
    }
}
tasks.configureEach {
    if (Regex("generate\\w+Python(RequirementsAssets|MiscAssets)").matches(name)) {
        inputs.file(trimFile).withPropertyName("trim").withPathSensitivity(PathSensitivity.NONE)
        doLast(TrimPython(trimFile, outputs.files))
    }
}

// PinsTest reads pins.json and the wheels' folder; GlueTest runs the glue with buildPython over the wheels.
val glue: File = file("src/main/python")
val ytbenchSample: File = rootProject.file("../tests/fixtures/ytbench/sample.json")
val youtubeData: File = rootProject.file("../tests/conformance/data/caracole/youtube/youtube.json")
val clip: File = file("src/androidTest/assets/youtube/clip.m4a")
tasks.withType<Test>().configureEach {
    inputs.file(pinsFile).withPropertyName("pins").withPathSensitivity(PathSensitivity.RELATIVE)
    inputs.files(wheels).withPropertyName("wheels")
    inputs.dir(glue).withPropertyName("glue").withPathSensitivity(PathSensitivity.RELATIVE)
    systemProperty("caracole.youtube.pins", pinsFile.relativeTo(projectDir).path)
    systemProperty("caracole.youtube.wheels", wheels.absolutePath)
    systemProperty("caracole.youtube.python", buildPythonPath)
    systemProperty("caracole.youtube.glue", glue.relativeTo(projectDir).path)
    inputs.dir(quickjsSrc).withPropertyName("quickjs").optional()
    systemProperty("caracole.youtube.quickjs", quickjsSrc.absolutePath)
    // YtDlpTrimTest: this variant's archives as TrimPython cut them, Chaquopy's tasks' outputs; youtube.json's
    // templates and the device tests' clip, which its trace downloads from a server of its own.
    val variant = name.removePrefix("test").removeSuffix("UnitTest")
    val lower = variant.replaceFirstChar { it.lowercase() }
    val trimmed = listOf("requirements", "misc").map { layout.buildDirectory.dir("python/assets/$it/$lower").get().asFile }
    dependsOn("generate${variant}PythonRequirementsAssets", "generate${variant}PythonMiscAssets")
    inputs.file(trimFile).withPropertyName("trim").withPathSensitivity(PathSensitivity.RELATIVE)
    inputs.files(trimmed).withPropertyName("trimmed").withPathSensitivity(PathSensitivity.RELATIVE)
    inputs.file(youtubeData).withPropertyName("youtubeData").withPathSensitivity(PathSensitivity.RELATIVE)
    inputs.file(clip).withPropertyName("clip").withPathSensitivity(PathSensitivity.RELATIVE)
    systemProperty("caracole.youtube.trim", trimFile.relativeTo(projectDir).path)
    systemProperty("caracole.youtube.trimmed", trimmed.joinToString(File.pathSeparator) { it.absolutePath })
    systemProperty("caracole.youtube.data", youtubeData.relativeTo(projectDir).path)
    systemProperty("caracole.youtube.clip", clip.relativeTo(projectDir).path)
    // BenchReportTest holds the bench's report to the sample tests/helpers/ytbench_gate.py's tests read.
    inputs.files(ytbenchSample).withPropertyName("ytbenchSample").withPathSensitivity(PathSensitivity.RELATIVE)
    systemProperty("caracole.youtube.ytbench_sample", ytbenchSample.relativeTo(projectDir).path)
}

kotlin {
    compilerOptions { jvmTarget.set(JvmTarget.JVM_17) }
}

configurations.matching { it.name.endsWith("UnitTestRuntimeClasspath") }.configureEach {
    exclude(group = "androidx.sqlite", module = "sqlite-bundled-android")
}

dependencies {
    // GateService's HostGate and YouTubeData (the argv's template, its tests'), core.youtube.
    implementation(project(":core"))

    // PinsTest, on the JVM: `gradle :youtube:testDebugUnitTest`, in `gradle test`.
    testImplementation("junit:junit:4.13.2")
    testImplementation(kotlin("test-junit"))
    testImplementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.9.0")
    // BenchReportTest's database (TestDb): the bench's record of runs over caracole's schema, on the JVM's bundled
    // SQLite (its natives), never the Android library's variant this module's tests would otherwise resolve.
    testImplementation(testFixtures(project(":core")))
    testImplementation("androidx.sqlite:sqlite-bundled-jvm:2.7.1")

    androidTestImplementation("androidx.test:runner:1.7.0")
    androidTestImplementation("androidx.test.ext:junit:1.3.0")
}
