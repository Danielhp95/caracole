# AGENTS.md: autochords/: chords and words from audio

The models, the sheet half and its re-lay, the words' hearing, the export for the phone and what the phone's port is held to.

## `autochords/`

- merge.py is pure Python and the only module `__init__.py` imports.
- sheet_lyrics.py, no model either (render.py imports it, in any package), puts lyrics that came after a sheet of none
  on it, `render_all` first thing, so every path to a page gives it them (`merge.with_plain_lyrics`, a version's
  `raw["lyrics"]` then "plain", and `raw["lyrics_key"]` their words' `lyrics_key`, sheet.py's, which it re-exports),
  for a sheet without `heard`; then re-lays one that keeps it over its words (`relay_onto_sheets`, below).
- sheet.py, no model and no audio reader either (no music.py, mutagen, torch or numpy; the lyrics module only inside
  a function: `test_the_sheet_half_reads_no_audio_file`), is the sheet half: `Heard(segments, beats, downbeats,
  duration)`, what run.py's `_hear` gives (the models' chords and beats, and `music.read_audio(audio).duration_s`, the
  one length the sheet is laid out against); `make_sheet(song, heard, *, source, transcript, silent, said) -> Made`,
  `synced_for(song, lyrics, heard) -> Timed | None` (`Timed.note`), `raw_of(song, made, *, video, maker)`, the
  version's raw; `synced_key`, `song_lyrics_key`, `lyrics_key` and `wider_lines`, what that raw keeps of the song's
  lyrics. Since E12 the raw also keeps what was heard and who made it from what (the design's §4.4), after its other
  members: `heard`, `heard_record(made.heard)` (`{"contract": CONTRACT, "duration", "chords": [[start, end, label],
  …], "beats", "downbeats"}`, floats as the models gave them, the labels the common names `make_sheet` takes, about
  19 KB for a dense ten minutes), which `heard_of(raw)` gives back (`read_heard`, strict: numbers never bools or
  texts, chords `[number, number, text]`, else ValueError) so that `make_sheet` lays out the very bytes again with no
  model (`test_a_sheet_laid_out_again_from_what_its_raw_kept_is_the_same_bytes`); and a `Maker`'s `made_on`
  ("computer", run.py `MADE_ON`), `made_by` (kv `sync:id`, peer_sync.py `own_id`), `models` (`chords`, `beats`:
  btc.py's and beats.py's `model_name(path)`, `name@<sha16 of the file>`, hashed once a process, no folder),
  `runtime` (the recognizer's, "torch 2.13.0"), `audio_name` (a purchase's file name; a file you gave's as it was
  given, audio_store.py's kv `audio:name:`, none for one kept before that record; none for YouTube's audio) and
  `audio_sha16` (audio.py `sha16`, read in 1 MiB blocks once a hearing: about 0.05 s for 70 MB), each where known (a
  fake recognizer names no model). The new members hold no path and no clock; the raw's older `audio` and the
  version's `url` still hold the audio's path, as before. A sheet without them (made before E12) is never due for
  that alone but by the owner's ask (`only`): its page then has beats to follow its recording by.
  run.py keeps the hearing half: the models, `on_step`, the words' hearing, `_skip_reason`, `_keep` (into the song's
  one auto version, versions.py `auto_version_of`, whoever made it: one taken at a sync keeps the other caracole's
  tab id, else the song's id; a second one no kept file names, from before E12, let go of with a warning,
  `auto_versions_beside`), and calls remeasure.py's `remeasure_once`; the models failing on the audio is the file's
  (`_unreadable`), the length's read after them failing caracole's (`_LengthUnread`, `_error`: the song still due,
  nothing filed against its audio).
  test_autochords_sheet.py pins what each kind of sheet made before the two halves were parted, by the bulk pass and
  a staged job's chords stage, a file that names no length among them.
  A human sheet is `_skip_reason`'s "has a human sheet" but where `autochords_pending(beside=True)` (with `only`)
  asks for the auto sheet beside it: a sheet from a YouTube video or an audio file the owner chose (staged.py
  `BESIDE`, youtube_sheet.py's `_Sheet`; the owner's choice of 2026-12-04), never a pass over the library, a
  transcription's or a pick's chords; such an auto sheet is never re-laid by `relay_onto_sheets` (no human sheet),
  as a purchase's beside one never was. Its raw says the owner asked for it (`"asked": true`, versions.py `ASKED`,
  `raw_of`'s `asked`, kept by a re-lay, `RELAY_KEEPS`, and by `_keep` making it again): a complete human sheet,
  which retires an auto sheet that only stood in for one (ug/fetch.py, lacuerda_fetch.py and ireal_fetch.py), leaves
  it (`versions.asked_for`). One made before 2026-12-11 has no such word, and goes as a stand-in does.
