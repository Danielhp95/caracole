"""yt-dlp run from the app's archives as youtube/trim.json cut them, by the shell's python3.13 (Chaquopy's buildPython):
YtDlpTrimTest's trace. Run as `python3.13 -I -S -B trim_trace.py ARGS.json`, ARGS naming the cut requirements-common.imy
and stdlib-common.imy, trim.json, youtube.json, the glue's folder, a clip and a scratch folder.

sys.path is those two archives, the glue and the host's lib-dynload alone (the host's native modules, less those
trim.json leaves out of the app, which a finder here refuses), so every module of yt-dlp and every pure module of the
standard library comes from the archives cut. Then, as the phone runs it:

- yt-dlp's option parser reads each of youtube.json's phone_argv templates, and YoutubeDL is built of each;
- a watch address and `ytsearch8:` find YouTube's extractors, and their classes load (lazy_extractors loads a site's
  module only here); every module of `yt_dlp/extractor/youtube/` (the challenge solvers' providers among them) imports,
  and yt-dlp-ejs reads its two scripts from its archive;
- the glue's `run` downloads a clip from a server of this script's on 127.0.0.1 (a process of its own) with the download template, as
  YtDlpEngineTest does on the device (the generic extractor's direct link).

It prints one JSON line: `missing`, every module some import asked for that no finder found (yt-dlp's optional ones
among them: what the test checks against the cut), and `downloaded`, the run's status, output and the file's bytes.
"""

import sys

startup = set(sys.modules)

import json  # noqa: E402
import os  # noqa: E402
import subprocess  # noqa: E402

args = json.load(open(sys.argv[1], encoding="utf-8"))
trim = json.load(open(args["trim"], encoding="utf-8"))
youtube = json.load(open(args["youtube_json"], encoding="utf-8"))
clip = open(args["clip"], "rb").read()

# The clip's server, a process of its own (no module of it is the trace's), which ends with the trace.
SERVER = """
import http.server, sys, threading
clip = open(sys.argv[1], "rb").read()
class Clip(http.server.BaseHTTPRequestHandler):
    def headers_only(self):
        self.send_response(200)
        self.send_header("Content-Type", "audio/mp4")
        self.send_header("Content-Length", str(len(clip)))
        self.end_headers()
    def do_HEAD(self):
        self.headers_only()
    def do_GET(self):
        self.headers_only()
        self.wfile.write(clip)
    def log_message(self, *_):
        pass
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Clip)
threading.Thread(target=server.serve_forever, daemon=True).start()
print(server.server_address[1], flush=True)
sys.stdin.read()  # until the trace's end closes it, however it ends
"""
server = subprocess.Popen([sys.executable, "-I", "-S", "-c", SERVER, args["clip"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
port = int(server.stdout.readline())

# Every module imported since the interpreter started (json, subprocess and what they import) imported again from
# the archives: what's left is the interpreter's own start, which Chaquopy's bootstrap has too.
for name in set(sys.modules) - startup:
    del sys.modules[name]

missing = []
left_out = set(trim["native"])


class LeftOut:
    """The native modules trim.json leaves out of the app, which the host's lib-dynload still has."""

    def find_spec(self, name, path=None, target=None):
        if name in left_out:
            missing.append(name)
            raise ModuleNotFoundError(f"No module named {name!r}", name=name)
        return None


class NotFound:
    """Last of all: a module no finder found."""

    def find_spec(self, name, path=None, target=None):
        missing.append(name)
        return None


dynload = [p for p in sys.path if p.endswith("lib-dynload")]
sys.path[:] = [args["requirements"], args["stdlib"], args["glue"], *dynload]
sys.path_importer_cache.clear()
sys.meta_path.insert(0, LeftOut())
sys.meta_path.append(NotFound())

import importlib  # noqa: E402
import os  # noqa: E402
import zipfile  # noqa: E402

import yt_dlp  # noqa: E402
from yt_dlp import YoutubeDL, parse_options  # noqa: E402

scratch = args["scratch"]
marks = youtube["placeholders"]


def filled(template, values):
    out = []
    for arg in template:
        for name, mark in marks.items():
            if mark in arg:
                arg = arg.replace(mark, values[name])
        out.append(arg)
    return out


target = f"http://127.0.0.1:{port}/clip.m4a"
values = {
    "cache_dir": os.path.join(scratch, "cache"),
    "qjs": os.path.join(scratch, "qjs"),
    "proxy": "",
    "into": os.path.join(scratch, "into"),
    "target": target,
}
watch = youtube["targets"]["watch_url"].replace("{id}", "dQw4w9WgXcQ")
search = youtube["targets"]["search_prefix"].replace("{n}", str(youtube["search_results"])) + "a song"
found = {}
for kind, template in sorted(youtube["phone_argv"].items()):
    ydl = YoutubeDL(parse_options(filled(template, values)).ydl_opts)
    for url in (watch, search):
        key = next(ie.ie_key() for ie in ydl._ies.values() if ie.suitable(url))
        found[url] = key
        ydl.get_info_extractor(key)  # the real class, loaded from its module
for key in ("Youtube", "YoutubeSearch", "YoutubeTab"):
    ydl.get_info_extractor(key)
assert found == {watch: "Youtube", search: "YoutubeSearch"}, found

with zipfile.ZipFile(args["requirements"]) as archive:
    names = sorted(n[:-4].replace("/", ".") for n in archive.namelist()
                   if n.startswith("yt_dlp/extractor/youtube/") and n.endswith(".pyc"))
for name in names:
    importlib.import_module(name.removesuffix(".__init__"))
import yt_dlp_ejs.yt.solver  # noqa: E402

assert yt_dlp_ejs.yt.solver.core() and yt_dlp_ejs.yt.solver.lib()
import yt_dlp.downloader  # noqa: E402,F401
import yt_dlp.postprocessor  # noqa: E402,F401

import caracole_ytdlp  # noqa: E402

out, err = os.path.join(scratch, "stdout"), os.path.join(scratch, "stderr")
status = caracole_ytdlp.run(filled(youtube["phone_argv"]["download"], values), out, err)
audio = os.path.join(values["into"], "audio.m4a")
print(json.dumps({
    "missing": sorted(set(missing)),
    "downloaded": {
        "status": status,
        "out": open(out, encoding="utf-8").read(),
        "err": open(err, encoding="utf-8").read(),
        "same": os.path.exists(audio) and open(audio, "rb").read() == clip,
    },
    "ytdlp": yt_dlp.version.__version__,
}))
server.stdin.close()
server.wait()
