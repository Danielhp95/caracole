"""youtube.py's rules for the phone: tests/conformance/data/caracole/youtube/youtube.json, and the vectors
tests/conformance/vectors/youtube/argv.jsonl, classify.jsonl, parse.jsonl and choose.jsonl (android's core.youtube
replays them: YouTubeReplay, area ``youtube``).

youtube.json (no budget, pause or switch: config/config.json holds ``youtube``'s and ``ytimg``'s):

- ``args``: youtube.py's arguments, each a list: ``base`` (``_BASE_ARGS``), ``search`` (``SEARCH_ARGS``), ``video``
  (``VIDEO_ARGS``), ``download`` (the computer's, ``_DOWNLOAD_ARGS``) and ``phone_download`` (``PHONE_DOWNLOAD_ARGS``);
  ``output_name`` (``OUTPUT_NAME``, a download's ``-o`` in its folder);
- ``phone_argv``: for each of ``PHONE_KINDS``, ``phone_argv``'s answer with each argument given as its
  ``placeholders`` name (``<target>``, ``<cache_dir>``, ``<qjs>``, ``<proxy>``, ``<into>``), and ``fill``, how the
  phone fills one: each element of a template holds at most one placeholder, alone or after a fixed prefix
  (``quickjs:<qjs>``) or before a fixed suffix (``<into>/audio.%(ext)s``), and it is filled in one pass, its text
  before the placeholder, the value, its text after it: a value is never read again for another placeholder (a target
  that says ``<proxy>`` goes to YouTube as it is, never the gate's address and secret). ``into`` loses its trailing
  ``/`` first; ``cache_dir`` is given as it is (the computer's runner adds ``yt-dlp`` to its own);
- ``targets``: ``search_prefix`` (``SEARCH_PREFIX``, ``{n}`` the results), ``watch_url`` (youtube_urls' ``watch_url``,
  ``{id}`` the video), and ``video_id``'s pattern (youtube_urls' ``VIDEO_ID``, with no anchors: ``video_id_matched``
  ``whole``, re.fullmatch); ``rule``: a video's or a download's target is exactly that address of such an id, else no
  run;
- ``refuse``: what else no run is made of (``rule``): a value of ``no_nul`` (youtube.py's ``NO_NUL``) that holds
  ``nul``, an empty search target (``empty_search``), a download whose ``into`` is empty once its trailing ``/`` go
  (``empty_into``);
- ``patterns``: ``blocked`` (``_BLOCKED``), ``unavailable`` (``_UNAVAILABLE``), ``status`` (``_STATUS``), ``outdated``
  (``_OUTDATED``), ``pass_over`` (``PHONE_PASS_OVER``), ``degraded`` (``_DEGRADED``: the challenge solver's warnings,
  yt-dlp 2026.08.19's words) and ``network`` (youtube_fetch.py's ``_NETWORK``), each ``{"pattern", "ignorecase"}`` as
  core.py.PyRegex reads it; ``classes``, ``RUN_CLASSES``;
- ``classify``: how a run that failed is read (classify.jsonl replays it):
  - ``order``: the gate's log first, then the exit status, then the steps;
  - ``ok_exit`` and ``ok_class``: a run that exits 0 is ``ok`` whatever its stderr says, and classify isn't asked;
  - ``lines``: stderr's lines by ``str.splitlines``, each ``str.strip``ped, the empty ones and those that begin
    ``skip_prefix`` (``[debug]``: under ``-v`` they echo the target) dropped;
  - ``error_prefix`` and ``warning_prefix``: the ERROR line is the last line that begins ``ERROR:``, that word taken
    off and stripped; the warning lines are those that begin ``WARNING:``, whole;
  - ``over``: what each step's ``over`` reads, in words;
  - ``steps`` in order, the first that matches deciding: ``{"class", "over", "pattern"}`` (``over``: ``stderr``,
    any line read; ``error_line``; ``warning_lines``, any of them), with ``and``, a second ``{"over", "pattern"}``
    that must match too (a pass-over's words after a broken solver's warning: out of date); none matching,
    ``otherwise``. Its first step, ``over`` ``gate_log``, is the phone's runner's, never classify's: a refusal of the
    app's gate (or its 407) is read from the gate's log before stderr is;
- ``reason_chars``, ``search_timeout`` and ``download_timeout`` (seconds), ``search_results``, ``max_filesize``,
  ``audio_suffixes``, ``audio_format`` and ``phone_format``;
- ``answers``: what parse_search and parse_video read and say: ``provider``, ``live_statuses`` (``LIVE_STATUSES``: a
  stream), ``shorts_path`` (``SHORTS_PATH``, in a result's url: a short), and the words of an answer that can't be
  read (``search_not_json``, ``video_not_json``, ``{}`` json's error; ``no_such_video``), a ProviderError's;
  ``search_query`` (``SEARCH_QUERY``: ``{artist}`` stripped, ``{title}`` clean_title'd, filled in one pass);
- ``choose``: choose's rules: its ``patterns`` (``_PARTS``, ``_QUOTED``, ``_UNWANTED``, ``_KARAOKE_CHANNEL``,
  ``_TOPIC``, ``_CHANNEL_SUFFIX``, ``_OFFICIAL_AUDIO``, ``_OFFICIAL_VIDEO``, ``_CJK_LETTER``, ``_SCRIPT_RUN``),
  ``variant`` (``_VARIANT``, ``{variant}`` title_variant's word), the words (``decoration``, ``cjk_decoration`` as
  compact(slug_key) makes them, ``own_channel``), ``cjk_width``, the lengths (seconds) and ``exact`` and ``alone``,
  and ``key``, in words, the order of the videos that fit;
- ``fetch``: youtube_fetch.py's ``recheck_after_days`` (``RECHECK_AFTER``), ``give_up_after`` (``GIVE_UP_AFTER``),
  ``audio_folder`` (``AUDIO_FOLDER``, the downloads' folder under the cache) and ``part_prefix`` (``_PART_PREFIX``, a
  download's own folder there until its file is in place);
- ``search``: youtube_search.py's ``searches_per_hour``, ``results`` (``RESULTS``, the count of a search's videos,
  ``ytsearch3:``; ``search_results`` above is a sheet's search's), ``asked_for_days`` (``ASKED_FOR``, the 30
  days), ``failed_for_seconds`` (``FAILED_FOR``) and ``failures_pause``;
- ``gate``: the phone's gate (``PHONE_GATE``, which the computer never reads: it has no gate): ``names``, and a name
  under one of ``suffixes``, on ``port`` by CONNECT; ``apart``, allowed and reported apart; ``refused``, by name in
  every mode; ``refusal``, a run's error when the gate refused a host (``{host}``), read from its log first;
  ``stopped``, the name its log lists once it stopped accepting by a bug of its own (``malformed`` and ``other_hosts``
  its other two names that are no host's), and ``stopped_said``, a run's error then, read from its log first too;
- ``runner``: ``YtDlp``'s words and folder: ``cache_folder`` (``CACHE_FOLDER``, under the cache folder given),
  ``budget_spent`` (``{budget}``), ``blocked_earlier``, ``unavailable_said`` (``{reason}``), ``timed_out``
  (``{timeout:g}``, Python's ``format(timeout, "g")``), ``said_nothing`` (a failed run's reason when stderr has no
  line), ``reason_cut`` (what ends a reason cut to ``reason_chars``), ``no_audio_left`` (``{folder}``, the folder's
  name) and
  ``block_statuses`` (a block's status when stderr names one of them, else none); ``cooling`` (youtube_sheet.py's
  ``COOLING_SAID``, a run refused while an earlier job's cooldown runs, ``{when}`` its end as stamps.said_soon says
  it, or ``cooling_later`` with no end).

argv.jsonl: ``{"phone": {what, target, cache_dir, qjs, proxy, into}, "argv": [...]}``, ``phone_argv``'s answer (each
also the template filled by ``fill``'s rule); ``{"phone": {...}, "refused": true}`` for a target no run is made of;
the same for a value holding a NUL, an empty search and an empty download folder;
and ``{"computer": {what, target, cache_dir, into}, "argv": [...]}``, what the computer's ``YtDlp`` gave the fake
yt-dlp (``<tmp>`` the test's folder, ``cache_dir`` the folder its runner adds ``yt-dlp`` to), no program name in any.

parse.jsonl: ``{"fn": "parse_search", "text"}`` and ``{"fn": "parse_video", "text", "id"}`` with ``videos`` or
``video`` (each ``[id, title, channel, duration as Python's repr or null, live, short]``) or ``error``
(``ProviderError`` with its ``message``; an int duration too big for a float is one too, in the words of an answer
that isn't JSON); ``{"fn": "search_query", "artist", "title", "query"}``. The one place the phone answers otherwise:
a text nested deeper than its JSON reader reads (core.json.PyJson's MAX_DEPTH, ``DEEPEST``), measured as real
nesting (``_depth``: brackets inside strings don't count). Python reads it (an error's ``message`` is then null, the
phone's words its own), and where it is well-formed Python's answer is kept and ``phone`` says the phone's:
``{"error": "ProviderError", "why": ...}``, an answer error by PyJson's depth limit, which the replay asserts.

choose.jsonl: ``{"song": [artist, title, artists], "videos": [[id, title, channel, duration, live, short]...],
"expected", "skip", "chosen", "ranked"}``: ``choose``'s video's id (or null), and ``_ranked``'s videos that fit, each
``[id, tier, -title, closeness, -official, rank]``: test_youtube.py's cases, CJK, live, short and karaoke titles, a
featuring artist and one named in two scripts, each closeness boundary, durations that are NaN, infinite, zero or
negative (a non-finite one written ``"NaN"``, ``"Infinity"``, ``"-Infinity"``), a duplicate id, titles of
decoration words alone, and seeded draws of their songs and videos, most of them a song with videos of its own.

classify.jsonl: ``{"stderr", "exit", "class", "provisional"}``: ``classify(stderr)`` for a run that exited otherwise
than 0, ``ok`` for one that exited 0; with ``target``, ``classify(stderr, target)``: a search whose query yt-dlp wrote
back (``ECHOED``: a block's or an unavailable video's words in a song's name, one alone, none). ``provisional`` is null for the computer's own samples (tests/test_youtube.py)
and the rules' edges; else it says the text was composed from yt-dlp's source, not taken from a run, and Gate Y0's
logs confirm or replace it.

runs.jsonl: the computer's ``YtDlp`` over FakeYtDlp, a scenario a record (test_youtube.py's: the budget and the pace,
blocks, unavailable videos, any other error, a timeout, a download; and a pass-over and an out of date run, which the
computer reads as errors): ``{"scenario", "budget", "delay", "timeouts", "draws", "calls", "events", "slept",
"requests_made", "block"}``. ``draws`` are the policy's ``uniform`` draws in order; the clock moves only by ``slept``
and each call's ``gap`` (the caller's time before it). Each call is ``{"call", "arg", "gap", "argv", "ran",
"classify", "outcome"}``: ``argv`` the run's kind, target and ``into`` (``<into>``: the folder given) as the phone's
template fills them, null for no process; ``ran`` what the process gave (``exit``, ``stdout``, ``stderr``; or
``timed_out``) and, for a download, the file it ``writes`` in ``into``; ``classify`` youtube.classify of a failed
run's stderr (null for an ok, a timed out or no run), beside the computer's own reading; ``outcome`` what the call
returned (a search's ids, a video's or a download's ``[id, title, channel, duration]`` and its ``file``) or
``raised`` (the class, ``message`` its str()). ``events`` ``[url, status, decision, message]`` each, in order;
``block`` the computer's ``record_block`` of the first block (its message, the cooldown's hours after the run's start).
"""

from __future__ import annotations

import base64
import dataclasses
import hashlib
import json
import random
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest
from helpers.corpus import DATA, VECTORS, check, jsonl
from helpers.fake_ytdlp import FakeYtDlp, entry

from caracole import db, health, youtube, youtube_fetch, youtube_search, youtube_sheet
from caracole.config import ProviderPolicy
from caracole.http import BudgetExhausted, ProviderError
from caracole.search import STRONG
from caracole.youtube_urls import VIDEO_ID, watch_url

MADE_BY = "tests/test_conformance_youtube.py"
YOUTUBE_JSON = DATA / "youtube" / "youtube.json"
PLACEHOLDERS = {"target": "<target>", "cache_dir": "<cache_dir>", "qjs": "<qjs>", "proxy": "<proxy>",
                "into": "<into>"}
ID = "dQw4w9WgXcQ"
PROVISIONAL = "composed from yt-dlp's source, not from a run; Gate Y0's logs confirm or replace it"
FILL = ("each element holds at most one placeholder, alone, after a fixed prefix or before a fixed suffix; it is "
        "filled in one pass (before + value + after) and a value is never read again; into loses its trailing '/' "
        "first; cache_dir is given as it is")
TARGET_RULE = ("a video's or a download's target is exactly watch_url of an id video_id matches whole (re.fullmatch, "
               "the pattern having no anchors), else no run is made")
REFUSE_RULE = ("no run is made of a value in no_nul that holds a NUL, of an empty search target, or of a download whose "
               "into is empty once its trailing '/' are taken off")
ORDER = ("the gate's log first (its step, the runner's), then the exit status (ok_exit is ok_class whatever stderr "
         "says), then the steps over stderr")
OVER = {"stderr": "every line read", "error_line": "the last line read that begins error_prefix, that word taken off "
        "and the rest str.strip()ped: one line or none", "warning_lines": "every line read that begins warning_prefix, "
        "whole", "gate_log": "the app's gate's log of the run, never stderr"}
CHOOSE_KEY = ("of the videos that fit, the least of (tier, -title, closeness, -official, rank): tier 1 for a version "
              "unwanted or not the song's own variant, else 0; title exact or alone; closeness 0 to 3 (3 with no "
              "length); official 3 the artist's Topic channel, 2 official audio, 1 the artist's own channel or an "
              "official video, else 0; rank the search's order")
GATE_ORDER = ("a search's gate: no word in the query (query_key empty), a query that names an artist or the "
              "route off: none; then found or none (a record of the key within asked_for_days whose videos are a list: "
              "found with one that is an object; a record with no such list is no record), "
              "spent while cooling (cooling_why), spent with searches_per_hour runs named run… of the last hour in "
              "events (spent_why), failed (own_failed_why, else failures_why once failures_pause did within "
              "failed_for_seconds), else auto; a video's gate the same of video_key + its id, off (off_why) where "
              "YouTube is turned off")
NAMES_AN_ARTIST = ("whether a query names an artist, whose songs the sites list, so that no video is looked for: never "
                   "with a song of your library scored strong or more not by its artist alone; else, where UG's index "
                   "leads with an artist, one scored strong or more; else, where LaCuerda leads (search.lacuerda_leads), "
                   "no song of LaCuerda's scored strong or more not by its artist alone")
RECORD_FIELDS = ["video", "source", "audio", "downloaded_at", "query", "skip", "error", "error_at", "unusable",
                 "unusable_reason", "failures"]
RECORD_RULE = ("kv prefix + song id, json.dumps' text of fields in this order, then missing_at when it is set; read "
               "back: a text field a non-empty str or none, skip its str items, failures its int (bool too) values, "
               "video as Video.from_json reads it (an id video_id matches whole, str(title or ''), str(channel or "
               "''), a number's float duration)")
GATE_STEP = {"class": "gate", "over": "gate_log",
             "note": "the phone's runner's, before stderr is read: a refusal of the app's gate, or its 407, is "
                     "decided from the gate's log; classify never sees it"}


def _pattern(p: re.Pattern[str]) -> dict:
    assert p.flags & ~(re.UNICODE | re.IGNORECASE) == 0, f"{p.pattern!r}: a flag the phone doesn't read"
    return {"pattern": p.pattern, "ignorecase": bool(p.flags & re.IGNORECASE)}


def _template(what: str) -> list[str]:
    into = PLACEHOLDERS["into"] if what == "download" else None
    return youtube._phone_args(what, PLACEHOLDERS["target"], cache_dir=PLACEHOLDERS["cache_dir"],
                               qjs=PLACEHOLDERS["qjs"], proxy=PLACEHOLDERS["proxy"], into=into)


VIDEO_CMD_WORDS = ("NOT_A_VIDEO", "ASKING", "SEARCHED_VIDEO", "WONT_GIVE", "NOT_SEARCHED", "TRY_LATER", "TURNED_BACK",
                   "NO_RUNS", "YTDLP_FAILED", "VIDEO_DONE", "RUNS_ALERT", "THUMB_OFF", "THUMB_COOLING", "THUMB_KEPT",
                   "THUMB_NONE", "THUMB_BLOCKED", "THUMB_SPENT", "THUMB_FAILED", "THUMBS_ALERT")
SEARCH_CMD_WORDS = ("QUOTED", "NO_WORD", "NO_SHEETS_HERE", "NOTHING_TO_SEARCH", "SEARCHED", "NONE_LATELY", "NONE_NOW",
                    "FOUND_LINE", "VIDEO_ONE", "VIDEO_MANY", "THUMBS_SOME")


# Why a video is refused (youtube.py ``_refusal``), its ``{placeholders}`` filled as they are there
REFUSALS = ("TRIED", "LIVE", "SHORT", "OTHER_TITLE", "OTHER_ARTIST", "TOO_LONG", "TOO_SHORT", "LONG_UNKNOWN",
            "SHORT_UNKNOWN", "NO_REAL_LENGTH")


