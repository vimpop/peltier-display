# Arduino sketches

Sketches for an 8×8 Peltier display made of four chained [driver boards](../PCB/).

| Sketch | What it does |
|---|---|
| [`peltier_heart`](peltier_heart/) | Shows a still heart. Start with this one to test the hardware. |
| [`peltier_video`](peltier_video/) | Plays a video in up to four grey levels, on a loop. *Bad Apple!!* is included. |

## Wiring

For an Arduino Nano or Uno (ATmega328P, 5 V). Connect it to the logic input header (U22) of the first board:

| Arduino | Board |
|---|---|
| D11 | D-In |
| D13 | CLK |
| D10 | Latch |
| D5 | nSleep |
| GND | GND |

Power the boards' VCC with 5 V. D10, D11 and D13 are fixed by the code and the SPI hardware, so they can't be moved. The sketches also use D9 for the shift registers' output-enable pin. These boards don't need it, so leave D9 unconnected.

## Upload

1. Open the sketch's `.ino` file in the Arduino IDE. No extra libraries are needed.
2. Select your board and port, then upload.
3. Optional: open the Serial Monitor at 115200 baud to see the current image or frame.

Both sketches start by heating every pixel at full power for 15 seconds.

## Settings

All settings are constants at the top of each sketch. Power values go from 0 to 63, where 63 is 100%.

**Both sketches**

| Constant | Meaning |
|---|---|
| `HOT_DUTY` | Heating power |
| `BOOT_HOT_MS` | Length of the heating phase at startup |
| `PELTIER_MAP` | Which output drives which pixel |
| `SPI_HZ` | Data speed. Lower it if pixels far from the Arduino misbehave. |
| `BAM_FAST` (heart), `BAM_PRESCALER` (video) | PWM frequency. A lower `SPI_HZ` may need a slower PWM; the sketch won't compile if the two don't fit. |

**`peltier_heart`**

| Constant | Meaning |
|---|---|
| `IMAGE` | The picture: `H` is hot, `_` is cold |
| `COLD_DUTY` | Cooling power |

**`peltier_video`**

| Constant | Meaning |
|---|---|
| `FRAME_MS` | Time per frame |
| `HOLD_DUTY`, `OFF_DUTY` | Holding power of the brightest and darkest level |
| `COOL_DUTY`, `COOL_MS` | Cold burst when a pixel gets darker. Increase `COOL_MS` if the previous image stays visible. |
| `TAIL_DUTY`, `TAIL_MS` | Weaker cooling after the burst. Reduce it if pixels end up too cold. |
| `FLIP_X`, `FLIP_Y` | Mirror the picture |

## Pixel layout

The default `PELTIER_MAP` assumes you are looking at the Peltier side, with the first board at the top and its input edge facing up. Each board covers two rows:

| | Left to right |
|---|---|
| Upper row | R8, R7, R6, R5, R4, R3, R2, R1 |
| Lower row | R16, R15, R14, R13, R12, R11, R10, R9 |

"Hot" means the side you look at gets warm, with pad 2 positive and pad 1 negative. If a pixel does the opposite, swap its two wires.

## Playing your own video

The video is stored in `peltier_video/video_frames.h`. **The included file is *Bad Apple!!*.** To play something else, make a new one from any video that `ffmpeg` can read, then upload the sketch again:

```bash
cd peltier_video
pip install numpy pillow
python3 make_frames.py video.mp4 --preview preview.png
```

You also need `ffmpeg` installed. The script picks the highest frame rate that fits in the Nano's memory, and tells you if the video is too long. Check the preview before uploading: with only 8×8 pixels, large shapes and strong contrast work best.

| Option | Meaning | Default |
|---|---|---|
| `--mode` | `grey` for normal footage, `bw` for black and white silhouettes | `grey` |
| `--crop` | `center` cuts out a square, `squash` squeezes the whole picture into one | `center` |
| `--start`, `--end` | Part of the video to use, in seconds | whole video |
| `--hot` | Which areas are hot, `white` or `black` | `white` |
| `--fps` | Frames stored per second of video | highest that fits, up to 20 |
| `--levels` | Grey levels, 2 to 4 | 4 |
| `--band` | Raise it to reduce flicker and size, at the cost of detail | 0.25 |
| `--preview` | Save a preview as `.png` or `.gif` | off |

Run `python3 make_frames.py --help` for the rest.

### Playback speed

Peltier elements change temperature slowly, so videos play as a timelapse: each frame is shown for 2 seconds (`FRAME_MS`). *Bad Apple!!* has 4344 frames, which takes about 2.4 hours. Film it and speed it up 40× to get the original speed.

The included *Bad Apple!!* file was made with:

```bash
python3 make_frames.py bad_apple.mp4 --mode bw --crop squash --end 217.2
```
