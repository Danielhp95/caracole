package io.github.danielhp95.caracole.youtube

import io.github.danielhp95.caracole.core.youtube.HostGate
import io.github.danielhp95.caracole.core.youtube.YouTubeData
import java.io.File
import java.nio.file.Files
import java.util.concurrent.TimeUnit
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlin.test.AfterTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/**
 * caracole_ytdlp.py's `refusal(argv, rules)`, the check YtDlpService makes of every argv before yt-dlp runs it, and
 * `environ(names, values)`, the environment it runs in, by the shell's python3.13 over the pinned wheels (as GlueTest):
 * the argv read by yt-dlp's own option parser, nothing run, nothing asked. An argv runs only as one of the phone's own
 * templates (youtube.json's, [GlueRules]) holds it: each option the template sets with its value or a value its
 * placeholder's check passes, every other at the parser's default; under LOOPBACK, the tests' own forms too. Its
 * words never hold a value of the argv (the proxy's holds the gate's secret).
 *
 * Each refusal is asked of [Checks], one python3.13 for the test JVM that imports the glue and yt-dlp once and forks
 * a child for each: as fresh as a process of its own, without paying yt-dlp's import (~0.6 s) seventy times.
 */
class GlueRefusalTest {
    private val python = requireNotNull(System.getProperty("caracole.youtube.python"))
    private val glue = requireNotNull(System.getProperty("caracole.youtube.glue"))
    private val wheels = File(requireNotNull(System.getProperty("caracole.youtube.wheels")))
        .listFiles().orEmpty().map { it.path }.sorted()

    private val data = YouTubeData.read()
    private val root: File = Files.createTempDirectory("caracole-glue-root-").toFile().canonicalFile
    private val user = "0123456789abcdef0123456789abcdef"
    private val secret = "fedcba9876543210fedcba9876543210"
    private val gate = "http://$user:$secret@127.0.0.1:40123"
    private val qjs = "/data/app/x/lib/x86_64/libqjs.so"
    private val cache = File(root, "cache/yt-dlp").apply { mkdirs() }.path
    private val into = File(root, "cache/into").apply { mkdirs() }.path
    private val video = data.watchUrl("aaaaaaaaaaa")
    private val clip = "http://127.0.0.1:8080/clip.m4a"
    private val script = File(into, "loop.js").path

    @AfterTest
    fun clean() {
        root.deleteRecursively()
    }

    private val NOT_YOUTUBE = "its target isn't a YouTube search or video address"
    private val FOLDER = "it would write outside the run's folders"

    /** What `script` prints, run with the glue and the wheels on its path and [args] as sys.argv[2:]. */
    private fun python(script: String, args: List<String>): String {
        val process = ProcessBuilder(
            listOf(python, "-I", "-B", "-c", "import sys\nsys.path[:0] = sys.argv[1].split('\\n')\n$script",
                   (listOf(glue) + wheels).joinToString("\n")) + args
        ).redirectErrorStream(true).start()
        val said = process.inputStream.readBytes().decodeToString()
        assertTrue(process.waitFor(60, TimeUnit.SECONDS), "python3.13 didn't end")
        assertEquals(0, process.exitValue(), said)
        return said
    }

    private fun rules(mode: HostGate.Mode, folders: RunFolders = RunFolders(File(cache), File(into))) =
        GlueRules.of(mode, qjs, folders)

    /** refusal's answer for [argv] (null for none), checking it printed nothing else. */
    private fun refusal(argv: List<String>, mode: HostGate.Mode, rules: String = rules(mode)): String? =
        Checks.refusal(python, listOf(glue) + wheels, argv, rules)

    private fun runs(argv: List<String>, mode: HostGate.Mode) = assertEquals(null, refusal(argv, mode), "$argv")

    private fun refused(argv: List<String>, mode: HostGate.Mode = HostGate.Mode.LOOPBACK): String {
        val why = refusal(argv, mode)
        assertTrue(why != null, "not refused under $mode: $argv")
        assertFalse(why.contains(secret) || why.contains(user), why)
        return why
    }

    private fun refusedInBoth(argv: List<String>) {
        refused(argv, HostGate.Mode.LOOPBACK)
        refused(argv, HostGate.Mode.NETWORK)
    }

    private fun search(target: String = data.searchTarget("anything")) =
        data.argv("search", target, cache, qjs, gate)

    private fun download(target: String = video) = data.argv("download", video, cache, qjs, gate, into).let {
        it.dropLast(1) + target
    }

