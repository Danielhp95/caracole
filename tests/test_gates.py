"""tests/helpers/gates.py: the merge gates a change needs, run at once."""

from __future__ import annotations

import shutil
import subprocess

import pytest

from helpers import gates
from helpers.gates import Gate


@pytest.mark.parametrize(("paths", "expected"), [
    pytest.param(["docs/usage.md", "AGENTS.md"], ["ui"], id="docs"),
    pytest.param(["android/AGENTS.md", "src/caracole/web/AGENTS.md"], ["ui"], id="a folder's AGENTS.md"),
    pytest.param(["src/caracole/search.py"], ["pytest"], id="python"),
    pytest.param(["tests/test_search.py"], ["pytest"], id="a test"),
    pytest.param(["android/core/src/main/kotlin/Core.kt"], ["pytest", "gradle", "e2e"], id="kotlin"),
    pytest.param(["android/app/build.gradle.kts"], ["pytest", "gradle", "e2e", "release"], id="a build script"),
    pytest.param(["android/ml/src/main/kotlin/Ml.kt"], ["pytest", "gradle-ml", "e2e"], id=":ml"),
    pytest.param(["android/flake.nix"], ["pytest", "gradle-ml", "e2e", "release"], id="android's flake"),
    pytest.param(["src/caracole/peer_sync.py"], ["pytest", "e2e"], id="sync"),
    pytest.param(["src/caracole/library_assets/sync.js"], ["ui", "shots"], id="the sync sheet's script"),
    pytest.param(["src/caracole/viewer/viewer.js", "src/caracole/viewer/viewer.css"], ["ui", "shots"],
                 id="the viewer's assets"),
    pytest.param(["src/caracole/web/guitar.css", "tests/test_viewer_toolbar.py"], ["ui", "shots"],
                 id="serve's own stylesheet and a page test"),
    pytest.param(["src/caracole/viewer/viewer.css", "src/caracole/viewer/page.py"], ["pytest", "gradle"],
                 id="an asset and the python that writes the page"),
    pytest.param(["src/caracole/viewer/voicings.json"], ["pytest", "gradle"], id="data the phone copies"),
    pytest.param(["tests/conformance/vectors/web/requests.jsonl"], ["pytest", "gradle", "e2e"], id="the corpus"),
    pytest.param(["src/caracole/autochords/run.py"], ["pytest", "autochords"], id="auto-chords"),
    pytest.param(["nix/package.nix"], ["pytest", "flake"], id="nix"),
    pytest.param(["flake.lock"], ["pytest", "autochords", "flake"], id="the lock"),
])
def test_a_change_runs_the_gates_its_paths_need(paths, expected):
    assert [gate.name for gate in gates.needed(paths)] == expected


@pytest.mark.parametrize(("paths", "status", "expected"), [
    pytest.param(["src/caracole/viewer/viewer.css"], {"src/caracole/viewer/viewer.css": "A"}, ["pytest", "gradle", "flake"],
                 id="a new stylesheet: a name page.py lists, a file the wheel holds"),
    pytest.param(["src/caracole/viewer/old.js"], {"src/caracole/viewer/old.js": "D"}, ["pytest", "gradle", "flake"],
                 id="a script removed"),
    pytest.param(["src/caracole/viewer/viewer.css", "tests/test_ui_new.py"],
                 {"src/caracole/viewer/viewer.css": "M", "tests/test_ui_new.py": "A"}, ["pytest", "gradle"],
                 id="a new test of another name is no page test"),
    pytest.param(["tests/test_viewer_new.py"], {"tests/test_viewer_new.py": "A"}, ["ui"], id="a new page test"),
])
def test_what_is_added_or_removed_under_src_is_more_than_presentation(paths, status, expected):
    assert [gate.name for gate in gates.needed(paths, status)] == expected