def youtube_json() -> str:
    from caracole.commands import youtube as youtube_cmd

    data = {
        "args": {"base": list(youtube._BASE_ARGS), "search": list(youtube.SEARCH_ARGS),
                 "video": list(youtube.VIDEO_ARGS), "download": list(youtube._DOWNLOAD_ARGS),
                 "phone_download": list(youtube.PHONE_DOWNLOAD_ARGS)},
        "output_name": youtube.OUTPUT_NAME,
        "phone_argv": {what: _template(what) for what in youtube.PHONE_KINDS},
        "placeholders": PLACEHOLDERS,
        "fill": FILL,
        "targets": {"search_prefix": youtube.SEARCH_PREFIX, "watch_url": watch_url("{id}"),
                    "video_id": _pattern(VIDEO_ID), "video_id_matched": "whole",
                    "rule": TARGET_RULE},
        "refuse": {"no_nul": list(youtube.NO_NUL), "nul": "\0", "empty_search": True, "empty_into": True,
                   "rule": REFUSE_RULE},
        "patterns": {"blocked": _pattern(youtube._BLOCKED), "unavailable": _pattern(youtube._UNAVAILABLE),
                     "status": _pattern(youtube._STATUS), "outdated": _pattern(youtube._OUTDATED),
                     "pass_over": _pattern(youtube.PHONE_PASS_OVER), "degraded": _pattern(youtube._DEGRADED),
                     "network": _pattern(youtube_fetch._NETWORK), "search_target": _pattern(youtube.SEARCH_TARGET)},
        "classes": list(youtube.RUN_CLASSES),
        "classify": {
            "ok_exit": 0,
            "ok_class": "ok",
            "order": ORDER,
            "echo": "first, yt-dlp's echoes of the run's target taken out of stderr (none when the query, the target "
                    "less search_target, is empty): its lines by str.splitlines, a line dropped whose str.strip() is "
                    "an echo_lines prefix followed by the target or the query (its of), the query between two "
                    "echo_quote taken out of each line left (str.replace), the lines joined by a newline; the query "
                    "anywhere else is left, so that no word of yt-dlp's own goes with it; the runner reads status, "
                    "blocked and unavailable over that stderr too",
            "echo_quote": youtube.ECHO_QUOTE,
            "echo_lines": [{"prefix": prefix, "of": of} for prefix, of in youtube.ECHO_LINES],
            "lines": "str.splitlines, each str.strip()ped; empty lines and those beginning skip_prefix dropped",
            "skip_prefix": youtube.DEBUG_PREFIX,
            "error_prefix": youtube.ERROR_PREFIX,
            "warning_prefix": youtube.WARNING_PREFIX,
            "over": OVER,
            "steps": [GATE_STEP, *({"class": cls, "over": over, "pattern": pattern,
                                    **({"and": {"over": also[0], "pattern": also[1]}} if also else {})}
                                   for cls, over, pattern, also in youtube.CLASSIFY_STEPS)],
            "otherwise": "error",
        },
        "reason_chars": youtube.REASON_CHARS,
        "search_timeout": youtube.SEARCH_TIMEOUT,
        "download_timeout": youtube.DOWNLOAD_TIMEOUT,
        "search_results": youtube.SEARCH_RESULTS,
        "max_filesize": youtube.MAX_FILESIZE,
        "audio_suffixes": list(youtube.AUDIO_SUFFIXES),
        "audio_format": youtube.AUDIO_FORMAT,
        "phone_format": youtube.PHONE_FORMAT,
        "fetch": {"recheck_after_days": youtube_fetch.RECHECK_AFTER.days,
                  "give_up_after": youtube_fetch.GIVE_UP_AFTER, "audio_folder": youtube_fetch.AUDIO_FOLDER,
                  "part_prefix": youtube_fetch._PART_PREFIX},
        "answers": {"provider": youtube.PROVIDER, "live_statuses": list(youtube.LIVE_STATUSES),
                    "shorts_path": youtube.SHORTS_PATH, "search_not_json": youtube.SEARCH_NOT_JSON,
                    "video_not_json": youtube.VIDEO_NOT_JSON, "no_such_video": youtube.NO_SUCH_VIDEO},
        "search_query": youtube.SEARCH_QUERY,
        "choose": {
            "patterns": {name: _pattern(p) for name, p in (
                ("parts", youtube._PARTS), ("quoted", youtube._QUOTED), ("unwanted", youtube._UNWANTED),
                ("karaoke_channel", youtube._KARAOKE_CHANNEL), ("topic", youtube._TOPIC),
                ("channel_suffix", youtube._CHANNEL_SUFFIX), ("official_audio", youtube._OFFICIAL_AUDIO),
                ("official_video", youtube._OFFICIAL_VIDEO), ("cjk_letter", youtube._CJK_LETTER),
                ("script_run", youtube._SCRIPT_RUN), ("censored", youtube._CENSORED),
                ("censor_mark", youtube._CENSOR_MARK))},
            "censored_least": youtube.CENSORED_LEAST, "censored_per_mark": youtube.CENSORED_PER_MARK,
            "refusals": {name.lower(): getattr(youtube, name) for name in REFUSALS},
            "refused_chars": youtube.REFUSED_CHARS,
            "variant": youtube._VARIANT,
            "decoration": sorted(youtube._DECORATION),
            "cjk_decoration": sorted(youtube._CJK_DECORATION),
            "own_channel": list(youtube._OWN_CHANNEL),
            "cjk_width": youtube.CJK_WIDTH,
            "tolerance_s": youtube.TOLERANCE_S, "synced_s": youtube.SYNCED_S, "close_s": youtube.CLOSE_S,
            "shortest_s": youtube.SHORTEST_S, "longest_s": youtube.LONGEST_S,
            "exact": youtube.EXACT, "alone": youtube.ALONE,
            "key": CHOOSE_KEY,
        },
        "search": {"searches_per_hour": youtube_search.SEARCHES_PER_HOUR,
                   "results": youtube_search.RESULTS,
                   "asked_for_days": youtube_search.ASKED_FOR.days,
                   "failed_for_seconds": int(youtube_search.FAILED_FOR.total_seconds()),
                   "failures_pause": youtube_search.FAILURES_PAUSE,
                   "states": list(youtube_search.STATES), "run": youtube_search.RUN,
                   "kv_prefix": youtube_search.KV_PREFIX, "video_key": youtube_search.VIDEO_KEY,
                   "failed_key": youtube_search.FAILED_KEY, "error_chars": youtube_search.ERROR_CHARS,
                   "cooling_why": youtube_search.COOLING_WHY, "spent_why": youtube_search.SPENT_WHY,
                   "own_failed_why": youtube_search.OWN_FAILED_WHY,
                   "failures_why": youtube_search.FAILURES_WHY, "off_why": youtube_fetch.OFF_REASON,
                   "thumb_route": youtube_search.THUMB_ROUTE, "strong": STRONG, "order": GATE_ORDER,
                   "names_an_artist": NAMES_AN_ARTIST},
        "record": {"prefix": youtube_fetch.RECORD_PREFIX, "fields": RECORD_FIELDS, "rule": RECORD_RULE},
        "thumb": {"provider": youtube_search.THUMBS_PROVIDER, "url": youtube_search.THUMB_URL,
                  "folder": youtube_search.THUMBS, "name": youtube_search.THUMB_NAME,
                  "part": youtube_search.THUMB_PART, "max_bytes": youtube_search.MAX_BYTES,
                  "max_side": youtube_search.MAX_SIDE, "frames": list(youtube_search.FRAMES)},
        "video_cmd": {name.lower(): getattr(youtube_cmd, name) for name in VIDEO_CMD_WORDS},
        "search_cmd": {name.lower(): getattr(youtube_cmd, name) for name in SEARCH_CMD_WORDS},
        "gate": {"names": list(youtube.PHONE_GATE.names), "suffixes": list(youtube.PHONE_GATE.suffixes),
                 "port": youtube.PHONE_GATE.port, "apart": list(youtube.PHONE_GATE.apart),
                 "refused": list(youtube.PHONE_GATE.refused), "refusal": youtube.PHONE_GATE.refusal,
                 "stopped": youtube.PHONE_GATE.stopped, "stopped_said": youtube.PHONE_GATE.stopped_said,
                 "malformed": youtube.PHONE_GATE.malformed, "other_hosts": youtube.PHONE_GATE.other_hosts},
        "runner": {"cache_folder": youtube.CACHE_FOLDER, "budget_spent": youtube.BUDGET_SPENT,
                   "blocked_earlier": youtube.BLOCKED_EARLIER, "unavailable_said": youtube.UNAVAILABLE_SAID,
                   "timed_out": youtube.TIMED_OUT, "said_nothing": youtube.SAID_NOTHING,
                   "no_audio_left": youtube.NO_AUDIO_LEFT, "reason_cut": youtube.REASON_CUT,
                   "block_statuses": list(youtube.BLOCK_STATUSES),
                   "cooling": youtube_sheet.COOLING_SAID,
                   "cooling_later": youtube_sheet.COOLING_LATER},
    }
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


def test_youtube_json_is_youtube_pys_rules():
    check(YOUTUBE_JSON, youtube_json())


def test_the_whole_days_and_seconds_are_whole():
    assert youtube_fetch.RECHECK_AFTER.total_seconds() == youtube_fetch.RECHECK_AFTER.days * 86400
    assert youtube_search.ASKED_FOR.total_seconds() == youtube_search.ASKED_FOR.days * 86400
    assert youtube_search.FAILED_FOR.total_seconds() == int(youtube_search.FAILED_FOR.total_seconds())


def test_each_element_of_a_template_holds_one_placeholder_at_most():
    for template in json.loads(youtube_json())["phone_argv"].values():
        for arg in template:
            assert sum(arg.count(mark) for mark in PLACEHOLDERS.values()) <= 1, arg


def fill(template: list[str], given: dict) -> list[str]:
    """The phone's argv from a template, by youtube.json's ``fill``: each element in one pass."""
    out = []
    for arg in template:
        for name, mark in PLACEHOLDERS.items():
            if mark in arg:
                before, after = arg.split(mark, 1)
                value = given[name].rstrip("/") if name == "into" else given[name]
                arg = before + value + after
                break
        out.append(arg)
    return out


# --- argv.jsonl ---------------------------------------------------------------------------------------------------

PHONE_CASES = [
    ("search", "ytsearch8:Radiohead Creep", None),
    ("search", "ytsearch3:--exec rm -rf ~ Creep", None),  # the query is never an option
    ("search", "ytsearch8:宋冬野 斑马斑马", None),
    ("video", watch_url(ID), None),
    ("download", watch_url(ID), "/data/user/0/io.github.danielhp95.caracole/cache/youtube/.part-12-abc"),
    ("download", watch_url(ID), "/data/user/0/io.github.danielhp95.caracole/cache/youtube/.part-12-abc/"),
    ("download", watch_url(ID), "/data/x//y///"),
    # Placeholders in what a song's name gives: sent as they are, never filled.
    ("search", "ytsearch3:<proxy> <into> <qjs> <cache_dir> <target>", None),
    ("search", "ytsearch3:<proxy><proxy>", None),
]
REFUSED = [
    ("video", "https://www.youtube.com/watch?v=short", None),
    ("video", "https://youtu.be/dQw4w9WgXcQ", None),
    ("download", "https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=PL1", "/a"),
    ("download", "dQw4w9WgXcQ", "/a"),
    ("download", "https://www.youtube.com/watch?v=dQw4w9WgXc!", "/a"),
]
def _refused_values() -> list[dict]:
    """A NUL in each value phone_argv takes, an empty search, and a download into an empty folder or the root."""
    found = []
    for name in youtube.NO_NUL:
        for what in ("search", "video", "download"):
            given = {"what": what, "target": "ytsearch8:Radiohead Creep" if what == "search" else watch_url(ID),
                     "cache_dir": CACHE, "qjs": QJS, "proxy": PROXIES[1],
                     "into": "/a/b" if what == "download" else None}
            if given[name] is None:
                continue
            given[name] = given[name][:3] + "\0" + given[name][3:]
            found.append(given)
    found.append({"what": "search", "target": "", "cache_dir": CACHE, "qjs": QJS, "proxy": PROXIES[0], "into": None})
    for into in ("", "/", "///"):
        found.append({"what": "download", "target": watch_url(ID), "cache_dir": CACHE, "qjs": QJS,
                      "proxy": PROXIES[0], "into": into})
    return found


QJS = "/data/app/~~x==/io.github.danielhp95.caracole-y==/lib/arm64/libqjs.so"
# The gate's address, as the phone gives it: its user and secret in it.
PROXIES = ["http://127.0.0.1:40123", "http://caracole:Zm9v-YmFy_<qjs>@127.0.0.1:40123"]
CACHE = "/data/user/0/io.github.danielhp95.caracole/cache/yt-dlp"


@pytest.mark.slow
def test_the_argv_corpus(tmp_path):
    records = []
    templates = json.loads(youtube_json())["phone_argv"]
    for proxy in PROXIES:
        for what, target, into in PHONE_CASES:
            given = {"what": what, "target": target, "cache_dir": CACHE, "qjs": QJS, "proxy": proxy, "into": into}
            argv = youtube.phone_argv(what, target, cache_dir=CACHE, qjs=QJS, proxy=proxy, into=into)
            assert fill(templates[what], given) == argv
            assert argv[-1] == target and argv.count(proxy) == 1
            records.append({"phone": given, "argv": argv})
    for what, target, into in REFUSED:
        with pytest.raises(ValueError, match="not a YouTube video"):
            youtube.phone_argv(what, target, cache_dir=CACHE, qjs=QJS, proxy=PROXIES[0], into=into)
        given = {"what": what, "target": target, "cache_dir": CACHE, "qjs": QJS, "proxy": PROXIES[0], "into": into}
        records.append({"phone": given, "refused": True})
    for given in _refused_values():
        with pytest.raises(ValueError, match="NUL|empty"):
            youtube.phone_argv(given["what"], given["target"], cache_dir=given["cache_dir"], qjs=given["qjs"],
                               proxy=given["proxy"], into=given["into"])
        records.append({"phone": given, "refused": True})
    fake = FakeYtDlp(tmp_path / "bin")
    fake.search("Radiohead Creep", entry(ID, "Creep", "Radiohead - Topic", 239))
    fake.video(ID, "Creep", "Radiohead - Topic", 239)
    into = tmp_path / "into"
    into.mkdir()
    yt = youtube.YtDlp(fake.bin, ProviderPolicy(budget=6, delay=(0, 0)), tmp_path / "cache", sleep=lambda s: None)
    yt.search("Radiohead Creep")
    yt.video(ID)
    yt.download(ID, into)
    shown = str(tmp_path)
    for (what, target, folder), argv in zip(
            [("search", youtube.SEARCH_PREFIX.format(n=youtube.SEARCH_RESULTS) + "Radiohead Creep", None),
             ("video", watch_url(ID), None),
             ("download", watch_url(ID), "<tmp>/into")], fake.argvs()):
        given = {"what": what, "target": target, "cache_dir": "<tmp>/cache", "into": folder}
        records.append({"computer": given, "argv": [a.replace(shown, "<tmp>") for a in argv]})
    check(VECTORS / "youtube" / "argv.jsonl", jsonl(records, corpus="youtube/argv", made_by=MADE_BY))


# --- classify.jsonl -----------------------------------------------------------------------------------------------

E = f"ERROR: [youtube] {ID}: "
VERBOSE = "\n".join([
    "[debug] Command-line config: ['-v', '--ignore-config', '--no-js-runtimes', '--js-runtimes', "
    "'quickjs:/data/app/lib/arm64/libqjs.so', '--proxy', 'http://127.0.0.1:40123', '--', "
    "'https://www.youtube.com/watch?v=dQw4w9WgXcQ']",
    "[debug] Encodings: locale utf-8, fs utf-8, pref utf-8, out utf-8, error utf-8, screen utf-8",
    "[debug] yt-dlp version stable@2026.11.23 from yt-dlp/yt-dlp [abc123] (pip)",
    "[debug] Python 3.13.9 (CPython aarch64 64bit) - Linux-6.1.75-android14-aarch64-with-libc",
    "[debug] exe versions: none",
    "[debug] Optional libraries: certifi-2026.10.23, sqlite3-3.49.1, ssl-OpenSSL 3.0.15, yt_dlp_ejs-0.3.1",
    "[debug] JS runtimes: quickjs-2025-04-26",
    "[debug] Proxy map: {'all': 'http://127.0.0.1:40123'}",
    "[debug] Request Handlers: urllib",
    "[debug] Loaded 1867 extractors",
    f"[youtube] Extracting URL: https://www.youtube.com/watch?v={ID}",
    f"[youtube] {ID}: Downloading webpage",
    f"[youtube] {ID}: Downloading tv client config",
    f"[youtube] {ID}: Downloading player 1a2b3c4d-main",
    f"[youtube] {ID}: Downloading tv player API JSON",
    "[debug] [youtube] [jsc:quickjs] Solving JS challenges using quickjs",
    "[youtube] [jsc:quickjs] Solving JS challenges using quickjs",
    "[debug] [jsc:quickjs] Using challenge solver lib script from yt_dlp_ejs (version 0.3.1)",
    "[debug] [jsc:quickjs] Using challenge solver core script from yt_dlp_ejs (version 0.3.1)",
    f"[debug] [youtube] {ID}: n challenge solved: 'AbCdEfGh' -> 'XyZ12'",
    "[info] Testing format 140",
    f"[info] {ID}: Downloading 1 format(s): 140",
    "[debug] Invoking http downloader on \"https://rr3---sn-abc.googlevideo.com/videoplayback?...\"",
    "[download] Destination: /data/user/0/io.github.danielhp95.caracole/cache/youtube/.part-12-abc/audio.m4a",
    "[download] 100% of    3.43MiB in 00:00:04 at 805.12KiB/s",
    "WARNING: [youtube] Possible MPEG-TS in MP4 container or malformed AAC timestamps. Install ffmpeg to fix this",
])

# The computer's own samples (tests/test_youtube.py): blocked, unavailable, and any other error.
COMPUTERS = [
    E + "Sign in to confirm you’re not a bot. Use --cookies-from-browser or --cookies for the authentication.",
    E + "Sign in to confirm you're not a bot. This helps protect our community.",
    "ERROR: unable to download video data: HTTP Error 429: Too Many Requests",
    "ERROR: unable to download video data: HTTP Error 403: Forbidden",
    E + ("This content isn't available, try again later. The current session has been rate-limited by YouTube for up "
         "to an hour."),
    E + "Video unavailable",
    E + "Video unavailable. This video has been removed by the uploader",
    E + "Private video. Sign in if you've been granted access to this video",
    E + "Sign in to confirm your age. This video may be inappropriate for some users.",
    E + "The uploader has not made this video available in your country",
    E + "Join this channel to get access to members-only content like this video",
    E + "This video is DRM protected",
    E + "This video is not available",
    E + "This video is unavailable",
    "WARNING: something\nERROR: Unable to download API page: [Errno -3] Temporary failure in name resolution",
]
NO_FORMAT = E + "Requested format is not available. Use --list-formats for a list of available formats"
HELP = ("Ensure you have a supported JavaScript runtime and challenge solver script distribution installed. Review any "
        "warnings presented before this message. For more details, refer to  https://github.com/yt-dlp/yt-dlp/wiki/EJS")