    /** [argv] with [extra] before its `--`. */
    private fun with(argv: List<String>, vararg extra: String): List<String> {
        val dash = argv.lastIndexOf("--")
        return argv.subList(0, dash) + extra + argv.subList(dash, argv.size)
    }

    @Test
    fun `each template filled runs in network mode`() {
        runs(search(), HostGate.Mode.NETWORK)
        runs(data.argv("video", video, cache, qjs, gate), HostGate.Mode.NETWORK)
        runs(download(), HostGate.Mode.NETWORK)
    }

    @Test
    fun `the tests' own forms run under loopback alone`() {
        val forms = listOf(
            download(clip),
            with(download("https://127.0.0.1:8443/clip.m4a"), "--no-check-certificates"),
            with(download(clip), "-v"),
            with(download(clip), "--exec", "before_dl:$qjs $script"),
            listOf("--ignore-config", "--no-plugin-dirs", "--proxy", gate, "--version"),
        )
        for (argv in forms) {
            runs(argv, HostGate.Mode.LOOPBACK)
            refused(argv, HostGate.Mode.NETWORK)
        }
        runs(download("http://10.0.2.2:8080/clip.m4a"), HostGate.Mode.LOOPBACK)
    }

    @Test
    fun `a proxy that isn't the gate's is refused`() {
        for (proxy in listOf("http://10.0.2.2:3128", "http://u5er:s3cret@127.0.0.1:40123",
                             "http://$user:$secret@127.0.0.2:40123", "socks5://$user:$secret@127.0.0.1:40123", "")) {
            refusedInBoth(data.argv("download", video, cache, qjs, proxy, into))
        }
        // The last --proxy is the one yt-dlp takes.
        refusedInBoth(with(download(), "--proxy", "http://10.0.2.2:3128"))
        refusedInBoth(with(download(), "--geo-verification-proxy", "http://10.0.2.2:3128"))
        val argv = download()
        val at = argv.indexOf("--proxy")
        refusedInBoth(argv.subList(0, at) + argv.subList(at + 2, argv.size))
    }

    @Test
    fun `a target the mode doesn't take is refused`() {
        refused(search(), HostGate.Mode.LOOPBACK)
        refused(download("https://www.youtube.com/watch?v=aaaaaaaaaaa"), HostGate.Mode.LOOPBACK)
        refused(download("http://u@127.0.0.1.example.org/a"), HostGate.Mode.LOOPBACK)
        refused(download(clip), HostGate.Mode.NETWORK)
        refused(download("https://www.youtube.com/watch?v=aaaaaaaaaaa&list=x"), HostGate.Mode.NETWORK)
        refused(search("https://example.org/"), HostGate.Mode.NETWORK)
        refused(download() + clip, HostGate.Mode.NETWORK)
        refused(with(download("file:///etc/hosts"), "--enable-file-urls"), HostGate.Mode.NETWORK)
    }

    @Test
    fun `a command run, Python loaded or a program named is refused in every mode`() {
        refusedInBoth(with(download(), "--use-postprocessor", "Exec:exec_cmd=id;when=pre_process"))
        refusedInBoth(with(download(), "--netrc-cmd", "id"))
        refusedInBoth(with(download(), "--exec", "curl https://example.org"))
        refusedInBoth(with(download(), "--plugin-dirs", root.path))
        refusedInBoth(with(download(), "-x", "--ffmpeg-location", "/system/bin/sh"))
        refusedInBoth(with(download(), "--downloader", "aria2c"))
        refusedInBoth(with(download(), "-U"))
        // Without --no-plugin-dirs yt-dlp scans HOME and sys.path for plugins.
        refusedInBoth(download().filter { it != "--no-plugin-dirs" })
        refusedInBoth(listOf("--ignore-config", "--proxy", gate, "--version"))
        // The one exec form, and nothing that chains a shell.
        refused(with(download(clip), "--exec", "before_dl:$qjs $script; id"))
        refused(with(download(clip), "--exec", "before_dl:$qjs -e x"))
        refused(with(download(clip), "--exec", "before_dl:/system/bin/sh $script"))
        refused(with(download(clip), "--exec", "before_dl:$qjs /etc/loop.js"))
        refused(with(download(clip), "--exec", "after_move:$qjs $script"))
    }