def test_not_presentation_names_the_first_path_that_isnt():
    assert gates.not_presentation(["docs/a.md", "src/caracole/viewer/viewer.css"]) is None
    assert gates.not_presentation(["docs/a.md", "src/caracole/viewer/page.py"]) == "src/caracole/viewer/page.py"
    assert gates.not_presentation(["src/caracole/viewer/x.css"], {"src/caracole/viewer/x.css": "A"}) == (
        "src/caracole/viewer/x.css (added)")


def test_identifiers_are_a_changed_lines_classes_ids_data_names_and_script_names():
    css = gates.identifiers("a.css", ["#head .facts > span.fact:not(.wide) { color: #fff; }",
                                      "/* .commented */ background: url(x.png);"])
    assert css == {"head", "facts", "fact", "wide"}  # #fff is a colour, too short
    html = gates.identifiers("a.html", ['<div class="toolbar row" id="credit" data-fact="video">'])
    assert html == {"toolbar", "credit", "fact"}
    js = gates.identifiers("a.js", ["function drawFacts(sheet) {", "  const SHEET_FACTS = 3;",
                                    "  el.dataset.chordModel = x; q('#credit .mark');"])
    assert js == {"drawFacts", "SHEET_FACTS", "chordModel", "credit", "mark"}


def write(root, files: dict[str, str]) -> None:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


def test_related_tests_are_those_that_say_the_rarer_names_first_at_most_the_cap(tmp_path, monkeypatch):
    write(tmp_path, {"tests/test_toolbar.py": "drawFacts credit", "tests/test_credit.py": "credit",
                     "tests/test_other.py": "nothing here", "tests/test_prefix.py": "credits and xcredit"})
    write(tmp_path, {f"tests/test_common_{n}.py": "common" for n in range(gates.COMMON + 1)})
    assert gates.related_tests({"drawFacts", "credit", "common"}, tmp_path) == [
        "tests/test_toolbar.py", "tests/test_credit.py"]
    assert gates.related_tests({"drawFacts", "credit"}, tmp_path, cap=1) == ["tests/test_toolbar.py"]
    assert gates.related_tests({"credit"}, tmp_path, leave=("tests/test_credit.py",)) == ["tests/test_toolbar.py"]


def test_a_modules_tests_are_named_after_it_with_its_package_or_without(tmp_path):
    write(tmp_path, {name: "" for name in ("tests/test_fetch.py", "tests/test_ug_fetch_more.py",
                                           "tests/test_fetcher.py", "tests/test_commands_get.py",
                                           "tests/test_commands_get_tab.py", "tests/test_viewer.py")})
    assert gates.module_tests("src/caracole/ug/fetch.py", tmp_path) == [
        "tests/test_ug_fetch_more.py", "tests/test_fetch.py"]
    assert gates.module_tests("src/caracole/commands/get.py", tmp_path) == [
        "tests/test_commands_get.py", "tests/test_commands_get_tab.py"]
    assert gates.module_tests("src/caracole/viewer/__init__.py", tmp_path) == ["tests/test_viewer.py"]


def test_the_corpus_areas_are_the_generators_that_import_a_module_or_write_an_area(tmp_path):
    write(tmp_path, {
        "tests/test_conformance_viewer_pages.py": "from helpers.viewer_pages import pages\n",
        "tests/test_conformance_keys.py": "from caracole.normalize import identity_key\ncheck('keys/a.jsonl')\n",
        "tests/test_conformance_render.py": "from caracole.viewer import (\n    page,\n    sheet,\n)\n",
        "tests/test_conformance_other.py": "import caracole.search\n",
        "tests/helpers/viewer_pages.py": "from caracole.viewer.page import build\n",
    })
    assert gates.corpus_tests(["src/caracole/viewer/page.py"], tmp_path) == [
        "tests/test_conformance_render.py", "tests/test_conformance_viewer_pages.py"]
    assert gates.corpus_tests(["src/caracole/normalize.py"], tmp_path) == ["tests/test_conformance_keys.py"]
    assert gates.corpus_tests(["tests/conformance/vectors/keys/a.jsonl"], tmp_path) == [
        "tests/test_conformance_keys.py"]
    assert gates.corpus_tests(["src/caracole/viewer/viewer.css"], tmp_path) == [
        "tests/test_conformance_viewer_pages.py"]