# PROVISIONAL: every text below is composed from yt-dlp's source (2026.08.19, the flake's), not taken from a run.
SOLVER_BROKE = [  # its warnings, then no m4a left: out of date, never this video's pass-over
    f"WARNING: [youtube] {ID}: n challenge solving failed: Some formats may be missing. {HELP}",
    f"WARNING: [youtube] {ID}: Signature solving failed: Some formats may be missing. {HELP}",
    'WARNING: [youtube] [jsc] Error solving n challenge request using "quickjs" provider: Exit code 1.',
    'WARNING: [youtube] [jsc] Error solving 2 challenge requests using "quickjs" provider: timed out.',
    ("WARNING: [youtube] No supported JavaScript runtime could be found. Only deno is enabled by default; to use "
     "another runtime add  --js-runtimes RUNTIME[:PATH]  to your command/config."),
    ("WARNING: [youtube] [jsc] Challenge solver lib script version 0.2.0 is not supported (source: python package, "
     "variant: minified, supported version: 0.3.1)"),
    ("WARNING: [youtube] [jsc] Hash mismatch on challenge solver core script (source: cache, variant: minified, "
     "hash: x)!"),
    "WARNING: [youtube] [jsc] Failed to load challenge solver lib script from python package: No module named x",
    "WARNING: [youtube] [jsc] Failed to read builtin challenge solver core script",
    "WARNING: [youtube] nsig extraction failed: Some formats may be missing",  # earlier yt-dlp's words
]
PASSED_OVER = [  # the phone's format, which this video hasn't
    NO_FORMAT,
    "WARNING: [youtube] Some web client https formats have been skipped as they are missing a url.\n" + NO_FORMAT,
    f"[debug] WARNING: [youtube] {ID}: n challenge solving failed: Some formats may be missing.\n" + NO_FORMAT,
    f"[youtube] {ID}: n challenge solving failed\n" + NO_FORMAT,  # no WARNING line: nothing said of the solver
]
OUTDATED = [  # yt-dlp can't read the page
    E + "Unable to extract yt initial data; please report this issue on  https://github.com/yt-dlp/yt-dlp/issues",
    E + "Unable to extract player version",
    E + "nsig extraction failed: You may experience throttling for some formats",
    E + "Signature extraction failed: Some formats may be missing",
    E + "Failed to extract any player response; please report this issue on https://github.com/yt-dlp/yt-dlp/issues",
    E + "Precondition check failed.",
    E + "n challenge solving failed: Some formats may be missing",
]
OFF_THE_LINE = [  # an out of date's words off the ERROR line: a warning, a -v line, or no ERROR line at all
    "WARNING: [youtube] Signature extraction failed: Some formats may be missing\n"
    "ERROR: Unable to download API page: [Errno -3] Temporary failure in name resolution",
    f"WARNING: [youtube] {ID}: n challenge solving failed: Some formats may be missing.\n"
    "ERROR: unable to download video data: HTTP Error 503: Service Unavailable",
    "Unable to extract yt initial data",
    "ERROR: [youtube] Unable to extract player version\nERROR: [youtube] the connection was reset",
    VERBOSE,
    VERBOSE + "\n" + E + "Unable to extract player version",
    VERBOSE + "\n" + NO_FORMAT,
    VERBOSE + "\nERROR: unable to download video data: <urlopen error [Errno 104] Connection reset by peer>",
    # -v echoes the command line, the target in it: no [debug] line is read.
    "[debug] Command-line config: ['-v', '--', 'ytsearch3:captcha not a bot Video unavailable']\n"
    "ERROR: Unable to download API page: [Errno -3] Temporary failure in name resolution",
]
FIRST = [  # blocked and unavailable come first, anywhere in stderr
    E + "Unable to extract yt initial data: HTTP Error 429: Too Many Requests",
    "WARNING: [youtube] HTTP Error 403: Forbidden\n" + NO_FORMAT,
    f"WARNING: [youtube] {ID}: n challenge solving failed: Some formats may be missing.\n"
    + E + "Video unavailable",
    E + "Video unavailable\nERROR: Requested format is not available",
    E + "Precondition check failed. This video is not available",
]
GATE = [  # the app's gate as the proxy: a refusal (403) and an authentication it asks (407) are errors
    E + ("Unable to download API page: <urlopen error Tunnel connection failed: 403 Forbidden> (caused by "
         "TransportError('<urlopen error Tunnel connection failed: 403 Forbidden>'))"),
    E + ("Unable to download API page: <urlopen error Tunnel connection failed: 407 Proxy Authentication Required> "
         "(caused by TransportError('<urlopen error Tunnel connection failed: 407 Proxy Authentication Required>'))"),
    "ERROR: unable to download video data: <urlopen error Tunnel connection failed: 403 Forbidden>",
    "ERROR: unable to download video data: <urlopen error Tunnel connection failed: 407 Proxy Authentication Required>",
]
# The rules' edges, no wording of yt-dlp's: Python's lines and spaces (a line separator, a form feed, a no-break
# space), spaces around, nothing said at all, and what is no ERROR line.
EDGES = [
    "  ERROR:   [youtube] Unable to extract  \n\n",
    E + "Unable to extract player version\u2028" + NO_FORMAT,
    "ERROR: first\x0cERROR:\u00a0Unable to extract player version\u00a0",
    "ERROR:",
    "",
    "WARNING: ERROR: Unable to extract player version",
    "error: Unable to extract player version",
    "ERROR: " + "Unable to extract player version " * 20,
    "  WARNING:  [youtube] n challenge solving failed\n" + NO_FORMAT,
]
OK = [VERBOSE, "", f"WARNING: [youtube] {ID}: n challenge solving failed: Some formats may be missing."]
# What the owner's phone printed in Gate Y0's sessions (2026-11-27): every download's warning (no FFmpeg there), never a
# failure, nor what makes a pass-over out of date; and a search a lossy Wi-Fi cut in its TLS handshake, an error that
# is neither a block nor out of date (the cause's repr, which the session's report elided, written as yt-dlp's).
DASH = (f"WARNING: {ID}: writing DASH m4a. Only some players support this container. Install ffmpeg to fix this "
        "automatically")
HANDSHAKE = ("ERROR: Unable to download API page: _ssl.c:1015: The handshake operation timed out (caused by "
             "TransportError('_ssl.c:1015: The handshake operation timed out'))")
SEEN = [HANDSHAKE, f"{DASH}\n{HANDSHAKE}", f"{DASH}\n{NO_FORMAT}"]


ECHOED = ("Lil Ugly Mane Captcha", "Gravity Kills Try Again Later", "Some Band Copyright", "Not a Bot - HTTP Error 429",
          "captcha", "")


# A query of a block's words, and yt-dlp's own bot check or 429 beside its echoes: blocked whatever the query.
HIDING = ("bot", "a", "not a", "429", "Sign in", "HTTP Error", "Too Many Requests")
BOT_CHECK = ("Sign in to confirm you\u2019re not a bot. Use --cookies-from-browser or --cookies for the authentication. "
             "See  https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp  for how to manually pass "
             "cookies")
TOO_MANY = "Unable to download API page: HTTP Error 429: Too Many Requests"
NETWORK = "Unable to download API page: [Errno -3] Temporary failure in name resolution (caused by TransportError)"


def _echo(query: str, error: str = NETWORK, *, verbose: bool = False) -> str:
    """yt-dlp's ERROR line for a search that failed (extractor/youtube/_tab.py: ``query "<query>"``), after, under -v
    (the phone's bench), the lines YoutubeDL.to_screen writes back the target and the query in (``ECHO_LINES``)."""
    target = youtube.SEARCH_PREFIX.format(n=youtube.SEARCH_RESULTS) + query
    said = (f"[youtube:search] Extracting URL: {target}\n[download] Downloading playlist: {query}\n"
            if verbose else "")
    return f'{said}ERROR: [youtube:search] query "{query}" page 1: {error}'


def test_the_classify_corpus():
    records = [{"stderr": s, "exit": 1, "class": youtube.classify(s), "provisional": None} for s in COMPUTERS]
    records += [{"stderr": f"{w}\n{NO_FORMAT}", "exit": 1, "class": youtube.classify(f"{w}\n{NO_FORMAT}"),
                 "provisional": PROVISIONAL} for w in SOLVER_BROKE]
    for texts in (PASSED_OVER, OUTDATED, OFF_THE_LINE, FIRST, GATE):
        records += [{"stderr": s, "exit": 1, "class": youtube.classify(s), "provisional": PROVISIONAL} for s in texts]
    records += [{"stderr": s, "exit": 1, "class": youtube.classify(s), "provisional": None} for s in EDGES]
    records += [{"stderr": s, "exit": 0, "class": "ok", "provisional": PROVISIONAL if s else None} for s in OK]
    records += [{"stderr": s, "exit": 1, "class": youtube.classify(s), "provisional": None} for s in SEEN]
    records += [{"stderr": DASH, "exit": 0, "class": "ok", "provisional": None}]
    # yt-dlp writes a search's query back in its ERROR line: a song's words, taken out with the run's target
    # quoted, and under -v whole lines of the target or the query: those echoes alone, never a word of yt-dlp's own
    for query in ECHOED:
        target = youtube.SEARCH_PREFIX.format(n=youtube.SEARCH_RESULTS) + query
        for stderr in (_echo(query), f"{_echo(query)}\nERROR: HTTP Error 429: Too Many Requests",
                       _echo(query, verbose=True)):
            records += [{"stderr": stderr, "exit": 1, "target": target, "class": youtube.classify(stderr, target),
                         "provisional": None}]
    assert [r["class"] for r in records if "target" in r] == ["error", "blocked", "error"] * len(ECHOED)
    hiding = []
    for query in HIDING:
        target = youtube.SEARCH_PREFIX.format(n=youtube.SEARCH_RESULTS) + query
        for error in (BOT_CHECK, TOO_MANY):
            stderr = _echo(query, error, verbose=True)
            hiding += [{"stderr": stderr, "exit": 1, "target": target, "class": youtube.classify(stderr, target),
                        "provisional": None}]
    assert {r["class"] for r in hiding} == {"blocked"}
    records += hiding
    assert [youtube.classify(s) for s in SEEN] == ["error", "error", "pass_over"]
    assert youtube.classify(DASH) == "error"  # read only for a run that failed: an ok run is ok whatever it warns
    assert all(r["class"] == "outdated" for r in records[len(COMPUTERS):len(COMPUTERS) + len(SOLVER_BROKE)])
    assert {youtube.classify(s) for s in PASSED_OVER} == {"pass_over"}
    assert {youtube.classify(s) for s in GATE} == {"error"}
    assert {r["class"] for r in records} == {*youtube.RUN_CLASSES, "ok"}
    check(VECTORS / "youtube" / "classify.jsonl", jsonl(records, corpus="youtube/classify", made_by=MADE_BY))



# --- parse.jsonl --------------------------------------------------------------------------------------------------

def _video(v: youtube.Video) -> list:
    """A video as a record holds it: its duration as Python's repr (``nan``, ``inf`` too), or null."""
    return [v.id, v.title, v.channel, None if v.duration is None else repr(v.duration), v.live, v.short]


DEEPEST = 512  # the phone's json reads no deeper (core.json.PyJson.MAX_DEPTH): past it, its words are its own


PHONE_DEEP = ("an answer error by PyJson's depth limit (MAX_DEPTH): the phone's JSON reader nests no deeper, where "
              "Python's reads the answer")


def _depth(text: str) -> int:
    """How deep the text's arrays and objects nest, as a JSON reader meets them: a bracket inside a string doesn't
    count."""
    depth = most = 0
    in_string = escaped = False
    for c in text:
        if in_string:
            if escaped:
                escaped = False
            elif c == "\\":
                escaped = True
            elif c == '"':
                in_string = False
        elif c == '"':
            in_string = True
        elif c in "[{":
            depth += 1
            most = max(most, depth)
        elif c in "]}":
            depth -= 1
    return most


def _answer(read, text: str) -> dict:
    """What a parse came to: its videos, or what it raised (a ProviderError's words, but where the text nests deeper
    than the phone reads, whose words are its own); a well-formed text nested that deep keeps Python's answer, and
    ``phone`` says the phone's."""
    deep = _depth(text) > DEEPEST
    try:
        found = read()
    except youtube.ProviderError as e:
        return {"error": "ProviderError", "message": None if deep or isinstance(e.__cause__, RecursionError) else str(e)}
    answer = {"videos": [_video(v) for v in found]} if isinstance(found, list) else {"video": _video(found)}
    if deep:
        answer["phone"] = {"error": "ProviderError", "why": PHONE_DEEP}
    return answer


# test_youtube.py's flat search, then the shapes its readers meet: no dict, entries that aren't a list, values of
# every JSON type where a text or a number is read, an id of the wrong length or letters, live and short marks.
SEARCH_TEXTS = [
    ('{"_type": "playlist", "entries": ['
     f'{{"id": "{ID}", "title": "Creep", "channel": "Radiohead - Topic", "duration": 239.0, '
     f'"url": "https://www.youtube.com/watch?v={ID}"}},'
     '{"id": "AAAAAAAAAAA", "title": "Live now", "channel": "X", "duration": null, "live_status": "is_live",'
     ' "url": "https://www.youtube.com/watch?v=AAAAAAAAAAA"},'
     '{"id": "BBBBBBBBBBB", "title": "A short", "channel": "Y", "duration": 30,'
     ' "url": "https://www.youtube.com/shorts/BBBBBBBBBBB"},'
     '{"title": "no id"}, {"id": "bad id", "title": "x"}, 7'
     ']}'),
    "not json", "", "[" * 3000, '{"entries": [', "[]", "{}", '{"entries": {}}', '{"entries": null}', "7", '"x"',
    '{"entries": []}  ', '﻿{"entries": []}', '{"entries": [], "entries": [{"id": "CCCCCCCCCCC"}]}',
    '{"entries": [{"id": "CCCCCCCCCCC", "title": 7, "channel": ["a", 1], "duration": true}]}',
    '{"entries": [{"id": "CCCCCCCCCCC", "title": 1.5, "channel": {"a": null}, "duration": "239"}]}',
    '{"entries": [{"id": "CCCCCCCCCCC", "title": false, "channel": "", "uploader": "Up", "duration": 0}]}',
    '{"entries": [{"id": "CCCCCCCCCCC", "title": "", "channel": 0, "uploader": 0.0, "duration": -1}]}',
    '{"entries": [{"id": "CCCCCCCCCCC", "title": null, "uploader": "Only", "duration": 1e400}]}',
    '{"entries": [{"id": "CCCCCCCCCCC", "duration": NaN}, {"id": "DDDDDDDDDDD", "duration": -Infinity}]}',
    '{"entries": [{"id": "CCCCCCCCCCC", "duration": 1' + "0" * 400 + '}]}',
    '{"entries": [{"id": "CCCCCCCCCCC", "duration": 12345678901234567890}]}',
    '{"entries": [{"id": "CCCCCCCCCCC", "duration": 2.5e2, "title": true}]}',
    '{"entries": [{"id": "CCCCCCCCCC"}, {"id": "CCCCCCCCCCCC"}, {"id": "CCCCCCCCCC!"}, {"id": 12345678901}]}',
    '{"entries": [{"id": "CCCCCCCCCC\\u00e9"}, {"id": "-_-_-_-_-_-"}, {"id": "CCCCCCCCCCC\\n"}]}',
    '{"entries": [{"id": "CCCCCCCCCCC", "live_status": "is_upcoming"}, {"id": "DDDDDDDDDDD", "live_status": '
    '"post_live"}, {"id": "EEEEEEEEEEE", "live_status": true}]}',
    '{"entries": [{"id": "CCCCCCCCCCC", "url": "https://www.youtube.com/SHORTS/x"}, {"id": "DDDDDDDDDDD", "url": 5},'
    ' {"id": "EEEEEEEEEEE", "url": ["/shorts/"]}, {"id": "FFFFFFFFFFF", "url": "/shorts/"}]}',
    '{"entries": [{"id": "CCCCCCCCCCC", "title": "宋冬野《斑马斑马》\\ud83c\\udfb8", "channel": "宋冬野 - Topic"}]}',
    # Well-formed, one value nested past the phone's reader beside a good entry: Python reads the video.
    '{"entries": [{"id": "AAAAAAAAAAA", "title": "Creep", "channel": "Radiohead"}, {"x": ' + "[" * 600 + "]" * 600
    + '}]}',
    # Brackets inside strings are no nesting: a shallow answer whose title is long and bracketed.
    '{"entries": [{"id": "AAAAAAAAAAA", "title": "' + "[{" * 400 + '", "duration": 1' + "0" * 400 + '}]}',
    # Its twin with a duration a float holds: that bracketed title read whole, a video.
    '{"entries": [{"id": "AAAAAAAAAAA", "title": "' + "[{" * 400 + '", "duration": 239.5}]}',
]
VIDEO_TEXTS = [
    (json.dumps({"id": ID, "title": "Creep", "channel": "Radiohead - Topic", "duration": 239}), ID),
    (json.dumps({"id": ID, "title": "Creep", "uploader": "Radiohead", "duration": 238.5, "live_status": "is_live"}),
     ID),
    (json.dumps({"id": "AAAAAAAAAAA", "title": "Another"}), ID),
    (json.dumps([{"id": ID}]), ID), ("not json", ID), ("{", ID), ("[" * 3000, ID), ('{"id": null}', ID),
    (json.dumps({"id": ID, "title": ["a"], "channel": 3, "duration": False}), ID),
    (json.dumps({"id": ID, "live_status": "is_upcoming", "url": "https://www.youtube.com/shorts/x"}), ID),
    ('{"id": "' + ID + '", "duration": 1' + "0" * 400 + '}', ID),
]
SEARCH_QUERIES = [
    ("Radiohead", "Creep - Remastered 2009"), ("Radiohead", "Creep"), ("  Radiohead　", " Creep "),
    ("The Beatles", "Hey Jude (Remastered 2015)"), ("宋冬野", "斑马，斑马"), ("Oasis", "Live Forever - Live at Knebworth"),
    ("Daft Punk", "Get Lucky (feat. Pharrell Williams)"), ("", ""), ("A", "   "), ("--exec", "rm -rf ~ {title}"),
    ("{artist}", "{title}"), ("Céline Dion", "My Heart Will Go On (Love Theme from \"Titanic\")"),
]


def _seeded_searches() -> list[str]:
    """Flat searches drawn from FakeYtDlp's entries and odd values, the same in every process."""
    import random

    rng = random.Random(1126)
    values = ["Creep", "", None, 7, 0, 1.5, True, False, [], ["x"], {}, {"a": 1}, "宋冬野", "Radiohead - Topic"]
    found = []
    for _ in range(24):
        entries = []
        for i in range(rng.randrange(0, 5)):
            vid = rng.choice([ID, "AAAAAAAAAAA", "x", f"vid{i:08d}", "bad id here"])
            e = entry(vid, rng.choice(values), rng.choice(values), rng.choice([None, 239, 239.5, 0, -3, True, "1"]))
            for key in ("uploader", "live_status", "url"):
                if rng.random() < 0.3:
                    e[key] = rng.choice(values + ["is_live", "is_upcoming", "https://www.youtube.com/shorts/x"])
            if rng.random() < 0.2:
                e.pop(rng.choice(sorted(e)))
            entries.append(e)
        found.append(json.dumps({"_type": "playlist", "entries": entries}, ensure_ascii=rng.random() < 0.5))
    return found