- btc.py (with the vendored btc_model.py and LICENSE-BTC) and beats.py need torch, librosa and beat_this; run.py runs
  them over the library (`autochords_pending`), logging each song it works on and its place among those due
  ("Working out the chords of A - T (3 of 12)", `_count_due`), and telling `on_step` each step (`STEPS`: the models
  set up, a song's chords, beats and sheet, then a song's vocals and words), which a staged job's chords stage says.
  - Before a song's chords, `autochords_pending(hearing=, transcriptions=)` hears its words (hearing.py, `_Listening`):
    up to `transcriptions` songs a run (`[autochords] transcribe_per_run`, 3; the command passes 0 with `transcribe`
    off), newest first, each one `why_not_offered` offers (the lyrics sites asked first, in the nightly run's own
    steps); its vocals, a waiting lookup let go first (`_Turns.hand_over`, the same `between` as between two songs),
    the song read again and still offered with the audio separated, then its words, a transcript or nothing sung
    making its sheet due (`_skip_reason`). A song past the cap gets its chords now, its words a later run.
  - In bulk: the setup's failure stops the hearing for the run, kept as `AutoStats.transcribe_problem`, the chords
    going on and the command exiting 0 on its account, and is noted against that audio (`note_hearing_failed`, kv
    `transcribe:failed:`, in `songs._PER_SONG_KV` and SongKv.kt: path, mtime, when, the words), so the next nights
    pass over the song (`hearing_failed`, `_Listening.first`, `_count_due`; no slot, no separation) until its audio
    changes or `transcript.RETRY_DAYS` (30) go by, todo.py listing it; by hand it stays offered, and any hearing that
    comes to something (a transcript, nothing sung, Whisper's refusal) drops the note; after the words a waiting
    lookup goes first before the chords (`turns.hand_over`), the song read again; audio Whisper can't load (the vocals
    read it with auto-chords' own reader) noted as Whisper's alone, its chords made tonight, never heard again (no
    separation, no slot) until it changes, todo.py listing it under the words not heard, never the files auto-chords
    can't read; a bug one of the run's `errors` (exit 1), logged with its traceback, its chords made all the same
    (`_hearing_bug`). The cap counts the songs whose hearing started; `_count_due` counts as due the first
    `transcriptions` songs offered their words. kv
    `autochords:status` keeps `heard`, `silent` and `transcribe_problem`, which todo.py says ("Lyrics that couldn't
    be transcribed", with the songs whose audio Whisper can't load while that alone keeps their words unheard).
  - The command builds no `Hearing` where `youtube_fetch.transcribe_problem` says this machine can't transcribe;
    the pass then says why once a song waits for its words. The owner's decision of 2026-11-25: the nightly unit
    gets no GPU (nix/module.nix), so with the CUDA build it hears no words (its wgpu separator has no adapter), the
    to-do page says so, and the words come from caracole serve's jobs; with the CPU build it hears them on the CPU,
    about 7 times a song's length each.
- audio.py, `load_mono`: every model's audio, mono at a rate, through librosa (libsndfile: WAV, FLAC, Ogg, MP3), else
  torchaudio (FFmpeg, through torchcodec) for the AAC of an .m4a, as YouTube's audio always is (youtube.py) and an
  iTunes purchase, and for an MP3 whose first frame names no length where libsndfile's decode is more than
  `DISAGREES_S` (0.5 s) off its frames' length (`mpeg_frames.counted_length`; libsndfile stops at its guess, the size
  over the first frame's bitrate, with no error), a WARNING naming the file (the journal keeps it at the default
  verbosity; such a file is rare and worth seeing), and should FFmpeg then fail, libsndfile's part kept with a
  WARNING of how much of the file it is, as before the fix: every other file read as libsndfile reads it;
  btc.py `load_audio` and separate.py `frame_db` both read through it (beat_this its own loader, FFmpeg's first,
  beats.py: one loader for both is not built, as it would move every file's beat samples), and `load_librosa` gives
  numba a cache folder first (a hardened unit has no writable home).
- remeasure.py, `remeasure_once`, at `autochords_pending(remeasure=True)`'s start (the bulk `caracole autochords`
  over every song, never a staged job about one song, nor `--song`), once ever (kv `autochords:remeasured`): every
  song with no human sheet, not ignored, whose MP3 names no length and whose guess (`mpeg_frames.Count`'s `guessed`)
  is `DISAGREES_S` off its frames' length: its auto sheet made due again (`autochords_mtime` cleared), unless another
  caracole made it (`sheet_lyrics.auto_made_elsewhere`: never made again here by itself, so neither touched nor said
  made again); read short, its
  transcript (`transcript:`) and caracole's nothing-sung verdict (`transcribe:none:` by "caracole") dropped, heard
  from a cut-short mix, so it is offered its words again, the owner's not-sung (`by` "you"), `transcribe:failed:`
  (its setup's) and `transcribe:unreadable:` (Whisper's own, whole read) kept; where its wanted.txt line is exactly as
  caracole writes one with the guess (`wanted.retime_wanted`), the line and its record corrected and, its lyrics
  missing, LRCLIB and Megalobiz asked again (`lyrics_at` cleared, `megalobiz:checked:` dropped). Each such song a
  WARNING, the run's `AutoStats.remeasured` (its summary's "remeasured N whose MP3 names no length, made again: …")
  and kv `autochords:status`'s `remeasured`, which todo.py lists under "Made again: MP3s that name no length" for that
  run alone.
- align.py, pure Python too, is run.py's: how far to shift timed lyrics LRCLIB timed for audio of another length, from
  the chords and beats alone:
  - `lyrics_offset`: candidate shifts scored, the best taken only by a clear margin, else the plain lyrics as before;
  - `shifted_lrc` moves line and word stamps alike, so word-timed lines keep their words;
  - the shift said on a line of the sheet's after the song's name, after the video's credit for audio from YouTube,
    and kept as `raw["lyrics_shift"]`.
- The song's tempo (merge.py `tempo`: 60 over the median period of `_beat_grid`'s beats, halved past `TEMPO_MAX` and
  doubled under `TEMPO_MIN`, the sheet page's 40–200, then rounded; None under two beats) is the head's last line,
  after every note (sheet.py `tempo_line`, "Tempo: 120 bpm"), `Made.tempo`, and `raw["tempo"]` after `columns`, always
  (null for none); viewer/sheet.py reads the line as the page's `tempoSheet`, where Play starts. A raw without the
  member (made before 2026-12-06) is `relay_due`'s last reason, so each heard sheet is re-laid once, with no model
  (Relay.kt's `due` alike).
- What was heard plays along on the sheet's page (the owner's ask of 2026-12-06): render.py's `_auto_sheet` reads
  `raw["heard"]` (`heard_of`) and `raw["lyrics_shift"]` (`_shift_of`) into `_Sheet.heard` and `.shift`, which
  `build_viewer` snaps to the beats (merge.py `snap_to_beats`, as `build_sheet` does) and puts in the data as `heard`
  (viewer/sung.py `heard_chords`: each chord's start on the lyrics' clock, the audio's less the shift, and its index
  among the sheet's chords as written); viewer.js's pill plays them (viewer/AGENTS.md). Neither is in a page's inputs
  (render.py `_inputs`): what was heard is what the text was laid out from. Sources.kt's `auto` alike. Its chart
  rows are timed from it too (2026-12-07): merge.py `chart_rows(segments, beats, downbeats, lines)` runs the layout
  again (`_body`, `build_sheet`'s middle, whose `_synced_body` and `_chart` take a `rows` list to fill; `ChartRow`:
  each line of bars written and each bar's start and end, every time a line `x3` plays), which page.py's
  `chart_timing` holds to the sheet's rows as written (viewer/AGENTS.md); `build_sheet`'s bytes are unchanged
  (AutoSheet.kt `chartRows`, `body`; the corpus's `chart_rows` records in merge.jsonl).
- A song's lyrics transcribed from its own audio, which hearing.py composes from, for transcribe_job.py:
  - words.py, pure Python: where someone sings, from the stem's loudness against the mix's (`sung_spans`); the words
    outside it dropped (`guard`); nothing sung (`too_little_sung`: under `MIN_SUNG_S`, 10 s; `too_few_words`: under
    `MIN_WORDS`, 8, or `MIN_WORDS_A_MINUTE`, 20, each with its why, "sung 6.2 s", "5 words in 1:10 sung"); the lines
    (`lines_of`) and the enhanced LRC (`to_lrc`);
  - transcript.py, no third-party import (every page build asks it): kv `transcript:<id>` and `transcribe:none:<id>`
    (`keep_transcript`, `note_heard_nothing`, its `why` and `by`), `transcribe:unreadable:<id>` (`WHISPER_CANT_READ`,
    `note_whisper_cant_read`: audio Whisper can't load, which auto-chords reads; of the current audio alone), and which
    songs are offered one (`why_not_offered`, which also reads run.py's `autochords:failed:<id>`, its key
    `UNREADABLE`; "Whisper can't read its audio" for the second, `anyway` or not; a song with a `[lyrics]` record and
    no lyrics never, `anyway` or not, after a human sheet and before its lyrics' status, by the record alone and no
    `checked:` kv: `picked_without_lyrics`, `PICKED_NONE` "the record you picked (lrclib 9) has given no lyrics: pick
    another, or clear the pick" while missing, true whether its site answered it a miss or a record written by hand on
    a song missing under its own name waits its 30 days, `PICKED_UNREAD` while it is pending, the owner's rule of the
    databases first, as one record of one site is all that is asked; Not sung: chords only, which runs no Whisper, as
    before it, `why_not_unsung` and `offers`' `transcribed` weighing no record, `without_picks`). Its four records of
    a song's audio (`RECORDS`: the transcript, nothing sung, Whisper's refusal, a failed hearing) are "of its audio" by
    one rule, `of_audio`, the owner's "yes" of 2026-11-27 (a file moved, renamed or touched keeps what was heard of
    it): its path and mtime the song's, else the same bytes by its content key (`audio_key`: `audio_size`, and
    `audio_sha256`, a given file's 16 hex digits from its kept name, audio_store.py `given_sha16`, no read; any other
    file's SHA-256, read only once the sizes agree, once a process while its stat stays, `_HASHED`; written only while
    the file's mtime is the one the record names, so a file changed during a hearing, or replaced since the song's
    row was read, keys nothing); one with no key (kept before keys were) other audio once path or mtime differ; a read
    that fails no verdict, nothing kept; a page build after a bulk move or touch between scans reads each such file
    once a process. A read answers so and writes nothing (a page build,
    `search`, the to-do page); `follow_audio`, where a write is allowed, re-points such a record (its path and mtime
    the song's) and keys an unkeyed one of the song's path and mtime: music.py `scan_music` right after it links a
    song's file again, and the nightly pass (`autochords_pending`) before each song. auto-chords' own
    `autochords:failed:` stays by path and mtime (run.py drops it once the file changes: a moved file is tried once
    more). A move rewrites no auto sheet's raw (its `audio` and the version's `file://` URL name the old path until
    the sheet is made or re-laid again): `audio_path` is no column of a song unit (peer_sync.py `SONG_COLUMNS`), so a
    move alone changes no digest; a rename keeps the mtime (`autochords_mtime` still its audio's: not due), a touch
    makes the sheet the models' again (its transcript, by content, used: no Whisper). The phone's Relay reads the
    path and mtime, else a given file's name against the key, never a purchase's bytes: it keeps none of these records
    of its own;
  - separate.py: demucs-rs, a program run as a subprocess (`DemucsSeparator`; `SeparatorFailed` in its own words,
    its output read as UTF-8 with what isn't replaced; a wgpu demucs-rs that dies by a signal after "Done!" with the
    stem written, as it does from Python, has separated it, logged; on success, what it said of its device logged
    at INFO, as it names no adapter: its GPU shaders, NVIDIA's "NVVM" line), and
    each frame's loudness (`frame_db`, audio.py's `load_mono` and librosa imported inside);
  - transcribe.py: Whisper large-v3 (`WhisperTranscriber`), torch and whisper imported inside, after `os.environ`
    gets Triton's cache (`TRITON_CACHE_DIR`) and, where NixOS has the driver's libcuda, `LIBRARY_PATH` for the linker
    of Triton's kernels (nixpkgs' Triton names no libcuda folder: Whisper's word timing would try to build them on
    every 30 s, fail, and fall back; flake.nix's GPU build carries no Triton at all, the same fallback); that fallback's
    warnings (`TRITON_FALLBACK`, twice a window where no C compiler builds them, as in caracole-web's unit) kept back from the request's Output and said once at INFO;
    `SetupFailed`, the GPU's (`is_setup_error`: out of memory, CUDA, cuDNN, device-side; at load as while hearing)
    or the model's ("Whisper's model won't load": any other load failure, on the GPU too), never the audio's;
    `is_audio_error`, Whisper failing to load the audio.
  - hearing.py, the one place both models run, no third-party import at its top and no job's stages
    (`Hearing(cfg, separator=, transcriber=)`, for a job of stages, transcribe_job.py's `HearsWords`, or a pass alike):
    `vocals(song, on_doing=)`, the mix's loudness, the stem, the sung spans (`Vocals`); `words(conn, song, vocals,
    stamp, on_doing=, anyway=)`, words.py's rule applied (Whisper not run under `MIN_SUNG_S`; nothing kept on too
    few words), the transcript kept (`Kept`) or nothing sung noted with why, by "caracole" (`Nothing`); `anyway`
    skips both rules, Whisper run whatever the spans, its words kept within them, or all of them with no span (the
    whole song one), only no word at all nothing sung; `close`. `words` refuses (ValueError, in its own words,
    before Whisper runs) vocals that aren't this Hearing's current stem of the song's audio as it is now: another
    song's, of audio replaced since, or a stem the next song's separation removed (`_current`).
  - It works in a `transcribe-*` folder under the cache (`WORK_PREFIX`), one song's stem at a time, gone with
    `close`; one a killed job left is swept at the next job's start (`sweep`: a folder no live Hearing holds
    (`_held`), its `OWNER`, `.owner`, flocked while it lives, as another transcription asked for now may take the lock
    while this one lets the lookups have it).
  - It builds the default separator and Whisper once a Hearing, at their first use, Whisper run first on run.py's
    test tone (`_test_tone`); demucs-rs not (it fails on the song as on a tone, the setup's alike, and each run costs
    about 30 s). Its failures are `HearingFailed(kind, words)`, told apart as run.py's: the setup's and the audio's.
    The setup's (`"setup"`) record nothing against the song, which stays offered: `frame_db` failing on the mix,
    whatever it raises ("can't measure the audio here (…)": a reader's failure is no proof the audio is bad),
    `SeparatorFailed`, a stem `frame_db` can't read or one more than `SHORT_STEM_FRAMES` (4, 0.2 s) shorter than the
    mix ("the separator can't run here (…)"), and `SetupFailed`. The audio's (`"audio"`, "Whisper can't read the
    audio") is Whisper's own "Failed to load audio" on the mix alone (transcribe.py `is_audio_error`), noted as
    Whisper's alone (`note_whisper_cant_read`, kv `transcribe:unreadable:`), whichever job or pass heard it, never
    filed against the chords, as Whisper reads through the ffmpeg program and auto-chords through its own reader,
    which says; `why_not_offered` reads it ("Whisper can't read its audio", after a site's lyrics, ignored and a human
    sheet, which come first) until the audio changes, or by hand (`anyway`, `caracole transcribe --force`, after an
    ffmpeg or Whisper upgrade), a refusal adding what to do (`refused_for`, `WHISPER_UNREADABLE_DO`);
    anything else Whisper raises is a bug, raised as it is, filing nothing; and nothing sung is noted.
- Which words go under the chords (sheet.py `make_sheet`): a site's lyrics whenever the song has any (a site's
  verdict that it is instrumental wins too: a chart alone, the transcript kept unused), else the
  transcript of its current audio (transcript.py `transcript_of`: of its own audio by `of_audio`, its path and mtime
  or, moved, its bytes), else none.
  - A transcript is used as timed lyrics whose duration is the audio's: no `synced_for`, no shift searched. The sheet
    says `transcript.NOTE` after the credit and the shift's line.
  - The version's `raw` gets `lyrics_source` "transcript", `transcript` (the LRC) and `transcript_made_at`, and none of
    the three otherwise; `raw["lyrics"]` stays "synced".
  - A sheet over the song's own lyrics (synced or plain, no transcript) keeps `raw["lyrics_key"]`, 16 hex digits of
    the SHA-256 of their plain text, its lines stripped and its blank runs folded (sheet.py `lyrics_key`,
    `song_lyrics_key`): `_skip_reason` makes it due again once the song's are other words; one with no key (made before
    it) never for that.
  - `_skip_reason` makes the song due again when such a sheet finds a site's lyrics or an instrumental verdict, or finds the kept transcript's
    `made_at` is not its own (other audio, or transcribed again), and when a sheet of none finds a transcript (not for an instrumental song).
  - youtube_sheet.py's `holds` says "chords over the transcribed lyrics" for it.
  - Those are a sheet's that keeps no `heard` alone (made before E12: the models', the design's R4). Since E13 (R2) a
    sheet that keeps it is never due for its words: `_skip_reason` says `RELAID` while they changed, else "up to date";
    other audio than it was heard from (`_skip_reason`'s new audio, checked first) or a sheet gone makes it the
    models' again, words or not. It is re-laid only where `sheet.relays_here(song)`: heard from the audio this side
    holds now (`autochords_mtime` its `audio_mtime`, never the path), or this side holds none (`audio_path` empty: a
    sheet taken from another caracole). Its words re-lay it with no model and no audio:
    sheet.py `relay_due(song, raw, noted=None)`, those same reasons moved as they were, plus a sheet over a site's
    words (keyed) whose song has none now or is instrumental (what a pick taken back made due by clearing
    `autochords_mtime`), and a keyed timed sheet whose `raw["synced_lyrics"]` isn't the song's `synced_key` now, one
    it has (the same words timed otherwise, a record picked for another cut: what a pick made due by clearing it;
    untimed now, or keyless, up to date; Relay.kt `due` alike); `relay(song, raw, noted=None) -> Made`, `make_sheet`
    over `read_heard(raw["heard"])`, the
    video `raw["youtube"]` names and `noted` (`Noted`: transcript, silent, said; by default `noted_in(raw)`, what it was
    laid with), `Made.kept` the raw's `RELAY_KEEPS` (`audio`, `youtube`, `made_on`, `made_by`, `models`, `runtime`,
    `audio_name`, `audio_sha16`) that `raw_of` writes in their places, so the raw is a fresh hearing's but for those
    (`test_a_re_lay_is_the_sheet_the_models_would_have_made`), a pure function: no clock, no kv, no machine
    (`test_two_caracoles_re_lay_the_same_sheet_over_the_same_words_alike`). sheet_lyrics.py: `noted_of(conn, song,
    raw)`, this caracole's kv (`transcript_of`, `heard_nothing`, `said_not_sung`) only where the song has audio here
    and `relays_here` (a file moved and relinked with its mtime is the same audio), else `noted_in`; `relay_reason`,
    None for a sheet without `heard`, for one heard from other audio (`relays_here`), and for one whose `heard`
    `read_heard` refuses (a newer contract, a damaged record:
    neither re-laid nor due, a WARNING once a process by song and reason, only where a re-lay was otherwise due);
    `relay_onto_sheets(conn, cfg, overrides=None, only=None, *, between=None) -> list[Song]`, `render_all`'s second
    step after `lyrics_onto_sheets` (which now takes only sheets without `heard`: none handled by both): one query
    over the kept auto versions whose raw has `heard` (of `only`'s ids in the SQL), no file read, each candidate read
    as it is before its re-lay
    (`between` two, overrides.toml read again after a hand-over), not ignored, no human sheet; `set_raw` and
    `keep_file` in one savepoint, info.json after (its failure said as its own, the sheet re-laid all the same); one
    that can't be laid or written logged, the others go on, never a miss, a bug one of `errors=` (the nightly pass's
    `stats.errors`, exit 1); the version's row (`tab_id`, `url`, `fetched_at`) untouched. `autochords_pending`'s
    `_due` re-lays a `RELAID` song itself (its words heard that night, say), counted `AutoStats.relaid` ("1 laid out
    again over new words"), apart from generated, skipped and failed. The staged jobs' chords stage re-lays first
    (staged.py `_relaid`, in `_autochords_sheet` and lyrics_pick.py's `chords` before its auto-chords check: no model,
    no hand-over, its words `holds`'), where `relays_here` (new audio a job brought, a file or a video, is heard by the
    models), and a pick or a clear clears `autochords_mtime` only for a sheet without `heard` (lyrics_pick.py
    `_models_remake`); transcribe_job.py's `_sheet_to_make` takes `RELAID` as a sheet to make.
  - A sheet another caracole made (E14, the design's R3 and R5): its raw's `made_by` not this side's id
    (sheet.py `made_by_another(raw, own)`, sheet_lyrics.py `made_elsewhere(conn, raw)` and `auto_made_elsewhere(conn,
    song_id)` by peer_sync.py `own_id`, a read; a raw that names none, made before E12, is this side's own, as
    ever). `_skip_reason(..., asked=False)` checks it before the audio's mtime (a take writes none; this side's
    `autochords_mtime` says nothing of whose the sheet is): `MADE_ELSEWHERE` ("made by another caracole from your audio
    there", sheet_lyrics.py's) by itself, whatever audio this side holds or gets, `RELAID` while its words re-lay it
    (`relays_here(song, elsewhere=True)`: from its own `heard`, never this side's transcript, `noted_of` giving
    `noted_in`); `_count_due` counts it nowhere, no failure, the to-do page and the card its chords done
    (youtube_fetch.py `song_state` CHORDS). None (made here, this side its maker, its one auto version's tab id kept)
    for an ask: `autochords_pending(only=, asked=None)`, `asked` by default whenever `only` names songs (`caracole
    autochords --song`; staged.py `_autochords_sheet`, which skips `_relaid` for such a sheet: a sheet from a video,
    from an audio file, a transcription's chords; transcribe_job.py `_sheet_to_make` asks `asked=True`); a lyrics pick
    is no ask (lyrics_pick.py `chords`: re-laid, else skipped in `MADE_ELSEWHERE`'s words, no model). And None for its
    chords alone (`lyrics` "none", no transcript of its own) once this side keeps a transcript of its own audio and no
    site has words or an instrumental verdict, while transcript.py `WORDS_WIN` (§11.5's yes, one constant: False
    leaves it; `why_not_offered` offers it either way, the card's Transcribe by hand); never one the owner said isn't
    sung (the raw's `not_sung_by` "you", the one trace of their word that crosses a sync). run.py `_words_replace`
    says which sheets words would replace, and `_hears_here` whether a pass spends Whisper and a slot on the song
    (an ask, a sheet of this side's or none, else `_words_replace`), `_Listening.first` and `_count_due` alike: a sheet
    made elsewhere over a transcript or a site's words is never heard again here. A lyrics pick on one whose `heard`
    can't be read says so (lyrics_pick.py `ELSEWHERE_UNREAD`: ask for a new sheet here); the to-do page says its
    chords were done on your other caracole (todo.py), the card's `youtube` note still says YouTube's (a later task).
    `caracole peer new-id` makes every earlier sheet another's.
- export.py, for the phone (nothing on the computer runs it but `nix build .#chord-models` and its tests): BTC and
  beat_this as ONNX graphs, `CONTRACT` what each takes and gives, torch's TorchScript exporter at opset 17:
  - `export_btc`: `btc-graph.onnx`, raw log-CQT frames (`features`, [N, 108, 144]) to `logits` ([N, 108, 170]),
    normalized inside in float32 as btc.py does (a window's frames past the audio's end are the checkpoint's mean),
    its layer norms' unbiased std written out, nothing folded; every tensor of the state dict an external initializer
    at its offset in the authors' `btc_model_large_voca.pt`, copied beside it unchanged, its bytes checked there:
    BTC's weights are never re-hosted; its `metadata_props` the float32 `mean` and `std` it normalizes with (a
    window's frames past the audio's end are padded with that mean, never 0) and the file's `weights_sha256`, the one
    thing that says which `.pt` belongs beside it;
  - `export_beats`: beat_this's final0, `spect` ([1, T, 128]) to `beat` and `downbeat`, and with `fp16` its weights
    stored as float16, cast to float32 as it loads; its nine attentions over time (`_ATTENDS_OVER_TIME`: the
    frontend's three a frequency band, the transformer's six a head) each one Scan of MatMul, Softmax and MatMul over
    a slice at a time (`_attention_by_slices`), the whole attention's answers to the bit in a fraction of the memory
    (a 1500-frame chunk's scores and softmax were two [32, 1, 1500, 1500] float32s at once, 576 MB of the phone's
    peak, `_attention_by_slices`' docstring);
  - `pt_offsets`: each tensor's offset and length in a checkpoint in torch's legacy format (pickles, then each
    storage's raw float32 bytes), since the phone will fetch such a file read by `_Strict`, the standard library's
    pure-Python unpickler guarded opcode by opcode (its notes): protocol 2's opcodes alone, the six globals of
    `_ALLOWED`, stand-ins that run nothing, BUILD only on a numpy dtype and a state dict's `_metadata`, no dictionary
    key but a text or a number (a deep tuple's hash overflows CPython's C stack), no read past the file's end
    (`_Bounded`); each record checked again where it is used, every failure a ValueError; it imports no torch.
    tests/helpers/legacy_pt.py writes such files with the standard library, so its tests run in any shell;
  - tests/test_autochords_export.py holds them to torch's answers in `.#autochords` (ONNX Runtime and mir_eval, its
    test-only packages): BTC's max abs 1e-4 and every argmax, beat_this's 1e-4 in fp32, the fp16 one 1e-2 on seeded
    frames and beats F ≥ 0.99 on music, the same bytes twice, and the sliced attention's answers bit for bit the
    whole one's (`sliced=False`) at 300 MB less peak over a chunk (a fresh process's VmHWM: `ru_maxrss` a child keeps
    from the process it was forked from).
- What the phone's port is held to, the conformance corpus's `autochords` area (tests/test_conformance_autochords_models.py,
  in `.#autochords`): the committed clips, tests/fixtures/autochords/*.wav (CC0, made by tests/helpers/synth_music.py,
  `render(spec, seed)`, pure Python, their README's table each one's spec), and PyTorch's answers on them, on one
  thread, as its sums' order moves the last bits with the threads (tests/helpers/autochords_reference.py,
  `reference(path)`: the computer's every step, BTC's and beat_this's own code; `python -m
  tests.helpers.autochords_reference IN OUT` the same for the owner's songs, never committed; its length read_audio's,
  and a song whose decoded samples, mel frames and length disagree by more than 0.1 s not written, saying which,
  `lengths_disagree`; `--hearings IN OUT` the compact one, the corpus's `hearing` record of each song,
  `hearing_record`, its `file` its name and SHA-256, `<stem>.hearing.json`, beside `meta.json`, models.jsonl's gates
  as committed, for ParityRunTest and the bench's B1 mode):
  - `vectors/autochords/frontend.jsonl`: each clip's log-CQT (float32) and log-mel (stored as float16), their frames'
    norms, its samples' SHA-256 and mutagen's length; three excerpts' log-CQT (long.wav's 2048, 2049 and 4095 samples
    from its second chunk on, btc.py's last chunk alone); its meta's `gates`, the design's B1 feature gate
    (`FRONTEND_GATES`: equal frames, each frame's cosine median ≥ 0.9999 and least ≥ 0.999 over the frames not
    silent, a silent one within 1e-3 of its floor and the phone's silent too);
  - `models.jsonl`: BTC's logits of that log-CQT (the last window padded with the mean), each frame's top two and
    margin, the chords; beat_this's logits of that log-mel as stored, its beats and downbeats; the chords and beats
    as played;
  - `data/caracole/autochords/frontend.json` (`frontend_json`, 67 KB): librosa 1.0's CQT of one chunk as it ran,
    watched step by step (each `audio.resample` and each `__cqt_response`: its STFT and its sparse complex64 basis),
    the lengths its scale divides by, btc.py's settings (`LOG_FLOOR` among them), and beat_this's mel window, norm and
    slaney filterbank (sparse): never recomputed on the phone, `:autochords`' resource;
  - `data/caracole/autochords/btc-graph.onnx` and `models.json` (the pins: each file's bytes and SHA-256, BTC's git
    blob, repository and commit, its mean and std, each model's name for `raw["models"]`), exported in the test from
    the shell's model files, the same bytes as `.#chord-models`; on the phone `:ml`'s resources, so a build with `:ml`'s
    (`:core` leaves `caracole/autochords/` out of its resources, so a build without `:ml` carries none of it);
  - every record checked against `BTCRecognizer.recognize` and `detect_beats` on the clip, exactly;
  - the gates the phone's runtime is held to, in models.jsonl's meta record (`gates`, the test's `GATES`, the
    design's §4.2): BTC's argmax equal on every frame but where the stored top-two margin is under 1e-3, its logits
    within 1e-4; beat_this's fp32 logits within 1e-3; the fp16-stored file's beats and downbeats at F ≥ 0.99
    (±0.07 s, mir_eval's 5 s trim), no logit bound. `test_onnx_runtime_meets_the_gates_on_the_stored_inputs` reads
    them there and holds this machine's ONNX Runtime to them;
  - the bytes hold on a CPU of the meta's `cpu_capability` (torch's kernels); on another the byte check is skipped,
    saying so, and the gates are the check.
  - around the models, pure functions of no model file, made in the test's own process: `peaks.jsonl` (beat_this's
    minimal postprocessor over seeded logits, int8 q·0.125 or float32, and hand-made edges), `chunks.jsonl`
    (`split_piece` and `aggregate_prediction` of every piece of 0 to 4,000 frames, each length's chunk starts and
    lengths and the runs each chunk fills, int32 deflated), `scores.jsonl` (mir_eval's WCSR by `majmin` and `tetrads`,
    `mir_eval_wcsr`, evaluate()'s own steps, and `beat.f_measure` untrimmed and after `trim_beats`, with their edges
    and refusals) and `data/caracole/autochords/scores.json` (mir_eval's pitch classes, qualities and MAX_TIME);
- its default-shell half, tests/test_conformance_autochords.py: `labels.jsonl` (btc.py's vocabularies, common names,
  `spell_for_key`, `frames_to_segments` and `round(k · FRAME_SECONDS, 3)`, over test_autochords_models.py's
  `COMMON_NAMES`, `SPELLINGS` and `FRAMES` and seeded songs and frames) and `data/caracole/autochords/labels.json`
  (btc.py's tables).