def test_the_gradle_modules_are_those_a_change_touched_or_whose_tests_read_it(tmp_path):
    write(tmp_path, {
        "android/viewer/build.gradle.kts": "", "android/server/build.gradle.kts": "",
        "android/core/build.gradle.kts": "", "android/e2e/build.gradle.kts": "",
        "android/viewer/src/test/kotlin/PagesTest.kt": 'corpus("viewer/pages.jsonl")',
        "android/server/src/test/kotlin/WebTest.kt": 'corpus("web/requests.jsonl"); fixture("viewer/x")',
        "android/e2e/src/test/kotlin/E2e.kt": 'corpus("web/requests.jsonl")',
    })
    assert gates.gradle_modules(["android/core/src/main/kotlin/A.kt"], tmp_path) == ["core"]
    assert gates.gradle_modules(["tests/conformance/vectors/web/requests.jsonl"], tmp_path) == ["server"]
    assert gates.gradle_modules(["tests/conformance/data/caracole/viewer/x.json"], tmp_path) == [
        "core", "server", "viewer"]
    assert gates.gradle_modules(["src/caracole/viewer/viewer.css", "src/caracole/viewer/page.py"], tmp_path) == [
        "server", "viewer"]
    assert gates.gradle_modules(["src/caracole/viewer/voicings.json", "src/caracole/web/guitar.js"], tmp_path) == [
        "server", "viewer"]
    assert gates.gradle_modules(["android/build.gradle.kts"], tmp_path) is None


def quiet(_: str) -> None:
    pass


def test_the_lanes_run_at_once_and_a_lanes_gates_one_after_another(tmp_path):
    # a and c meet, each waiting for the other's mark, which they can do only at once; b, in a's lane, starts once a
    # has ended.
    def meet(mine: str, theirs: str) -> str:
        return f"touch {mine}; i=0; until [ -e {theirs} ]; do i=$((i+1)); [ $i -lt 2000 ] || exit 3; sleep 0.01; done"
    a = Gate("a", ("sh", "-c", meet("a-up", "c-up") + "; touch a-done"), None, lane="android")
    b = Gate("b", ("sh", "-c", "test -e a-done"), None, lane="android")
    c = Gate("c", ("sh", "-c", meet("c-up", "a-up")), None)
    results = gates.run([a, b, c], tmp_path, cwd=tmp_path, said=quiet)
    assert {name: result.status for name, result in results.items()} == {"a": 0, "b": 0, "c": 0}