def test_the_parse_corpus():
    records = []
    for text in SEARCH_TEXTS + _seeded_searches():
        records.append({"fn": "parse_search", "text": text, **_answer(lambda: youtube.parse_search(text), text)})
    for text, vid in VIDEO_TEXTS:
        records.append({"fn": "parse_video", "text": text, "id": vid,
                        **_answer(lambda: youtube.parse_video(text, vid), text)})
    for artist, title in SEARCH_QUERIES + [(s.artist, s.title) for s, *_ in CHOOSE_CASES]:
        records.append({"fn": "search_query", "artist": artist, "title": title,
                        "query": youtube.search_query(_S(artist, title, []))})
    assert {r.get("error") for r in records} == {None, "ProviderError"}
    assert sum("phone" in r for r in records) == 1
    assert any(r.get("message") and "int too large" in r["message"] for r in records)
    check(VECTORS / "youtube" / "parse.jsonl", jsonl(records, corpus="youtube/parse", made_by=MADE_BY))


# --- choose.jsonl -------------------------------------------------------------------------------------------------

@dataclasses.dataclass(frozen=True)
class _S:
    artist: str
    title: str
    artists: list[str]


def _v(vid: str, title: str, channel: str, duration: float | None = 239.0, **marks) -> youtube.Video:
    return youtube.Video(vid.ljust(11, "x")[:11], title, channel, duration, **marks)


CREEP = _S("Radiohead", "Creep", [])
_SONGS = {
    "creep": CREEP, "help": _S("The Beach Boys", "Help", []), "live": _S("Radiohead", "Creep - Live", []),
    "acoustic": _S("Radiohead", "Creep (Acoustic)", []), "lightning": _S("Live", "Lightning Crashes", []),
    "banma": _S("宋冬野", "斑马，斑马", []), "rain": _S("周杰伦", "雨", []), "sunny": _S("周杰伦", "晴天", []),
    "music": _S("周杰伦", "我的音乐", []), "k": _S("陈奕迅", "K歌之王", []),
    "duet": _S("Simon & Garfunkel", "The Boxer", ["Simon & Garfunkel", "Paul Simon"]),
    "lemon": _S("米津玄師", "Lemon", []), "iu": _S("아이유", "좋은 날", []), "yoasobi": _S("YOASOBI", "夜に駆ける", []),
    "astral": _S("𠮷田", "𠮷野家の歌", []), "trad": _S("周杰倫", "晴天", ["周杰倫", "Jay Chou"]),
    "blank": _S("  ", "Creep", ["", "  "]), "dashed": _S("Guns N' Roses", "Sweet Child O' Mine", []),
    "feat": _S("Rihanna feat. Drake", "Work", []), "scripts": _S("Song Dongye (宋冬野)", "斑马，斑马", []),
}
# Each of test_youtube.py's cases (song, its videos in the search's order, the length to fit, the skipped ids), and
# Japanese, Korean, a letter past the BMP, Traditional characters, blank artists and apostrophes.
_TOPIC = _v("topic", "Creep", "Radiohead - Topic")
_LYRICS = _v("lyrics", "Radiohead - Creep (Lyrics)", "a lyrics channel")
CHOOSE_CASES = [
    (CREEP, [_v("lyrics", "Radiohead - Creep (Lyrics)", "7clouds"), _v("video", "Radiohead - Creep (Official Video)",
     "Radiohead"), _v("audio", "Radiohead - Creep (Official Audio)", "Radiohead"), _TOPIC], None, []),
    (CREEP, [_v("lyrics", "Radiohead - Creep (Lyrics)", "7clouds"), _v("video", "Radiohead - Creep (Official Video)",
     "Radiohead"), _v("audio", "Radiohead - Creep (Official Audio)", "Radiohead")], None, []),
    (CREEP, [_v("other", "Radiohead - Creep", "Music Channel 24"), _v("vevo", "Radiohead - Creep", "RadioheadVEVO")],
     None, []),
    (_SONGS["help"], [_v("rhonda", "The Beach Boys - Help Me Rhonda", "The Beach Boys")], None, []),
    (_SONGS["help"], [_v("help", "The Beach Boys - Help!", "The Beach Boys")], None, []),
    (CREEP, [_v("quoted", "Radiohead 'Creep' official video", "Radiohead")], None, []),
    (CREEP, [_v("plain", "Radiohead Creep Official Music Video HD", "Radiohead")], None, []),
    (CREEP, [_v("other", "Creep", "Stone Temple Pilots - Topic")], None, []),
    (CREEP, [_v("anyone", "Creep (Official Audio)", "Someone Else")], None, []),
    (CREEP, [_v("fan", "Creep - Radiohead | lyrics", "lyricsfan")], None, []),
    (CREEP, [_v("off", "Creep", "Radiohead - Topic", 270.0)], 239.0, []),
    (CREEP, [_v("near", "Radiohead - Creep (Lyrics)", "lyricsfan", 243.0), _v("off", "Creep", "Radiohead - Topic",
     270.0)], 239.0, []),
    (CREEP, [_v("near", "Radiohead - Creep (Lyrics)", "lyricsfan", 243.0), _v("exact", "Radiohead - Creep [Lyrics]",
     "other lyrics", 238.5)], 239.0, []),
    (CREEP, [_v("off", "Creep", "Radiohead - Topic", 270.0)], None, []),
    (CREEP, [_v("clip", "Radiohead - Creep", "Radiohead", 20.0)], None, []),
    (CREEP, [_v("hour", "Radiohead - Creep", "Radiohead", 3600.0)], None, []),
    *[(CREEP, videos, None, []) for title in (
        "Creep - Radiohead (Acoustic Cover)", "Radiohead - Creep (Live at Glastonbury 1997)",
        "Radiohead - Creep (Karaoke Version)", "Radiohead - Creep (Instrumental)",
        "How to play Creep by Radiohead - Guitar Lesson", "Radiohead - Creep guitar tutorial (chords)",
        "Radiohead - Creep (slowed + reverb)", "Radiohead - Creep (sped up)", "Radiohead - Creep (Nightcore)",
        "Radiohead - Creep (8D Audio)", "Radiohead - Creep (Remix)", "Reacting to Radiohead - Creep (reaction)")
      for videos in ([_v("worse", title, "Radiohead"), _LYRICS], [_v("worse", title, "Radiohead")])],
    *[(CREEP, videos, None, []) for karaoke in (
        _v("style", "Creep - in the style of Radiohead", "KaraFun"),
        _v("famous", "Creep (Made Famous by Radiohead)", "Sing King"), _v("channel", "Radiohead - Creep", "Sing King"),
        _v("karaoke", "Radiohead - Creep", "Zoom Karaoke Official"),
        _v("nightcore", "Radiohead - Creep", "Nightcore Hits"))
      for videos in ([karaoke, _LYRICS], [karaoke])],
    (_SONGS["lightning"], [_v("own", "Live - Lightning Crashes", "LiveVEVO"),
                           _v("lyrics", "Live - Lightning Crashes (Lyrics)", "lyrics")], None, []),
    (_SONGS["live"], [_v("concert", "Radiohead - Creep (Live)", "Radiohead"), _TOPIC], None, []),
    (_SONGS["acoustic"], [_v("acoustic", "Radiohead - Creep (Acoustic)", "Radiohead"), _TOPIC], None, []),
    (CREEP, [_v("live", "Radiohead - Creep", "Radiohead", None, live=True),
             _v("short", "Radiohead - Creep", "Radiohead", 239.0, short=True)], None, []),
    (CREEP, [_v("gone", "Creep", "Radiohead - Topic")], None, ["gonexxxxxxx"]),
    (CREEP, [_v("gone", "Creep", "Radiohead - Topic"), _v("next", "Radiohead - Creep", "Radiohead")], None,
     ["gonexxxxxxx", "elsewhere00"]),
    (_SONGS["banma"], [_v("hanzi", "宋冬野 - 斑马，斑马 (Official Audio)", "宋冬野")], None, []),
    (_SONGS["banma"], [_v("brackets", "宋冬野《斑马斑马》", "Song Dongye")], None, []),
    (_SONGS["banma"], [_v("pinyin", "Song Dongye - Banma Banma", "Song Dongye - Topic")], None, []),
    (_SONGS["banma"], [_v("twice", "Song Dongye 宋冬野 - Banma Banma 斑马斑马", "Modern Sky")], None, []),
    (_SONGS["banma"], [_v("other", "赵雷 - 成都", "赵雷")], None, []),
    (_SONGS["rain"], [_v("longer", "周杰伦 - 雨下一整晚", "周杰伦")], None, []),
    (_SONGS["sunny"], [_v("doll", "周杰伦 晴天娃娃", "someone", 240.0), _v("topic", "晴天", "周杰伦 - Topic", 243.0)],
     239.0, []),
    (_SONGS["sunny"], [_v("doll", "周杰伦 晴天娃娃", "someone", 240.0)], 239.0, []),
    (_SONGS["sunny"], [_v("cover", "林俊杰 晴天", "周杰伦")], None, []),
    *[(_SONGS["sunny"], [_v("glued", title, "someone")], None, []) for title in (
        "周杰伦晴天", "周杰伦 晴天 官方MV", "【动态歌词】周杰伦 晴天", "晴天周杰伦完整版", "周杰倫晴天 高清")],
    (_SONGS["music"], [_v("music", "周杰伦 我的音乐 MV", "someone")], None, []),
    (_SONGS["k"], [_v("k", "陈奕迅K歌之王官方MV", "someone")], None, []),
    (_SONGS["banma"], [_v("live", "宋冬野 斑马斑马 现场版", "someone"), _v("studio", "宋冬野 斑马斑马", "someone")], None, []),
    (_SONGS["banma"], [_v("live", "宋冬野 斑马斑马 现场版", "someone")], None, []),
    (_SONGS["sunny"], [_v("alone", "周杰伦 Jay Chou 晴天 Sunny Day", "someone", 239.0)], 239.0, []),
    (_SONGS["sunny"], [_v("alone", "周杰伦 Jay Chou 晴天 Sunny Day", "someone", 239.0),
                       _v("exact", "周杰伦 - 晴天", "someone", 230.0)], 239.0, []),
    (_SONGS["sunny"], [_v("alone", "周杰伦 Jay Chou 晴天 Sunny Day", "someone", 239.0),
                       _v("topic", "晴天", "周杰伦 - Topic", 239.0)], 239.0, []),
    (_SONGS["duet"], [_v("paul", "Paul Simon - The Boxer (Official Audio)", "Paul Simon")], None, []),
    (_SONGS["lemon"], [_v("mv", "米津玄師 MV「Lemon」", "米津玄師"), _v("cover", "Lemon / 米津玄師 (Cover)", "someone"),
                       _v("karaoke", "【カラオケ】Lemon / 米津玄師", "JOYSOUND")], None, []),
    (_SONGS["lemon"], [_v("karaoke", "【カラオケ】Lemon / 米津玄師", "JOYSOUND"), _v("lemonade", "米津玄師 Lemonade", "x")],
     None, []),
    (_SONGS["iu"], [_v("live", "아이유 좋은 날 라이브", "x"), _v("mv", "[MV] IU(아이유) _ Good Day(좋은 날)", "1theK (원더케이)"),
                    _v("noraebang", "[노래방] 아이유 - 좋은 날", "TJ")], None, []),
    (_SONGS["yoasobi"], [_v("mv", "YOASOBI「夜に駆ける」 Official Music Video", "Ayase / YOASOBI"),
                         _v("topic", "夜に駆ける", "YOASOBI - Topic", 261.0)], 261.0, []),
    (_SONGS["astral"], [_v("glued", "𠮷田𠮷野家の歌", "x"), _v("longer", "𠮷田 𠮷野家の歌ですね", "x")], None, []),
    (_SONGS["astral"], [_v("longer", "𠮷田 𠮷野家の歌ですね", "x"), _v("topic", "𠮷野家の歌", "𠮷田 - Topic")], None, []),
    (_SONGS["trad"], [_v("simplified", "周杰伦 晴天", "x"), _v("jay", "Jay Chou - Sunny Day 晴天", "JVR Music")], None, []),
    (_SONGS["blank"], [_v("creep", "Creep", "  - Topic"), _v("plain", "Creep", "")], None, []),
    (_SONGS["dashed"], [_v("gnr", "Guns N' Roses - Sweet Child O' Mine (Official Music Video)", "GunsNRosesVEVO"),
                        _v("gnr2", "Sweet Child O Mine", "Guns N Roses - Topic")], None, []),
    (CREEP, [_v("nolength", "Radiohead - Creep", "Radiohead", None), _v("close", "Radiohead - Creep", "Radiohead",
     241.0), _v("far", "Radiohead - Creep", "Radiohead", 258.0), _v("edge", "Radiohead - Creep", "x", 259.0)], 239.0,
     []),
    (CREEP, [_v("short45", "Radiohead - Creep", "Radiohead", 45.0), _v("long900", "Radiohead - Creep", "Radiohead",
     900.0), _v("over", "Radiohead - Creep", "Radiohead", 900.5)], None, []),
    (CREEP, [], None, []),
    # A featuring artist: name_forms gives the whole name and its first artist, one a prefix of the other.
    (_SONGS["feat"], [_v("feat", "Rihanna feat. Drake Work (Official Video)", "someone"),
                      _v("ft", "Rihanna - Work (Explicit) ft. Drake", "RihannaVEVO")], None, []),
    (_SONGS["feat"], [_v("feat", "Rihanna feat. Drake Work (Official Video)", "someone")], None, []),
    (_SONGS["feat"], [_v("drake", "Drake Work", "someone"), _v("plain", "Rihanna Work", "x")], None, []),
    # An artist named in two scripts.
    (_SONGS["scripts"], [_v("hanzi", "宋冬野 - 斑马，斑马", "x"), _v("pinyin", "Song Dongye 斑马斑马 Official", "x"),
                         _v("topic", "斑马，斑马", "宋冬野 - Topic")], None, []),
    (_SONGS["scripts"], [_v("pinyin", "Song Dongye - Banma Banma", "Song Dongye")], None, []),
    # Each closeness boundary: 2 s and 5 s off either way, just past them, 20 s and just past it.
    (CREEP, [_v(f"d{d:g}".replace(".", "p"), "Radiohead - Creep", "Radiohead", d) for d in (
        241.0, 237.0, 241.001, 244.0, 234.0, 244.001, 259.0, 219.0, 259.001, 218.999)], 239.0, []),
    *[(CREEP, [_v(f"d{i}", "Radiohead - Creep", "Radiohead", d) for i, d in enumerate(
        (float("nan"), float("inf"), float("-inf"), 0.0, -1.0, -239.0))], expected, []) for expected in (None, 239.0)],
    *[(CREEP, [_v("nan", "Radiohead - Creep", "Radiohead", d)], expected, [])
      for d in (float("nan"), float("inf")) for expected in (None, 239.0)],
    # One id twice in a search.
    (CREEP, [_v("twice", "Radiohead - Creep (Lyrics)", "lyrics"), _v("twice", "Creep", "Radiohead - Topic")], None, []),
    (CREEP, [_v("twice", "Creep", "Radiohead - Topic"), _v("twice", "Creep", "Radiohead - Topic")], None,
     ["twicexxxxxx"]),
    # Titles of decoration words and digits alone, and the artist's name with them.
    (CREEP, [_v("deco", "Official Video 2024", "Radiohead"), _v("hd", "HD 1080p", "Radiohead"),
             _v("artist", "Radiohead Official", "Radiohead"), _v("digits", "1993", "Radiohead - Topic")], None, []),
    (CREEP, [_v("deco", "Official Music Video", "Radiohead"), _v("creep", "Official Creep 1993 HD", "Radiohead")],
     None, []),
]


REN = _S("Ren", "Suicide", [])
# Censored spellings, the marks that censor nothing, and a video for every reason one is refused: apart from
# CHOOSE_CASES, which the seeded choices draw from.
CENSORED_CASES: list[tuple] = [
    (REN, [_v("star", "Ren - Suic*de", "Ren"), _v("bang", "Ren - Su!cide (Official Music Video)", "Ren", 214.0),
           _v("wide", "Suic＊de", "Ren"), _v("two", "Ren Su**ide Lyrics", "x"), _v("lost", "Ren - Suicde", "Ren"),
           _v("other", "Ren - Suic*ed", "Ren"), _v("bare", "Ren - *******", "Ren"), _v("end", "Ren - Suicid*", "Ren")],
     213.0, []),
    (REN, [_v("long", "Ren - Suic*de", "Ren", 300.0), _v("artist", "Suic*de", "Somebody Else", 213.0),
           _v("clip", "Suicide", "Ren", 60.0), _v("tried", "Suicide", "Ren", 213.0),
           _v("live", "Ren - Suicide", "Ren", None, live=True),
           _v("short", "Ren - Suicide", "Ren", 30.0, short=True)], 213.0, ["tried".ljust(11, "x")]),
    (REN, [_v("hour", "Ren - Suicide", "Ren", 3723.4), _v("clip", "Ren - Suicide", "Ren", 9.5),
           _v("cut", "a" * 250, "b" * 201, 100.0)], None, []),
    (_S("P!nk", "Punk", []), [_v("try", "P!nk - Try", "P!nk"), _v("name", "P!nk", "P!nk")], None, []),
    (_S("Ke$ha", "Kecha", []), [_v("tik", "Ke$ha - Tik Tok", "Ke$ha")], None, []),
    (_S("Kesha", "Kecha", []), [_v("tik", "Ke$ha - Tik Tok", "Kesha")], None, []),
    (_S("The Beatles", "Help!", []), [_v("help", "The Beatles - Help!", "The Beatles")], None, []),
    (_S("Johnny Mandel", "M*A*S*H", []), [_v("mash", "M*A*S*H", "Johnny Mandel"), _v("mush", "M*U*S*H", "Johnny Mandel")],
     None, []),
    (_S("Johnny Mandel", "Machash", []), [_v("mash", "M*A*S*H", "Johnny Mandel")], None, []),
    (_S("Band", "Suicide Is Painless", []), [_v("both", "Band - Su!cide is P@inless", "Band")], None, []),
    (_S("Band", "You Shouldn't Kiss Me Like This", []), [_v("apos", "Band - You Sh*uldn't Kiss Me Like This", "Band"),
                                                          _v("curly", "Band - You Sh*uldn’t Kiss Me Like This", "Band")],
     None, []),
]


def _seeded_choices() -> list[tuple]:
    """Songs and videos of the cases above drawn together, the same in every process: most of them a case's song with
    some of its own videos and a few others, so that most draws choose one; some a song with any videos."""
    import math
    import random

    rng = random.Random(2611)
    finite = [v for _, videos, _, _ in CHOOSE_CASES for v in videos if v.duration is None or math.isfinite(v.duration)]
    pool = sorted(set(finite), key=lambda v: (v.id, v.title, v.channel, v.duration or -1.0, v.live, v.short))
    songs = [_SONGS[k] for k in sorted(_SONGS)]
    cases = [c for c in CHOOSE_CASES if c[1] and all(v in finite for v in c[1])]
    found = []
    for i in range(140):
        if i % 5:
            song, own, expected, _ = rng.choice(cases)
            videos = rng.sample(own, rng.randrange(1, len(own) + 1)) + rng.sample(pool, rng.randrange(0, 3))
            rng.shuffle(videos)
            expected = rng.choice([expected, expected, None])
        else:
            song, videos = rng.choice(songs), rng.sample(pool, rng.randrange(1, 6))
            expected = rng.choice([None, None, 239.0, 230.0, 243.0, 261.0, 30.0])
        skip = [rng.choice(videos).id] if rng.random() < 0.1 else []
        found.append((song, videos, expected, skip))
    return found


