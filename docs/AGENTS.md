# AGENTS.md: docs/

What each document is for.

## `docs/`

- usage.md: configuration, commands, the to-do page, overrides.toml, the library folder.
- deploy.md: a server on Ubuntu 24.04 without Nix, and nothing of NixOS's (the owner's own deploy; the owner's
  ask of 2026-12-20): its units and caracole-admin do what nix/module.nix's do, so a change to a unit there changes
  them too. Its last sections (the first run, checking auto-chords, logs, moving an index, restoring the database,
  when something is wrong) are the same on NixOS, and nixos.md links to them.
- nixos.md: caracole on NixOS as a flake input (the owner's ask of 2026-12-20: no channels, one section): the
  steps, every option of nix/module.nix in one table (type, default, what it does and when to change it), a minimal
  and a fuller example, then what a configuration adds after (Syncthing, restic, auto-chords, the page on a
  network, publishing the site indexes), each with its snippet for `configuration.nix`. A change to the module's options (one added, removed or renamed, a default or a description
  changed) changes its table and examples in the same commit; no test checks it. Its examples and snippets evaluate against the
  flake's module with no failed assertion and no warning.
- install.md, and the design files above.
- A short page for each thing caracole does, which the README's bullets link to: sheets.md, search.md, songbooks.md,
  autochords.md, phone.md; sources.md: the sites and the exceptions to their rules. README.md is the front page: what
  it is, computer and phone, Install, the Gallery, links. Its Install is a newcomer's: a route for each reader
  (the Android app, NixOS, Ubuntu without Nix), numbered steps and a check that it works. Its NixOS route is short
  (the input, the enable lines) and links to nixos.md, as deploy.md and install.md do. usage.md is the reference under them. All in plain, short
  prose (the owner's ask of 2026-11-23: concise, for people, nothing that reads as machine-written).
- web-search.md designs a search-API fallback for matching, not built.
- android_port.md: caracole in Kotlin on the phone, its plan and what is built of it, milestones 1 to 6 (its research:
  superpowers/specs/2026-11-02-android-native-port-feasibility.md).
- screenshots/: the README's and the pages' pictures, of a demo library of public-domain songs, and make.py, which builds that
  library with no request and takes them again (its docstring says how): retake them when the pages they show change.
- logo/: caracole's logo, its masters (caracole_icon.png, the project's and every page's, with a small copy for the
  README; app_logo.png, the Android app's launcher icon) and trace.py, which traces a master's black and copper into
  page_icon.py's paths or the launcher icon's (`drawable/ic_launcher_foreground.xml`, `ic_launcher_monochrome.xml`):
  trace them again when a master changes.
- superpowers/plans/2026-11-03-android-port-m1-m3.md and 2026-11-03-android-port-m4-m6.md: the Kotlin port's plans
  for milestones 1–3 and 4–6, their lanes and their interfaces; plans/2026-11-03-sync-redesign.md with
  specs/2026-11-03-sync-redesign-design.md, the sync sheet and the `.caracole` file;
  specs/2026-11-03-conformance-corpus.md, specs/2026-11-03-canonical-json.md, specs/2026-11-03-html-parsing.md and
  specs/2026-11-03-politeness-crossing.md, the contracts it rests on; spikes/2026-11-03-android/, the spikes'
  Kotlin, kept as `.kt.txt`.
