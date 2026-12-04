# One version of caracole, shown on both sides

The owner's ask of 2026-12-04, before 1.0: "Make sure that the versions are being shown both in settings and on the
library page." It follows the day's bug: a phone at 0.9.9 showed an older laptop's pages, and nothing on either side
said which caracole was which. The computer's caracole has said 0.1.0 since the start; the app shows its version
nowhere.

A later change (its look not chosen yet) will have the phone say when one side is behind the other. This one gives
it what it needs: one number, shown, and each side told the other's.

## One number

- caracole has one version, the app's `versionName`: `pyproject.toml`'s `version`, `src/caracole/__init__.py`'s
  `__version__` and `android/app/build.gradle.kts`'s `versionName` are the same text, "0.9.9" today, raised together
  at a release (android/README.md's Release says so; a test holds the three equal, skipping where android/ isn't in
  the tree, as the package build's sandbox).
- Everything that states the Python version follows in the same commit: tests (test_cli.py's "caracole 0.1.0"),
  nix/ (the package's version), docs/deploy.md's pins where they name it.

## Shown

- **The library page** (the computer's served page, the offline `index.html`, the phone's page): its foot line,
  "Updated by caracole 4 Dec, 10:43." today, names the version of the caracole that wrote it: "Updated by caracole
  0.9.9 · 4 Dec, 10:43." The phone's page says the app's version (its debug build's suffix left out of the page).
- **The phone's Settings**: at the screen's foot, a quiet line "caracole 0.9.9" (the debug build: its whole
  versionName), selectable so it can be copied into a bug report; and in the computer's card, under its address, the
  computer's version once a sync has learned it: "Desk · caracole 0.9.9" ("Desk · an older caracole" for a computer
  whose state names none).

## Each side told the other's

- `GET /api/peer/state` names the computer's version (`version`, a string); a state with none is an older
  caracole's. The phone keeps it with what it already keeps of the computer (beside kv `phone:settings`), a restore
  keeping it as it keeps those, and forgets it when the computer's address changes.
- The phone names its own in every request to the computer already (its user agent, `caracole-android/<version>`):
  nothing more is added here.
- Nothing compares two versions yet, and no page says "behind": that is the next change.

## Constraints

- The peer state is a conformance area: the corpus regenerated, Kotlin's `PeerState` following, in the same commit.
- A page's foot is part of every page's bytes on both sides: the library page vectors regenerated.
- The pages' rules, the app's words, 44 px targets (the root AGENTS.md).