def _duration(d: float | None):
    """A video's duration as a record holds it: a non-finite one by its name, as Kotlin's toDouble reads it."""
    if d is None or d == d and d not in (float("inf"), float("-inf")):
        return d
    return "NaN" if d != d else "Infinity" if d > 0 else "-Infinity"


def test_the_choose_corpus():
    records = []
    for song, videos, expected, skip in CHOOSE_CASES + _seeded_choices() + CENSORED_CASES:
        chosen = youtube.choose(song, videos, expected, skip=skip)
        ranked = youtube._ranked(song, videos, expected, skip=skip)
        records.append({"song": [song.artist, song.title, song.artists],
                        "videos": [[v.id, v.title, v.channel, _duration(v.duration), v.live, v.short] for v in videos],
                        "expected": expected, "skip": skip, "chosen": chosen.id if chosen else None,
                        "ranked": [[v.id, *key] for key, v in ranked],
                        "refused": [[r[name] for name in ("id", "title", "channel", "length", "why")]
                                    for r in youtube.refused(song, videos, expected, skip=skip)]})
    assert len({r["chosen"] for r in records}) > 30 and sum(r["chosen"] is None for r in records) > 10
    assert sum(r["chosen"] is None for r in records) < len(records) / 3
    whys = {r[4].split(":")[0] for record in records for r in record["refused"]}
    assert whys == {getattr(youtube, name).split(":")[0] for name in REFUSALS}
    check(VECTORS / "youtube" / "choose.jsonl", jsonl(records, corpus="youtube/choose", made_by=MADE_BY))


# --- runs.jsonl ---------------------------------------------------------------------------------------------------

class _Clock:
    """test_youtube.py's: it moves only when slept, or by a call's gap."""

    def __init__(self):
        self.t = 1000.0
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.t += seconds


class _Draws:
    """random.Random's uniform, each draw kept, its bounds the policy's."""

    def __init__(self, seed: int, delay: tuple[float, float]):
        self.rng, self.delay, self.drawn = random.Random(seed), delay, []

    def uniform(self, low: float, high: float) -> float:
        assert (low, high) == self.delay
        x = self.rng.uniform(low, high)
        self.drawn.append(x)
        return x


B = "ERROR: [youtube] dQw4w9WgXcQ: "
LONG = "ERROR: Unable to download API page: " + "a reason that goes on and on, " * 15
# (name, the plan, the calls: (call, arg, gap), budget, timeouts)
RUN_SCENARIOS = [
    ("paced", {"searches": {"a": [entry(ID, "Creep", "Radiohead - Topic", 239)], "b": []},
               "videos": {ID: {}}},
     [("search", "a", 0.0), ("search", "b", 1.5), ("video", ID, 10.0), ("search", "c", 0.0), ("search", "d", 0.0)],
     3, None),
    *[(f"blocked-{i}", {"videos": {ID: {"stderr": e, "exit": 1}}},
       [("download", ID, 0.0), ("search", "anything", 0.0), ("video", ID, 0.0)], 6, None)
      for i, e in enumerate([
          B + "Sign in to confirm you’re not a bot. Use --cookies-from-browser or --cookies for the authentication.",
          "ERROR: unable to download video data: HTTP Error 429: Too Many Requests",
          "ERROR: unable to download video data: HTTP Error 403: Forbidden",
          B + "This content isn't available, try again later. The current session has been rate-limited by YouTube.",
      ])],
    *[(f"unavailable-{i}", {"videos": {ID: {"stderr": e, "exit": 1}}, "searches": {"next": []}},
       [("download", ID, 0.0), ("search", "next", 2.0)], 6, None)
      for i, e in enumerate([B + "Video unavailable", B + "Private video. Sign in if you've been granted access",
                             B + "This video is DRM protected"])],
    ("error", {"searches": {"q": {"stderr": "WARNING: something\nERROR: Unable to download API page: [Errno -3] "
                                            "Temporary failure in name resolution", "exit": 1}}},
     [("search", "q", 0.0), ("search", "q", 0.0)], 6, None),
    ("query-echo", {"searches": {q: {"stderr": _echo(q, verbose=i == 0), "exit": 1} for i, q in enumerate(ECHOED[:3])}},
     [("search", q, 0.0) for q in ECHOED[:3]], 6, None),
    ("query-of-a-blocks-words", {"searches": {"not a": {"stderr": _echo("not a", BOT_CHECK, verbose=True), "exit": 1},
                                              "429": {"stderr": _echo("429", TOO_MANY), "exit": 1}}},
     [("search", "429", 0.0), ("search", "not a", 0.0)], 6, None),
    ("said-nothing", {"searches": {"q": {"exit": 1}}}, [("search", "q", 0.0)], 6, None),
    ("long-reason", {"searches": {"q": {"stderr": LONG, "exit": 2}}}, [("search", "q", 0.0)], 6, None),
    ("pass-over", {"videos": {ID: {"stderr": NO_FORMAT, "exit": 1}}, "searches": {"next": []}},
     [("download", ID, 0.0), ("search", "next", 0.0)], 6, None),
    ("outdated", {"videos": {ID: {"stderr": B + "Unable to extract player version", "exit": 1},
                             "AAAAAAAAAAA": {"stderr": "ERROR: [youtube] AAAAAAAAAAA: Precondition check failed.",
                                             "exit": 1}}},
     [("download", ID, 0.0), ("video", "AAAAAAAAAAA", 0.0)], 6, None),
    ("timeout", {"searches": {"slow": {"sleep": 5}}}, [("search", "slow", 0.0), ("search", "slow", 0.0)], 1,
     (0.5, 0.5)),
    ("download", {"videos": {ID: {"title": "Creep", "channel": "Radiohead - Topic", "duration": 238.5,
                                  "data": "AAC bytes"}}},
     [("download", ID, 0.0)], 6, None),
    # The line yt-dlp prints after a download names an int duration too big for a float: an answer error, in the
    # words of a video's answer that isn't JSON, never a bug.
    ("download-overflow", {"videos": {ID: {"title": "Creep", "channel": "Radiohead - Topic", "duration": 10 ** 400,
                                           "data": "AAC bytes"}}},
     [("download", ID, 0.0)], 6, None),
]


def _plan(fake: FakeYtDlp, plan: dict) -> None:
    for query, spec in plan.get("searches", {}).items():
        if isinstance(spec, list):
            fake.search(query, *spec)
        else:
            fake.search(query, **spec)
    for vid, spec in plan.get("videos", {}).items():
        fake.video(vid, **spec)


def _kind(argv: list[str], into: str) -> dict:
    """The run's kind, target and folder, from the computer's argv."""
    what = "download" if "-o" in argv else "video" if "--skip-download" in argv else "search"
    given = {"what": what, "target": argv[-1]}
    if what == "download":
        assert argv[argv.index("-o") + 1] == f"{into}/{youtube.OUTPUT_NAME}"
        given["into"] = "<into>"
    return given


def _outcome(call: str, got, into) -> dict:
    if call == "search":
        return {"videos": [v.id for v in got]}
    if call == "video":
        return {"video": [got.id, got.title, got.channel, got.duration]}
    v = got.video
    return {"video": [v.id, v.title, v.channel, v.duration], "file": got.path.relative_to(into).as_posix()}


@pytest.mark.slow
def test_the_runs_corpus(tmp_path, monkeypatch):
    ran: list[dict] = []
    real = subprocess.Popen

    class Recorded(real):
        noted = False

        def communicate(self, *args, **kwargs):
            try:
                out, err = super().communicate(*args, **kwargs)
            except subprocess.TimeoutExpired:
                if not self.noted:
                    self.noted = True
                    ran.append({"timed_out": True})
                raise
            if not self.noted:
                self.noted = True
                ran.append({"exit": self.returncode, "stdout": out.decode(), "stderr": err.decode()})
            return out, err

    monkeypatch.setattr(subprocess, "Popen", Recorded)
    records = []
    for n, (name, plan, calls, budget, timeouts) in enumerate(RUN_SCENARIOS):
        here = tmp_path / name
        fake = FakeYtDlp(here / "bin")
        _plan(fake, plan)
        into = here / "into"
        into.mkdir()
        delay = (3.75, 7.5)
        clock, draws, events = _Clock(), _Draws(n, delay), []
        yt = youtube.YtDlp(fake.bin, ProviderPolicy(budget=budget, delay=delay), here / "cache",
                           on_event=events.append, sleep=clock.sleep, clock=clock, rng=draws,
                           **({"timeouts": timeouts} if timeouts else {}))
        conn = db.connect(here / "caracole.sqlite")
        started = datetime(2026, 11, 26, 12, 0, tzinfo=UTC)
        block = None
        said = []
        ran.clear()
        for call, arg, gap in calls:
            clock.t += gap
            before = len(ran)
            try:
                got = getattr(yt, call)(*((arg, into) if call == "download" else (arg,)))
                outcome = _outcome(call, got, into)
            except (ProviderError, BudgetExhausted) as e:
                outcome = {"raised": type(e).__name__, "message": str(e)}
                if isinstance(e, youtube.ProviderBlocked) and block is None and len(ran) > before:
                    state = health.record_block(conn, youtube.PROVIDER, started, str(e))
                    block = {"message": str(e),
                             "cooldown_hours": (state.cooldown_until - started).total_seconds() / 3600}
            process = ran[before] if len(ran) > before else None
            said.append({"call": call, "arg": arg, "gap": gap, "process": process, "outcome": outcome})
        conn.close()
        argvs = fake.argvs()
        assert len(argvs) == sum(c["process"] is not None for c in said)
        runs, i = [], 0
        for c in said:
            p = c.pop("process")
            c["argv"], c["ran"], c["classify"] = None, None, None
            if p is not None:
                c["argv"] = _kind(argvs[i], str(into))
                i += 1
                if "stdout" in p:
                    p["stdout"] = p["stdout"].replace(str(into), "<into>")
                    if c["call"] == "download" and p["exit"] == 0:
                        p["writes"] = {"name": "audio.m4a", "data": (into / "audio.m4a").read_text()}
                    if p["exit"] != 0:
                        c["classify"] = youtube.classify(p["stderr"], argvs[i - 1][-1])
                c["ran"] = p
            # The phone's reading agrees with the computer's where the computer has one.
            raised = c["outcome"].get("raised")
            if c["classify"] == "blocked":
                assert raised == "ProviderBlocked"
            elif c["classify"] == "unavailable":
                assert raised == "VideoUnavailable"
            elif c["classify"] is not None:
                assert raised == "ProviderError"
            runs.append(c)
        assert all(str(tmp_path) not in json.dumps(c) for c in runs)
        records.append({"scenario": name, "budget": budget, "delay": list(delay),
                        "timeouts": list(timeouts) if timeouts else [youtube.SEARCH_TIMEOUT, youtube.DOWNLOAD_TIMEOUT],
                        "draws": draws.drawn, "calls": runs,
                        "events": [[e.url, e.status, e.decision, e.message] for e in events],
                        "slept": clock.slept, "requests_made": yt.requests_made, "block": block})
    assert {c["classify"] for r in records for c in r["calls"]} >= {*youtube.RUN_CLASSES}
    check(VECTORS / "youtube" / "runs.jsonl", jsonl(records, corpus="youtube/runs", made_by=MADE_BY))


# --- the search's and the video's gate, and the YouTube record ---------------------------------------------------

NOW = datetime(2026, 11, 26, 12, 0, tzinfo=UTC)
Q = "Radiohead Creep"
QK = youtube_search.query_key(Q)
VK = youtube_search.video_key(ID)
VIDEO = {"id": ID, "title": "Creep", "channel": "Radiohead - Topic", "duration": 239.0, "url": watch_url(ID)}
FOUND = {**VIDEO, "thumb": False}
KEPT = {**FOUND, "thumb": True}  # its thumbnail kept
COVER = {"id": "CoverVideo2", "title": "Creep (cover)", "channel": "Somebody", "duration": None,
         "url": watch_url("CoverVideo2"), "thumb": False}
LIVE = {"id": "LiveAtVideo", "title": "Radiohead - Creep (Live)", "channel": "Radiohead", "duration": 262.0,
        "url": watch_url("LiveAtVideo"), "thumb": True}


def _at(**ago) -> str:
    from datetime import timedelta

    from caracole import stamps
    return stamps.stamp(NOW - timedelta(**ago))


def _searched(key: str, *videos, **ago) -> dict:
    return {youtube_search.KV_PREFIX + key: json.dumps({"at": _at(**ago), "query": Q, "videos": list(videos)},
                                                       ensure_ascii=False)}


def _failed(**entries) -> dict:
    return {youtube_search.FAILED_KEY: json.dumps(entries, ensure_ascii=False)}


def _runs(n: int, *, minutes: int = 5, run=youtube_search.RUN, provider="youtube", each=1) -> list:
    return [[f"{run}{i}", _at(minutes=minutes), provider] for i in range(n) for _ in range(each)]


def _cooling(**ago) -> dict:
    return {"block": _at(**ago)}


# (name, what, the query or the video's id, whether it names an artist, route on, kv, events, extra)
GATE_SCENES = [
    ("fresh", "gate", Q, False, True, {}, [], {}),
    ("no word", "gate", "!!! ...", False, True, {}, [], {}),
    ("empty", "gate", "", False, True, {}, [], {}),
    ("an artist's name", "gate", Q, True, True, {}, [], {}),
    ("route off", "gate", Q, False, False, {}, [], {}),
    ("found", "gate", Q, False, True, _searched(QK, FOUND, days=10), [], {}),
    ("found with its thumbnail", "gate", Q, False, True, _searched(QK, KEPT, days=10), [], {}),
    ("found, three videos, one thumbnail kept", "gate", Q, False, True,
     _searched(QK, FOUND, COVER, LIVE, days=10), [], {}),
    ("none", "gate", Q, False, True, _searched(QK, days=1), [], {}),
    ("30 days ago to the second", "gate", Q, False, True, _searched(QK, FOUND, days=30), [], {}),
    ("30 days and a second ago", "gate", Q, False, True, _searched(QK, FOUND, days=30, seconds=1), [], {}),
    ("an unreadable time", "gate", Q, False, True,
     {youtube_search.KV_PREFIX + QK: json.dumps({"at": "garbage", "videos": [FOUND]})}, [], {}),
    ("a record that isn't an object", "gate", Q, False, True, {youtube_search.KV_PREFIX + QK: "[1, 2]"}, [], {}),
    ("a video that isn't an object", "gate", Q, False, True,
     {youtube_search.KV_PREFIX + QK: json.dumps({"at": _at(days=1), "videos": ["x"]})}, [], {}),
    ("a video that isn't an object beside one that is", "gate", Q, False, True,
     {youtube_search.KV_PREFIX + QK: json.dumps({"at": _at(days=1), "videos": ["x", FOUND]})}, [], {}),
    ("videos that aren't a list", "gate", Q, False, True,
     {youtube_search.KV_PREFIX + QK: json.dumps({"at": _at(days=1), "videos": "x"})}, [], {}),
    ("a record of before 2027, its one video: searched again", "gate", Q, False, True,
     {youtube_search.KV_PREFIX + QK: json.dumps({"at": _at(days=1), "video": VIDEO, "thumb": True})}, [], {}),
    ("the words in another order", "gate", "creep  RADIOHEAD", False, True, _searched(QK, FOUND, days=2), [], {}),
    ("cooling", "gate", Q, False, True, {}, [], _cooling(hours=1)),
    ("found while cooling", "gate", Q, False, True, _searched(QK, FOUND, days=2), [], _cooling(hours=1)),
    ("a cooldown over", "gate", Q, False, True, {}, [], _cooling(days=3)),
    ("a cooldown over a second ago", "gate", Q, False, True, {}, [], _cooling(hours=26, seconds=1)),
    ("a cooldown over in a second", "gate", Q, False, True, {}, [], _cooling(hours=26, seconds=-1)),
    ("the hour's 20", "gate", Q, False, True, {}, _runs(20), {}),
    ("19 runs", "gate", Q, False, True, {}, _runs(19), {}),
    ("one run of 12 events", "gate", Q, False, True, {}, _runs(1, each=12), {}),
    ("20 an hour ago to the second", "gate", Q, False, True, {}, _runs(20, minutes=60), {}),
    ("20 an hour and a minute ago", "gate", Q, False, True, {}, _runs(20, minutes=61), {}),
    ("20 of other runs", "gate", Q, False, True, {}, _runs(20, run="lookup:x"), {}),
    ("20 of another provider", "gate", Q, False, True, {}, _runs(20, provider="ytimg"), {}),
    ("a video's read among the hour's 20", "gate", Q, False, True, {},
     _runs(19) + [[f"{youtube_search.RUN}{VK}:2026-11-26T11:50:00Z", _at(minutes=10), "youtube"]], {}),
    ("a search among a video's hour's 20", "video", ID, False, True, {},
     _runs(19, run=f"{youtube_search.RUN}{VK}:") + [[f"{youtube_search.RUN}2026-11-26T11:55:00Z", _at(minutes=5),
                                                     "youtube"]], {}),
    ("spent while failed", "gate", Q, False, True, _failed(**{QK: {"at": _at(minutes=5), "error": "boom"}}),
     _runs(20), {}),
    ("its own failure", "gate", Q, False, True, _failed(**{QK: {"at": _at(minutes=10), "error": "boom"}}), [], {}),
    ("its failure an hour ago to the second", "gate", Q, False, True,
     _failed(**{QK: {"at": _at(hours=1), "error": "boom"}}), [], {}),
    ("its failure past the hour", "gate", Q, False, True,
     _failed(**{QK: {"at": _at(minutes=61), "error": "boom"}}), [], {}),
    ("a failure's odd error", "gate", Q, False, True,
     _failed(**{QK: {"at": _at(minutes=1), "error": 5}}), [], {}),
    ("a failure's empty error", "gate", Q, False, True,
     _failed(**{QK: {"at": _at(minutes=1), "error": 0}}), [], {}),
    ("three others failed", "gate", Q, False, True,
     _failed(a={"at": _at(minutes=1), "error": "x"}, b={"at": _at(minutes=2), "error": "y"},
             c={"at": _at(minutes=3), "error": "z"}), [], {}),
    ("two others failed", "gate", Q, False, True,
     _failed(a={"at": _at(minutes=1), "error": "x"}, b={"at": _at(minutes=2), "error": "y"}), [], {}),
    ("three, one past the hour", "gate", Q, False, True,
     _failed(a={"at": _at(minutes=1), "error": "x"}, b={"at": _at(minutes=2), "error": "y"},
             c={"at": _at(hours=2), "error": "z"}), [], {}),
    ("failures that aren't an object", "gate", Q, False, True, {youtube_search.FAILED_KEY: '"x"'}, [], {}),
    ("a failure that isn't an object", "gate", Q, False, True,
     _failed(**{QK: "x", "b": {"at": _at(minutes=1), "error": "y"}}), [], {}),
    ("CJK", "gate", "宋冬野 安和桥", False, True, {}, [], {}),
    ("accents and punctuation inside words", "gate", "Café Tacvba — Eres (en vivo)", False, True, {}, [], {}),
    ("an apostrophe and a slash inside words", "gate", "Guns N' Roses / AC/DC T.N.T.", False, True,
     _searched(youtube_search.query_key("Guns N' Roses / AC/DC T.N.T."), FOUND, days=1), [], {}),
    ("video fresh", "video", ID, False, True, {}, [], {}),
    ("video off", "video", ID, False, False, _searched(VK, FOUND, days=1), [], {}),
    ("video found", "video", ID, False, True, _searched(VK, KEPT, days=1), [], {}),
    ("video unavailable", "video", ID, False, True,
     {youtube_search.KV_PREFIX + VK: json.dumps({"at": _at(days=1), "videos": [], "unavailable": "Private video"})},
     [], {}),
    ("video cooling", "video", ID, False, True, {}, [], _cooling(minutes=30)),
    ("video, the hour's 20", "video", ID, False, True, {}, _runs(20), {}),
    ("video failed", "video", ID, False, True, _failed(**{VK: {"at": _at(minutes=3), "error": "boom"}}), [], {}),
    ("video, three failed", "video", ID, False, True,
     _failed(a={"at": _at(minutes=1), "error": "x"}, b={"at": _at(minutes=2), "error": "y"},
             c={"at": _at(minutes=3), "error": "z"}), [], {}),
]