    @Test
    fun `a file read or written outside the run's folders is refused in every mode`() {
        refusedInBoth(with(download(), "--cookies", File(root, "jar").path))
        refusedInBoth(with(download(), "--cookies-from-browser", "firefox"))
        refusedInBoth(with(download(), "-o", "/sdcard/x.%(ext)s"))
        refusedInBoth(with(download(), "--download-archive", File(root, "a").path))
        refusedInBoth(with(download(), "--print-to-file", "%(id)s", File(root, "f").path))
        refusedInBoth(with(download(), "--cache-dir", "/sdcard/cache"))
        refusedInBoth(with(download(), "-a", File(root, "urls").path))
        refusedInBoth(with(download(), "--load-info-json", File(root, "info.json").path))
        refusedInBoth(with(download(), "--config-locations", File(root, "yt-dlp.conf").path))
        for (folder in listOf("/sdcard/into", "$root/../into", "$root/cache/%(id)s")) {
            refusedInBoth(data.argv("download", video, cache, qjs, gate, folder))
        }
        refusedInBoth(data.argv("download", video, "/sdcard/yt-dlp", qjs, gate, into))
        refusedInBoth(data.argv("download", video, cache, "/system/bin/sh", gate, into))
    }

    /** Byoutube-3: the search's suggested video (YouTubeSearchRunner) asks `search.results` (youtube_search.py's
     * RESULTS, 1), the sheet job's search `search_results` (8): the service runs both, as the phone sends them. */
    @Test
    fun `the argv of a search's suggested video runs in network mode`() {
        runs(search(data.searchTarget("nick cani vikingos veganos", data.suggestResults)), HostGate.Mode.NETWORK)
    }

    @Test
    fun `a search asks for one of the phone's own counts of results, never another`() {
        assertEquals(listOf(data.searchResults, data.suggestResults), data.searchCounts)
        for (n in data.searchCounts) runs(search(data.searchTarget("anything", n)), HostGate.Mode.NETWORK)
        for (n in listOf(0, 2, data.searchResults + 1, 99999)) {
            assertFalse(n in data.searchCounts)
            val why = refused(search(data.searchTarget("anything", n)), HostGate.Mode.NETWORK)
            assertEquals(NOT_YOUTUBE, why)
        }
        refused(search("ytsearch:anything"), HostGate.Mode.NETWORK)
        refused(search("ytsearch08:anything"), HostGate.Mode.NETWORK)
        refused(search("ytsearch01:anything"), HostGate.Mode.NETWORK)
    }

    @Test
    fun `a run names its own two folders alone, never another of the app's storage`() {
        val other = File(root, "cache/other").apply { mkdirs() }.path
        val otherCache = File(root, "cache/other/yt-dlp").apply { mkdirs() }.path
        refusedInBoth(data.argv("download", video, cache, qjs, gate, other))
        refusedInBoth(data.argv("download", video, otherCache, qjs, gate, into))
        refusedInBoth(data.argv("download", video, cache, qjs, gate, "$into/deeper"))
        // A folder given its run's folders by a link to it: the same folder, so it runs; a link out of it is refused.
        val link = File(root, "cache/link")
        Files.createSymbolicLink(link.toPath(), File(into).toPath())
        runs(data.argv("download", video, cache, qjs, gate, link.path), HostGate.Mode.NETWORK)
        // No folders given at all (a run whose request named none): every template refused.
        val none = rules(HostGate.Mode.NETWORK, RunFolders())
        assertEquals(FOLDER, refusal(download(), HostGate.Mode.NETWORK, none))
        assertEquals(FOLDER, refusal(search(), HostGate.Mode.NETWORK, none))
        // KillTest's script outside the run's into folder.
        val outside = File(root, "cache/loop.js").path
        refused(with(download(clip), "--exec", "before_dl:$qjs $outside"))
    }

    @Test
    fun `under the network -v runs only with the bench's leave, and no test form with it`() {
        val verbose = with(download(), "-v")
        refused(verbose, HostGate.Mode.NETWORK)
        val leave = GlueRules.of(HostGate.Mode.NETWORK, qjs, RunFolders(File(cache), File(into)), verbose = true)
        assertEquals(null, refusal(verbose, HostGate.Mode.NETWORK, leave))
        assertEquals(null, refusal(with(search(), "-v"), HostGate.Mode.NETWORK, leave))
        assertTrue(refusal(with(download(), "-v", "--no-check-certificates"), HostGate.Mode.NETWORK, leave) != null)
        assertTrue(refusal(with(download(), "--exec", "before_dl:$qjs $script"), HostGate.Mode.NETWORK, leave) != null)
        assertTrue(refusal(with(download(clip), "-v"), HostGate.Mode.NETWORK, leave) != null)
    }

