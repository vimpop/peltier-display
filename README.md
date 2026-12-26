# Peltier display

<div align="center">
<table align="center">
  <tr>
    <th>By eye</th>
    <th>Thermal camera</th>
  </tr>
  <tr>
    <td><img src="images/heart-photo.jpg" alt="The display on a desk, connected to an Arduino, with nothing visible on it" width="300"></td>
    <td><img src="images/heart-thermal.jpg" alt="The same display through a thermal camera, showing a glowing heart" width="300"></td>
  </tr>
  <tr>
    <th colspan="2">Playing Bad Apple!! (40× speed)</th>
  </tr>
  <tr>
    <td colspan="2"><img src="images/bad-apple.gif" alt="Bad Apple!! playing on the display, next to the original video" width="626"></td>
  </tr>
</table>
</div>

An 8×8 display that uses Peltier elements as pixels. It draws with heat instead of light: each pixel can be heated or cooled on its own, and you view the picture through a thermal camera.

It runs on an Arduino Nano or Uno, four identical 16-channel driver boards and 64 TEC1-04902 K16 Peltier elements. The included sketches show a still heart and play video in four grey levels, with *Bad Apple!!* included. You can also [convert your own video](arduino/README.md#playing-your-own-video).

## Contents

| Folder | Contents |
|---|---|
| [`PCB/`](PCB/) | Driver board: schematic, EasyEDA Pro project, manufacturing files, pinouts and parts list |
| [`arduino/`](arduino/) | Sketches, wiring and settings |

## How it works

<img src="images/display.jpg" alt="3D render of the display: four driver boards joined into an 8×8 grid of Peltier elements" width="500">

```
Arduino → board 1 → board 2 → board 3 → board 4
          16 px     16 px     16 px     16 px
```

- Each pixel has its own DRV8837 H-bridge, which sets the direction of the current and so whether the pixel heats or cools.
- 74HC595 shift registers control the H-bridges, so the whole display needs only four Arduino pins.
- The Arduino sets the power of each pixel in 64 steps by switching it on and off quickly (bit-angle modulation).

## What you need

| Qty | Part | Notes |
|---:|---|---|
| 4 | Driver boards with parts | [Manufacturing files](PCB/manufacturing/) and [parts per board](PCB/README.md#bill-of-materials) |
| 64 | TEC1-04902 K16 Peltier element, 20 × 20 × 4 mm | [AliExpress listing](https://www.aliexpress.com/item/1005009820188693.html) |
| 1 | Arduino Nano or Uno (ATmega328P, 5 V) | |
| 1 | Adjustable power supply with a current limit | For the Peltier elements: 1.7 V, at least 10.4 A |
| 1 | 5 V supply | For the logic |
| 1 | Fuse and holder | Rated slightly above the current limit you set |
| | Thermal tape | To mount the Peltier elements |
| | Thick wire for power, jumper wires for the Arduino | |
| 1 | Thermal camera | To see the picture |

## Build one

1. Order and assemble the four boards.
2. Stick 16 Peltier elements to the bottom of each board with thermal tape, then solder their wires. See [Mounting the Peltier elements](PCB/README.md#mounting-the-peltier-elements).
3. Chain the boards and connect [power](PCB/README.md#power): 5 V for the logic and **no more than 1.7 V** for the Peltier elements.
4. Connect the Arduino as shown in [Wiring](arduino/README.md#wiring).
5. Upload [`peltier_heart`](arduino/peltier_heart/) first. A still image makes it easy to spot a swapped or dead pixel.

> [!WARNING]
> The full display draws over 10 A, and parts can get hot enough to burn you. Use a power supply with a current limit and wiring rated for the current, add a fuse, and don't leave the display running unattended. The boards have no temperature sensors, so nothing shuts them down if the Peltier elements overheat.

## Limits

- **Slow:** each video frame is shown for 2 seconds, so *Bad Apple!!* takes about 2.4 hours to play.
- **Low resolution:** 64 pixels and four grey levels.
- **No temperature control:** there are no sensors, so the sketch only estimates how warm each pixel is.
- **No heatsinks:** heat from the back of the Peltier elements goes into the boards.

## Credits and license

The code and the board design are released under the [MIT License](LICENSE).

*Bad Apple!!* is not covered by that license. The rights to the music and video belong to their creators: the song is by ZUN (Team Shanghai Alice), arranged by Alstroemeria Records with vocals by nomico, and the shadow art video is by Anira. The frames in [`video_frames.h`](arduino/peltier_video/video_frames.h) were made from [this upload](https://www.youtube.com/watch?v=FtutLA63Cp8).
