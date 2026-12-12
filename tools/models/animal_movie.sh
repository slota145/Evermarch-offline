#!/usr/bin/env bash
# Frames from `gen_animals.py --movie <dir>` -> <dir>/<name>.mp4: every clip with its name, loops repeated.
# Usage: tools/models/animal_movie.sh <frames dir> <name>
set -euo pipefail
cd "${1:?frames dir}"; NAME="${2:?name}"
: > list.txt
for f in *_000.png; do
	c="${f%_000.png}"
	n=$(ls "${c}"_*.png | wc -l)
	loops=$(( n < 30 ? 6 : (n < 60 ? 2 : 0) ))
	ffmpeg -y -loglevel error -stream_loop "$loops" -framerate 30 -i "${c}_%03d.png" \
		-vf "tpad=stop_mode=clone:stop_duration=0.8,drawtext=text='${c}':x=12:y=10:fontsize=22:fontcolor=white" \
		-pix_fmt yuv420p -c:v libx264 "clip_${c}.mp4"
	echo "file clip_${c}.mp4" >> list.txt
done
ffmpeg -y -loglevel error -f concat -i list.txt -c:v libx264 -pix_fmt yuv420p "${NAME}.mp4"
rm -f clip_*.mp4 list.txt
ls -la "${NAME}.mp4"