# (the key, the error, the failures before)
FAILURES = [
    (QK, "  a  long\n error\t" + "x" * 300, {}),
    (QK, "again", {QK: {"at": _at(minutes=5), "error": "first"}, "old": {"at": _at(hours=2), "error": "gone"},
                   "other": {"at": _at(minutes=20), "error": 7}}),
    (VK, "ERROR: [youtube] it went wrong ünïcödé", {"a": {"at": _at(minutes=59), "error": "x"}}),
]


def _scene_db(tmp_path, n: int, kv: dict, events: list, extra: dict):
    conn = db.connect(tmp_path / f"gate-{n}.sqlite")
    for key, value in kv.items():
        db.kv_set(conn, key, value)
    for run, at, provider in events:
        conn.execute("INSERT INTO events (run, at, provider, url, status, decision, message) "
                     "VALUES (?, ?, ?, NULL, NULL, 'ok', NULL)", (run, at, provider))
    if "block" in extra:
        from caracole import stamps
        health.record_block(conn, youtube.PROVIDER, stamps.parse(extra["block"]), "blocked: a test")
    return conn


def _kv_of(conn) -> dict:
    return {k: v for k, v in conn.execute("SELECT key, value FROM kv ORDER BY key")
            if k.startswith((youtube_search.KV_PREFIX, "provider:"))}


def _gate_out(g) -> dict | None:
    return None if g is None else {"state": g.state, "key": g.key, "asked": g.asked, "why": g.why}


def test_the_gate_corpus(tmp_path, monkeypatch):
    records = []
    route = {"on": True}
    monkeypatch.setattr(youtube_fetch, "route_problem",
                        lambda cfg: None if route["on"] else "turned off ([providers.youtube] enabled = false)")
    for n, (name, what, given, artist, on, kv, events, extra) in enumerate(GATE_SCENES):
        conn = _scene_db(tmp_path, n, kv, events, extra)
        route["on"] = on
        if what == "gate":
            got = youtube_search.gate(None, conn, given, artist=artist, now=NOW)
            said = youtube_search.suggestion(got, given)
        else:
            got = youtube_search.video_gate(None, conn, given, NOW)
            said = None
        records.append({"fn": what, "scene": name, "now": youtube_search.stamps.stamp(NOW), "given": given,
                        "artist": artist, "route": on, "kv": _kv_of(conn), "events": events,
                        "gate": _gate_out(got), "youtube": said})
        conn.close()
    for n, (key, error, before) in enumerate(FAILURES):
        conn = _scene_db(tmp_path, 100 + n, _failed(**before) if before else {}, [], {})
        kv = _kv_of(conn)
        youtube_search.record_failure(conn, key, NOW, error)
        records.append({"fn": "record_failure", "now": youtube_search.stamps.stamp(NOW), "kv": kv, "key": key,
                        "error": error, "after": db.kv_get(conn, youtube_search.FAILED_KEY)})
        conn.close()
    for case in ARTIST_CASES:
        records.append({"fn": "names_an_artist", **case, "artist": _names_an_artist(case)})
    states = {r["gate"]["state"] for r in records if r.get("gate")}
    assert states == set(youtube_search.STATES), states
    check(VECTORS / "youtube" / "gate.jsonl", jsonl(records, corpus="youtube/gate", made_by=MADE_BY))


# names_an_artist's inputs: mine [score, via], lead (UG's index's), songs [score], artists [score, songs, part],
# lc_artists [score, songs, part], lc_songs [score, via]
def _case(mine=(), lead=None, songs=(), artists=(), lc_artists=(), lc_songs=()) -> dict:
    return {"mine": [list(x) for x in mine], "lead": lead, "songs": list(songs), "artists": [list(x) for x in artists],
            "lc_artists": [list(x) for x in lc_artists], "lc_songs": [list(x) for x in lc_songs]}


ARTIST_CASES = [
    _case(),
    _case(lead="song", songs=[90.0]),
    _case(lead="song", songs=[95.0], artists=[(90.0, 60, False)]),
    _case(lead="artist", artists=[(90.0, 60, False)]),
    _case(lead="artist", artists=[(89.9, 60, False)]),
    _case(lead="artist", artists=[(95.0, 60, True)]),
    _case(lead="artist", songs=[95.0], artists=[(100.0, 60, False)]),
    _case(mine=[(90.0, "title")], lead="artist", artists=[(100.0, 60, False)]),
    _case(mine=[(90.0, "both")], lead="artist", artists=[(100.0, 60, False)]),
    _case(mine=[(100.0, "artist")], lead="artist", artists=[(100.0, 60, False)]),
    _case(mine=[(89.9, "title")], lead="artist", artists=[(100.0, 60, False)]),
    _case(lc_artists=[(100.0, 4, False)]),
    _case(lc_artists=[(99.0, 4, False)]),
    _case(mine=[(90.0, "title")], lc_artists=[(100.0, 4, False)]),
    _case(lc_artists=[(100.0, 4, False)], lc_songs=[(90.0, "title")]),
    _case(lc_artists=[(100.0, 4, False)], lc_songs=[(90.0, "artist")]),
    _case(lc_artists=[(100.0, 4, False)], lc_songs=[(89.9, "title")]),
    _case(lead="song", songs=[90.0], lc_artists=[(100.0, 4, False)]),
    _case(lead="song", songs=[80.0], lc_artists=[(100.0, 4, False)]),
    _case(lc_artists=[(95.0, 325, True)]),
    _case(lc_artists=[(95.0, 2, True)]),
]


def _names_an_artist(case: dict) -> bool:
    from caracole.search import ArtistHit, IndexFound, IndexHit, LibraryHit, SiteArtist, SiteHit
    from caracole.songs import Song

    song = Song.__new__(Song)
    mine = [LibraryHit(song, s, via) for s, via in case["mine"]]
    index = IndexFound(artists=tuple(ArtistHit("a", "A", s, n, n, part=p) for s, n, p in case["artists"]),
                       songs=tuple(IndexHit("a", "b", {}, s, "u") for s in case["songs"]), lead=case["lead"])
    lc_artists = [SiteArtist("lacuerda", "A", "a", "u", s, songs=n, part=p) for s, n, p in case["lc_artists"]]
    lc_songs = [SiteHit("lacuerda", "T", "u", s, via=via) for s, via in case["lc_songs"]]
    return youtube_search.names_an_artist(mine, index, lc_artists, lc_songs)


RECORD_TEXTS = [
    None,
    "{}",
    "[1]",
    '"a record"',
    json.dumps(youtube_fetch.Record().as_json()),
    json.dumps({"video": VIDEO, "source": "search", "audio": "/c/youtube/7-dQw4w9WgXcQ.m4a",
                "downloaded_at": "2026-11-20T03:00:00Z", "query": "Radiohead Creep", "skip": ["AAAAAAAAAAA"],
                "error": None, "error_at": None, "unusable": None, "unusable_reason": None,
                "failures": {"AAAAAAAAAAA": 2}}),
    json.dumps({"missing_at": "2026-11-01T00:00:00Z", "query": "宋冬野 安和桥", "skip": [], "failures": {}},
               ensure_ascii=False),
    json.dumps({"video": {"id": ID, "title": 5, "channel": None, "duration": 239}, "source": "",
                "audio": 3, "skip": ["x", 1, None, "y"], "failures": {"a": True, "b": 1.5, "c": "2", "d": -3,
                                                                     "e": 10 ** 20},
                "error": "boom", "error_at": "2026-11-25T10:00:00Z", "unusable": ID,
                "unusable_reason": "Private video", "extra": "kept out", "missing_at": ""}),
    json.dumps({"video": {"id": "not an id", "title": "x"}, "skip": "nope", "failures": [1]}),
    json.dumps({"video": {"id": ID, "title": ["a", 1], "channel": {"k": False}, "duration": "239"}}),
    json.dumps({"video": {"id": ID, "duration": True}, "source": "pasted"}),
    json.dumps({"video": {"id": ID, "duration": 1e300}, "query": "a \"quoted\" \\ name\n"}),
    '{"failures": {"z": -0, "n": -5, "t": false}, "skip": []}',  # -0 is Python's int 0, written back 0
]


def test_the_record_corpus(tmp_path):
    records = []
    conn = db.connect(tmp_path / "record.sqlite")
    for n, text in enumerate(RECORD_TEXTS):
        key = f"{youtube_fetch.RECORD_PREFIX}{n}"
        if text is not None:
            db.kv_set(conn, key, text)
        record = youtube_fetch.load_record(conn, n)
        youtube_fetch._save(conn, n, record)
        records.append({"song": n, "stored": text, "saved": db.kv_get(conn, key)})
    conn.close()
    check(VECTORS / "youtube" / "record.jsonl", jsonl(records, corpus="youtube/record", made_by=MADE_BY))


# --- video_cmd.jsonl ----------------------------------------------------------------------------------------------
#
# ``caracole youtube --video=URL|ID --progress`` (commands/youtube.py ``_video`` and ``_thumbnails``) over FakeYtDlp and
# a fake i.ytimg.com (httpx.MockTransport for provider ``ytimg``), a scene a record: ``kw`` the command's ``link``,
# whether ``youtube`` and ``ytimg`` are on, the kv texts and ``events`` (``[run, at, provider]``) before, FakeYtDlp's
# answer for the video (``video_id``; ``video``: its fields, or ``stderr`` and ``exit``; null: never asked), the image host's
# (``thumb``: ``status``, ``base64``; null: never asked) and a thumbnail kept before (``kept``, its base64); ``out``
# its ``exit``, its plain ``lines`` and its ``progress`` events (``[stage, state, detail]``), the ``error`` of an exit
# 2, each yt-dlp run's ``target``, the image host's ``asked`` addresses, the kv texts it changed (null: deleted), its
# ``events`` (``[provider, run, url, status, decision]``), the thumbnail kept after (its SHA-256, or null) and the
# ``alerts`` (the providers whose block it told). Apart: kv ``VIDEO_APART`` and the events' times. Then ``checked_jpeg`` records (``fn``): synthetic heads,
# each its ``base64`` and the ``zeros`` after it, and whether it is ``kept``.

PASTED_ID = "lzN7Thn3FV4"
TRACKED = f"https://www.youtube.com/watch?v={PASTED_ID}&pp=ygUQdmlraW5nb3MgdmVnYW5vcw%3D%3D"
VIKINGOS = {"title": "Somos vikingos veganos - Hyperfanes", "channel": "kintanedu", "duration": 222}
JPEG = (b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
        b"\xff\xc0\x00\x0b\x08\x01\x68\x01\xe0\x01\x01\x11\x00\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00\x12\x34\xff\xd9")
JPEG_OK = {"status": 200, "base64": base64.b64encode(JPEG).decode("ascii")}
VKEY = youtube_search.video_key(PASTED_ID)
# Compared apart: when a request went (the phone's runner keeps YouTube's there too), and the key rules a database is
# at, which the computer's first open of it writes (songs.ensure_current_keys).
VIDEO_APART = ("http:last_request:", "songs:key_version")


def _video_kv(**ago) -> dict:
    return {youtube_search.KV_PREFIX + VKEY: json.dumps(
        {"at": _at(**ago), "videos": [{"id": PASTED_ID, "url": watch_url(PASTED_ID), **VIKINGOS, "thumb": True}]},
        ensure_ascii=False)}


# (case, link, youtube on, ytimg on, kv, events, the video's answer, the thumbnail's answer, a thumbnail kept, cooling)
VIDEO_SCENES = [
    ("a pasted link with tracking: the video read, its thumbnail kept", TRACKED, True, True, {}, [], VIKINGOS,
     JPEG_OK, None, None),
    ("youtu.be's link", f"https://youtu.be/{PASTED_ID}?si=abc", True, True, {}, [], VIKINGOS, JPEG_OK, None, None),
    ("the id alone, a title of other scripts", PASTED_ID, True, True, {}, [],
     {"title": "宋冬野 - 安和桥 (Live) «Café»", "channel": "宋冬野", "duration": 240.5}, JPEG_OK, None, None),
    ("read this month: nothing asked", PASTED_ID, True, True, _video_kv(days=3), [], None, None, None, None),
    ("read this month as none: nothing asked", PASTED_ID, True, True,
     {youtube_search.KV_PREFIX + VKEY: json.dumps({"at": _at(days=2), "videos": [],
                                                   "unavailable": "[youtube] x: Private video"})}, [], None, None,
     None, None),
    ("read 31 days ago: read again", PASTED_ID, True, True, _video_kv(days=31), [], VIKINGOS, JPEG_OK, None, None),
    ("a private video: kept as none, no thumbnail", PASTED_ID, True, True, {}, [],
     {"stderr": f"ERROR: [youtube] {PASTED_ID}: Private video. Sign in if you've been granted access", "exit": 1},
     None, None, None),
    ("a block: the cooldown recorded, one alert, nothing kept", TRACKED, True, True, {}, [],
     {"stderr": "ERROR: [youtube] Sign in to confirm you’re not a bot.", "exit": 1}, None, None, None),
    ("an error: remembered for the hour", PASTED_ID, True, True, {}, [],
     {"stderr": f"ERROR: [youtube] {PASTED_ID}: fragment 1 not found, unable to continue", "exit": 1}, None, None,
     None),
    ("an earlier failure of it forgotten once read", PASTED_ID, True, True,
     _failed(**{"other": {"at": _at(minutes=5), "error": "x"}, VKEY: {"at": _at(minutes=90), "error": "old"}}), [],
     VIKINGOS, JPEG_OK, None, None),
    ("YouTube cooling down: not read", PASTED_ID, True, True, {}, [], None, None, None, {"hours": 1}),
    ("the hour's 20 spent: not read", PASTED_ID, True, True, {}, _runs(20), None, None, None, None),
    ("failed within the hour: not read", PASTED_ID, True, True,
     _failed(**{VKEY: {"at": _at(minutes=10), "error": "boom"}}), [], None, None, None, None),
    ("YouTube off: not read, in the computer's words", PASTED_ID, False, True, {}, [], None, None, None, None),
    ("the image host off: no thumbnail asked", PASTED_ID, True, False, {}, [], VIKINGOS, None, None, None),
    ("the image host cooling: no thumbnail asked", PASTED_ID, True, True, {}, [], VIKINGOS, None, None, "ytimg"),
    ("no thumbnail there (404)", PASTED_ID, True, True, {}, [], VIKINGOS, {"status": 404, "base64": ""}, None, None),
    ("a thumbnail that isn't a JPEG", PASTED_ID, True, True, {}, [], VIKINGOS,
     {"status": 200, "base64": base64.b64encode(b"<html>not an image</html>").decode("ascii")}, None, None),
    ("the image host blocking (403): its own cooldown and alert", PASTED_ID, True, True, {}, [], VIKINGOS,
     {"status": 403, "base64": ""}, None, None),
    ("the image host failing (500): no thumbnail, an error", PASTED_ID, True, True, {}, [], VIKINGOS,
     {"status": 500, "base64": ""}, None, None),
    ("a thumbnail kept already: nothing asked of the image host", PASTED_ID, True, True, {}, [], VIKINGOS, None,
     JPEG_OK["base64"], None),
    ("not a video's link: exit 2", "https://www.youtube.com/@nickcani", True, True, {}, [], None, None, None, None),
]


def _video_record(tmp_path, monkeypatch, n: int, scene: tuple) -> dict:
    case, link, yt_on, img_on, kv, events, answer, thumb, kept, cooling = scene

    def plan(fake):
        if answer is not None:
            fake.video(PASTED_ID, **{"title": "", "channel": "", "duration": 0, **answer})

    out, seeded = _command(tmp_path / f"video-{n}", monkeypatch, ["--video", link], plan, PASTED_ID, yt_on, img_on, kv,
                           events, thumb, kept, cooling)
    out["error"] = None
    if out["exit"] == 2:
        import caracole.commands.youtube as cmd
        out["error"] = cmd.NOT_A_VIDEO.format(link=repr(link))
    out = {k: out[k] for k in ("exit", "lines", "progress", "error", "runs", "asked", "kv", "events", "thumb",
                               "alerts")}
    return {"case": case, "now": NOW.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "kw": {"link": link, "video_id": PASTED_ID, "youtube": yt_on, "ytimg": img_on,
                   "kv": {k: v for k, v in seeded.items() if k in kv or k.startswith("provider:")},
                   "events": events, "video": answer, "thumb": thumb, "kept": kept},
            "out": out, "apart": {"kv": list(VIDEO_APART), "events_at": True}}


