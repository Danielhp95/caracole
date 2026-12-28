# Chords from audio

Some songs have no chords on any site. With this optional add-on, caracole listens to the song
and writes the chords itself, on your computer.

The result is a draft, and the sheet says so ("auto-generated, unverified"). If a site gets a
proper sheet later, caracole uses that one.

## Where the audio comes from

- A file you bought. Put it in `~/Music` and caracole matches it by its tags.
- YouTube. The nightly run takes the audio of a few songs that have no sheet.
- A video you choose. Paste its link on the library page and the sheet is made right away.
- A file from your computer: the **+** on the library page (or drop the file on it, or a song's
  Make a sheet, Choose an audio or video file), or `caracole audio FILE`. caracole keeps a copy as the song's audio,
  in place of anything it had, and makes the sheet right away. Of a video (MP4, MOV, MKV, WebM) it keeps the sound
  alone.

Whichever it is, it is also the song's recording: the song's sheet plays it, and lights the beat it is at
([Reading a song](sheets.md)).

A video you choose or a file you give makes a sheet for any song that isn't ignored, even one with a sheet from a
site: its auto chords are then made beside it (`sheet (auto).html`, the card's **Make auto chords**, then its Auto
chords row), and the site's sheet stays the song's sheet, in its songbooks and exports. Auto chords you asked for so
stay when a complete sheet comes later; those caracole made by itself only stand in for one, and go. The nightly run never does
that by itself: it takes audio from YouTube and makes chords only for songs with no sheet. A video for a song with
audio of its own (a purchase, or a file you gave) is still refused: auto-chords uses that audio.

