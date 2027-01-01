import logging
import os
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from caracole import lacuerda_index as li
from caracole.db import kv_get_json
from caracole.health import get_state, is_cooling, record_block
from caracole.http import BudgetExhausted, ProviderBlocked, ProviderError
from caracole.lacuerda import LCArtist
from caracole.notify import Notifier
from caracole.pipeline import PROVIDERS, RunReport, Services, Step, run_pipeline

NOW = datetime(2026, 10, 18, 3, 30, tzinfo=UTC)


class FakeClient:
    def __init__(self, requests_made=0):
        self.requests_made = requests_made

    def close(self):
        pass


class Outbox:
    def __init__(self):
        self.sent = []

    def transport(self):
        def handler(request):
            self.sent.append((request.headers.get("title"), request.content.decode()))
            return httpx.Response(200)

        return httpx.MockTransport(handler)

    def notifier(self):
        return Notifier("https://ntfy.sh/t", transport=self.transport())


def services(outbox, **requests):
    """A client for every provider, as ``make_services`` makes them, each having made ``requests[p]``."""
    return Services(
        clients={p: FakeClient(requests.get(p, 0)) for p in PROVIDERS},
        notifier=outbox.notifier(),
    )


def step(name, provider=None, result="ok", calls=None):
    def run(ctx):
        if calls is not None:
            calls.append(name)
        if isinstance(result, BaseException):
            raise result
        return result

    return Step(name=name, provider=provider, run=run)


def test_runs_steps_in_order_and_reports(conn, cfg):
    calls, out = [], Outbox()
    steps = [step("sync", calls=calls, result="2 new songs"), step("match", calls=calls), step("todo", calls=calls)]
    report = run_pipeline(cfg, conn=conn, services=services(out), steps=steps, now=NOW)
    assert calls == ["sync", "match", "todo"]
    assert report.steps == {"sync": "2 new songs", "match": "ok", "todo": "ok"}
    assert report.ok and not report.errors
    assert out.sent and out.sent[-1][0] == "caracole run"
    assert "sync: 2 new songs" in out.sent[-1][1]
    last = kv_get_json(conn, "run:last")
    assert last["run_id"] == "2026-10-18T03:30:00Z" and last["steps"]["sync"] == "2 new songs"


def test_ug_block_cools_down_and_never_marks_not_found(conn, cfg):
    calls, out = [], Outbox()
    blocked = ProviderBlocked("ug", "https://tabs.ultimate-guitar.com/tab/1", 403, "HTTP 403")
    steps = [
        step("index", provider="ug", calls=calls),
        step("fetch", provider="ug", result=blocked, calls=calls),
        step("lacuerda", provider="lacuerda", calls=calls),
        step("todo", calls=calls),
    ]
    report = run_pipeline(cfg, conn=conn, services=services(out, ug=12), steps=steps, now=NOW)
    assert report.blocked == ["ug"]
    assert report.steps["fetch"].startswith("blocked")
    assert calls == ["index", "fetch", "lacuerda", "todo"]
    assert is_cooling(conn, "ug", NOW + timedelta(hours=23))
    assert report.ok  # a block is expected behaviour, not a failure
    titles = [t for t, _ in out.sent]
    assert titles.count("caracole: Ultimate Guitar blocked") == 1
    # The alert and the run's summary say it in the same words.
    [alert] = [body for t, body in out.sent if t == "caracole: Ultimate Guitar blocked"]
    assert alert == ("Ultimate Guitar blocked caracole (HTTP 403) during the fetch step, so caracole leaves it "
                     "alone until 2026-10-19 05:30 UTC. Nothing was marked not found.")
    assert alert in report.summary().splitlines()


def test_only_the_first_block_of_a_streak_sends_an_alert_and_the_summary_says_every_one(conn, cfg):
    # The owner's choice of 2026-11-15: a site that blocks every try alerts once for the streak, never at each try
    # 16, 32, 64 days apart; the run's summary still says each block.
    blocked = ProviderBlocked("gametabs", "https://gametabs.net/sitemap.xml", 403, "challenge page")
    record_block(conn, "gametabs", NOW - timedelta(days=3), "challenge page")  # the streak's first, over
    out = Outbox()
    report = run_pipeline(cfg, conn=conn, services=services(out), now=NOW,
                          steps=[step("gametabs", provider="gametabs", result=blocked)])
    assert report.blocked == ["gametabs"]
    assert get_state(conn, "gametabs").strikes == 2
    assert [t for t, _ in out.sent if t.endswith("blocked")] == []
    assert "gametabs.net blocked caracole" in report.summary()


UG_BLOCKED = "caracole: Ultimate Guitar blocked"


def alerting(cfg, monkeypatch):
    """A config with an ntfy URL, and the outbox both the run's notifier and a command's ``alert_block`` send to."""
    import dataclasses

    from caracole.commands import _common
    from caracole.config import NtfyConfig

    out = Outbox()
    monkeypatch.setattr(_common, "transport_for", lambda provider: out.transport())
    return dataclasses.replace(cfg, ntfy=NtfyConfig(url="https://ntfy.sh/t")), out


def met_by_whom_it_let_go_first():
    """What the run's client raises, back with the lock, once a block another caracole met is recorded
    (``_LockedClient._after_a_lookup``)."""
    return ProviderBlocked("ug", "https://tabs.ultimate-guitar.com/tab/2", None, "met by a lookup caracole let go first")


def test_the_first_block_of_a_streak_sends_one_alert_once_though_the_run_meets_the_block_a_command_it_let_go_first_met(
        conn, cfg, monkeypatch):
    # One alert for the first block of a streak, whoever met it (the run's step or a command; a lookup none). In a
    # pause of the fetch step the run let `caracole fetch --song` (serve's review page) go first, which UG blocked: the
    # command recorded the block and alerted. Back with the lock, the run's client refuses to send for it, and the step
    # records the same block (no strike) and sends no second alert.
    from caracole.commands import _common

    on, out = alerting(cfg, monkeypatch)

    def fetch(ctx):
        state = record_block(conn, "ug", NOW + timedelta(minutes=5), "ug: 403: https://tabs.ultimate-guitar.com/tab/9")
        _common.alert_block(on, "ug", "Ultimate Guitar blocked caracole (HTTP 403).", conn=conn, state=state)
        raise met_by_whom_it_let_go_first()

    run_pipeline(on, conn=conn, services=services(out), steps=[Step("fetch", fetch, provider="ug")], now=NOW)
    assert get_state(conn, "ug").strikes == 1
    assert [t for t, _ in out.sent if t == UG_BLOCKED] == [UG_BLOCKED]


def test_the_first_block_of_a_streak_a_lookup_met_in_the_runs_handoff_is_alerted_by_the_run(conn, cfg, monkeypatch):
    # A lookup sends no alert (get.py records the block alone). In a pause of the fetch step the run let `caracole get`
    # go first, which UG blocked: the run's step meets that block, the streak's first, and sends its one alert.
    on, out = alerting(cfg, monkeypatch)

    def fetch(ctx):
        record_block(conn, "ug", NOW + timedelta(minutes=5), "ug: 403: https://tabs.ultimate-guitar.com/tab/9")
        raise met_by_whom_it_let_go_first()

    run_pipeline(on, conn=conn, services=services(out), steps=[Step("fetch", fetch, provider="ug")], now=NOW)
    assert get_state(conn, "ug").strikes == 1
    assert [t for t, _ in out.sent if t == UG_BLOCKED] == [UG_BLOCKED]


def test_a_streak_a_lookup_began_outside_a_handoff_sends_no_alert_at_its_later_blocks(conn, cfg, monkeypatch):
    # As it stands (the owner's to decide otherwise): a lookup that begins a streak with no bulk work beside it sends
    # none, and the run blocked again once the cooldown is over leaves strike 2, which alerts no one.
    on, out = alerting(cfg, monkeypatch)
    record_block(conn, "ug", NOW - timedelta(hours=30), "ug: 403: HTTP 403")  # caracole get, alone

    def blocked(ctx):
        raise ProviderBlocked("ug", "https://tabs.ultimate-guitar.com/tab/2", 403, "HTTP 403")

    run_pipeline(on, conn=conn, services=services(out), steps=[Step("fetch", blocked, provider="ug")], now=NOW)
    assert get_state(conn, "ug").strikes == 2
    assert [t for t, _ in out.sent if t == UG_BLOCKED] == []


def test_a_new_streak_after_one_a_command_alerted_for_is_alerted_again(conn, cfg, monkeypatch):
    # A command alerted for a streak's first block; UG answered a run after the cooldown, which ends the streak; the
    # next block begins a new streak, whose first block alerts again.
    from caracole.commands import _common
    from caracole.health import record_ok

    on, out = alerting(cfg, monkeypatch)
    state = record_block(conn, "ug", NOW - timedelta(days=3), "ug: 403: HTTP 403")
    _common.alert_block(on, "ug", "Ultimate Guitar blocked caracole (HTTP 403).", conn=conn, state=state)
    record_ok(conn, "ug", NOW - timedelta(days=1))

    def blocked(ctx):
        raise ProviderBlocked("ug", "https://tabs.ultimate-guitar.com/tab/2", 403, "HTTP 403")

    run_pipeline(on, conn=conn, services=services(out), steps=[Step("fetch", blocked, provider="ug")], now=NOW)
    assert get_state(conn, "ug").strikes == 1
    assert [t for t, _ in out.sent if t == UG_BLOCKED] == [UG_BLOCKED, UG_BLOCKED]


def test_later_steps_of_a_blocked_provider_are_skipped(conn, cfg):
    calls, out = [], Outbox()
    blocked = ProviderBlocked("ug", "u", 429, "HTTP 429")
    steps = [step("index", provider="ug", result=blocked, calls=calls), step("fetch", provider="ug", calls=calls)]
    report = run_pipeline(cfg, conn=conn, services=services(out), steps=steps, now=NOW)
    assert calls == ["index"]
    assert report.steps["fetch"] == "skipped: ug blocked this run"


def test_cooling_provider_skipped_next_run(conn, cfg):
    record_block(conn, "ug", NOW - timedelta(hours=2), "HTTP 403")
    calls, out = [], Outbox()
    steps = [step("fetch", provider="ug", calls=calls), step("lyrics", provider="lrclib", calls=calls)]
    report = run_pipeline(cfg, conn=conn, services=services(out), steps=steps, now=NOW)
    assert calls == ["lyrics"]
    assert report.steps["fetch"].startswith("skipped: ug cooling down until 2026-10-19 03:30 UTC")


def test_successful_use_resets_cooldown_strikes(conn, cfg):
    record_block(conn, "ug", NOW - timedelta(days=3), "HTTP 403")
    out = Outbox()
    run_pipeline(cfg, conn=conn, services=services(out, ug=5), steps=[step("fetch", provider="ug")], now=NOW)
    assert get_state(conn, "ug").strikes == 0


def test_a_block_a_lookup_met_during_the_run_stands_at_its_end(conn, cfg):
    # UG answered the index step. In a pause of the lyrics step the run let a lookup go first
    # (_common.hand_over), and UG blocked the lookup, which recorded the block (get.py). The run's end,
    # which saw UG answer its own requests and never met the block itself, must leave that cooldown.
    met = NOW + timedelta(minutes=12)

    def lyrics(ctx):
        record_block(conn, "ug", met, "ug: 403: https://tabs.ultimate-guitar.com/tab/1: HTTP 403")

    steps = [step("index", provider="ug"), Step("lyrics", lyrics, provider="lrclib"), step("fetch", provider="ug"),
             step("todo")]
    report = run_pipeline(cfg, conn=conn, services=services(Outbox(), ug=1), steps=steps, now=NOW)
    assert report.steps["fetch"] == "skipped: ug cooling down until 2026-10-19 05:42 UTC"
    state = get_state(conn, "ug")
    assert state.strikes == 1 and state.cooldown_until == met + timedelta(hours=26)