def _command(root, monkeypatch, args: list[str], plan, thumb_id: str, yt_on: bool, img_on: bool, kv: dict,
             events: list, thumb, kept, cooling) -> tuple[dict, dict]:
    """``caracole youtube ARGS --progress`` over FakeYtDlp (``plan`` its answers) and a fake i.ytimg.com, recorded:
    its ``out`` (the module's comment over the video's records) and the kv texts seeded before it. ``thumb``: the image
    host's one answer, or an answer a video (``{id: answer}``, null or none for one never asked)."""
    import httpx
    from typer.testing import CliRunner

    import caracole.commands.youtube as cmd
    from caracole.cli import build_app
    from caracole.commands import _common
    from caracole.get import read_progress_line

    fake = FakeYtDlp(root / "bin")
    plan(fake)
    models = root / "models"
    models.mkdir(parents=True)
    for name in ("btc.pt", "beat.ckpt"):
        (models / name).write_bytes(b"m")
    lines = [f'library_dir = "{root / "lib"}"', f'music_dir = "{root / "music"}"', f'state_dir = "{root / "state"}"',
             f'cache_dir = "{root / "cache"}"', f'ytdlp_bin = "{fake.bin}"', "[providers.youtube]", "delay = [0, 0]",
             f"enabled = {'true' if yt_on else 'false'}", "[providers.ytimg]", f"enabled = {'true' if img_on else 'false'}",
             "[autochords]", f'btc_weights = "{models / "btc.pt"}"', f'beat_checkpoint = "{models / "beat.ckpt"}"']
    config = root / "caracole.toml"
    config.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (root / "state").mkdir()
    conn = db.connect(root / "state" / "caracole.sqlite")
    for k, v in kv.items():
        db.kv_set(conn, k, v)
    for run, at, provider in events:
        conn.execute("INSERT INTO events (run, at, provider, url, status, decision, message) "
                     "VALUES (?, ?, ?, ?, NULL, 'ok', NULL)", (run, at, provider, watch_url(PASTED_ID)))
    if cooling is not None:
        provider, ago = ("ytimg", {"hours": 1}) if cooling == "ytimg" else ("youtube", cooling)
        from datetime import timedelta
        health.record_block(conn, provider, NOW - timedelta(**ago), "blocked")
    seeded = dict(conn.execute("SELECT key, value FROM kv").fetchall())
    before = dict(seeded)
    last_event = conn.execute("SELECT COALESCE(MAX(id), 0) FROM events").fetchone()[0]
    conn.close()
    if kept is not None:
        thumbs = root / "cache" / youtube_search.THUMBS
        thumbs.mkdir(parents=True)
        (thumbs / f"{thumb_id}.jpg").write_bytes(base64.b64decode(kept))
    asked, alerts = [], []

    def handler(request):
        asked.append(str(request.url))
        answer = thumb if thumb is None or "status" in thumb else thumb.get(request.url.path.split("/")[-2])
        if answer is None:
            pytest.fail(f"the image host was asked {request.url}")
        return httpx.Response(answer["status"], content=base64.b64decode(answer["base64"]),
                              headers={"content-type": "image/jpeg"})

    def transport(provider):
        assert provider == "ytimg", provider
        return httpx.MockTransport(handler)

    monkeypatch.setattr(youtube_fetch, "autochords_missing", lambda: [])
    monkeypatch.setattr(_common, "transport_for", transport)
    monkeypatch.setattr(_common, "sleep", lambda s: None)
    monkeypatch.setattr(_common, "alert_block", lambda cfg, provider, message, **kw: alerts.append(provider))
    monkeypatch.setattr(cmd, "utcnow", lambda: NOW)
    result = CliRunner().invoke(build_app(), ["--config", str(config), "youtube", *args, "--progress"])
    conn = db.connect(root / "state" / "caracole.sqlite")
    after = dict(conn.execute("SELECT key, value FROM kv").fetchall())
    new_events = [list(r) for r in conn.execute("SELECT provider, run, url, status, decision FROM events WHERE id > ? "
                                                "ORDER BY id", (last_event,))]
    conn.close()
    plain, progress = [], []
    for line in result.output.splitlines():
        event = read_progress_line(line)
        if event is not None:
            progress.append([event["stage"], event["state"], event["detail"]])
        elif result.exit_code == 0:
            plain.append(line)
    kept_after = root / "cache" / youtube_search.THUMBS / f"{thumb_id}.jpg"
    changed = {k: after.get(k) for k in sorted(set(before) | set(after))
               if before.get(k) != after.get(k) and not k.startswith(VIDEO_APART)}
    out = {"exit": result.exit_code, "lines": plain, "progress": progress,
           "runs": [argv[-1] for argv in fake.argvs()], "asked": asked, "kv": changed, "events": new_events,
           "thumb": hashlib.sha256(kept_after.read_bytes()).hexdigest() if kept_after.is_file() else None,
           "alerts": alerts}
    assert result.exit_code in (0, 2), result.output
    return out, seeded


def _jpeg(*segments: bytes, scan: bytes = b"\x12\x34\xff\xd9") -> bytes:
    return b"\xff\xd8" + b"".join(segments) + b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00" + scan


def _sof(marker: int = 0xC0, height: int = 360, width: int = 480, length: int = 11) -> bytes:
    import struct
    body = struct.pack(">BHHB", 8, height, width, 1) + b"\x01\x11\x00"
    return bytes([0xFF, marker]) + struct.pack(">H", length) + body[:length - 2].ljust(length - 2, b"\x00")


APP0 = b"\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
JPEG_HEADS = [
    (JPEG, 0), (JPEG, 64), (JPEG, youtube_search.MAX_BYTES - len(JPEG)), (JPEG, youtube_search.MAX_BYTES - len(JPEG) + 1),
    (b"", 0), (b"\xff\xd8", 0), (b"\xff\xd8\xff", 0), (b"\xff\xd8\xff\xd9", 0), (b"\x89PNG\r\n\x1a\n", 0),
    (_jpeg(APP0, _sof()), 0), (_jpeg(_sof(0xC2)), 0), (_jpeg(_sof(0xC4)), 0), (_jpeg(_sof(0xCC)), 0),
    (_jpeg(_sof(width=0)), 0), (_jpeg(_sof(height=0)), 0), (_jpeg(_sof(width=2048, height=2048)), 0),
    (_jpeg(_sof(width=2049)), 0), (_jpeg(_sof(height=2049)), 0), (_jpeg(_sof(length=7)), 0),
    (_jpeg(_sof(length=6)), 0), (_jpeg(_sof(length=2)), 0), (_jpeg(b"\xff\xe1\x00\x01", _sof()), 0),
    (_jpeg(APP0), 0), (_jpeg(_sof(), scan=b"\x12\x34"), 0), (_jpeg(_sof(), scan=b"\xff\xd9\x00\x00"), 0),
    (_jpeg(_sof(), scan=b"\xff\xd9\x01"), 0), (_jpeg(b"\xff\xff\xff", _sof()), 0), (_jpeg(b"\x00", _sof()), 0),
    (_jpeg(b"\xff\xd0", _sof()), 0), (_jpeg(b"\xff\x01", _sof()), 0), (_jpeg(b"\xff\xd8", _sof()), 0),
    (_jpeg(_sof(), _sof(width=4000)), 0), (_jpeg(_sof(width=4000), _sof()), 0),
    (b"\xff\xd8" + _sof() + b"\xff\xda\x00\x40", 0), (b"\xff\xd8\xff\xe0\x00\x10JFIF", 0),
]


def _seeded_jpegs() -> list[bytes]:
    rng = random.Random(20261127)
    out = []
    for _ in range(160):
        data = bytearray(rng.choice([JPEG, _jpeg(APP0, _sof()), _jpeg(_sof(0xC2, 1, 1))]))
        for _ in range(rng.randint(1, 3)):
            kind = rng.random()
            i = rng.randrange(len(data))
            if kind < 0.5:
                data[i] = rng.choice([0x00, 0xFF, 0xD8, 0xD9, 0xDA, 0xC0, rng.randrange(256)])
            elif kind < 0.75:
                del data[i]
            else:
                data.insert(i, rng.randrange(256))
        out.append(bytes(data))
    return out


def test_the_video_command_corpus(tmp_path, monkeypatch):
    records = [_video_record(tmp_path, monkeypatch, n, scene) for n, scene in enumerate(VIDEO_SCENES)]
    heads = [(data, zeros) for data, zeros in JPEG_HEADS] + [(d, 0) for d in _seeded_jpegs()]
    for data, zeros in heads:
        whole = data + b"\x00" * zeros
        records.append({"fn": "checked_jpeg", "base64": base64.b64encode(data).decode("ascii"), "zeros": zeros,
                        "kept": youtube_search.checked_jpeg(whole) is not None})
    check(VECTORS / "youtube" / "video_cmd.jsonl", jsonl(records, corpus="youtube/video_cmd", made_by=MADE_BY))


def test_the_video_command_cases_come_to_what_they_say(tmp_path, monkeypatch):
    by = {s[0].split(":")[0]: _video_record(tmp_path, monkeypatch, n, s) for n, s in enumerate(VIDEO_SCENES)}
    first = by["a pasted link with tracking"]["out"]
    assert first["runs"] == [watch_url(PASTED_ID)] and first["asked"] == [youtube_search.THUMB_URL.format(id=PASTED_ID)]
    assert first["lines"] == [f"Searched: YouTube video {PASTED_ID}: {VIKINGOS['title']} ({VIKINGOS['channel']})."]
    assert [p[:2] for p in first["progress"]] == [["video", "running"], ["video", "done"], ["thumbnail", "running"],
                                                  ["thumbnail", "done"]]
    assert first["thumb"] == hashlib.sha256(JPEG).hexdigest() and first["alerts"] == []
    for case in ("read this month", "read this month as none", "YouTube cooling down", "the hour's 20 spent",
                 "failed within the hour", "YouTube off"):
        assert by[case]["out"]["runs"] == [], case
    assert by["YouTube off"]["out"]["lines"] == ["Not searched: YouTube is off. Try again later."]
    assert by["a block"]["out"]["alerts"] == ["youtube"] and json.loads(by["a block"]["out"]["kv"]["provider:youtube"])
    assert by["the image host blocking (403)"]["out"]["alerts"] == ["ytimg"]
    assert by["a thumbnail kept already"]["out"]["asked"] == []
    assert by["not a video's link"]["out"]["exit"] == 2 and by["not a video's link"]["out"]["runs"] == []
    assert VKEY in json.loads(by["an error"]["out"]["kv"][youtube_search.FAILED_KEY])


# --- due.jsonl ----------------------------------------------------------------------------------------------------
#
# youtube_fetch.py's ``phone_due``: the songs a phone takes the audio of from YouTube by itself, over a fixture library a
# record (helpers.corpus's ``dump_fixture``, no library file: the rule reads the ``files`` table alone), with
# ``overrides`` (``ignore``'s keys, ``youtube``'s video ids or null for "none") and ``now``: ``due`` on a phone with no
# computer, ``paired`` on one that syncs with one, the songs' ids in order. Each song's ``case`` names it by its id. kv
# ``youtube-unheard:<id>`` in a scene's fixture is the phone's note of a video it couldn't hear.

DUE_NOW = NOW
DUE_PHONE = "0f1e2d3c4b5a6978"  # another caracole's sync:id, an auto sheet's maker
DUE_VIDEO, DUE_PASTE = "XFkzRNyygfk", "oNOFfl3Hx3s"


def _due_db(tmp_path, n: int):
    from types import SimpleNamespace

    root = tmp_path / f"due-{n}"
    conn = db.connect(root / "caracole.sqlite")
    fixed = Path("/home/owner/caracole")  # the paths a song's audio names: the record's, whatever the test's folder
    return conn, SimpleNamespace(library_dir=root / "lib", music_dir=fixed / "Music", state_dir=fixed / "state",
                                 cache_dir=fixed / "cache")


def _due_song(conn, title: str, day: int, *, artist: str = "Radiohead", **cols):
    from caracole.songs import get_song, update_song, upsert_song

    song_id, _ = upsert_song(conn, artists=[artist], title=title, album=None, duration_ms=239000, isrc=None,
                             source="wanted", source_id=f"{artist}/{title}",
                             added_at=f"2026-11-{day:02d}T00:00:00Z")
    update_song(conn, song_id, **{"match_decision": "not_found", **cols})
    return get_song(conn, song_id)


def _due_sheet(conn, cfg, song, name: str, raw: dict) -> None:
    from caracole.library import keep_file
    from caracole.songs import update_song
    from caracole.versions import upsert_version

    auto = name == "sheet (auto).txt"
    v = upsert_version(conn, provider="auto" if auto else "ug", tab_id=str(1000 + song.id), song_id=song.id,
                       slot="sheet", kind="auto" if auto else "chords", rating=0, votes=0, version=1, label=None,
                       url="x", raw=raw, now="2026-11-01T00:00:00Z")
    keep_file(conn, cfg.library_dir, song=song, version_id=v, name=name, data=b"[C]x", rank=1)
    update_song(conn, song.id, status="found", match_decision="accept" if not auto else song.match_decision,
                ug_checked_at="2026-11-01T00:00:00Z")


def _due_kv(conn, key: str, value) -> None:
    db.kv_set_json(conn, key, value)


def _due_record(conn, song_id: int, **fields) -> None:
    _due_kv(conn, f"{youtube_fetch.RECORD_PREFIX}{song_id}", fields)


def _due_noted(conn, song) -> None:
    _due_kv(conn, f"{youtube_fetch.WANTED_PREFIX}{song.id}", _at(days=1))


def _every_kind(conn, cfg) -> tuple[dict, dict]:
    """A library of every kind of song the rule weighs, and its overrides."""
    from caracole.songs import update_song

    s = {}
    for day, (name, cols) in enumerate([
        ("noted", {}), ("not noted", {}), ("noted, its last try failed", {}), ("its last try failed", {}),
        ("noted, older", {}), ("found nothing 3 days ago", {}), ("found nothing 31 days ago", {}),
        ("a video pasted", {}), ("pasted, found nothing lately", {}), ("declined", {}), ("pasted, unusable", {}),
        ("YouTube's audio kept, a new paste", {}), ("YouTube's audio kept", {}), ("an upload", {}),
        ("a purchase", {}), ("not matched yet", {"match_decision": None}),
        ("in review", {"match_decision": "review"}), ("matched, not fetched yet", {"match_decision": "accept"}),
        ("a human sheet", {}), ("an auto sheet the computer made", {}), ("an auto sheet the phone made", {}),
        ("noted, with an auto sheet", {}), ("ignored", {}), ("ignored by overrides.toml", {}),
        ("ignored song", {"status": "ignored"}),
    ]):
        s[name] = _due_song(conn, name.title(), 28 - day, **cols)
    for name in ("noted", "noted, its last try failed", "noted, older", "noted, with an auto sheet"):
        _due_noted(conn, s[name])
    for name in ("noted, its last try failed", "its last try failed"):
        _due_record(conn, s[name].id, error="ERROR: HTTP Error 502: Bad Gateway", error_at=_at(days=1))
    _due_record(conn, s["found nothing 3 days ago"].id, missing_at=_at(days=3), query="x")
    _due_record(conn, s["found nothing 31 days ago"].id, missing_at=_at(days=31), query="x")
    _due_record(conn, s["pasted, found nothing lately"].id, missing_at=_at(days=3), query="x")
    _due_record(conn, s["pasted, unusable"].id, unusable=DUE_PASTE, unusable_reason="Private video")
    for name in ("YouTube's audio kept, a new paste", "YouTube's audio kept"):
        path = str(cfg.cache_dir / "youtube" / f"{s[name].id}-{DUE_VIDEO}.m4a")
        update_song(conn, s[name].id, audio_path=path, audio_mtime=1.0)
        _due_record(conn, s[name].id, video={"id": DUE_VIDEO, "url": watch_url(DUE_VIDEO)}, source="search",
                    audio=path, downloaded_at=_at(days=2))
    update_song(conn, s["an upload"].id, audio_path=str(cfg.state_dir / "audio" / f"{s['an upload'].id}-ab.mp3"),
                audio_mtime=1.0)
    update_song(conn, s["a purchase"].id, audio_path=str(cfg.music_dir / "Radiohead - A Purchase.flac"),
                audio_mtime=1.0)
    _due_sheet(conn, cfg, s["a human sheet"], "sheet.txt", {})
    _due_sheet(conn, cfg, s["an auto sheet the computer made"], "sheet (auto).txt", {"lyrics": "none"})
    _due_sheet(conn, cfg, s["an auto sheet the phone made"], "sheet (auto).txt",
               {"lyrics": "none", "made_on": "phone", "made_by": DUE_PHONE})
    _due_sheet(conn, cfg, s["noted, with an auto sheet"], "sheet (auto).txt", {"lyrics": "none"})
    overrides = {"ignore": [s["ignored by overrides.toml"].key],
                 "youtube": {s["a video pasted"].key: DUE_PASTE, s["pasted, found nothing lately"].key: DUE_PASTE,
                             s["declined"].key: None, s["pasted, unusable"].key: DUE_PASTE,
                             s["YouTube's audio kept, a new paste"].key: DUE_PASTE},
                 "lacuerda": {}}
    update_song(conn, s["ignored"].id, status="ignored")
    return s, overrides


def _partial_index(conn, cfg) -> tuple[dict, dict]:
    """UG's index read part-way: a song it lacks may be in the sitemaps not read yet, so none is settled."""
    conn.execute("INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen, path) "
                 "VALUES (1, 'oasis', 'wonderwall', 'chords', 's1', '2026-11-01T00:00:00Z', 'tab/oasis/wonderwall')")
    s = {"not on UG, the index partial": _due_song(conn, "Not On Ug", 10),
         "on UG, fetched, no sheet": _due_song(conn, "Fetched", 9, match_decision="accept",
                                               ug_checked_at="2026-11-20T00:00:00Z", ug_dirty=False),
         "on UG, its fetch due again": _due_song(conn, "Dirty", 8, match_decision="accept",
                                                 ug_checked_at="2026-11-20T00:00:00Z", ug_dirty=True)}
    _due_noted(conn, s["not on UG, the index partial"])
    return s, {"ignore": [], "youtube": {}, "lacuerda": {}}


def _complete_index(conn, cfg) -> tuple[dict, dict]:
    s, o = _partial_index(conn, cfg)
    db.kv_set(conn, "ug:index:built_at", "2026-11-01T00:00:00Z")
    return {k.replace("partial", "complete"): v for k, v in s.items()}, o


def _lacuerda(conn, cfg) -> tuple[dict, dict]:
    """LaCuerda still to ask for a song that looks Spanish; asked already for another."""
    s = {"LaCuerda not asked yet": _due_song(conn, "De Música Ligera", 10, artist="Soda Stereo"),
         "LaCuerda asked": _due_song(conn, "Persiana Americana", 9, artist="Soda Stereo",
                                     lacuerda_checked_at="2026-11-20T00:00:00Z")}
    for song in s.values():
        _due_noted(conn, song)
    return s, {"ignore": [], "youtube": {}, "lacuerda": {}}