def test_a_gate_that_fails_says_so_and_its_lane_goes_on(tmp_path):
    bad = Gate("bad", ("sh", "-c", "echo broken; exit 2"), None, lane="x", env={"MARK": "set"})
    then = Gate("then", ("sh", "-c", 'test "$MARK" = ""'), None, lane="x")
    results = gates.run([bad, then], tmp_path, cwd=tmp_path, said=quiet)
    assert (results["bad"].status, results["bad"].last, results["then"].status) == (2, "broken", 0)
    assert (tmp_path / "bad.log").read_text() == "broken\n"


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git (the package build's sandbox has none)")
def test_list_names_the_gates_of_what_changed_since_main_committed_or_not(tmp_path, monkeypatch, capsys):
    def git(*args: str) -> None:
        subprocess.run(("git", "-c", "user.name=t", "-c", "user.email=t@t", *args), cwd=tmp_path, check=True,
                       capture_output=True)
    git("init", "-q", "-b", "main")
    git("commit", "-q", "--allow-empty", "-m", "base")
    git("checkout", "-q", "-b", "work")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "usage.md").write_text("committed\n")
    git("add", "docs")
    git("commit", "-q", "-m", "docs")
    (tmp_path / "src" / "caracole").mkdir(parents=True)
    (tmp_path / "src" / "caracole" / "peer_sync.py").write_text("untracked\n")
    monkeypatch.chdir(tmp_path)
    assert gates.main(["--list"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "2 paths changed since main; gates: pytest, e2e, flake", "presentation: no (src/caracole/peer_sync.py)",
        "  pytest: nix develop -c pytest -q",
        "  e2e: CARACOLE_ANDROID_E2E=1 nix develop -c pytest -q -n 0 -p no:cacheprovider tests/test_android_e2e.py",
        "  flake: nix flake check"]


def test_every_gate_is_every_one_but_those_another_supersedes():
    assert [gate.name for gate in gates.every()] == ["pytest", "gradle-ml", "e2e", "release", "autochords", "flake"]


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git (the package build's sandbox has none)")
def test_all_names_every_gate_even_with_nothing_changed(tmp_path, monkeypatch, capsys):
    subprocess.run(("git", "init", "-q", "-b", "main"), cwd=tmp_path, check=True)
    subprocess.run(("git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "base"),
                   cwd=tmp_path, check=True)
    monkeypatch.chdir(tmp_path)
    assert gates.main(["--all", "--list"]) == 0
    assert capsys.readouterr().out.splitlines()[0] == (
        "0 paths changed since main; gates: pytest, gradle-ml, e2e, release, autochords, flake")


def test_all_and_only_are_not_asked_together(capsys):
    with pytest.raises(SystemExit):
        gates.main(["--all", "--only", "pytest"])


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git (the package build's sandbox has none)")
def test_a_stylesheets_change_runs_the_ui_gate_with_the_tests_its_changed_lines_concern(tmp_path, monkeypatch,
                                                                                        capsys):
    def git(*args: str) -> None:
        subprocess.run(("git", "-c", "user.name=t", "-c", "user.email=t@t", *args), cwd=tmp_path, check=True,
                       capture_output=True)
    write(tmp_path, {"src/caracole/viewer/viewer.css": ".facts { color: red; }\n.other { color: blue; }\n",
                     "src/caracole/viewer/page.py": "", "tests/test_inline.py": "",
                     "tests/test_viewer_facts.py": "'.facts'", "tests/test_viewer_other.py": "'.other'",
                     "tests/test_page.py": "", "tests/test_conformance_viewer_pages.py": ""})
    git("init", "-q", "-b", "main")
    git("add", ".")
    git("commit", "-q", "-m", "base")
    git("checkout", "-q", "-b", "work")
    write(tmp_path, {"src/caracole/viewer/viewer.css": ".facts { color: green; }\n.other { color: blue; }\n"})
    monkeypatch.chdir(tmp_path)
    assert gates.main(["--ui-tests"]) == 0
    assert capsys.readouterr().out.split() == ["tests/test_inline.py", "tests/test_page.py",
                                               "tests/test_conformance_viewer_pages.py", "tests/test_viewer_facts.py"]
    assert gates.main(["--list"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[:2] == ["1 paths changed since main; gates: ui, shots", "presentation: yes"]
    assert out[2].startswith("  ui: nix develop -c pytest -q -n 4 ") and out[2].endswith(
        "tests/test_viewer_facts.py")
    write(tmp_path, {"src/caracole/viewer/page.py": "changed = True\n"})
    assert gates.main(["--targeted", "--list"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[:2] == ["2 paths changed since main; gates: pytest, corpus, gradle, shots",
                       "presentation: no (src/caracole/viewer/page.py)"]
    assert "tests/test_page.py" in out[2] and "tests/test_viewer_facts.py" in out[2]
    assert out[3].endswith("tests/test_conformance_viewer_pages.py")


def test_a_documents_readers_are_the_tests_that_name_it_never_an_agents_md(tmp_path):
    write(tmp_path, {"tests/test_deploy.py": "read('docs/deploy.md')", "tests/test_notes.py": "AGENTS.md",
                     "tests/test_other.py": ""})
    assert gates.doc_readers(["docs/deploy.md", "src/caracole/AGENTS.md"], tmp_path) == ["tests/test_deploy.py"]


# --- what a change of each kind selects -----------------------------------------------------------------------------

@pytest.mark.parametrize(("paths", "expected"), [
    pytest.param(["src/caracole/viewer/viewer.js", "src/caracole/search.py"], ["pytest", "gradle"],
                 id="a script with python: :server's and :viewer's tests read the scripts"),
    pytest.param(["src/caracole/library_assets/sync.js", "src/caracole/search.py"], ["pytest", "gradle"],
                 id="the library page's script with python"),
    pytest.param(["src/caracole/cli.py"], ["pytest", "flake"], id="the CLI the module's units are parsed with"),
    pytest.param(["src/caracole/config.py"], ["pytest", "flake"], id="the config the module's caracole.toml loads in"),
    pytest.param(["android/app/proguard-rules.pro"], ["pytest", "gradle", "e2e", "release"], id="R8's rules"),
    pytest.param(["tests/conformance/vectors/autochords/models.jsonl"], ["pytest", "gradle-ml", "e2e"],
                 id="the models' vectors :ml's EndToEndTest reads"),
])
def test_more_changes_run_the_gates_their_paths_need(paths, expected):
    assert [gate.name for gate in gates.needed(paths)] == expected


def test_the_smoke_set_holds_the_scripts_scan_the_vocabulary_and_the_swaps_words():
    assert {"tests/test_page_scripts.py", "tests/test_vocabulary.py", "tests/test_phone_swaps.py"} <= set(gates.SMOKE)


def test_the_gradle_modules_of_a_page_asset_are_those_whose_tests_read_it(tmp_path):
    assert gates.gradle_modules(["src/caracole/viewer/viewer.js"], tmp_path) == ["server", "viewer"]
    assert gates.gradle_modules(["src/caracole/library_assets/sync.css"], tmp_path) == ["server"]
    assert gates.gradle_modules(["src/caracole/web/guitar.js"], tmp_path) == ["server"]


def test_a_generator_that_imports_a_changed_test_or_helper_is_run(tmp_path):
    write(tmp_path, {
        "tests/test_conformance_render.py": "from test_viewer_harpfit import LINES\n",
        "tests/test_conformance_search.py": "def f():\n    import test_search as ts\n",
        "tests/test_conformance_pages.py": "from helpers.viewer_pages import pages\n",
        "tests/test_conformance_other.py": "",
        "tests/test_viewer_harpfit.py": "", "tests/test_search.py": "", "tests/helpers/viewer_pages.py": "",
    })
    assert gates.corpus_tests(["tests/test_viewer_harpfit.py"], tmp_path) == ["tests/test_conformance_render.py"]
    assert gates.corpus_tests(["tests/test_search.py"], tmp_path) == ["tests/test_conformance_search.py"]
    assert gates.corpus_tests(["tests/helpers/viewer_pages.py"], tmp_path) == ["tests/test_conformance_pages.py"]


def test_a_frozen_input_runs_its_generator(tmp_path):
    write(tmp_path, {"tests/test_conformance_keys.py": "", "tests/conformance/inputs/test_conformance_keys.json": "{}"})
    assert gates.corpus_tests(["tests/conformance/inputs/test_conformance_keys.json"], tmp_path) == [
        "tests/test_conformance_keys.py"]


def test_a_presentation_change_to_a_test_a_generator_reads_runs_the_generator_too(tmp_path):
    write(tmp_path, {"tests/test_conformance_render.py": "from test_viewer_harpfit import LINES\n",
                     "tests/test_viewer_harpfit.py": "LINES = 1\n"})
    status = {"tests/test_viewer_harpfit.py": "M"}
    assert gates.presentation_only(list(status), status)
    assert "tests/test_conformance_render.py" in gates.ui_tests(list(status), status, "main", tmp_path)


def test_targeted_runs_the_tests_that_import_a_changed_helper(tmp_path):
    write(tmp_path, {"tests/test_fetch.py": "from helpers.fake_sites import Site\n",
                     "tests/test_other.py": "", "tests/helpers/fake_sites.py": ""})
    status = {"tests/helpers/fake_sites.py": "M"}
    made = gates.targeted(list(status), status, "main", tmp_path)
    assert [gate.name for gate in made] == ["pytest"]
    assert "tests/test_fetch.py" in made[0].command and "tests/test_other.py" not in made[0].command


@pytest.mark.parametrize("path", ["tests/conftest.py", "src/caracole/data.toml"])
def test_targeted_falls_back_to_the_whole_suite_when_it_selects_nothing(tmp_path, path):
    write(tmp_path, {path: ""})
    status = {path: "M"}
    made = gates.targeted(list(status), status, "main", tmp_path)
    assert [gate.command for gate in made if gate.name == "pytest"] == [("nix", "develop", "-c", "pytest", "-q")]


def test_targeted_runs_the_nix_words_for_a_command_or_the_cli(tmp_path):
    write(tmp_path, {"tests/test_nix_words.py": "", "src/caracole/commands/autochords.py": ""})
    status = {"src/caracole/commands/autochords.py": "M"}
    made = gates.targeted(list(status), status, "main", tmp_path)
    assert "tests/test_nix_words.py" in made[0].command


def test_the_screenshots_maker_alone_runs_the_smoke_test_of_the_demo_library(tmp_path):
    write(tmp_path, {"tests/test_ui_smoke.py": ""})
    status = {"docs/screenshots/make.py": "M"}
    made = gates.concrete(gates.needed(list(status), status), list(status), status, "main", tmp_path)
    assert [gate.name for gate in made] == ["ui"] and "tests/test_ui_smoke.py" in made[0].command


def git_repo(tmp_path):
    def git(*args: str) -> None:
        subprocess.run(("git", "-c", "user.name=t", "-c", "user.email=t@t", *args), cwd=tmp_path, check=True,
                       capture_output=True)
    git("init", "-q", "-b", "main")
    git("commit", "-q", "--allow-empty", "-m", "base")
    git("checkout", "-q", "-b", "work")
    return git


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git (the package build's sandbox has none)")
def test_a_path_of_any_script_is_read_as_it_is_never_quoted(tmp_path):
    git = git_repo(tmp_path)
    write(tmp_path, {"docs/canción.md": "x\n", "docs/old name.md": "x\n"})
    git("add", ".")
    git("commit", "-q", "-m", "docs")
    (tmp_path / "docs" / "old name.md").rename(tmp_path / "docs" / "new ñame.md")
    git("add", "-A")
    write(tmp_path, {"src/caracole/viewer/añadido.css": "x\n"})
    assert gates.statuses("main", tmp_path) == {
        "docs/canción.md": "A", "docs/new ñame.md": "A", "src/caracole/viewer/añadido.css": "A"}
    git("commit", "-q", "-m", "renamed")
    assert gates.statuses("main", tmp_path)["docs/new ñame.md"] == "A"


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git (the package build's sandbox has none)")
def test_an_untracked_file_outside_every_gate_decides_nothing(tmp_path):
    git_repo(tmp_path)
    write(tmp_path, {"improvements.md": "", "run.sh": "", "temp.sh": "", "docs/new.md": "",
                     "src/caracole/viewer/new.css": "", "tests/helpers/x.py": "", "nix/x.nix": "",
                     "android/x.txt": ""})
    assert list(gates.statuses("main", tmp_path)) == [
        "android/x.txt", "docs/new.md", "nix/x.nix", "src/caracole/viewer/new.css", "tests/helpers/x.py"]