def test_budget_and_provider_errors_are_not_failures(conn, cfg):
    out = Outbox()
    steps = [
        step("fetch", provider="ug", result=BudgetExhausted("ug")),
        step("lyrics", provider="lrclib", result=ProviderError("lrclib", "u", 502, "HTTP 502")),
        step("todo"),
    ]
    report = run_pipeline(cfg, conn=conn, services=services(out), steps=steps, now=NOW)
    assert report.ok
    assert report.steps["fetch"] == "budget spent (ug)"
    assert report.steps["lyrics"].startswith("error:")
    assert get_state(conn, "lrclib").last_error.endswith("HTTP 502")


def test_unexpected_error_marks_the_run_failed_but_later_steps_still_run(conn, cfg):
    calls, out = [], Outbox()
    steps = [step("match", result=RuntimeError("boom"), calls=calls), step("todo", calls=calls)]
    report = run_pipeline(cfg, conn=conn, services=services(out), steps=steps, now=NOW)
    assert calls == ["match", "todo"]
    assert not report.ok
    assert report.steps["match"] == "failed: RuntimeError: boom"
    assert any("boom" in e for e in report.errors)


def test_report_summary_mentions_requests(conn, cfg):
    out = Outbox()
    report = run_pipeline(cfg, conn=conn, services=services(out, ug=7, lrclib=3), steps=[step("todo")], now=NOW)
    assert report.requests == {"ug": 7, "lrclib": 3, "megalobiz": 0, "azlyrics": 0, "lacuerda": 0, "gtptabs": 0,
                               "harptabs": 0, "gametabs": 0, "ireal": 0}
    assert ("Requests: Ultimate Guitar 7, LRCLIB 3, Megalobiz 0, AZLyrics 0, LaCuerda 0, gtptabs.com 0, "
            "harptabs.com 0, gametabs.net 0, iReal Pro's forum 0."
            in report.summary().splitlines())


def test_requests_are_counted_against_each_clients_budget(conn, cfg):
    from caracole.config import ProviderPolicy
    from caracole.http import PoliteClient

    lrclib = PoliteClient("lrclib", ProviderPolicy(budget=200, delay=(0.0, 0.0)), cfg.cache_dir,
                          user_agent="caracole-test", transport=httpx.MockTransport(lambda r: httpx.Response(200)))
    svc = Services(clients={"lrclib": lrclib}, notifier=Outbox().notifier())
    report = run_pipeline(cfg, conn=conn, services=svc, steps=[step("todo")], now=NOW)
    assert report.budgets == {"lrclib": 200}
    assert "Requests: LRCLIB 0 of 200." in report.summary().splitlines()


def test_a_step_plugs_into_the_summary_by_returning_a_result(conn, cfg):
    # A new provider's step: what it did, and the songs an error left, in the run's words.
    from caracole.report import Failure, StepResult

    def gtptabs(ctx):
        return StepResult(title="GtpTabs", done=["2 sheets kept"], status="2 kept, 1 error",
                          failures=[Failure("gtptabs", "A – B", "didn't answer (HTTP 503)")])

    out = Outbox()
    report = run_pipeline(cfg, conn=conn, services=services(out), steps=[Step("gtptabs", gtptabs)], now=NOW)
    assert report.steps == {"gtptabs": "2 kept, 1 error"}
    lines = report.summary().splitlines()
    assert "GtpTabs: 2 sheets kept." in lines
    assert "gtptabs.com didn't answer (HTTP 503), so 1 song will be tried again on the next run." in lines
    assert out.sent[-1] == ("caracole run", report.summary())  # ntfy gets the same words


def test_a_step_that_returns_a_line_of_text_still_shows_it(conn, cfg):
    out = Outbox()
    report = run_pipeline(cfg, conn=conn, services=services(out), steps=[step("gtptabs", result="2 kept")],
                          now=NOW)
    assert report.steps == {"gtptabs": "2 kept"}
    assert "gtptabs: 2 kept." in report.summary().splitlines()


def test_a_cooldown_that_skips_two_steps_is_said_once(conn, cfg):
    record_block(conn, "ug", NOW - timedelta(hours=2), "HTTP 403")
    steps = [step("index", provider="ug"), step("fetch", provider="ug")]
    report = run_pipeline(cfg, conn=conn, services=services(Outbox()), steps=steps, now=NOW)
    said = [line for line in report.summary().splitlines() if "cooling down" in line]
    assert said == ["Ultimate Guitar is cooling down after a block until 2026-10-19 03:30 UTC, so caracole "
                    "leaves it alone this run."]


def test_the_run_is_timed_on_its_own_clock(conn, cfg, monkeypatch):
    import caracole.pipeline as pipeline

    readings = iter([100.0])
    monkeypatch.setattr(pipeline, "clock", lambda: next(readings, 225.0))
    report = run_pipeline(cfg, conn=conn, services=services(Outbox()), steps=[step("todo")], now=NOW)
    assert report.seconds == 125.0
    assert report.summary().splitlines()[-1] == "Took 2 min 5 s."


def test_a_bug_is_logged_with_its_traceback_behind_one_line(conn, cfg, caplog):
    out = Outbox()
    steps = [step("match", result=RuntimeError("boom")), step("todo")]
    with caplog.at_level(logging.ERROR, logger="caracole.pipeline"):
        report = run_pipeline(cfg, conn=conn, services=services(out), steps=steps, now=NOW)
    [record] = caplog.records
    assert record.getMessage().startswith("The match step failed: RuntimeError: boom.")
    assert "\n" not in record.getMessage() and record.exc_info is not None  # the traceback follows it
    assert ("The match step failed: RuntimeError: boom. That's a bug in caracole: its traceback is in the log, "
            "and the run exits 1.") in report.summary().splitlines()
    assert out.sent[-1][0] == "caracole run failed"


def test_default_steps_are_in_plan_order():
    # gtptabs after the scan: a Guitar Pro file you dropped into _inbox/ is filed first, and the
    # song then gets no second one.
    from caracole.pipeline import default_steps

    assert [s.name for s in default_steps()] == [
        "sync", "icons", "index", "ug-directory", "match", "lyrics", "megalobiz", "azlyrics", "fetch", "lacuerda", "ireal",
        "scan", "gtptabs", "harptabs", "gametabs", "youtube", "render", "todo", "backup",
    ]
    providers = {s.name: s.provider for s in default_steps()}
    assert providers["fetch"] == "ug" and providers["gtptabs"] == "gtptabs"
    assert providers["harptabs"] == "harptabs" and providers["gametabs"] == "gametabs"
    assert providers["ug-directory"] == "ug" and providers["ireal"] == "ireal"


def gtptabs_context(conn, cfg, client=None, overrides=None):
    from caracole.overrides import Overrides
    from caracole.pipeline import StepContext

    svc = Services(clients={"gtptabs": client or FakeClient()}, notifier=Outbox().notifier())
    return StepContext(cfg=cfg, conn=conn, overrides=overrides or Overrides(), now=NOW, run_id="r", services=svc,
                       report=RunReport(run_id="r", started="r"))


def test_default_gtptabs_step_passes_overrides_and_reports_errors(conn, cfg, monkeypatch):
    import caracole.gtptabs_fetch as gf
    from caracole.overrides import Overrides
    from caracole.pipeline import _gtptabs

    seen = {}

    def fake(conn_, client, library_dir, now, *, overrides=None):
        seen.update(overrides=overrides, library_dir=library_dir)
        return gf.GtpTabsStats(sitemaps=2, tried=3, kept=1, missing=1, errors=1)

    monkeypatch.setattr(gf, "gtptabs_files", fake)
    o = Overrides(ignore=frozenset({"blur/song-2"}))
    result = _gtptabs(gtptabs_context(conn, cfg, overrides=o))
    assert seen == {"overrides": o, "library_dir": cfg.library_dir}
    assert result.status == "2 sitemaps indexed, 3 tried, 1 Guitar Pro file kept, 1 not on gtptabs.com, 1 error"
    assert result.title == "gtptabs.com" and result.done == ["1 Guitar Pro file downloaded", "1 song not there"]
    assert [p.text for p in result.problems] == [  # an error no song's failure stands for: the sitemaps'
        "gtptabs.com's sitemaps couldn't be read this run; they are asked for again on the next run, and the log "
        "says why."]
    assert get_state(conn, "gtptabs").last_error == "1 error this run"


def test_the_gtptabs_step_names_the_songs_an_error_left(conn, cfg, monkeypatch):
    from conftest import add_song

    import caracole.gtptabs_fetch as gf
    from caracole.http import ProviderUnavailable
    from caracole.pipeline import default_steps

    song = add_song(conn, "Blur", "Beetlebum")
    later = add_song(conn, "Blur", "Song 2")
    failures = [(song, ProviderError("gtptabs", "https://gtptabs.com/tabs/2/blur.html", 502, "HTTP 502")),
                (later, ProviderUnavailable("gtptabs", None, None, "too many errors this run"))]
    monkeypatch.setattr(gf, "gtptabs_files", lambda *a, **k: gf.GtpTabsStats(tried=1, errors=1, failures=failures))
    steps = [s for s in default_steps() if s.name == "gtptabs"]
    report = run_pipeline(cfg, conn=conn, services=services(Outbox()), steps=steps, now=NOW)
    result = report.results["gtptabs"]
    assert [(f.song, f.provider) for f in result.failures] == [("Blur – Beetlebum", "gtptabs"),
                                                                ("Blur – Song 2", "gtptabs")]
    assert result.problems == []  # every error is a song's, each said on its own line
    lines = report.summary().splitlines()
    assert ("gtptabs.com didn't answer (HTTP 502) and caracole stopped asking it, so 2 songs will be looked for on "
            "gtptabs.com again on the next run.") in lines
    assert get_state(conn, "gtptabs").last_error == "1 error this run"


def test_the_gtptabs_step_says_when_its_budget_is_spent(conn, cfg, monkeypatch):
    import caracole.gtptabs_fetch as gf
    from caracole.pipeline import _gtptabs

    monkeypatch.setattr(gf, "gtptabs_files", lambda *a, **k: gf.GtpTabsStats(tried=2, kept=2, budget_exhausted=True))
    result = _gtptabs(gtptabs_context(conn, cfg))
    assert result.status == "2 tried, 2 Guitar Pro files kept, 0 not on gtptabs.com, 0 errors (budget spent)"
    assert result.done == ["2 Guitar Pro files downloaded"] and result.spent == ["gtptabs"]


def test_a_new_sites_steps_say_what_they_did_in_the_runs_summary(conn, cfg, monkeypatch):
    import caracole.gtptabs_fetch as gf
    from caracole.pipeline import default_steps

    import caracole.harptabs_fetch as hf

    monkeypatch.setattr(gf, "gtptabs_files", lambda *a, **k: gf.GtpTabsStats(tried=3, kept=2, missing=1))
    monkeypatch.setattr(hf, "harptabs_tabs", lambda *a, **k: hf.HarpTabsStats(tried=2, kept=1, missing=1))
    steps = [s for s in default_steps() if s.name in ("gtptabs", "harptabs")]
    lines = run_pipeline(cfg, conn=conn, services=services(Outbox()), steps=steps, now=NOW).summary().splitlines()
    assert "gtptabs.com: 2 Guitar Pro files downloaded, 1 song not there." in lines
    assert "harptabs.com: 1 harmonica tab kept, 1 song not there." in lines


def test_a_new_sites_steps_say_nothing_when_they_did_nothing(conn, cfg, monkeypatch):
    import caracole.gtptabs_fetch as gf
    from caracole.pipeline import default_steps

    monkeypatch.setattr(gf, "gtptabs_files", lambda *a, **k: gf.GtpTabsStats())
    steps = [s for s in default_steps() if s.name == "gtptabs"]
    summary = run_pipeline(cfg, conn=conn, services=services(Outbox()), steps=steps, now=NOW).summary()
    assert "gtptabs.com:" not in summary


