#!/usr/bin/env bash
# The small videos PhoneSoundsTest takes the sound out of on a device (tone, 3 s; a picture of 64 x 64), made by ffmpeg:
# each container with a sound the phone copies, one with a codec it doesn't, one with no sound, one whose picture is
# longer than its sound, one cut short, and two whose sound starts late (one with no picture). From this folder: bash make.sh
set -euo pipefail
make() { # file, video codec, sound seconds, then ffmpeg's options for the sound
    local out="$1" picture="$2" seconds="$3"
    shift 3
    ffmpeg -nostdin -v error -y -f lavfi -i testsrc=s=64x64:r=5:d=3 -f lavfi -i "sine=440:d=$seconds" \
        -c:v "$picture" -b:v 40k "$@" -metadata title="Vikingos veganos" -metadata artist="Nick Cani" \
        -fflags +bitexact -flags +bitexact "$out"
}
make aac.mp4 mpeg4 3 -c:a aac -b:a 48k
make aac.mov mpeg4 3 -c:a aac -b:a 48k
make aac.mkv mpeg4 3 -c:a aac -b:a 48k
make mp3.mkv mpeg4 3 -c:a libmp3lame -b:a 48k
make opus.webm libvpx 3 -c:a libopus -b:a 48k
make ac3.mkv mpeg4 3 -c:a ac3 -b:a 64k
make short.mkv mpeg4 1 -c:a aac -b:a 48k
make silent.mp4 mpeg4 3 -an
ffmpeg -nostdin -v error -y -i aac.mkv -itsoffset 5 -i aac.mkv -map 0:v -map 1:a -c copy \
    -fflags +bitexact -flags +bitexact late.mkv
ffmpeg -nostdin -v error -y -itsoffset 5 -i aac.mkv -map 0:a -c copy -f matroska \
    -fflags +bitexact -flags +bitexact late.mka
head -c "$(($(stat -c %s aac.mkv) / 2))" aac.mkv > cut.mkv
