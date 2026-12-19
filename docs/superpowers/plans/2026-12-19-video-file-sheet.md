# A song's sheet from a video file

Status: a plan, for review; no code is written yet.

The owner's ask (2026-12-19): "should just extract the audio from the video file, this should reuse most of the same
code as getting music from an audio file, essentially audio extraction -> same pipeline as before."

## What is there now

- `audio_store.sniff` takes an MP4 of an `isom` or `mp42` brand for an M4A, and mutagen reads it when it has a sound
  track: an ordinary .mp4 is accepted today and kept whole. MOV (`qt  `), MKV and WebM are refused (415).
- caracole serve holds an upload's body whole in memory (server.py), 128 MiB at most. The phone spools its body to
  `.upload-<id>.part` (AudioStore.stage).
- The job (`caracole audio --upload`) finds a staged audio file; the dialog needs its length, tags and names first.

## Decisions

1. **One step before the pipeline.** A video has its sound (its first audio track) taken out, and that audio file is what
   is staged, hashed, kept and heard. After `stage` and `keep` nothing knows there was a video, but for the name it was
   given under ("Artist - Title.mp4", which names the song as an audio file's name does).
2. **What a video is, by its bytes.** Matroska or WebM: the EBML magic. MP4 or MOV: `ftyp`, and a `vide` handler
   in a `trak` of its `moov`, found by a small bounded box walker written on both sides. An `ftyp` file with no `vide`
   track goes the way it went (M4A, or refused): an M4A's cover is no track, so it is unchanged. One with
   `vide` and no `soun` is refused with no program run.
3. **The sound is copied where the store keeps its codec, else written again losslessly.**

   | Codec | Computer | Phone |
   |---|---|---|
   | AAC | copied, `.m4a` | copied, `.m4a` (MediaMuxer) |
   | MP3 | copied, `.mp3` | copied, `.mp3` (its frames, as they are) |
   | Opus | copied, `.ogg` | copied, `.ogg` from Android 10; before it decoded |
   | ALAC, FLAC, Vorbis | copied, `.m4a`, `.flac`, `.ogg` | decoded to 16-bit WAV, where Android has a decoder |
   | others (PCM, AC-3…) | FLAC, 16-bit, two channels at most | the same WAV, where Android has a decoder |

   A copy that fails is tried once as FLAC. FLAC at 16 bits is exact for 16-bit PCM, not for 24-bit or float.
   At most `MAX_SECONDS` + 1 s is taken, so a film costs no more than a long song and is then refused as too long.
4. **ffmpeg and ffprobe on the computer**, in a new `video.py`, run as youtube.py runs yt-dlp: an argument list, no
   shell, `ytdlp_env`, a session of its own killed whole at a timeout (10 minutes), a Ctrl-C or a stop (`_CtrlCHeld`,
   `_stop`). The input is anyone's: the demuxer is forced from the bytes (`-f mov`, `-f matroska`), and
   `-protocol_whitelist file` keeps it from opening anything else. `+bitexact`, so the same video gives the same bytes
   and "has this file's audio already" holds. MediaExtractor and MediaMuxer on the phone.
5. **Where it runs.** In the upload's own request, before the store's lock is taken: serve gives each request a thread, so
   no other route waits, and the dialog hears a refusal at once. serve's stop also ends an extraction under way
   (`video.stop_all`), as its session hears no Ctrl-C. `caracole audio FILE` extracts before it takes caracole.lock.
6. **Where the video lies meanwhile.** A 0700 `video-*` folder under `cache_dir`, gone when the request or command ends,
   however it ends; one a killed process left is deleted a day after, at the next extraction. Never in `state_dir`,
   which is backed up. On the phone, the store's spool, under the sweep it has.
7. **Limits.** An uploaded video: 1 GiB (`VIDEO_MAX`), on both sides (the phone's `Route.limit` is an Int).
   `caracole audio FILE` takes any size. What an upload leaves staged keeps `AUDIO_MAX`, 128 MiB: a video's sound past it
   is refused. The store now says 413 for an audio file between the two limits, where server.py did; the
   page still refuses it unsent.
8. **Dependency.** `ffmpeg-headless`'s `bin` goes on the auto-chords wrapper's PATH. The auto-chords package's
   closure has that very store path already (checked on the laptop's built 1.2.0), so it grows by nothing. The default
   package makes no sheets from audio and gets none. docs/deploy.md's Ubuntu steps install ffmpeg already. No change
   to the NixOS module. Without ffmpeg a video is refused in words saying so, the chooser offers audio alone, and audio
   files work as before.

## What was tried

ffmpeg 9.0.2 on 2 s clips (2026-12-19): MP4, MOV and MKV with AAC, MKV with MP3, WebM with Opus and with Vorbis (copied);
MKV with AC-3, MOV with PCM (to FLAC). Each result was the same bytes twice, and today's `audio_store.examine`
read each with its length, artist and title. ffprobe on a clip with no sound exits 0 and lists no stream.
Nothing was tried on Android.

## Containers

- Computer: MP4, M4V, MOV, MKV, WebM.
- Phone: the same, as far as its MediaExtractor reads them. MOV is the one to prove on a device. A codec with no
  decoder there (AC-3, say) is refused: "can't be read".

## Tasks, each test first, a commit each

1. **video.py** and tests/test_video.py: `sniff`, the box walker, `sound_of`, the folder and its sweep, `stop_all`. Clips
   made by the ffmpeg under test: each container and codec above, no sound, cut short, no ffmpeg, a timeout, an
   interrupt, nothing left behind, a walker given hostile sizes (a box count cap). flake.nix: ffmpeg-headless in the
   dev shells and the checks; nix/package.nix: the wrapper and the check inputs.
2. **The store and the command**: `stage` takes bytes or a stream. It reads up to `AUDIO_MAX` in memory as now, and
   writes to disk only a video, or an MP4 past that. `given(cfg, file)` gives `caracole audio FILE` the file itself or
   its sound; `AudioRequest` carries the name it was given under.
3. **The server**: a `spool` route (the phone has one) gets a reader of the body, not its bytes. A body cut short is the
   400 it is now, never part of a file staged; what a refusal left unread is drained after the answer, so the client
   reads it. `POST /audio/upload` takes `VIDEO_MAX`.
4. **The page**: `audio_member` gains `video_limit` (0 with no ffmpeg) and `video_too_big`. library.js: the chooser's
   types, the limit by the kind of file, the dialog's words ("Choose an audio or video file"), and what it says while
   the sound is taken out after the last byte is sent. The card's layout, and the line under Make a sheet, stay the
   other lane's.
5. **The corpus**: audio_store.json gains the limit and the new refusals; audio_store.jsonl the sniff's and the walker's
   answers; audio_routes.jsonl a video's scenes. Today's "clip.m4a" (pictures, no sound) changes its words, and the
   oversized body becomes `VIDEO_MAX` + 1. Same commit: the Kotlin below that replays it.
6. **The phone**: core's AudioStore gets the rules and an injected `Sounds` (a video in, its sound out) beside its
   `Examiner`; a second spool for the sound, the video's deleted first; PhoneDeps, AudioRoutes' limit, LibraryPage.
   `:ml`'s VideoSound does it with Android; AudioShare.chooser offers video types when the page asks for them. The share
   sheet's manifest and ShareActivity are untouched.
7. **Docs**: usage.md, deploy.md, install.md, the AGENTS.md of each folder touched, package.nix's comment.

Then `gates --targeted`, Gradle's `:core`, `:server`, `:app` (and `:ml`'s JVM tests in the ml shell), each under the heavy
lock. For a device, not run here: a new `VideoSoundTest` (`device-test.sh --ml`), and AudioRoutesOnDeviceTest.

## Least sure of, for the review

- **1 GiB.** At usual phone bitrates a 4-minute song is about 0.5 GB in 1080p, but about 1.4 GB in 4K, which would be
  refused from the page. 2 GiB or more needs the phone's `Route.limit` to become a Long.
- **Extracting in the request, not in the job.** The dialog needs the length, the tags and any refusal, and a copy
  takes seconds. But a re-encode to FLAC (PCM, AC-3), or a slow disk, holds the request with no progress to show.
- **The phone's fallback to WAV.** Two channels at 48 kHz reach 128 MiB in 11.6 minutes, where the computer's FLAC goes on.
  It is also the least tested part: only a device can run it. Dropping it would refuse Vorbis WebM and PCM MOV.
- **MediaMuxer's AAC** may write an edit list or a brand that shifts the length or the decode slightly against the
  computer's for the same video. The two were never held to the byte here, but the length does go to the lyrics sites.
- **An MP4 with a picture track and no ffmpeg** was accepted whole, as "M4A", and is now refused. That follows "the video
  is never kept"; an audiobook whose chapters carry pictures meets the same rule.