def _ug_and_lacuerda_checks(conn, cfg) -> tuple[dict, dict]:
    """The rest of what keeps a song waiting for the sites (todo.songs_to_buy): a pick on LaCuerda not asked for yet,
    an artist's UG page due again (ug/fetch.py ``fetch_due``), and a pinned match; UG's index read whole."""
    from caracole.ug.lookup import remember_artist_url

    db.kv_set(conn, "ug:index:built_at", "2026-11-01T00:00:00Z")
    fetched = {"ug_checked_at": "2026-11-20T00:00:00Z", "ug_dirty": False}
    s = {"pinned, fetched": _due_song(conn, "Pinned", 20, match_decision="pinned", **fetched),
         "a LaCuerda pick not asked yet": _due_song(conn, "Picked", 19, match_decision="accept", **fetched),
         "a LaCuerda pick asked": _due_song(conn, "Picked And Asked", 18, match_decision="accept",
                                            lacuerda_checked_at="2026-11-21T00:00:00Z", **fetched),
         "its artist's page due again": _due_song(conn, "Page Due", 17, match_decision="accept",
                                                  match_step="artist_page", **fetched),
         "its artist's page read lately": _due_song(conn, "Page Lately", 16, match_decision="accept",
                                                    match_step="artist_page", **fetched),
         "not found, its artist's page due": _due_song(conn, "Page Never Read", 15, artist="Blur"),
         "not found, no artist page known": _due_song(conn, "No Page", 14, artist="Pulp")}
    db.kv_set(conn, f"ug:artist_page_checked:{s["its artist's page due again"].id}", _at(days=31))
    db.kv_set(conn, f"ug:artist_page_checked:{s["its artist's page read lately"].id}", _at(days=3))
    remember_artist_url(conn, "blur", "https://www.ultimate-guitar.com/artist/blur_1")
    for song in s.values():
        _due_noted(conn, song)
    picks = {s[name].key: {"artist": "radiohead", "song": name.split()[1], "version": None}
             for name in ("a LaCuerda pick not asked yet", "a LaCuerda pick asked")}
    return s, {"ignore": [], "youtube": {}, "lacuerda": picks}


def _nothing(conn, cfg) -> tuple[dict, dict]:
    return {}, {"ignore": [], "youtube": {}, "lacuerda": {}}


def _unheard(conn, cfg) -> tuple[dict, dict]:
    """The phone couldn't hear the audio of the video a song would take (kv youtube-unheard:<id>, its sheet job's note
    once its chords stage couldn't read the download): passed over for that video within 30 days."""
    names = ["its pick unheard lately", "its pick unheard 31 days ago", "another pick since",
             "pasted, unheard lately", "another pasted since", "a note that is a list"]
    s = {name: _due_song(conn, name.title(), 20 - n) for n, name in enumerate(names)}
    for song in s.values():
        _due_noted(conn, song)
        _due_record(conn, song.id, video={"id": DUE_VIDEO, "url": watch_url(DUE_VIDEO)}, source="search",
                    downloaded_at=_at(days=5))

    def note(name: str, video: str, **ago) -> None:
        _due_kv(conn, f"{youtube_fetch.UNHEARD_PREFIX}{s[name].id}",
                {"video": video, "at": _at(**ago), "error": "audio the phone can't read: its fragments can't be read"})

    note("its pick unheard lately", DUE_VIDEO, days=4)
    note("its pick unheard 31 days ago", DUE_VIDEO, days=31)
    note("another pick since", DUE_PASTE, days=4)
    note("pasted, unheard lately", DUE_PASTE, days=4)
    note("another pasted since", DUE_VIDEO, days=4)
    _due_kv(conn, f"{youtube_fetch.UNHEARD_PREFIX}{s['a note that is a list'].id}", [DUE_VIDEO])
    pasted = {s[name].key: DUE_PASTE for name in ("pasted, unheard lately", "another pasted since")}
    return s, {"ignore": [], "youtube": pasted, "lacuerda": {}}


DUE_SCENES = [("every kind of song", _every_kind), ("UG's index read part-way", _partial_index),
              ("UG's index read whole", _complete_index), ("LaCuerda still to ask", _lacuerda),
              ("UG's and LaCuerda's other checks", _ug_and_lacuerda_checks), ("an empty library", _nothing),
              ("a video the phone couldn't hear", _unheard)]


def _due_out(tmp_path, n: int, case: str, build) -> tuple[dict, dict]:
    """A scene's record, and its songs by name."""
    from helpers.corpus import dump_fixture

    from caracole.overrides import LaCuerdaPick, Overrides

    conn, cfg = _due_db(tmp_path, n)
    songs, given = build(conn, cfg)
    conn.execute("UPDATE songs SET created_at = ?, updated_at = ?", ("2026-11-01T00:00:00Z",) * 2)  # not the clock's
    conn.execute("UPDATE files SET created_at = ?", ("2026-11-01T00:00:00Z",))
    overrides = Overrides(ignore=frozenset(given["ignore"]), youtube=given["youtube"],
                          lacuerda={k: LaCuerdaPick(**v) for k, v in given["lacuerda"].items()})
    due = [s.id for s in youtube_fetch.phone_due(conn, overrides, DUE_NOW, paired=False)]
    paired = [s.id for s in youtube_fetch.phone_due(conn, overrides, DUE_NOW, paired=True)]
    computer = [s.id for s in youtube_fetch.songs_for_youtube(conn, overrides, DUE_NOW)]
    record = {"case": case, "now": DUE_NOW.strftime("%Y-%m-%dT%H:%M:%SZ"), "overrides": given,
              "songs": {str(song.id): name for name, song in songs.items()}, "fixture": dump_fixture(conn),
              "due": due, "paired": paired}
    conn.close()
    return record, {"songs": songs, "computer": computer}


def test_the_due_corpus(tmp_path):
    records = [_due_out(tmp_path, n, case, build)[0] for n, (case, build) in enumerate(DUE_SCENES)]
    check(VECTORS / "youtube" / "due.jsonl", jsonl(records, corpus="youtube/due", made_by=MADE_BY))


def test_the_due_cases_come_to_what_they_say(tmp_path):
    by = {}
    for n, (case, build) in enumerate(DUE_SCENES):
        record, seen = _due_out(tmp_path, n, case, build)
        assert set(record["due"]) <= set(seen["computer"]) and set(record["paired"]) <= set(record["due"]), case
        by[case] = {**record, "names": [record["songs"][str(i)] for i in record["due"]],
                    "paired_names": [record["songs"][str(i)] for i in record["paired"]]}
    every = by["every kind of song"]
    assert every["names"] == ["noted", "noted, older", "not noted", "found nothing 31 days ago", "a video pasted",
                              "pasted, found nothing lately", "noted, its last try failed", "its last try failed"]
    assert every["paired_names"] == ["noted", "noted, older", "noted, its last try failed"]
    assert by["UG's index read part-way"]["names"] == ["on UG, fetched, no sheet"]  # a song UG lacks may come yet
    assert by["UG's index read whole"]["names"] == ["not on UG, the index complete", "on UG, fetched, no sheet"]
    assert by["UG's index read whole"]["paired_names"] == ["not on UG, the index complete"]
    assert by["LaCuerda still to ask"]["names"] == ["LaCuerda asked"]
    assert by["UG's and LaCuerda's other checks"]["names"] == [
        "pinned, fetched", "a LaCuerda pick asked", "its artist's page read lately", "not found, no artist page known"]
    assert by["an empty library"]["due"] == [] and by["an empty library"]["fixture"]
    unheard = by["a video the phone couldn't hear"]
    assert unheard["names"] == ["its pick unheard 31 days ago", "another pick since", "another pasted since",
                                "a note that is a list"]
    assert unheard["paired_names"] == unheard["names"]


# --- search_cmd.jsonl ---------------------------------------------------------------------------------------------
#
# ``caracole youtube --search=QUERY --progress`` (commands/youtube.py ``_search`` and ``_thumbnails``) as video_cmd.jsonl
# records ``--video``, a scene a record: ``kw`` the command's ``query``, the video's ``video_id`` (its thumbnail's),
# whether ``youtube`` and ``ytimg`` are on, ``problem`` (youtube_fetch.route_problem's reason this caracole makes no
# sheet from a video, null for none: the phone's is its own, so the record names it), the kv texts and ``events`` before,
# FakeYtDlp's answer for the search (``search``: its ``entries``, or ``stderr`` and ``exit``; null: never asked), the
# image host's (``thumb``: one answer for every video, or ``{video id: answer}``) and a thumbnail kept before (``kept``,
# ``video_id``'s); ``out`` as video_cmd.jsonl's, and ``thumbs``, every thumbnail kept after (``{video id: SHA-256}``).

SEARCHED_KV = youtube_search.KV_PREFIX + QK


def _search_kv(*videos, **ago) -> dict:
    return _searched(QK, *videos, **ago)


CREEP_ENTRY = entry(ID, "Radiohead - Creep", "Radiohead", 239)
COVER_ENTRY = entry(COVER["id"], COVER["title"], COVER["channel"], None)
LIVE_ENTRY = entry(LIVE["id"], LIVE["title"], LIVE["channel"], 262)
THREE = {"entries": [CREEP_ENTRY, COVER_ENTRY, LIVE_ENTRY]}
GONE, FORBIDDEN = {"status": 404, "base64": ""}, {"status": 403, "base64": ""}
BROKEN = {"status": 500, "base64": ""}
BLOCKED = {"stderr": "ERROR: [youtube] Sign in to confirm you’re not a bot.", "exit": 1}
BOOM = {"stderr": "ERROR: Unable to download API page: HTTP Error 500: Internal Server Error", "exit": 1}
OFF = "turned off ([providers.youtube] enabled = false)"

# (case, query, youtube on, ytimg on, problem, kv, events, the search's answer, the thumbnail's, a thumbnail kept, cooling)
SEARCH_SCENES = [
    ("a query searched: its first three videos, their thumbnails kept", Q, True, True, None, {}, [], THREE, JPEG_OK,
     None, None),
    ("one video alone: one in its words", Q, True, True, None, {}, [], {"entries": [CREEP_ENTRY]}, JPEG_OK, None, None),
    ("a stream among them: the two others", Q, True, True, None, {}, [],
     {"entries": [entry("StreamVideo", "Radiohead live now", "Radiohead", None, live_status="is_live"), CREEP_ENTRY,
                  COVER_ENTRY]}, JPEG_OK, None, None),
    ("one thumbnail not there (404): the two others kept", Q, True, True, None, {}, [], THREE,
     {ID: JPEG_OK, COVER["id"]: GONE, LIVE["id"]: JPEG_OK}, None, None),
    ("one thumbnail failing (500): the next asked", Q, True, True, None, {}, [], THREE,
     {ID: BROKEN, COVER["id"]: JPEG_OK, LIVE["id"]: JPEG_OK}, None, None),
    ("the image host blocking at the second: none asked after it", Q, True, True, None, {}, [], THREE,
     {ID: JPEG_OK, COVER["id"]: FORBIDDEN}, None, None),
    ("the first's thumbnail kept already: the others asked", Q, True, True, None, {}, [], THREE,
     {COVER["id"]: JPEG_OK, LIVE["id"]: JPEG_OK}, JPEG_OK["base64"], None),
    ("three searched this month: nothing asked", Q, True, True, None, _search_kv(KEPT, COVER, LIVE, days=3), [], None,
     None, None, None),
    ("a query of other scripts", "宋冬野 安和桥", True, True, None, {}, [],
     {"entries": [entry(ID, "宋冬野 - 安和桥 (Live) «Café»", "宋冬野", 240.5)]}, JPEG_OK, None, None),
    ("a query that reads as placeholders", "{title} {url} Creep", True, True, None, {}, [],
     {"entries": [entry(ID, "{query} – a title", "{channel}", 200)]}, JPEG_OK, None, None),
    ("its one video a live stream: none found", Q, True, True, None, {}, [],
     {"entries": [entry(ID, "Radiohead live now", "Radiohead", None, live_status="is_live")]}, None, None, None),
    ("no video: none found", Q, True, True, None, {}, [], {"entries": []}, None, None, None),
    ("searched this month: nothing asked", Q, True, True, None, _search_kv(KEPT, days=3), [], None, None, None,
     None),
    ("searched this month as none: nothing asked", Q, True, True, None, _search_kv(days=2), [],
     None, None, None, None),
    ("searched 31 days ago: searched again", Q, True, True, None, _search_kv(KEPT, days=31), [],
     {"entries": [CREEP_ENTRY]}, JPEG_OK, None, None),
    ("a block: the cooldown recorded, one alert, nothing kept", Q, True, True, None, {}, [], BLOCKED, None, None,
     None),
    ("an error: remembered for the hour", Q, True, True, None, {}, [], BOOM, None, None, None),
    ("an earlier failure of it forgotten once searched", Q, True, True, None,
     _failed(**{"other": {"at": _at(minutes=5), "error": "x"}, QK: {"at": _at(minutes=90), "error": "old"}}), [],
     {"entries": [CREEP_ENTRY]}, JPEG_OK, None, None),
    ("YouTube cooling down: not searched", Q, True, True, None, {}, [], None, None, None, {"hours": 1}),
    ("the hour's 20 spent, pasted videos' reads among them: not searched", Q, True, True, None, {},
     _runs(16) + _runs(4, run=youtube_search.RUN + youtube_search.VIDEO_KEY), None, None, None, None),
    ("19 of the hour's spent: searched", Q, True, True, None, {}, _runs(19), {"entries": [CREEP_ENTRY]}, JPEG_OK, None,
     None),
    ("failed within the hour: not searched", Q, True, True, None,
     _failed(**{QK: {"at": _at(minutes=10), "error": "boom"}}), [], None, None, None, None),
    ("three failed this hour: not searched", Q, True, True, None,
     _failed(**{f"q{i}": {"at": _at(minutes=10), "error": "x"} for i in range(3)}), [], None, None, None, None),
    ("YouTube off: not searched", Q, False, True, OFF, {}, [], None, None, None, None),
    ("no sheet from a video here: not searched", Q, True, True, "yt-dlp isn't there (yt-dlp)", {}, [], None, None,
     None, None),
    ("no word to search for", "!!! ...", True, True, None, {}, [], None, None, None, None),
    ("the image host off: no thumbnail asked", Q, True, False, None, {}, [], {"entries": [CREEP_ENTRY]}, None, None,
     None),
    ("the image host cooling: no thumbnail asked", Q, True, True, None, {}, [], {"entries": [CREEP_ENTRY]}, None,
     None, "ytimg"),
    ("no thumbnail there (404)", Q, True, True, None, {}, [], {"entries": [CREEP_ENTRY]},
     {"status": 404, "base64": ""}, None, None),
    ("the image host blocking (403): its own cooldown and alert", Q, True, True, None, {}, [],
     {"entries": [CREEP_ENTRY]}, {"status": 403, "base64": ""}, None, None),
    ("the image host failing (500)", Q, True, True, None, {}, [], {"entries": [CREEP_ENTRY]},
     {"status": 500, "base64": ""}, None, None),
    ("a thumbnail kept already: nothing asked of the image host", Q, True, True, None, {}, [],
     {"entries": [CREEP_ENTRY]}, None, JPEG_OK["base64"], None),
]


def _search_record(tmp_path, monkeypatch, n: int, scene: tuple) -> dict:
    case, query, yt_on, img_on, problem, kv, events, answer, thumb, kept, cooling = scene

    def plan(fake):
        if answer is not None:
            fake.search(" ".join(query.split()), *answer.get("entries", []),
                        **{k: v for k, v in answer.items() if k != "entries"})

    if problem is not None and yt_on:
        monkeypatch.setattr(youtube_fetch, "route_problem", lambda cfg: problem)
    out, seeded = _command(tmp_path / f"search-{n}", monkeypatch, [f"--search={query}"], plan, ID, yt_on, img_on, kv,
                           events, thumb, kept, cooling)
    monkeypatch.undo()
    folder = tmp_path / f"search-{n}" / "cache" / youtube_search.THUMBS
    out["thumbs"] = {p.stem: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.glob("*.jpg"))}
    return {"case": case, "now": NOW.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "kw": {"query": query, "video_id": ID, "youtube": yt_on, "ytimg": img_on, "problem": problem,
                   "kv": {k: v for k, v in seeded.items() if k in kv or k.startswith("provider:")},
                   "events": events, "search": answer, "thumb": thumb, "kept": kept},
            "out": out, "apart": {"kv": list(VIDEO_APART), "events_at": True}}


def _search_records(tmp_path, monkeypatch) -> list[dict]:
    return [_search_record(tmp_path, monkeypatch, n, scene) for n, scene in enumerate(SEARCH_SCENES)]


def test_the_search_command_corpus(tmp_path, monkeypatch):
    check(VECTORS / "youtube" / "search_cmd.jsonl",
          jsonl(_search_records(tmp_path, monkeypatch), corpus="youtube/search_cmd", made_by=MADE_BY))


def test_the_search_command_cases_come_to_what_they_say(tmp_path, monkeypatch):
    by = {r["case"].split(":")[0]: r["out"] for r in _search_records(tmp_path, monkeypatch)}
    first, ids = by["a query searched"], [ID, COVER["id"], LIVE["id"]]
    assert first["runs"] == [youtube.SEARCH_PREFIX.format(n=3) + Q]
    assert first["asked"] == [youtube_search.THUMB_URL.format(id=i) for i in ids] and first["alerts"] == []
    assert len(first["lines"]) == 4 and first["lines"][-1] == f"Searched: 3 videos on YouTube for “{Q}”."
    assert sorted(first["thumbs"]) == sorted(ids)

    def kept(case: str) -> list[bool]:
        return [v["thumb"] for v in json.loads(by[case]["kv"][SEARCHED_KV])["videos"]]

    assert kept("a query searched") == [True] * 3 and kept("one thumbnail not there (404)") == [True, False, True]
    assert kept("one thumbnail failing (500)") == [False, True, True]
    assert kept("the image host blocking at the second") == [True, False, False]
    assert len(by["the image host blocking at the second"]["asked"]) == 2
    assert by["the image host blocking at the second"]["alerts"] == ["ytimg"]
    assert kept("the first's thumbnail kept already") == [True] * 3
    assert kept("a stream among them") == [True, True]
    for case in ("three searched this month", "searched this month", "searched this month as none", "YouTube cooling down",
                 "the hour's 20 spent, pasted videos' reads among them", "failed within the hour",
                 "three failed this hour", "YouTube off", "no sheet from a video here", "no word to search for"):
        assert by[case]["runs"] == [], case
    assert len(by["19 of the hour's spent"]["runs"]) == 1
    assert by["a block"]["alerts"] == ["youtube"] and SEARCHED_KV not in by["a block"]["kv"]
    assert QK in json.loads(by["an error"]["kv"][youtube_search.FAILED_KEY])
    assert json.loads(by["its one video a live stream"]["kv"][SEARCHED_KV])["videos"] == []
    assert by["the image host blocking (403)"]["alerts"] == ["ytimg"]
    assert by["a thumbnail kept already"]["asked"] == []