An MP3 that never says its length (a recorder's, with no Xing or VBRI header) is measured by its frames and heard
whole, and a sheet an older caracole made from only its first part is made again once, by itself.

Each sheet remembers what was heard (the chords with their times, the beats, the song's length), which caracole
made it, from which file (its name and a hash of its bytes) and with which models. A song has one
sheet from audio, whichever of your caracoles made it. A sheet made before this remembers none of it, and is left as
it is.

A sheet made on your other device (taken at a sync) is kept as it is: the nightly run here never makes it again, even
from audio of the song this computer has or gets later. New words lay it out again, as below. To replace it, ask for a
sheet here: an audio file, a video, `caracole autochords --song`, or Transcribe the lyrics. The sheet is then this
computer's. One exception: if every lyrics site missed and this computer hears the words in its own audio, its sheet
over them replaces a chords-only one from the other device. A copied database given a new id (`caracole peer new-id`)
counts every sheet made before as the other caracole's. If both devices made one before a sync, the sync asks which
to keep, and says of each who made it, from what, and over which words.

Taking audio from YouTube goes against its robots.txt and its terms of service. That is your
call. `[providers.youtube] enabled = false` in caracole.toml turns it off, and the add-on then
works from your own files only. caracole never tries to get around a block.
More on this: [the sites caracole reads](sources.md).

## Tempo

The sheet's head says the song's tempo, worked out from the beats heard ("Tempo: 120 bpm": 60 over the median beat,
halved or doubled into 40–200, rounded). The Harmony tab's Play starts at it, and says "the song's" while it does; − and
+ still change it for that sheet. A sheet with no beats heard says none, and plays at 80 as before. A human sheet that
states its tempo on a line of its own ("Tempo: 96", "Tempo = 96 bpm") plays at it too. A sheet made before this gains
the line once, laid out again from what was heard, with no model; the phone does the same.

## Playing along

The sheet's page plays its chords along with the song as it scrolls: **♪** in the scroll's pill, each chord as long
as it was heard (snapped to the beats, as the sheet was laid out), at the song's tempo or the one − and + set while it
is on, the line being sung kept a third of the way down with a bar under it filling as it goes, the chord sounding
and its shape on a small card above the pill. It needs what was heard, which a sheet keeps since 2026-11-27;
a sheet made before shows no **♪**. The computer's pages and the phone's play the same chords at the same times.

Its chart rows (the intro, an instrumental, the outro, or a whole song's chart) are lit as they play too, the bar
playing in a darker cell, with a short bar under it filling over its beats while **♪** plays. Nothing more is kept for
it: the page lays the sheet out again from what was heard (over its timed lyrics, then over none) and times only rows
that come out exactly as the sheet writes them.

## Lyrics

When a site has the lyrics, the chords go over the words. If the lyrics were timed for a
recording of another length, caracole shifts them to fit and says so on the sheet.
When lyrics arrive after the sheet was made, become other words, or come timed otherwise (another record of the same
words picked for your cut), the sheet is laid out again over them in seconds from what was heard, without listening to
the song again. A sheet made before caracole kept what was heard is made again by the models instead, as before (for
the same words retimed, only when you pick them), and one made before caracole kept track of its words isn't made
again for other words.

When no site has them and the song has audio of its own (YouTube's, a purchase's or a file you gave it),
**Transcribe the lyrics** on the song's card (or `caracole transcribe`) writes them down from the audio with Whisper.
The sheet is marked as transcribed, and lyrics from a site replace them later.

A sheet from a video you paste, or from a file you give, does this by itself: the lyrics sites first, then, if every
one missed, the words heard from the audio, then the chords over them. If the transcription fails, you still get the
chords, and the card still offers Transcribe the lyrics. `[autochords] transcribe = false` in caracole.toml turns this
off.

The nightly auto-chords run does the same for up to three songs a night, newest first, before their chords
(`[autochords] transcribe_per_run`, 0 for none). A song past that gets its chords tonight and its words on a later
night, and its sheet is made again then. On a CPU each song heard takes about 7 times its length, so three 4-minute
songs are about an hour and a half. If hearing a song fails (the separator, a stem cut short, Whisper's setup), the
night stops hearing, and the next nights pass over that song for 30 days, or until its file changes, so that the
others are heard; the to-do page lists it, and its card still offers Transcribe the lyrics.

With the GPU build (`autochords-cuda`), the nightly unit hears no words: its separator needs the GPU, and the nightly
unit doesn't see it. The to-do page says so. The words then come from the library page's jobs: a sheet from a video,
or Transcribe the lyrics on the song's card. With the CPU build, the nightly unit hears them on the CPU.

Audio Whisper can't read still gets its chords, wherever its words were to be heard. caracole then stops offering to
transcribe it until the file changes, and the to-do page lists it.

When caracole gets it wrong, the card lets you say otherwise. A song in which nothing sung was heard has **Transcribe
anyway**; one whose sheet is over its transcript has **Not sung: chords only**, which drops the words and never hears
that audio again (a new file is heard once more).

A file moved, renamed or touched is the same audio: its transcript, and these verdicts, follow its bytes. Only other
bytes are a new file. A file touched (its time on the disk changed) still has its chords and beats worked out again.

## Install

```sh
nix profile add 'github:Danielhp95/caracole#autochords'        # about 6.7 GB
nix profile add 'github:Danielhp95/caracole#autochords-cuda'   # for an NVIDIA GPU, about 10 GB
```

On NixOS, set `services.caracole.autochords.enable = true`, and `.cuda = true` for the GPU
([nixos.md](nixos.md#auto-chords)). On Ubuntu see [deploy.md](deploy.md#12-auto-chords);
lyrics are not transcribed there.

You don't need a GPU. Chords take a few minutes per song on a CPU. Transcribing lyrics takes up
to half an hour on a CPU and a couple of minutes on a GPU.

## Commands

| Command | What it does |
|---|---|
| `caracole autochords [--song "Artist - Title"]` | Makes sheets from the audio you have |
| `caracole youtube` | Takes tonight's audio from YouTube now |
| `caracole youtube --song "Artist - Title" [--url URL] --sheet` | Makes that song's sheet from a video, now |
| `caracole youtube --song "Artist - Title" --none` | Never uses YouTube for that song |
| `caracole transcribe --song "Artist - Title"` | Transcribes the lyrics, then remakes the sheet |
| `caracole transcribe --song "Artist - Title" --force` / `--none` | It is sung after all / it isn't sung |
| `caracole audio FILE [--song "Artist - Title"]` | Makes that song's sheet from an audio file of yours, or a video's sound, now |
| `caracole audio FILE --only-keep` | Keeps the file as the song's recording, to play on its sheet, and makes no sheet |
| `caracole audio --linked --song "Artist - Title"` | Makes the sheet from the recording the song has |
| `caracole audio --remove --song "Artist - Title"` | Removes the song's recording; a track you bought stays |

Details: [Audio from YouTube](usage.md#audio-from-youtube).

## On the phone

The Android app makes a sheet from an audio file too, on the phone itself, with no computer
([android/README.md](../android/README.md#chords-from-audio-a-sheet-from-a-file)). It needs an arm64 phone with
Android 13 or later and 6 GB of memory; any other says why ("no chord models for this phone's processor" on an x86_64
one).

1. In Settings › **Chords from audio**, tap **Download**. The two models, about 55 MB, come once: beat_this's from
   this repository's `models` release on GitHub, BTC's from its authors' own repository. On mobile data it asks
   first. Once they are there, a tap on the row shows **Remove the chord models**, which deletes them; the sheets you made stay.
2. Tap the **+** on the library page, or a song's Make a sheet (Choose an audio or video file; Make auto chords for a
   song with a sheet, made beside it), or share an audio file to caracole from another app (one at a time). Check the
   artist and title, then **Make sheet**.

As on the computer, it asks the lyrics sites first, then works out the chords and the beats, and lays the chords over
the words. The phone hears no words: where every lyrics site missed, the sheet is chords only, and the card says that
the computer can hear them from its own audio of the song. A song's card can look its lyrics up under another name on
the phone too; picking one lays the sheet out again without the models.

It won't start below 15 % of battery unless the phone is charging, and it waits while the phone is too hot. Your audio
never leaves the phone: no audio is sent anywhere to make the sheet, and the file stays in the app's own storage, never
synced. The sheet you sync names the file, its full path included, and goes only to your own other caracole, which
keeps it, unless it hears the words itself where every lyrics site missed (above).

The file is the song's recording there too: its sheet plays it, and follows it beat by beat. So do the sheets whose
recording only the computer has, once you press Play ([on the phone](phone.md#playing-along-with-the-recording)).

On an arm64 phone the app also makes a sheet from a YouTube video you paste or share, with its own yt-dlp and the same
models: the lyrics sites first, then the chords ([the phone](phone.md#a-sheet-from-a-youtube-video)).

## The models for the phone

`nix build .#chord-models` exports both models to ONNX, the format the phone runs them in.

| File | Size | What it is |
|---|---|---|
| `btc-graph.onnx` | 1.4 MB | BTC, the chords model, without its weights |
| `btc_model_large_voca.pt` | 12.2 MB | BTC's weights: its authors' own file, unchanged. The graph reads them from it |
| `beat_this-final0.onnx` | 83.2 MB | beat_this, the beats model |
| `beat_this-final0-fp16.onnx` | 42.7 MB | the same, its weights stored at half precision |

caracole never republishes BTC's weights; the graph only points into its authors' file. Two builds
give the same bytes. beat_this's graph works out its attentions one slice at a time: the same answers, to
the bit, in about half the memory (a phone's limit is 1 GB).

BTC's graph takes the raw features and normalizes them itself. Its metadata gives the mean and
standard deviation it uses (`mean`, `std`) and the SHA-256 of the weights file it expects
(`weights_sha256`). Check the file against that hash before running the graph. Pad the frames
after the end of the audio with that mean, never with 0, or the chords of the last 10 seconds
come out wrong.