def test_gtptabs_turned_off_is_skipped_and_gets_no_client(conn, cfg, tmp_path):
    import dataclasses

    from caracole.config import ProviderPolicy
    from caracole.pipeline import default_steps, make_services

    off = dataclasses.replace(cfg, providers={**cfg.providers, "gtptabs": ProviderPolicy(20, (2.5, 5.0), False)})
    made = make_services(off, conn, "2026-10-19T03:30:00Z")
    try:
        assert set(made.clients) == {"ug", "lrclib", "megalobiz", "azlyrics", "lacuerda", "harptabs", "gametabs", "ireal"}
    finally:
        made.close()
    steps = [s for s in default_steps() if s.name == "gtptabs"]
    report = run_pipeline(off, conn=conn, services=services(Outbox()), steps=steps, now=NOW)
    assert report.ok and report.steps["gtptabs"] == "skipped: gtptabs is off ([providers.gtptabs] enabled = false)"


def test_the_run_makes_a_client_for_every_provider_turned_on(conn, cfg):
    from caracole.pipeline import make_services

    made = make_services(cfg, conn, "2026-10-19T03:30:00Z")
    try:
        assert set(made.clients) == {"ug", "lrclib", "megalobiz", "azlyrics", "lacuerda", "gtptabs", "harptabs",
                                     "gametabs", "ireal"}
    finally:
        made.close()


def test_a_gtptabs_block_cools_it_down_and_marks_no_song(conn, cfg, tmp_path):
    from conftest import add_song
    from helpers.gtptabs_site import HTML, FakeGtpTabs

    from caracole.pipeline import default_steps

    song = add_song(conn, "Blur", "Beetlebum")
    site = FakeGtpTabs(pages={"https://gtptabs.com/sitemapGoogle.xml": (403, "Forbidden", HTML)})
    client = site.client(cfg.cache_dir, now=NOW)
    svc = Services(clients={"gtptabs": client}, notifier=Outbox().notifier())
    steps = [s for s in default_steps() if s.name == "gtptabs"]
    report = run_pipeline(cfg, conn=conn, services=svc, steps=steps, now=NOW)
    assert report.ok and report.blocked == ["gtptabs"]
    assert report.steps["gtptabs"].startswith("blocked")
    assert is_cooling(conn, "gtptabs", NOW + timedelta(hours=25))
    assert kv_get_json(conn, f"gtptabs:checked:{song.id}") is None


def test_a_harptabs_block_cools_it_down_and_marks_no_song(conn, cfg):
    # caracole asks harptabs.com with its own user agent, which it answered on 2026-10-27: a 403 even so is a
    # block, honoured as any site's (its cooldown, one alert), never worked around.
    from conftest import add_song
    from helpers.harptabs_site import FakeHarpTabs

    from caracole.pipeline import default_steps

    song = add_song(conn, "Ritchie Valens", "La Bamba")
    site = FakeHarpTabs()
    site.page("tab/89/la-bamba", "Forbidden", status=403)
    out = Outbox()
    svc = Services(clients={"harptabs": site.client(cfg.cache_dir, now=NOW)}, notifier=out.notifier())
    steps = [s for s in default_steps() if s.name == "harptabs"]
    report = run_pipeline(cfg, conn=conn, services=svc, steps=steps, now=NOW)
    assert report.ok and report.blocked == ["harptabs"] and report.steps["harptabs"].startswith("blocked")
    assert is_cooling(conn, "harptabs", NOW + timedelta(hours=25))
    assert kv_get_json(conn, f"harptabs:checked:{song.id}") is None
    assert site.requests[-1] == "https://www.harptabs.com/tab/89/la-bamba"  # nothing after the block


def test_the_harptabs_step_keeps_a_tab_and_says_so(conn, cfg):
    from conftest import add_song
    from helpers.harptabs_site import FakeHarpTabs

    from caracole.pipeline import default_steps

    add_song(conn, "Ritchie Valens", "La Bamba")
    svc = Services(clients={"harptabs": FakeHarpTabs().client(cfg.cache_dir, now=NOW)}, notifier=Outbox().notifier())
    steps = [s for s in default_steps() if s.name == "harptabs"]
    report = run_pipeline(cfg, conn=conn, services=svc, steps=steps, now=NOW)
    # What the budget leaves goes to the artist pages, for searches: Billy Joel's, and two gone (404).
    assert report.steps["harptabs"] == ("1 sitemap indexed, 1 tried, 1 harmonica tab kept, 0 not on harptabs.com, "
                                        "0 errors; artist index: 3 pages read, 3 of 3 artists")
    assert "harptabs.com: 1 harmonica tab kept, 3 artist pages read." in report.summary().splitlines()


def test_the_harptabs_step_reads_artist_pages_with_what_the_budget_leaves_your_songs_artists_first(conn, cfg):
    from conftest import add_song
    from helpers.harptabs_site import BASE, SITEMAP, FakeHarpTabs

    from caracole.harptabs_index import index_state
    from caracole.pipeline import default_steps

    add_song(conn, "Billy Joel", "Vienna")  # no tab of that title in the sitemap: no tab page asked for
    site = FakeHarpTabs()
    svc = Services(clients={"harptabs": site.client(cfg.cache_dir, budget=2, now=NOW)}, notifier=Outbox().notifier())
    steps = [s for s in default_steps() if s.name == "harptabs"]
    report = run_pipeline(cfg, conn=conn, services=svc, steps=steps, now=NOW)
    assert site.requests == [SITEMAP, f"{BASE}/artist/1178/billy-joel"]
    assert report.steps["harptabs"].endswith("; artist index: 1 page read, 1 of 3 artists (budget spent)")
    assert index_state(conn).tabs == 7


def test_the_harptabs_step_asks_nothing_for_an_empty_library(conn, cfg):
    from helpers.harptabs_site import FakeHarpTabs

    from caracole.pipeline import default_steps

    site = FakeHarpTabs()
    svc = Services(clients={"harptabs": site.client(cfg.cache_dir, now=NOW)}, notifier=Outbox().notifier())
    steps = [s for s in default_steps() if s.name == "harptabs"]
    run_pipeline(cfg, conn=conn, services=svc, steps=steps, now=NOW)
    assert site.requests == []


def test_a_gametabs_block_cools_it_down_and_marks_no_song(conn, cfg):
    # gametabs.net's terms forbid bots; the owner chose to read it anyway, on every other rule: a 429 there is a
    # block, honoured as any site's (its cooldown, one alert), never worked around.
    from conftest import add_song
    from helpers.gametabs_site import FakeGameTabs

    from caracole.pipeline import default_steps

    song = add_song(conn, "Hollow Knight", "Resting Grounds")
    site = FakeGameTabs()
    site.page("tabs/hollow-knight/resting-grounds", "Too Many Requests", status=429)
    out = Outbox()
    svc = Services(clients={"gametabs": site.client(cfg.cache_dir, now=NOW)}, notifier=out.notifier())
    steps = [s for s in default_steps() if s.name == "gametabs"]
    report = run_pipeline(cfg, conn=conn, services=svc, steps=steps, now=NOW)
    assert report.ok and report.blocked == ["gametabs"] and report.steps["gametabs"].startswith("blocked")
    assert is_cooling(conn, "gametabs", NOW + timedelta(hours=25))
    assert kv_get_json(conn, f"gametabs:checked:{song.id}") is None
    assert site.requests[-1] == "https://gametabs.net/tabs/hollow-knight/resting-grounds"  # nothing after the block


def test_an_ireal_block_cools_it_down_and_marks_no_song(conn, cfg):
    from conftest import add_song
    from helpers.ireal_site import BASE, THAD_JONES, FakeIReal

    from caracole.pipeline import default_steps

    song = add_song(conn, "Thad Jones", "Groove Merchant")
    site = FakeIReal()
    site.page(THAD_JONES, "Too Many Requests", status=429)
    out = Outbox()
    svc = Services(clients={"ireal": site.client(cfg.cache_dir, now=NOW)}, notifier=out.notifier())
    steps = [s for s in default_steps() if s.name == "ireal"]
    report = run_pipeline(cfg, conn=conn, services=svc, steps=steps, now=NOW)
    assert report.ok and report.blocked == ["ireal"] and report.steps["ireal"].startswith("blocked")
    assert is_cooling(conn, "ireal", NOW + timedelta(hours=25))
    assert kv_get_json(conn, f"ireal:checked:{song.id}") is None
    assert site.requests[-1] == f"{BASE}/{THAD_JONES}"  # nothing after the block
    assert any("iReal Pro's forum blocked" in str(sent) for sent in out.sent)


def test_the_ireal_step_reads_the_curated_playlist_then_its_songs_then_the_other_playlists(conn, cfg):
    from conftest import add_song
    from helpers.ireal_site import BASE, JAZZ_1460, JAZZ_FORUM, FakeIReal

    from caracole.pipeline import default_steps

    add_song(conn, "Erroll Garner", "Misty")
    site = FakeIReal()
    svc = Services(clients={"ireal": site.client(cfg.cache_dir, budget=10, now=NOW)}, notifier=Outbox().notifier())
    steps = [s for s in default_steps() if s.name == "ireal"]
    report = run_pipeline(cfg, conn=conn, services=svc, steps=steps, now=NOW)
    # The sitemaps (7 requests), the curated playlist, whose Misty is Garner's (from the cache, no request more), then
    # the forum's page and one more playlist, the budget spent.
    assert site.requests[7:] == [f"{BASE}/{JAZZ_1460}", f"{BASE}/{JAZZ_FORUM}",
                                 f"{BASE}/threads/fusion-and-smooth-jazz.210/"]
    assert report.steps["ireal"] == ("6 sitemaps indexed, 1 tried, 1 chart kept, 0 not on iReal Pro's forum, 0 errors; "
                                     "playlists: 2 pages read, 2 of 7 playlists (budget spent)")
    assert "iReal Pro's forum: 1 chart kept, 2 playlists read." in report.summary().splitlines()


def test_the_ireal_step_reads_a_pick_a_lookup_made_while_it_read_the_playlist(conn, cfg, monkeypatch):
    from conftest import add_song
    from helpers.ireal_site import BASE, JAZZ_1460, FakeIReal

    from caracole.commands import _common
    from caracole.library import kept_files
    from caracole.pipeline import default_steps

    song = add_song(conn, "Count Basie", "Groove Merchant")  # no candidate of its own: only a pick reads a chart
    site = FakeIReal()
    asked = site.handler

    def handler(request):
        if str(request.url) == f"{BASE}/{JAZZ_1460}":  # a lookup goes first in this pause, and picks a chart
            cfg.overrides_file.parent.mkdir(parents=True, exist_ok=True)
            cfg.overrides_file.write_text('[ireal]\n"Count Basie - Groove Merchant" = '
                                          '"https://forums.irealpro.com/threads/groove-merchant-thad-jones.9518/"\n',
                                          encoding="utf-8")
            monkeypatch.setattr(_common, "_handoffs", _common.handoffs() + 1)
        return asked(request)

    site.handler = handler
    svc = Services(clients={"ireal": site.client(cfg.cache_dir, now=NOW)}, notifier=Outbox().notifier())
    run_pipeline(cfg, conn=conn, services=svc, steps=[s for s in default_steps() if s.name == "ireal"], now=NOW)
    assert [f.name for f in kept_files(conn, song.id)] == ["sheet.json", "sheet.txt"]


def test_the_ireal_step_asks_nothing_for_an_empty_library(conn, cfg):
    from helpers.ireal_site import FakeIReal

    from caracole.pipeline import default_steps

    site = FakeIReal()
    svc = Services(clients={"ireal": site.client(cfg.cache_dir, now=NOW)}, notifier=Outbox().notifier())
    steps = [s for s in default_steps() if s.name == "ireal"]
    run_pipeline(cfg, conn=conn, services=svc, steps=steps, now=NOW)
    assert site.requests == []