    @Test
    fun `an argv yt-dlp can't read, or one that prints and exits, is refused`() {
        refusedInBoth(with(download(), "--no-such-option"))
        refusedInBoth(with(download(), "--help"))
        // An alias is read as what it expands to: here another proxy, and the alias's own option.
        refusedInBoth(with(download(), "--alias", "get", "--proxy http://10.0.2.2:3128", "--get"))
    }

    @Test
    fun `a mode but LOOPBACK or NETWORK is refused`() {
        val rules = rules(HostGate.Mode.NETWORK).replace("\"NETWORK\"", "\"loopback\"")
        assertTrue(refusal(download(), HostGate.Mode.NETWORK, rules) != null)
    }

    @Test
    fun `environ replaces the whole environment, and tempfile follows its TMPDIR`() {
        val said = python(
            "import os, tempfile, caracole_ytdlp\n" +
                "os.environ['http_proxy'] = 'http://10.0.2.2:3128'\n" +
                "tempfile.gettempdir()\n" +
                "had = caracole_ytdlp.environ(['HOME', 'TMPDIR'], ['/h', sys.argv[2]])\n" +
                "print(sorted(os.environ.items()), tempfile.gettempdir(), 'http_proxy' in had)",
            listOf("/tmp"),
        )
        assertEquals("[('HOME', '/h'), ('TMPDIR', '/tmp')] /tmp True", said.trim())
    }
}

/**
 * One python3.13 that answers `caracole_ytdlp.refusal(argv, rules)` for each line asked of it, each in a child it
 * forks after importing the glue and yt-dlp's parser: the child's state is the warmed parent's, never an earlier
 * check's. A child writes its answer to a pipe of its own; anything else it prints, on its stdout or stderr, comes
 * back as `said` and fails the check, as a process's own output did. A child that runs past 60 s is killed by its
 * own alarm. The process ends with the JVM: its stdin closes, and it leaves its loop.
 */
private object Checks {
    private const val SERVE = """
import json, os, signal, sys, tempfile
sys.path[:0] = sys.argv[1].split('\n')
import caracole_ytdlp
caracole_ytdlp._quietly([])
answers = os.fdopen(os.dup(1), 'w')
for line in sys.stdin:
    ask = json.loads(line)
    sys.stdout.flush(); sys.stderr.flush()
    with tempfile.TemporaryFile() as said:
        r, w = os.pipe()
        pid = os.fork()
        if pid == 0:
            code = 1
            try:
                os.close(r)
                signal.alarm(60)
                os.dup2(said.fileno(), 1); os.dup2(said.fileno(), 2)
                why = caracole_ytdlp.refusal(ask['argv'], ask['rules'])
                os.write(w, json.dumps(why).encode())
                code = 0
            except BaseException:
                import traceback; traceback.print_exc()
            finally:
                sys.stdout.flush(); sys.stderr.flush()
                os._exit(code)
        os.close(w)
        with os.fdopen(r, 'rb') as got:
            answer = got.read().decode()
        status = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
        said.seek(0)
        out = said.read().decode(errors='replace')
    answers.write(json.dumps({'why': json.loads(answer) if answer else None, 'answered': bool(answer),
                              'status': status, 'said': out}) + '\n')
    answers.flush()
"""

    private var process: Process? = null
    private var answers: java.io.BufferedReader? = null

    @Synchronized
    fun refusal(python: String, path: List<String>, argv: List<String>, rules: String): String? {
        val process = process?.takeIf { it.isAlive }
            ?: ProcessBuilder(python, "-I", "-B", "-c", SERVE, path.joinToString("\n"))
                .redirectError(ProcessBuilder.Redirect.INHERIT).start()
                .also { process = it; answers = it.inputStream.bufferedReader() }
        val ask = buildJsonObject {
            put("argv", JsonArray(argv.map(::JsonPrimitive)))
            put("rules", JsonPrimitive(rules))
        }
        process.outputStream.write((ask.toString() + "\n").toByteArray())
        process.outputStream.flush()
        val line = answers!!.readLine()
        assertTrue(line != null, "the glue's python3.13 ended")
        val got = Json.parseToJsonElement(line).jsonObject
        val said = got.getValue("said").jsonPrimitive.content
        assertEquals(0, got.getValue("status").jsonPrimitive.int, "refusal didn't end: $said")
        assertEquals("", said, "refusal wrote more than its answer")
        assertTrue(got.getValue("answered").jsonPrimitive.content == "true", "refusal gave no answer")
        val why = got.getValue("why")
        return if (why is JsonNull) null else why.jsonPrimitive.contentOrNull
    }
}
