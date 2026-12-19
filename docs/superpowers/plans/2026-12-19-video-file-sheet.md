# A song's sheet from a video file

Status: reviewed and revised (2026-12-19), then implemented.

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
2. **What a video is.** Its first bytes say what it may be: Matroska or WebM (the EBML magic), or an `ftyp` file. Of an
   `ftyp` file, ffprobe's tracks decide on the computer, `:autochords`' Mp4 on the phone (the `Sounds` the app injects):
   an M4A with no picture track (a cover is none) is the audio file it was, unchanged.
3. **The sound is copied where the store keeps its codec.**

   | Codec | Computer | Phone |
   |---|---|---|
   | AAC | copied, `.m4a` | copied, `.m4a` (MediaMuxer) |
   | MP3 | copied, `.mp3` | copied, `.mp3` (its frames, as they are) |
   | Opus | copied, `.ogg` | copied, `.ogg`, from Android 10 |
   | ALAC, FLAC, Vorbis | copied, `.m4a`, `.flac`, `.ogg` | refused in words |
   | others (PCM, AC-3…) | FLAC, 16-bit, two channels at most | refused in words |

   A copy ffmpeg refuses is tried once as FLAC. At most `MAX_SECONDS` + 1 s is taken. The phone's tags are the video's.
4. **ffmpeg and ffprobe on the computer**, in a new `video.py`: an argument list, no shell, `ytdlp_env`, `-nostdin`, a
   Popen polled so that it is killed at its time (2 minutes for an upload, 10 for a file of your own) and as soon as the
   client is gone. It stays in caracole's own process group, so a Ctrl-C reaches it and systemd's stop ends it: no
   registry. The input is `file:` and its absolute path (a name with a colon or a dash first), the demuxer forced,
   `-protocol_whitelist file`, `-map_chapters -1 -vn -sn -dn`, `+bitexact` (the same video, the same bytes).
5. **A damaged video is refused.** ffmpeg exits 0 on one cut short. The sound's length is held against the track's own
   (ffprobe's, or Matroska's DURATION tag): short by more than 0.5 s and 2 %, refused. Where only the container's
   length is known, a track may really be shorter than the picture: refused only if ffmpeg complained too. Matroska
   states when a track ends, so the time of its first packet is taken off; a length ffprobe guessed is none, and a file
   that states none is refused only where ffmpeg met its end early. A FLAC is written again, never copied: it would
   state the length it had before a cut.
6. **Where it runs.** In the upload's own request, with no store lock held; `caracole audio FILE` before caracole.lock.
   One extraction at a time, behind a lock of its own.
7. **The newest upload wins.** An extraction takes seconds to minutes, in which another file may be chosen: each upload
   takes a number as its request begins (`audio_store.begin`), and under the store's lock one older than the newest
   staged stages nothing and deletes nothing ("That upload is gone…"), on both sides. serve also stops one whose client
   went away.
8. **Where the video lies meanwhile.** `cache_dir/video-<16 hex>/`, 0700, its files 0600, held by an flock, deleted
   with its request or command; one a killed process left, which nothing holds, goes at the next extraction and
   as serve starts; as serve stops, it ends the extraction running and deletes its folder. The sound is read from there and written into the store as any upload is (0600), never
   renamed. On the phone, the store's spool, under the sweep it has.
9. **Limits.** An uploaded video 1 GiB (`VIDEO_MAX`), on both sides; `caracole audio FILE` any size. What an upload
   leaves staged stays `AUDIO_MAX`: a video's sound past it is refused (`-fs` just above it bounds the file). Room is
   checked from the Content-Length before a byte is read, and again as the body is spooled. A body is refused by its
   first bytes and its stated length before the rest is read, and what is left unread is drained for 30 s at most.
10. **Dependency.** `ffmpeg-headless`'s `bin` on the auto-chords wrapper's PATH, in that package's closure already; the
   default package gets none. `ffmpeg_bin` (`$CARACOLE_FFMPEG_BIN`) names another, its ffprobe beside it. No change to
   the NixOS module; docs/deploy.md's Ubuntu steps install ffmpeg already. Without it: an MP4 caracole reads today
   as an M4A is kept whole, as now, up to `AUDIO_MAX`; MOV, MKV and WebM are refused, saying ffmpeg is missing.

## What was tried

ffmpeg 9.0.2 on 2 s clips (2026-12-19): MP4, MOV and MKV with AAC, MKV with MP3, WebM with Opus and with Vorbis (copied);
MKV with AC-3, MOV with PCM (to FLAC). Each result was the same bytes twice, and today's `audio_store.examine`
read each with its length, artist and title. ffprobe on a clip with no sound exits 0 and lists no stream.
Nothing was tried on Android.

Cut in half, an MKV and an MP4 gave part of their sound with exit 0 and a line on stderr ("File ended prematurely",
"partial file").

## Containers

- Computer: MP4, M4V, MOV, MKV, WebM.
- Phone: MP4, M4V, MKV and WebM with AAC, MP3 or Opus. MOV is promised in the docs only once a device test passed.

## Tasks, each test first

1. video.py, its config and tests/test_video.py (real ffmpeg, `slow`); conftest pins ffmpeg to none, as yt-dlp is.
2. The store (`begin`, `stage` of a stream, `given`), the command, the name a file was given under.
3. The server's `spool` route, its bounded drain, the client gone; serve's sweep.
4. The page: `audio_member`'s `video_limit` and `video_too_big`, library.js's chooser, drop and dialog words.
5. The corpus and the phone together: the rules and words as data, the sniff's answers, the routes' scenes with an
   injected extractor (a committed fixture's bytes), the oversized case a length with no body; core's AudioStore,
   AudioRoutes, LibraryPage, PhoneDeps, the app's PhoneSounds (src/ml), AudioShare.chooser. unported.toml names what isn't ported.
6. Nix, the docs, the AGENTS.md files; the root AGENTS.md's invariant on what serve writes for an audio sheet.

A held fake extractor tests the order of two uploads. Then `gates --targeted` and Gradle's affected modules, under the
heavy lock. For a device, not run here: `PhoneSoundsTest` (`device-test.sh --models PhoneSoundsTest`), AudioRoutesOnDeviceTest.