def test_megalobiz_follows_lrclib_and_gives_a_song_it_missed_timed_lyrics(conn, cfg):
    from conftest import add_song
    from helpers.megalobiz_site import FakeMegalobiz
    from test_lyrics_pending import FakeLrclib

    from caracole.lyrics import lyrics_from_json
    from caracole.pipeline import default_steps
    from caracole.songs import get_song

    names = [s.name for s in default_steps()]
    assert names.index("megalobiz") == names.index("lyrics") + 1
    song = add_song(conn, "Eagles", "Hotel California", duration_ms=391000)
    lrclib, site = FakeLrclib(), FakeMegalobiz([None])
    svc = Services(clients={"lrclib": lrclib.client(cfg.cache_dir), "megalobiz": site.client(cfg.cache_dir, now=NOW)},
                   notifier=Outbox().notifier())
    steps = [s for s in default_steps() if s.name in ("lyrics", "megalobiz")]
    report = run_pipeline(cfg, conn=conn, services=svc, steps=steps, now=NOW)
    assert report.ok and report.steps["lyrics"].startswith("0 found, 1 missing")
    assert report.steps["megalobiz"] == "1 found, 0 timed, 0 missing, 0 errors"
    stored = get_song(conn, song.id)
    assert stored.lyrics_status == "found" and lyrics_from_json(stored.lyrics_json).provider == "megalobiz"


def test_a_megalobiz_block_cools_it_down_and_marks_no_song(conn, cfg):
    from conftest import add_song
    from helpers.megalobiz_site import FakeMegalobiz

    from caracole.pipeline import default_steps
    from caracole.songs import get_song, update_song

    song = add_song(conn, "Eagles", "Hotel California")
    update_song(conn, song.id, lyrics_status="missing", lyrics_at="2026-10-01T00:00:00Z")
    site = FakeMegalobiz([None], failing={"search": 429})
    out = Outbox()
    svc = Services(clients={"megalobiz": site.client(cfg.cache_dir, now=NOW)}, notifier=out.notifier())
    steps = [s for s in default_steps() if s.name == "megalobiz"]
    report = run_pipeline(cfg, conn=conn, services=svc, steps=steps, now=NOW)
    assert report.ok and report.blocked == ["megalobiz"] and report.steps["megalobiz"].startswith("blocked")
    assert is_cooling(conn, "megalobiz", NOW + timedelta(hours=25))
    assert kv_get_json(conn, f"megalobiz:checked:{song.id}") is None
    assert get_song(conn, song.id).lyrics_status == "pending"  # no miss: back to pending, as after an error
    assert len(site.requests) == 1  # nothing after the block


def test_megalobiz_turned_off_is_skipped(conn, cfg):
    from dataclasses import replace

    from caracole.config import ProviderPolicy
    from caracole.pipeline import default_steps

    off = replace(cfg, providers={**cfg.providers, "megalobiz": ProviderPolicy(budget=60, delay=(0.5, 1.0),
                                                                            enabled=False)})
    steps = [s for s in default_steps() if s.name == "megalobiz"]
    report = run_pipeline(off, conn=conn, services=Services(clients={}, notifier=Outbox().notifier()), steps=steps,
                          now=NOW)
    assert report.steps["megalobiz"] == "skipped: megalobiz is off ([providers.megalobiz] enabled = false)"


def test_the_gametabs_step_keeps_a_tab_and_reads_game_pages_with_what_the_budget_leaves(conn, cfg):
    from conftest import add_song
    from helpers.gametabs_site import BASE, FakeGameTabs

    from caracole.gametabs_index import index_state
    from caracole.pipeline import default_steps

    add_song(conn, "Hollow Knight", "Resting Grounds")
    site = FakeGameTabs()
    svc = Services(clients={"gametabs": site.client(cfg.cache_dir, budget=11, now=NOW)}, notifier=Outbox().notifier())
    steps = [s for s in default_steps() if s.name == "gametabs"]
    report = run_pipeline(cfg, conn=conn, services=svc, steps=steps, now=NOW)
    # The sitemaps (7 requests), the song's two candidates, then your song's game's page first, and one more.
    assert site.requests[9:] == [f"{BASE}/tabs/hollow-knight", f"{BASE}/tabs/actraiser"]
    assert report.steps["gametabs"] == ("6 sitemaps indexed, 1 tried, 1 tab kept, 0 not on gametabs.net, 0 errors; "
                                        "game index: 2 pages read, 2 of 7 game pages (budget spent)")
    assert "gametabs.net: 1 game music tab kept, 2 game pages read." in report.summary().splitlines()
    assert index_state(conn).tabs == 11


def test_the_gametabs_step_asks_nothing_for_an_empty_library(conn, cfg):
    from helpers.gametabs_site import FakeGameTabs

    from caracole.pipeline import default_steps

    site = FakeGameTabs()
    svc = Services(clients={"gametabs": site.client(cfg.cache_dir, now=NOW)}, notifier=Outbox().notifier())
    steps = [s for s in default_steps() if s.name == "gametabs"]
    run_pipeline(cfg, conn=conn, services=svc, steps=steps, now=NOW)
    assert site.requests == []


def test_unreadable_overrides_stop_the_run_with_an_alert(conn, cfg):
    cfg.overrides_file.parent.mkdir(parents=True, exist_ok=True)
    cfg.overrides_file.write_text("[pins]\n", encoding="utf-8")
    calls, out = [], Outbox()
    report = run_pipeline(cfg, conn=conn, services=services(out), steps=[step("todo", calls=calls)], now=NOW)
    assert not report.ok and calls == []
    assert out.sent[-1][0] == "caracole run failed" and "pins" in out.sent[-1][1]


def test_unreadable_overrides_still_rewrite_the_todo_page_with_the_error_first(conn, cfg):
    # Two [artist_url] blocks pasted one after the other, as the page used to show them.
    from caracole.pipeline import default_steps

    cfg.overrides_file.parent.mkdir(parents=True, exist_ok=True)
    cfg.overrides_file.write_text(
        '[artist_url]\n"Joaquín Sabina" = "https://www.ultimate-guitar.com/artist/joaquin_sabina_1"\n\n'
        '[artist_url]\n"宋冬野" = "https://www.ultimate-guitar.com/artist/song_dongye_2"\n', encoding="utf-8")
    (cfg.library_dir / "_todo.md").write_text("# caracole to-do\n\n_Updated 2026-10-17 03:30 UTC_\n", encoding="utf-8")
    report = run_pipeline(cfg, conn=conn, services=services(Outbox()), steps=default_steps(), now=NOW)
    assert not report.ok and list(report.steps) == ["overrides"]
    page = todo_page(cfg)
    assert "_Updated 2026-10-18 03:30 UTC" in page
    setup = page.split("\n## ", 1)[1].split("\n## ", 1)[0]
    assert setup.startswith("Setup problems") and "Cannot declare ('artist_url',) twice" in setup


def test_an_overrides_file_that_isnt_utf8_stops_the_run_like_any_unreadable_one(conn, cfg):
    # Saved as Latin-1, it used to raise UnicodeDecodeError out of the run: no page, no alert.
    cfg.overrides_file.parent.mkdir(parents=True, exist_ok=True)
    cfg.overrides_file.write_bytes('[ignore]\nsongs = ["Maná - Rayando el Sol"]\n'.encode("latin-1"))
    calls, out = [], Outbox()
    report = run_pipeline(cfg, conn=conn, services=services(out), steps=[step("todo", calls=calls)], now=NOW)
    assert not report.ok and calls == [] and list(report.steps) == ["overrides"]
    assert out.sent[-1][0] == "caracole run failed" and "line 2 is not valid UTF-8" in out.sent[-1][1]
    setup = todo_page(cfg).split("\n## ", 1)[1].split("\n## ", 1)[0]
    assert setup.startswith("Setup problems") and "line 2 is not valid UTF-8 (save the file as UTF-8)" in setup


def test_run_command_exit_codes(tmp_path, monkeypatch):
    from typer.testing import CliRunner

    import caracole.pipeline as pipeline
    from caracole.cli import build_app

    cfgfile = tmp_path / "caracole.toml"
    cfgfile.write_text(f'state_dir = "{tmp_path / "state"}"\ncache_dir = "{tmp_path / "cache"}"\n'
                       f'library_dir = "{tmp_path / "lib"}"\n', encoding="utf-8")
    from caracole.report import Problem, StepResult, bug

    blocked = Problem("Ultimate Guitar blocked caracole (HTTP 429) during the fetch step, …")
    results = iter([
        RunReport(run_id="r", started="r", steps={"fetch": "blocked: ug: 429"}, blocked=["ug"],
                  results={"fetch": StepResult(problems=[blocked])}),
        RunReport(run_id="r", started="r", steps={"lyrics": "budget spent (lrclib)"},
                  results={"lyrics": StepResult(spent=["lrclib"])}),
        RunReport(run_id="r", started="r", steps={"match": "failed: RuntimeError: boom"}, errors=["match: boom"],
                  results={"match": StepResult(problems=[bug(RuntimeError("boom"), "match")])}),
    ])
    monkeypatch.setattr(pipeline, "run_pipeline", lambda cfg, **kw: next(results))
    block = CliRunner().invoke(build_app(), ["--config", str(cfgfile), "run"])
    assert block.exit_code == 0 and blocked.text in block.stdout  # a block is no failure
    spent = CliRunner().invoke(build_app(), ["--config", str(cfgfile), "run"])
    assert spent.exit_code == 0  # nor is a spent budget
    bad = CliRunner().invoke(build_app(), ["--config", str(cfgfile), "run"])
    assert bad.exit_code == 1 and "The match step failed: RuntimeError: boom." in bad.stdout  # a bug is


def test_a_run_re_keys_the_songs_before_the_sync_reads_wanted_txt(conn, cfg):
    # After an upgrade that changed a line's key, the sync must find its first-seen time under
    # the new key; read under none, it would be the run's, and the song would jump the queue.
    import json

    from caracole.db import kv_delete, kv_set
    from caracole.pipeline import default_steps
    from caracole.songs import KEY_VERSION_KV, list_songs
    from caracole.wanted import FIRST_SEEN_KEY

    old_key, september = "soda-stereo/persiana-americana-en-vivo", "2026-09-01T00:00:00Z"
    conn.execute(
        "INSERT INTO songs (key, artist, title, artists, source_ids, added_at, created_at, "
        "updated_at) VALUES (?, 'Soda Stereo', 'Persiana Americana - En Vivo', ?, ?, ?, ?, ?)",
        (old_key, json.dumps(["Soda Stereo"]), json.dumps({"wanted": [old_key]}), september,
         september, september),
    )
    kv_set(conn, FIRST_SEEN_KEY + old_key, september)
    kv_delete(conn, KEY_VERSION_KV)
    cfg.wanted_file.parent.mkdir(parents=True, exist_ok=True)
    cfg.wanted_file.write_text("Soda Stereo - Persiana Americana - En Vivo\n", encoding="utf-8")
    sync = [s for s in default_steps() if s.name == "sync"]

    run_pipeline(cfg, conn=conn, services=services(Outbox()), steps=sync, now=NOW)

    [song] = list_songs(conn)
    assert (song.key, song.added_at) == ("soda-stereo/persiana-americana", september)


# --- one caracole at a time ---------------------------------------------------------------


def lock_is_free(cfg) -> bool:
    """Whether another process could take caracole's lock now."""
    import fcntl
    import os

    path = cfg.state_dir / "caracole.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_CREAT)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    finally:
        os.close(fd)
    return True


def test_the_runs_clients_keep_the_pause_after_another_caracoles_last_request(conn, cfg, monkeypatch):
    # A `caracole-admin fetch` asked UG 3 s ago: the run's first UG request waits out UG's pause.
    from caracole.commands import _common
    from caracole.pipeline import make_services

    slept = []
    monkeypatch.setattr(_common, "sleep", slept.append)
    at = (datetime.now(UTC) - timedelta(seconds=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    conn.execute(
        "INSERT INTO events (run, at, provider, url, status, decision) VALUES (?, ?, ?, ?, ?, ?)",
        ("earlier", at, "ug", "https://tabs.ultimate-guitar.com/tab/1", 200, "ok"),
    )
    made = make_services(cfg, conn, "2026-10-18T03:30:00Z")
    made.close()  # UG's directory's client too: each holds caracole's lock until closed
    pause = sum(slept)  # in slices, each a chance to hand the lock to a lookup
    low, high = cfg.provider("ug").delay
    assert low - 4 <= pause <= high - 3


def test_a_run_makes_no_client_for_the_services_a_link_shared_to_the_phone_is_read_from(conn, cfg):
    # Apple's catalogue, Spotify's, TIDAL's and YouTube's oEmbed are the phone's alone (config.SHARE_PROVIDERS): no
    # run asks them, so none gets a client, whatever their switches say.
    from caracole.config import SHARE_PROVIDERS
    from caracole.pipeline import make_services

    made = make_services(cfg, conn, "2026-10-18T03:30:00Z")
    made.close()  # UG's directory's client too: each holds caracole's lock until closed
    assert not set(SHARE_PROVIDERS) & set(made.clients)
    assert not set(SHARE_PROVIDERS) & set(PROVIDERS)


def test_a_run_lets_go_of_the_lock_its_clients_held(conn, cfg):
    # Its own clients hold caracole's lock; once the run is over, another caracole may go on.
    report = run_pipeline(cfg, conn=conn, steps=[step("todo")], now=NOW)
    assert report.ok
    assert lock_is_free(cfg)


def test_the_fetch_step_can_read_overrides_toml_again_after_a_lookup(conn, cfg, monkeypatch):
    # A lookup that the run let go first may pin a tab: the fetch reads the file again then.
    from caracole.overrides import Overrides
    from caracole.pipeline import StepContext, _fetch
    from caracole.ug import fetch as ug_fetch

    seen = []
    monkeypatch.setattr(ug_fetch, "fetch_songs", lambda ctx, songs, **kw: seen.append(ctx) or ug_fetch.FetchStats())
    cfg.overrides_file.parent.mkdir(parents=True, exist_ok=True)
    cfg.overrides_file.write_text('[pin]\n"Radiohead - Creep" = ["https://tabs.ultimate-guitar.com/tab/1"]\n',
                                  encoding="utf-8")
    ctx = StepContext(cfg=cfg, conn=conn, overrides=Overrides(), now=NOW, run_id="r", services=services(Outbox()),
                      report=RunReport(run_id="r", started="r"))
    _fetch(ctx)
    [fctx] = seen
    assert fctx.overrides == Overrides() and list(fctx.reload_overrides().pin.values()) == [(1,)]


def test_default_match_step_skips_while_the_index_is_empty(conn, cfg):
    from caracole.pipeline import _match, StepContext
    from caracole.overrides import Overrides
    from conftest import add_song

    add_song(conn, "Radiohead", "Creep")
    out = Outbox()
    ctx = StepContext(cfg=cfg, conn=conn, overrides=Overrides(), now=NOW, run_id="r", services=services(out),
                      report=RunReport(run_id="r", started="r"))
    assert _match(ctx).status.startswith("skipped: the index is empty")
    assert conn.execute("SELECT match_decision FROM songs").fetchone()[0] is None


def test_default_match_step_waits_for_an_index_a_build_left_half_done(conn, cfg):
    # A build stopped part-way (a block, the budget, Ctrl-C) indexed one sitemap: Radiohead's tabs are in
    # one it never read. Creep must not become not_found, and the stored decision stays as it is.
    from conftest import add_song

    from caracole.overrides import Overrides
    from caracole.pipeline import StepContext, _match
    from caracole.songs import get_song, update_song
    from caracole.ug.index import upsert_rows

    upsert_rows(conn, [(1001, "oasis", "wonderwall", "chords", "oasis/wonderwall-chords-1001")], "1", NOW)
    creep = add_song(conn, "Radiohead", "Creep")
    wall = add_song(conn, "Oasis", "Wonderwall")
    update_song(conn, wall.id, match_decision="accept", match_step="exact", match_artist_key="oasis",
                match_song_key="wonderwall", match_score=100.0)
    ctx = StepContext(cfg=cfg, conn=conn, overrides=Overrides(), now=NOW, run_id="r", services=services(Outbox()),
                      report=RunReport(run_id="r", started="r"))
    summary = _match(ctx).status
    assert get_song(conn, creep.id).match_decision is None, summary
    assert summary.startswith("skipped: the index is incomplete")
    assert get_song(conn, wall.id).match_decision == "accept"


def test_default_index_step_counts_the_songs_its_refresh_marked(conn, cfg, monkeypatch):
    # The refresh flags the songs as it stores each sitemap; the step counts them from its stats, flagging none again.
    from caracole.overrides import Overrides
    from caracole.pipeline import StepContext, _index
    from caracole.ug import index as ug_index

    ug_index.upsert_rows(conn, [(1001, "oasis", "wonderwall", "chords", "oasis/wonderwall-chords-1001")], "1", NOW)

    def marked_again(conn_, tab_ids):
        raise AssertionError("the refresh marked these songs already")

    monkeypatch.setattr(ug_index, "mark_dirty_for_new", marked_again)
    monkeypatch.setattr(ug_index, "refresh_index", lambda conn_, client, now: ug_index.IndexStats(
        sitemaps_fetched=1, sitemaps_unchanged=1, rows=3, new_tab_ids=(3001, 3002), parsed=("last",),
        songs_marked=frozenset({7})))
    ctx = StepContext(cfg=cfg, conn=conn, overrides=Overrides(), now=NOW, run_id="r", services=services(Outbox()),
                      report=RunReport(run_id="r", started="r"))
    result = _index(ctx)
    assert (result.done, result.status) == (["2 new tabs", "1 song to fetch again"], "2 new tabs, 1 songs to refetch")


def keep_sheet_before_lyrics(conn, cfg, song, content):
    """A UG sheet kept while the song's lyrics were pending: sheet.txt and sheet.json, no coverage."""
    import json

    from caracole.library import keep_file
    from caracole.ug.page import strip_markup
    from caracole.versions import upsert_version

    url = "https://tabs.ultimate-guitar.com/tab/soda-stereo/persiana-americana-chords-101"
    vid = upsert_version(conn, provider="ug", tab_id="101", song_id=song.id, slot="sheet", kind="chords",
                         rating=4.5, votes=20, version=1, label=None, url=url, raw={"id": 101},
                         now="2026-10-01T00:00:00Z")
    files = {"sheet.txt": strip_markup(content), "sheet.json": json.dumps({"content": content, "url": url})}
    for name, text in files.items():
        keep_file(conn, cfg.library_dir, song=song, version_id=vid, name=name, data=text.encode(), rank=1)
    return vid


def test_default_fetch_step_scores_sheets_kept_before_their_lyrics(conn, cfg):
    # The lyrics step has since found the song's lyrics: the sheet covers half of them.
    from conftest import add_song

    from caracole.lyrics import Lyrics
    from caracole.pipeline import default_steps
    from caracole.songs import update_song
    from caracole.versions import get_version

    song = add_song(conn, "Soda Stereo", "Persiana Americana")
    content = "[Verso]\n[ch]Am[/ch]      [ch]F[/ch]\nwalking down the river road tonight\n"
    vid = keep_sheet_before_lyrics(conn, cfg, song, content)
    plain = "walking down the river road tonight\ncounting every lantern on the shore\n"
    lyrics = Lyrics(plain=plain, synced=None, instrumental=False, duration=None, lrclib_id=1)
    update_song(conn, song.id, status="found", lyrics_status="found", lyrics_json=lyrics.to_json())
    out = Outbox()
    steps = [s for s in default_steps() if s.name in ("fetch", "todo")]

    report = run_pipeline(cfg, conn=conn, services=services(out), steps=steps, now=NOW)

    assert report.steps["fetch"] == "0 songs done, 0 failed, 1 kept sheet rescored"
    assert get_version(conn, vid).coverage == 0.5
    todo = (cfg.library_dir / "_todo.md").read_text(encoding="utf-8")
    assert "**Soda Stereo - Persiana Americana**: 50% of the lyrics" in todo


def test_default_lacuerda_step_passes_overrides_and_reports_errors(conn, cfg, monkeypatch):
    import caracole.lacuerda_fetch as lf
    from caracole.overrides import Overrides
    from caracole.pipeline import StepContext, _lacuerda

    seen = {}

    def fake(conn_, client, library_dir, rank, now, *, overrides=None, reload_overrides=None):
        seen["overrides"] = overrides
        return lf.LaCuerdaStats(tried=2, kept=1, missing=0, errors=1, budget_exhausted=False)

    monkeypatch.setattr(lf, "lacuerda_sheets", fake)
    monkeypatch.setattr(li, "index_pass", lambda conn_, client, now: li.IndexStats())
    o = Overrides(block=frozenset({1}))
    out = Outbox()
    ctx = StepContext(cfg=cfg, conn=conn, overrides=o, now=NOW, run_id="r", services=services(out),
                      report=RunReport(run_id="r", started="r"))
    summary = _lacuerda(ctx).status
    assert seen["overrides"] is o
    assert "1 error" in summary
    assert get_state(conn, "lacuerda").last_error is not None


def lacuerda_step(conn, cfg, monkeypatch, sheets, index, *, songs=True, popular=None):
    """The default lacuerda step with its three passes faked, for a library with a song (or none): what it
    returns, and the passes it made."""
    from conftest import add_song

    import caracole.lacuerda_fetch as lf
    from caracole.overrides import Overrides
    from caracole.pipeline import StepContext, _lacuerda

    made = []

    def fake_sheets(*args, **kwargs):
        made.append("sheets")
        return sheets

    def fake_index(conn_, client, now):
        made.append("index")
        assert (client, now) == (ctx.services.client("lacuerda"), NOW)  # the sheets' client: one budget
        return index

    def fake_popular(conn_, client, now):
        made.append("popular")
        assert (client, now) == (ctx.services.client("lacuerda"), NOW)  # the same client: one budget
        return popular or lf.PopularStats()

    monkeypatch.setattr(lf, "lacuerda_sheets", fake_sheets)
    monkeypatch.setattr(li, "index_pass", fake_index)
    monkeypatch.setattr(lf, "popular_pages", fake_popular)
    if songs:
        add_song(conn, "Radiohead", "Creep")
    ctx = StepContext(cfg=cfg, conn=conn, overrides=Overrides(), now=NOW, run_id="r", services=services(Outbox()),
                      report=RunReport(run_id="r", started="r"))
    return _lacuerda(ctx), made


def test_the_lacuerda_step_reads_the_artist_listings_with_what_the_sheets_left_of_the_budget(conn, cfg, monkeypatch):
    import caracole.lacuerda_fetch as lf

    li.store_artists(conn, "tabs/e/index0.html", [LCArtist("estopa", "Estopa", 159)])
    result, made = lacuerda_step(conn, cfg, monkeypatch, lf.LaCuerdaStats(tried=1, kept=1), li.IndexStats(pages=3))
    assert made == ["sheets", "index", "popular"]
    assert result.done == ["1 sheet kept", "3 pages of artists read"]
    assert result.status == ("1 tried, 1 sheet kept, 0 not on LaCuerda, 0 errors; "
                             "artist index: 3 pages read, 1 artist, 0 songs")
    assert result.spent == [] and result.problems == []


def test_the_lacuerda_step_leaves_the_listings_when_the_sheets_spent_the_budget(conn, cfg, monkeypatch):
    import caracole.lacuerda_fetch as lf

    result, made = lacuerda_step(conn, cfg, monkeypatch, lf.LaCuerdaStats(tried=3, budget_exhausted=True),
                                 li.IndexStats(pages=3))
    assert made == ["sheets"]
    assert result.spent == ["lacuerda"]
    assert result.status.endswith("artist index: 0 pages read, 0 artists, 0 songs (budget spent)")


def test_the_lacuerda_step_reads_popular_artists_pages_with_what_the_sheets_and_listings_left(conn, cfg, monkeypatch):
    import caracole.lacuerda_fetch as lf

    result, made = lacuerda_step(conn, cfg, monkeypatch, lf.LaCuerdaStats(tried=1), li.IndexStats(),
                                 popular=lf.PopularStats(read=4, errors=1))
    assert made == ["sheets", "index", "popular"]
    assert result.done == ["4 popular artist pages read"]
    assert result.status.endswith("artist index: 0 pages read, 0 artists, 0 songs; 4 popular artist pages read, "
                                  "1 error")
    # The listings spent the budget: no popular page tonight.
    _, made = lacuerda_step(conn, cfg, monkeypatch, lf.LaCuerdaStats(), li.IndexStats(budget_exhausted=True))
    assert made == ["sheets", "index"]


def test_the_lacuerda_step_reads_no_listing_for_an_empty_library(conn, cfg, monkeypatch):
    import caracole.lacuerda_fetch as lf

    result, made = lacuerda_step(conn, cfg, monkeypatch, lf.LaCuerdaStats(), li.IndexStats(pages=3), songs=False)
    assert made == ["sheets"] and result.done == []


def test_the_lacuerda_step_says_when_the_listings_spent_the_budget_or_failed(conn, cfg, monkeypatch):
    import caracole.lacuerda_fetch as lf

    result, _ = lacuerda_step(conn, cfg, monkeypatch, lf.LaCuerdaStats(), li.IndexStats(pages=1, budget_exhausted=True))
    assert (result.done, result.spent) == (["1 page of artists read"], ["lacuerda"])
    result, _ = lacuerda_step(conn, cfg, monkeypatch, lf.LaCuerdaStats(), li.IndexStats(errors=1))
    assert [p.text for p in result.problems] == [
        "LaCuerda's artist listings couldn't be read this run; they are asked for again on the next run, "
        "and the log says why."]
    assert get_state(conn, "lacuerda").last_error == "its artist listings couldn't be read this run"


def test_default_scan_step_says_how_many_links_the_inbox_refused(conn, cfg, tmp_path):
    # As `caracole scan` does: a link in place of _inbox/, or in it, is never read, and the run says so.
    from caracole.overrides import Overrides
    from caracole.pipeline import StepContext, _scan

    ctx = StepContext(cfg=cfg, conn=conn, overrides=Overrides(), now=NOW, run_id="r", services=services(Outbox()),
                      report=RunReport(run_id="r", started="r"))
    assert _scan(ctx).status == "0 purchases linked, 0 Guitar Pro files filed"
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "Soda Stereo - Signos.gp5").write_bytes(b"GP")
    cfg.library_dir.mkdir(parents=True)
    (cfg.library_dir / "_inbox").symlink_to(elsewhere)
    assert _scan(ctx).status == "0 purchases linked, 0 Guitar Pro files filed, 1 symbolic link refused"
    (cfg.library_dir / "_inbox").unlink()
    (cfg.library_dir / "_inbox").mkdir()
    for name in ("a.gp5", "b.gp5"):
        (cfg.library_dir / "_inbox" / name).symlink_to(elsewhere / "Soda Stereo - Signos.gp5")
    assert _scan(ctx).status == "0 purchases linked, 0 Guitar Pro files filed, 2 symbolic links refused"


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads files it has no permission for")
def test_the_scan_step_names_an_inbox_file_it_couldnt_read_and_doesnt_fail(conn, cfg):
    from caracole.overrides import Overrides
    from caracole.pipeline import StepContext, _scan

    ctx = StepContext(cfg=cfg, conn=conn, overrides=Overrides(), now=NOW, run_id="r", services=services(Outbox()),
                      report=RunReport(run_id="r", started="r"))
    inbox = cfg.library_dir / "_inbox"
    inbox.mkdir(parents=True)
    locked = inbox / "A download.gp5"
    locked.write_bytes(b"GP")
    locked.chmod(0)
    try:
        result = _scan(ctx)
    finally:
        locked.chmod(0o644)
    assert result.status == "0 purchases linked, 0 Guitar Pro files filed, 1 unreadable"
    assert [p.text for p in result.problems] == [
        "Left in _inbox: A download.gp5 (can't read it: Permission denied)."]


@pytest.mark.skipif(os.geteuid() == 0, reason="root writes into read-only folders")
def test_the_scan_step_counts_a_file_filed_but_not_taken_out_of_the_inbox_apart(conn, cfg):
    from caracole.overrides import Overrides
    from caracole.pipeline import StepContext, _scan
    from conftest import add_song

    add_song(conn, "Soda Stereo", "Signos")
    ctx = StepContext(cfg=cfg, conn=conn, overrides=Overrides(), now=NOW, run_id="r", services=services(Outbox()),
                      report=RunReport(run_id="r", started="r"))
    inbox = cfg.library_dir / "_inbox"
    inbox.mkdir(parents=True)
    (inbox / "Soda Stereo - Signos.gp5").write_bytes(b"GP")
    inbox.chmod(0o555)
    try:
        result = _scan(ctx)
    finally:
        inbox.chmod(0o755)
    assert result.status == "0 purchases linked, 1 Guitar Pro files filed, 1 not taken out of _inbox"
    assert [p.text for p in result.problems] == [
        "Left in _inbox: Soda Stereo - Signos.gp5 (filed, but caracole can't take it out of _inbox: "
        "Permission denied)."]


def test_the_scan_step_keeps_a_songs_own_audio_file_and_lets_go_of_one_no_song_names(conn, cfg):
    # audio_store.py's files: a purchase the scan finds never takes an upload's place, and tidy deletes the rest.
    from conftest import add_song
    from helpers.audio_files import given, write

    from caracole.overrides import Overrides
    from caracole.pipeline import StepContext, _scan
    from caracole.songs import get_song

    song = add_song(conn, "Radiohead", "Creep", duration_ms=None)
    gone = add_song(conn, "Oasis", "Wonderwall", duration_ms=None)
    mine = given(conn, cfg.state_dir, song, "FLAC")
    left = given(conn, cfg.state_dir, gone, "MP3")
    conn.execute("DELETE FROM songs WHERE id = ?", (gone.id,))  # a song merged into another, say
    write(cfg.music_dir / "Radiohead - Creep.wav", "WAV", artist="Radiohead", title="Creep")
    ctx = StepContext(cfg=cfg, conn=conn, overrides=Overrides(), now=NOW, run_id="r", services=services(Outbox()),
                      report=RunReport(run_id="r", started="r"))
    _scan(ctx)
    assert get_song(conn, song.id).audio_path == str(mine) and mine.exists()
    assert not left.exists()


def test_fetch_summary_counts_settled_sheets(conn, cfg, monkeypatch):
    import caracole.ug.fetch as fetch
    from caracole.overrides import Overrides
    from caracole.pipeline import StepContext, _fetch

    monkeypatch.setattr(fetch, "songs_to_fetch", lambda *a, **k: [])
    monkeypatch.setattr(fetch, "rescore_kept_sheets", lambda *a, **k: 0)
    monkeypatch.setattr(fetch, "fetch_songs", lambda *a, **k: fetch.FetchStats(
        songs_done=1, songs_failed=0, budget_exhausted=True, sheets_done=2))
    ctx = StepContext(cfg=cfg, conn=conn, overrides=Overrides(), now=NOW, run_id="r", services=services(Outbox()),
                      report=RunReport(run_id="r", started="r"))
    result = _fetch(ctx)
    assert result.status == "2 sheets settled, 1 song done, 0 failed (budget spent)"
    assert (result.title, result.done, result.spent) == ("Ultimate Guitar", ["2 sheets settled", "1 song done"],
                                                         ["ug"])


def shared_folder(conn):
    """What keep_file raises for the second of two songs whose names make one folder."""
    from conftest import add_song

    from caracole.library import SharedFolder

    return SharedFolder(add_song(conn, "Rodrigo", "Concierto, part two"), add_song(conn, "Rodrigo", "Concierto, part one"),
                        "sheet.txt")


SHARED = ("Rodrigo - Concierto, part two's sheet.txt isn't kept: Rodrigo - Concierto, part one shares its folder "
          "(their names make one), and its sheet.txt is there. Nothing written over it. The song waits for a folder "
          "of its own: remove one of the two (caracole remove), then ask again under a shorter title.")


def test_the_fetch_and_lacuerda_steps_say_which_song_waits_for_a_folder_another_songs_name_makes(
        conn, cfg, monkeypatch):
    import caracole.lacuerda_fetch as lf
    import caracole.ug.fetch as fetch
    from caracole.overrides import Overrides
    from caracole.pipeline import StepContext, _fetch

    shared = shared_folder(conn)
    monkeypatch.setattr(fetch, "songs_to_fetch", lambda *a, **k: [])
    monkeypatch.setattr(fetch, "rescore_kept_sheets", lambda *a, **k: 0)
    monkeypatch.setattr(fetch, "fetch_songs", lambda *a, **k: fetch.FetchStats(songs_done=1, shared=[shared]))
    ctx = StepContext(cfg=cfg, conn=conn, overrides=Overrides(), now=NOW, run_id="r", services=services(Outbox()),
                      report=RunReport(run_id="r", started="r"))
    assert [p.text for p in _fetch(ctx).problems] == [SHARED]
    result, _ = lacuerda_step(conn, cfg, monkeypatch, lf.LaCuerdaStats(tried=1, shared=[shared]), li.IndexStats())
    assert [p.text for p in result.problems] == [SHARED]


def test_the_default_steps_say_in_the_summary_what_they_did_and_leave_out_the_zeros(conn, cfg):
    from conftest import add_song

    from caracole.pipeline import default_steps

    cfg.library_dir.mkdir(parents=True, exist_ok=True)
    cfg.wanted_file.write_text("Soda Stereo - Persiana Americana\n", encoding="utf-8")
    add_song(conn, "Radiohead", "Creep")
    steps = [s for s in default_steps() if s.name in ("sync", "index", "match", "scan", "render", "todo")]
    report = run_pipeline(cfg, conn=conn, services=services(Outbox()), steps=steps, now=NOW)
    lines = report.summary().splitlines()
    assert lines[:2] == ["First, build the index once: caracole index build (about 4 minutes).",
                         "Until then, no song is matched or looked for on Ultimate Guitar."]
    assert "Songs: 1 in wanted.txt, 1 new." in lines
    assert not [line for line in lines if " 0 " in line or line.startswith(("Matching", "PDFs", "Music"))]
    assert sum("caracole index build" in line for line in lines) == 1  # said once, though two steps wait for it
    assert f"1 thing on your to-do page needs you: {cfg.library_dir / '_todo.md'}" in lines


# --- provider health on the to-do page ------------------------------------------------------


def todo_page(cfg):
    return (cfg.library_dir / "_todo.md").read_text(encoding="utf-8")


def todo_step():
    from caracole.pipeline import default_steps

    return [s for s in default_steps() if s.name == "todo"]


def test_todo_page_counts_this_runs_requests_as_the_last_success(conn, cfg):
    # The page is written before the run ends; a first run must not say "never" after 80 good requests.
    run_pipeline(cfg, conn=conn, services=services(Outbox(), ug=60, lrclib=10, megalobiz=6, lacuerda=5, gtptabs=3,
                                                   harptabs=1, gametabs=4, ireal=2),
                 steps=todo_step(), now=NOW)
    page = todo_page(cfg)
    assert "| ug | OK | 2026-10-18 03:30 UTC |  | 60 |" in page
    assert "| lrclib | OK | 2026-10-18 03:30 UTC |  | 10 |" in page
    assert "| megalobiz | OK | 2026-10-18 03:30 UTC |  | 6 |" in page
    assert "| gtptabs | OK | 2026-10-18 03:30 UTC |  | 3 |" in page
    assert "| harptabs | OK | 2026-10-18 03:30 UTC |  | 1 |" in page
    assert "| gametabs | OK | 2026-10-18 03:30 UTC |  | 4 |" in page
    assert "| ireal | OK | 2026-10-18 03:30 UTC |  | 2 |" in page
    rows = [line for line in page.split("## Provider health", 1)[1].splitlines() if line.startswith("| ")]
    # Every provider this run asked; YouTube and its image host, which need auto-chords and its models, are off here,
    # never used.
    assert [row.split(" |")[0] for row in rows if "never" in row] == ["| azlyrics", "| youtube", "| ytimg"]
    assert "| youtube | off: " in page and "| ytimg | off: " in page


def health_row(cfg, provider):
    return next(line for line in todo_page(cfg).splitlines() if line.startswith(f"| {provider} |"))


def test_ug_fetch_errors_reach_provider_health_and_an_all_error_run_is_no_success(conn, cfg):
    # Every UG request answers 502, so the fetch fails every song: an error for the page, and no success.
    from conftest import add_song

    from caracole.config import ProviderPolicy
    from caracole.health import EventLog
    from caracole.http import PoliteClient
    from caracole.pipeline import default_steps
    from caracole.songs import update_song

    for n in range(5):
        conn.execute(
            "INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen, path) "
            "VALUES (?, 'radiohead', ?, 'chords', '1', 'x', ?)",
            (100 + n, f"song-{n}", f"radiohead/song-{n}-chords-{100 + n}"),
        )
        s = add_song(conn, "Radiohead", f"Song {n}")
        update_song(conn, s.id, match_decision="accept", match_step="exact", match_artist_key="radiohead",
                    match_song_key=f"song-{n}")
    ug = PoliteClient("ug", ProviderPolicy(budget=60, delay=(0.0, 0.0)), cfg.cache_dir, user_agent="caracole-test",
                      transport=httpx.MockTransport(lambda request: httpx.Response(502, text="bad gateway")),
                      sleep=lambda s: None, on_event=EventLog(conn, "2026-10-18T03:30:00Z"))
    svc = Services(clients={"ug": ug, "lrclib": FakeClient(), "lacuerda": FakeClient()}, notifier=Outbox().notifier())
    steps = [s for s in default_steps() if s.name in ("fetch", "todo")]

    report = run_pipeline(cfg, conn=conn, services=svc, steps=steps, now=NOW)

    assert report.steps["fetch"] == "0 songs done, 5 failed"
    state = get_state(conn, "ug")
    assert state.last_error == "5 songs failed this run" and state.last_error_at == NOW
    assert state.last_ok is None
    row = health_row(cfg, "ug")
    assert row.startswith("| ug | errors | never | 5 songs failed this run (2026-10-18 03:30 UTC) |"), row


def test_a_run_with_some_good_answers_still_counts_as_a_success(conn, cfg):
    # One 502 among good answers: the provider works, and its error is shown beside the success.
    from caracole.health import EventLog
    from caracole.http import Event

    log = EventLog(conn, "2026-10-18T03:30:00Z")
    log(Event("ug", "https://tabs.ultimate-guitar.com/tab/1", 200, "ok"))
    log(Event("ug", "https://tabs.ultimate-guitar.com/tab/2", 502, "error", "HTTP 502"))
    steps = [step("fetch", provider="ug", result=ProviderError("ug", "u", 502, "HTTP 502")), *todo_step()]
    run_pipeline(cfg, conn=conn, services=services(Outbox(), ug=2), steps=steps, now=NOW)
    assert get_state(conn, "ug").last_ok == NOW
    row = health_row(cfg, "ug")
    assert row.startswith("| ug | OK | 2026-10-18 03:30 UTC | ug: 502: u: HTTP 502"), row


# --- the youtube step ---------------------------------------------------------------------------


def youtube_cfg(cfg, tmp_path, monkeypatch):
    """A caracole with auto-chords (its packages taken to be there), its model files and a fake yt-dlp."""
    from helpers.fake_ytdlp import route_on

    return route_on(cfg, tmp_path, monkeypatch)


def youtube_step():
    from caracole.pipeline import default_steps

    return [s for s in default_steps() if s.name == "youtube"]


def test_the_youtube_step_comes_after_the_sites_and_before_the_pdfs():
    from caracole.pipeline import default_steps

    names = [s.name for s in default_steps()]
    assert names.index("gametabs") < names.index("youtube") < names.index("render")
    assert {s.name: s.provider for s in default_steps()}["youtube"] == "youtube"


def test_without_auto_chords_the_youtube_step_asks_nothing_and_gets_no_runner(conn, cfg, tmp_path, monkeypatch):
    # The default package has no torch: a download nothing can make chords of is no use.
    import dataclasses

    from helpers.fake_ytdlp import route_on

    import caracole.youtube_fetch as yf
    from caracole.pipeline import make_services

    plain, fake = route_on(cfg, tmp_path, monkeypatch)
    monkeypatch.setattr(yf, "autochords_missing", lambda: ["torch", "librosa", "beat_this"])
    plain = dataclasses.replace(plain, ytdlp_bin=fake.bin)
    made = make_services(plain, conn, "2026-10-19T03:30:00Z")
    try:
        assert "youtube" not in made.clients
    finally:
        made.close()
    report = run_pipeline(plain, conn=conn, services=services(Outbox()), steps=youtube_step(), now=NOW)
    assert report.ok and report.steps["youtube"].startswith("skipped: built without auto-chords")
    assert fake.argvs() == [] and "YouTube" not in report.summary()


def test_with_auto_chords_the_run_makes_a_yt_dlp_runner_that_holds_the_lock(conn, cfg, tmp_path, monkeypatch):
    from caracole.commands import _common
    from caracole.pipeline import make_services

    ycfg, _ = youtube_cfg(cfg, tmp_path, monkeypatch)
    made = make_services(ycfg, conn, "2026-10-19T03:30:00Z")
    lock = ycfg.state_dir / _common.LOCK_NAME
    try:
        assert set(made.clients) == {"ug", "lrclib", "megalobiz", "azlyrics", "lacuerda", "gtptabs", "harptabs",
                                     "gametabs", "ireal", "youtube"}
        assert made.clients["youtube"].policy.budget == ycfg.providers["youtube"].budget
        assert lock in _common._held
    finally:
        made.close()
    assert lock not in _common._held


def test_youtube_turned_off_is_skipped(conn, cfg, tmp_path, monkeypatch):
    import dataclasses

    from caracole.config import ProviderPolicy

    ycfg, fake = youtube_cfg(cfg, tmp_path, monkeypatch)
    off = dataclasses.replace(ycfg, providers={**ycfg.providers, "youtube": ProviderPolicy(6, (3.75, 7.5), False)})
    report = run_pipeline(off, conn=conn, services=services(Outbox()), steps=youtube_step(), now=NOW)
    assert report.steps["youtube"] == "skipped: youtube is off ([providers.youtube] enabled = false)"
    assert fake.argvs() == []


def youtube_run(conn, ycfg, fake, *, budget=6, notifier=None):
    from caracole.config import ProviderPolicy
    from caracole.health import EventLog
    from caracole.youtube import YtDlp

    yt = YtDlp(fake.bin, ProviderPolicy(budget, (0.0, 0.0)), ycfg.cache_dir, sleep=lambda s: None,
               on_event=EventLog(conn, "2026-10-18T03:30:00Z"))
    svc = Services(clients={"youtube": yt}, notifier=notifier or Outbox().notifier())
    return run_pipeline(ycfg, conn=conn, services=svc, steps=youtube_step(), now=NOW)


@pytest.mark.slow
def test_the_youtube_step_says_what_it_downloaded_and_counts_its_runs(conn, cfg, tmp_path, monkeypatch):
    from conftest import add_song
    from helpers.fake_ytdlp import entry

    from caracole.songs import update_song

    ycfg, fake = youtube_cfg(cfg, tmp_path, monkeypatch)
    for title in ("Creep", "Airbag"):
        update_song(conn, add_song(conn, "Radiohead", title, duration_ms=239000).id, match_decision="not_found")
    fake.search("Radiohead Creep", entry("XFkzRNyygfk", "Creep", "Radiohead - Topic", 239))
    fake.video("XFkzRNyygfk", "Creep", "Radiohead - Topic", 239)
    report = youtube_run(conn, ycfg, fake)
    assert report.ok and report.steps["youtube"] == "2 tried, 1 downloaded, 1 not on YouTube, 0 unavailable, 0 errors"
    lines = report.summary().splitlines()
    assert "YouTube: 1 song downloaded, 1 song not there." in lines
    assert any("YouTube 3 of 6" in line for line in lines)
    assert get_state(conn, "youtube").last_ok == NOW


@pytest.mark.slow
def test_youtube_errors_leave_their_songs_for_the_next_run(conn, cfg, tmp_path, monkeypatch):
    from conftest import add_song

    from caracole.songs import update_song

    ycfg, fake = youtube_cfg(cfg, tmp_path, monkeypatch)
    update_song(conn, add_song(conn, "Radiohead", "Creep").id, match_decision="not_found")
    fake.search("Radiohead Creep", stderr="ERROR: Unable to download API page: HTTP Error 503: Service Unavailable",
                exit=1)
    report = youtube_run(conn, ycfg, fake)
    assert report.ok and report.steps["youtube"].endswith("1 error")
    assert ("YouTube didn't answer (HTTP 503), so 1 song will be looked for on YouTube again on the next run."
            in report.summary().splitlines())
    assert get_state(conn, "youtube").last_error == "1 song failed this run"


@pytest.mark.slow
def test_a_youtube_bot_check_cools_it_down_with_one_alert_and_marks_no_song(conn, cfg, tmp_path, monkeypatch):
    from conftest import add_song

    from caracole.songs import update_song

    ycfg, fake = youtube_cfg(cfg, tmp_path, monkeypatch)
    song = add_song(conn, "Radiohead", "Creep")
    update_song(conn, song.id, match_decision="not_found")
    fake.search("Radiohead Creep", stderr="ERROR: [youtube] Sign in to confirm you’re not a bot.", exit=1)
    out = Outbox()
    report = youtube_run(conn, ycfg, fake, notifier=out.notifier())
    assert report.ok and report.blocked == ["youtube"] and report.steps["youtube"].startswith("blocked")
    assert is_cooling(conn, "youtube", NOW + timedelta(hours=25))
    assert [title for title, _ in out.sent].count("caracole: YouTube blocked") == 1
    assert kv_get_json(conn, f"youtube:{song.id}") is None
    again = youtube_run(conn, ycfg, fake)
    assert again.steps["youtube"].startswith("skipped: youtube cooling down until")
    assert len(fake.argvs()) == 1


def test_azlyrics_follows_megalobiz_and_gives_a_song_both_missed_plain_lyrics(conn, cfg):
    from conftest import add_song
    from helpers.azlyrics_site import ARTIST, SONG, FakeAzLyrics
    from helpers.megalobiz_site import FakeMegalobiz
    from test_lyrics_pending import FakeLrclib

    from caracole.lyrics import lyrics_from_json
    from caracole.pipeline import default_steps
    from caracole.songs import get_song

    names = [s.name for s in default_steps()]
    assert names.index("azlyrics") == names.index("megalobiz") + 1
    assert names.index("azlyrics") < names.index("fetch")  # sheets are scored against the lyrics it finds
    song = add_song(conn, "pomme", "mononoke")
    lrclib, megalobiz, site = FakeLrclib(), FakeMegalobiz(), FakeAzLyrics()
    svc = Services(clients={"lrclib": lrclib.client(cfg.cache_dir), "megalobiz": megalobiz.client(cfg.cache_dir, now=NOW),
                            "azlyrics": site.client(cfg.cache_dir, now=NOW)}, notifier=Outbox().notifier())
    steps = [s for s in default_steps() if s.name in ("lyrics", "megalobiz", "azlyrics")]
    report = run_pipeline(cfg, conn=conn, services=svc, steps=steps, now=NOW)
    assert report.ok and report.steps["azlyrics"] == "1 found, 0 missing, 0 errors"
    assert site.requests == [ARTIST, SONG]
    stored = lyrics_from_json(get_song(conn, song.id).lyrics_json)
    assert (stored.provider, stored.synced) == ("azlyrics", None)


def test_the_nightly_lyrics_steps_keep_to_the_lyrics_table(conn, cfg):
    # [lyrics]: a song asked under its `as`, and two with a record picked, each asked of its own site alone, for that
    # record alone; no other site asks about them.
    from conftest import add_song
    from helpers.azlyrics_site import SONG, FakeAzLyrics
    from helpers.megalobiz_site import FakeMegalobiz
    from test_lyrics_pending import FakeLrclib, record

    from caracole.lyrics import lyrics_from_json
    from caracole.overrides import set_lyrics_name, set_lyrics_record
    from caracole.pipeline import default_steps
    from caracole.songs import get_song

    named = add_song(conn, "Plan B", "Ill Manors (Official Video)")
    on_az = add_song(conn, "Pomme", "Mononoké (live)")
    on_mz = add_song(conn, "Los Águilas", "Hotel Californio", duration_ms=391000)
    set_lyrics_name(cfg.overrides_file, named.display, "Plan B - Ill Manors")
    set_lyrics_record(cfg.overrides_file, on_az.display, "azlyrics:pomme/mononoke")
    set_lyrics_record(cfg.overrides_file, on_mz.display, "megalobiz:24519")
    lrclib = FakeLrclib([record(id=9, artistName="Plan B", trackName="Ill Manors", albumName="", duration=213.0)])
    megalobiz, az = FakeMegalobiz([None]), FakeAzLyrics()
    svc = Services(clients={"lrclib": lrclib.client(cfg.cache_dir), "megalobiz": megalobiz.client(cfg.cache_dir, now=NOW),
                            "azlyrics": az.client(cfg.cache_dir, now=NOW)}, notifier=Outbox().notifier())
    steps = [s for s in default_steps() if s.name in ("lyrics", "megalobiz", "azlyrics")]

    report = run_pipeline(cfg, conn=conn, services=svc, steps=steps, now=NOW)

    assert report.ok
    assert lrclib.requests == [("get", {"artist_name": "Plan B", "track_name": "Ill Manors", "duration": "213"})]
    assert [e for e, _ in megalobiz.requests] == ["lrc"] and az.requests == [SONG]
    providers = {s.id: lyrics_from_json(get_song(conn, s.id).lyrics_json).provider for s in (named, on_az, on_mz)}
    assert providers == {named.id: "lrclib", on_az.id: "azlyrics", on_mz.id: "megalobiz"}


def test_an_azlyrics_block_cools_it_down_and_marks_no_song(conn, cfg):
    from conftest import add_song
    from helpers.azlyrics_site import ARTIST, FakeAzLyrics

    from caracole.pipeline import default_steps
    from caracole.songs import get_song, update_song

    song = add_song(conn, "pomme", "mononoke")
    update_song(conn, song.id, lyrics_status="missing", lyrics_at="2026-10-01T00:00:00Z")
    site = FakeAzLyrics(failing={ARTIST: "block"})
    out = Outbox()
    svc = Services(clients={"azlyrics": site.client(cfg.cache_dir, now=NOW)}, notifier=out.notifier())
    steps = [s for s in default_steps() if s.name == "azlyrics"]
    report = run_pipeline(cfg, conn=conn, services=svc, steps=steps, now=NOW)
    assert report.ok and report.blocked == ["azlyrics"] and report.steps["azlyrics"].startswith("blocked")
    assert is_cooling(conn, "azlyrics", NOW + timedelta(hours=25))
    assert kv_get_json(conn, f"azlyrics:checked:{song.id}") is None
    assert get_song(conn, song.id).lyrics_status == "pending"  # no miss: back to pending, as after an error
    assert len(site.requests) == 1  # nothing after the block
    assert [title for title, _ in out.sent].count("caracole: AZLyrics blocked") == 1  # one alert, never one a song


def test_azlyrics_turned_off_is_skipped(conn, cfg):
    from dataclasses import replace

    from caracole.config import ProviderPolicy
    from caracole.pipeline import default_steps

    off = replace(cfg, providers={**cfg.providers, "azlyrics": ProviderPolicy(budget=1, delay=(0.0, 0.0),
                                                                           enabled=False)})
    steps = [s for s in default_steps() if s.name == "azlyrics"]
    report = run_pipeline(off, conn=conn, services=Services(clients={}, notifier=Outbox().notifier()), steps=steps,
                          now=NOW)
    assert report.steps["azlyrics"] == "skipped: azlyrics is off ([providers.azlyrics] enabled = false)"


def test_a_site_with_no_budget_has_none_in_the_summary(conn, cfg):
    from caracole.config import NO_BUDGET, ProviderPolicy
    from caracole.http import PoliteClient

    client = PoliteClient("azlyrics", ProviderPolicy(budget=NO_BUDGET, delay=(0.0, 0.0)), cfg.cache_dir,
                          user_agent="caracole-test")
    report = run_pipeline(cfg, conn=conn, services=Services(clients={"azlyrics": client}, notifier=Outbox().notifier()),
                          steps=[step("todo")], now=NOW)
    assert "AZLyrics 0." in report.summary() and "of 9" not in report.summary()


def test_the_render_step_puts_lyrics_a_step_before_found_on_an_auto_sheet(conn, cfg, monkeypatch):
    from conftest import add_song
    from helpers.rendered import fake_chordpro

    from caracole import render
    from caracole.autochords import ChordSegment, build_sheet
    from caracole.autochords.run import _keep
    from caracole.library import song_dir
    from caracole.lyrics import Lyrics
    from caracole.pipeline import default_steps
    from caracole.songs import update_song

    render_all = render.render_all
    monkeypatch.setattr(render, "render_all", lambda *a, **kw: render_all(*a, runner=fake_chordpro, **kw))
    song = add_song(conn, "pomme", "mononoke")
    _keep(conn, cfg, song, build_sheet([ChordSegment(0.0, 4.0, "C")], title="mononoke", artist="pomme"), "none", None,
          "2026-10-30T13:42:00Z")
    update_song(conn, song.id, lyrics_status="found", lyrics_json=Lyrics(
        plain="Une ligne inventée", synced=None, instrumental=False, duration=None, lrclib_id=1).to_json())
    steps = [s for s in default_steps() if s.name == "render"]
    report = run_pipeline(cfg, conn=conn, services=Services(clients={}, notifier=Outbox().notifier()), steps=steps,
                          now=NOW)
    assert report.ok and "1 auto sheet given lyrics" in report.summary()
    page = song_dir(cfg.library_dir, song) / "sheet (auto).html"
    assert "Une ligne inventée" in page.read_text(encoding="utf-8")


# --- what the run says as it goes: a line as each step starts and ends, and a live line ----------------------------


class _Terminal:
    """A terminal's stderr, for a ticker's live line."""

    def __init__(self):
        import io

        self.out = io.StringIO()

    def write(self, text):
        return self.out.write(text)

    def flush(self):
        pass

    def isatty(self):
        return True

    def shown(self) -> list[str]:
        """Every live line written, in turn (each carriage return a rewrite), blank ones left out."""
        return [part.rstrip() for part in self.out.getvalue().split("\r") if part.strip()]


def _ticker(screen):
    from caracole.progress import Console, Ticker

    return Ticker(Console(screen, environ={"TERM": "xterm"}, width=lambda: 200))


def test_each_step_says_when_it_starts_and_how_it_ended_and_a_skipped_step_once(conn, cfg, caplog, monkeypatch):
    import caracole.pipeline as pipeline

    readings = iter([100.0, 101.0, 103.5, 110.0, 172.0])
    monkeypatch.setattr(pipeline, "clock", lambda: next(readings, 200.0))
    record_block(conn, "ug", NOW - timedelta(hours=2), "HTTP 403")
    steps = [step("sync", result="2 new songs"), step("index", provider="ug"), step("lyrics", provider="lrclib")]
    with caplog.at_level(logging.INFO, logger="caracole.pipeline"):
        run_pipeline(cfg, conn=conn, services=services(Outbox()), steps=steps, now=NOW)
    assert [r.getMessage() for r in caplog.records if r.name == "caracole.pipeline"] == [
        "[1/3] sync",
        "[1/3] sync: 2 new songs (2.5 s)",
        "[2/3] index: skipped: ug cooling down until 2026-10-19 03:30 UTC",  # nothing ran: one line
        "[3/3] lyrics",
        "[3/3] lyrics: ok (1 min 2 s)",
    ]


def test_a_terminal_sees_the_step_under_way_and_the_line_is_gone_before_the_summary(conn, cfg):
    screen = _Terminal()
    ticker = _ticker(screen)
    seen = []

    def lyrics(ctx):
        ctx.ticker.show("LRCLIB · 3 of up to 200 requests")
        seen.append(screen.shown()[-1])
        return "ok"

    steps = [step("sync"), Step("lyrics", lyrics, provider="lrclib"), step("todo")]
    run_pipeline(cfg, conn=conn, services=services(Outbox()), steps=steps, now=NOW, ticker=ticker)
    assert seen == ["[2/3] lyrics · LRCLIB · 3 of up to 200 requests"]
    assert screen.shown() == ["[1/3] sync", "[2/3] lyrics", "[2/3] lyrics · LRCLIB · 3 of up to 200 requests",
                              "[3/3] todo"]
    assert screen.out.getvalue().endswith("\r" + " " * len("[3/3] todo") + "\r")  # cleared: the summary's turn


def test_the_runs_clients_count_their_requests_on_its_ticker(conn, cfg, monkeypatch):
    # Every provider's client says how far it is into its budget; the heartbeat changes no pause.
    import httpx

    from caracole.commands import _common
    from caracole.pipeline import make_services

    monkeypatch.setattr(_common, "transport_for", lambda provider: httpx.MockTransport(lambda r: httpx.Response(200)))
    monkeypatch.setattr(_common, "sleep", lambda seconds: None)
    screen = _Terminal()
    ticker = _ticker(screen)
    made = make_services(cfg, conn, "2026-10-19T03:30:00Z", ticker=ticker)
    try:
        ticker.begin("[6/19] lyrics")
        made.client("lrclib").get("https://lrclib.net/api/get", params={"track_name": "x"})
    finally:
        made.close()
        ticker.close()
    assert screen.shown()[-1].startswith("[6/19] lyrics · LRCLIB · 1 of up to 200 requests  up to about ")


def test_the_run_ends_with_a_last_status_line_so_no_step_looks_under_way(conn, cfg, monkeypatch):
    # systemctl status caracole, after the run: what it came to, never "[20/19] backup".
    import caracole.pipeline as pipeline
    from caracole.progress import Ticker

    readings = iter([100.0])
    monkeypatch.setattr(pipeline, "clock", lambda: next(readings, 225.0))
    told = []
    ticker = Ticker(None, status=told.append)
    report = run_pipeline(cfg, conn=conn, services=services(Outbox()), steps=[step("sync", result="2 new songs")],
                          now=NOW, ticker=ticker)
    first = next(line for line in report.summary().splitlines() if line.strip())
    assert told == ["[1/1] sync", f"Finished in 2 min 5 s · {first}"]
    told.clear()
    failing = run_pipeline(cfg, conn=conn, services=services(Outbox()), now=NOW, ticker=ticker,
                           steps=[step("match", result=RuntimeError("boom"))])
    assert told[-1].startswith("Failed in ") and "The match step failed" in told[-1] and not failing.ok
