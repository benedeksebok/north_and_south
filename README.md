# North & South: Border War

**A turn-based campaign with real-time battles on a fictional frontier in 1861. A single Python file, with all graphics, sound and music generated from code. Runs on Windows and macOS.**

[Download for Windows and Mac](https://github.com/benedeksebok/north_and_south/releases/)

![Title screen](screenshots/North_and_South_screenshot_001.png)

> **Summary:** A strategy/action game inspired by the 16-bit classics of the late '80s. Lead the *Blue Alliance* or the *Grey League* across a fictional 16-province frontier: move armies on a turn-based campaign map, then fight real-time battles with infantry, cavalry and artillery, and chase down supply wagons in a side-scrolling mini-game. The whole game is a single Python file built on `pygame-ce`. All art, sound effects and the period-style march music are generated procedurally at startup, so there are no asset files.

---

## Contents

- [Features](#features)
- [Screenshots](#screenshots)
- [Installation and running](#installation-and-running)
- [Building the Windows .exe](#building-the-windows-exe)
- [Building the macOS .app](#building-the-macos-app)
- [How to play](#how-to-play)
- [Controls](#controls)
- [Saving and settings](#saving-and-settings)
- [Technical background](#technical-background)
- [Project structure](#project-structure)
- [Legal notice](#legal-notice)

---

## Features

- **Two fictional factions:** the *Blue Alliance* is lord of the northern woods and hills, the *Grey League* is the people of the southern plains and swamps.
- **Campaign map:** 16 provinces, railway lines and stations, rivers, mountains, swamps. A painterly, high-resolution map that can be freely zoomed and scrolled.
- **Real-time battles:** infantry, cavalry and artillery on terrain-dependent battlefields (plains, forest, hills, swamp, snow in winter). Modern strategy-game controls: box selection, groups, attack move, charge, pause and speed-up.
- **Atmospheric battlefield:** soldiers leave footprints, horses leave hoofprints and cannons leave wheel ruts on the ground, and shots are accompanied by billowing gunpowder smoke.
- **Wagon chase mini-game:** if you capture an enemy railway station, you can pursue the fleeing supply wagon.
- **Period sound:** an original fife-and-drum and brass band march, muzzle-loading muskets, cannon thunder, clashing swords and bugle calls. Every sound is synthesized from code.
- **Modern interface:** gold and dark blue panels, key hints, help (F1), an interface that scales reasonably well to any window size, fullscreen mode.
- **Single file:** no external images or sound files needed. Only the `pygame-ce` package is required.

---

## Screenshots

### Title screen
The campaign map drifts in the background, with marching troops and firing cannons.

![Title screen](screenshots/North_and_South_screenshot_001.png)

### New campaign: choosing a side and difficulty
![Choosing a side](screenshots/North_and_South_screenshot_002.png)

### Campaign map
Provinces, railway lines, capitals and the armies of both sides. The treasury, the date and the share of territory are shown at the top.

![Campaign map](screenshots/North_and_South_screenshot_003.png)

### Wagon chase
A side-scrolling mini-game with a multi-layered, painted landscape and pixel-art characters.

![Wagon chase](screenshots/North_and_South_screenshot_004.png)

---

## Installation and running

**Requirements:** Python 3.10 or newer and the `pygame-ce` package. Tested with Python 3.14 and pygame-ce 2.5.8 on Windows 10 and macOS 27 (Apple Silicon).

**Windows:**

```bash
pip install -r requirements.txt
python North_and_South.py
```

**macOS:**

```bash
python3 -m pip install -r requirements.txt
python3 North_and_South.py
```

Instead of using `requirements.txt`, you can also install the package directly: `pip install pygame-ce` (on macOS `python3 -m pip install pygame-ce`).

> You need **`pygame-ce`** (Community Edition), not the plain `pygame` package. If both are installed they may conflict: in that case remove plain `pygame` (`pip uninstall pygame`).

On first launch the game draws the HD map in about 4 seconds (shown by a loading bar). The music and the less frequently used sounds are generated in the background, so the music starts about 3 seconds after the title screen appears.

---

## Building the Windows .exe

A standalone `.exe` that needs no installation can be built with [PyInstaller](https://pyinstaller.org/):

```bash
py -m pip install pyinstaller
py -m PyInstaller --onefile --windowed --clean --icon=North_and_South.ico North_and_South.py
```

The result is `dist/North_and_South.exe`, which runs without Python.

> Tip: publish the finished `.exe` as a **GitHub Release** rather than uploading it to the repository. This is why `.gitignore` excludes the `build/` and `dist/` folders.

---

## Building the macOS .app

The application has to be built on macOS, because PyInstaller only ever builds for the system it runs on:

```bash
python3 -m pip install -r requirements.txt pyinstaller pillow
python3 -m PyInstaller --windowed --clean --icon=North_and_South.ico North_and_South.py
```

The result is `dist/North_and_South.app`, which runs without Python. The `pillow` package is needed to convert the `.ico` icon.

> An application built this way is not signed with an Apple developer certificate. If you launch a downloaded copy, macOS may block it the first time: you can allow it to open under **System Settings → Privacy & Security**.

---

## How to play

### Objective
**Capture the enemy capital** before the enemy captures yours. The capital of the Blue Alliance is **Frosthold**, that of the Grey League is **Dusthold**.

### The campaign
- The game is turn-based, and one turn is one month (the campaign starts in the spring of 1861). The months from **December to February** count as winter: a snowy map and snowy battlefields.
- Each of your armies can move once per turn into a **neighbouring** province. If one of your own armies is there, the two merge. If an enemy army is there, a battle follows. If you move into an empty enemy province, you capture it.
- **Income** at the end of every turn, per province:

  | Province | Gold / month |
  |---|---|
  | Base | +1 |
  | Railway station | +1 |
  | Capital | +2 |

- **Recruit** (T): new units join the army stationed in your capital.

  | Unit | Amount | Price |
  |---|---|---|
  | Infantry | +3 | 8 gold |
  | Cavalry | +2 | 10 gold |
  | Artillery | +1 | 12 gold |

- An army can hold at most **16 infantry, 8 cavalry and 4 cannon**.
- Every 4th turn **volunteers** arrive in both capitals (+2 infantry).

### Battles
When two armies clash, you have two options:

- **To battle! / Defend!**: you command the battle in real time.
- **Quick resolve**: the computer decides the outcome immediately. The dialog shows the estimated odds of winning in advance.

The unit types:

| Unit | Strength | Weakness |
|---|---|---|
| **Infantry** | Fires from a distance, the backbone of the army | Slow reload, slow movement |
| **Cavalry** | Fast, very strong in melee, ideal against cannon | Vulnerable under fire |
| **Artillery** | Long range, shells wound several units at once | Cannot fire at very close range, slow, weak in melee |

- Units standing behind trees are harder to hit. Movement is slower in swamps and in winter.
- **Retreat** (R, then confirm): you leave the battlefield, but about 30% of your army is lost and the battle counts as a defeat.
- If the defender loses, they retreat to a neighbouring province of their own. If surrounded, they surrender.

### Wagon chase
If you capture an **enemy railway station**, a supply wagon flees from it. If you give chase, you have **35 seconds** to catch it before it reaches the hills. If you catch it, you win **14–22 gold** in loot.

- Without galloping you are slower than the wagon, but galloping uses the horse's stamina. Gallop in bursts and let the stamina recover.
- Jump over the obstacles (fences, rocks, logs and the barrels falling off the wagon). If you hit one, the horse stumbles and slows down a lot.

### Difficulty

| Level | Effect |
|---|---|
| Easy | The enemy receives 20% less gold |
| Normal | A balanced campaign |
| Hard | The enemy receives 35% more gold |

---

## Controls

### General

| Key | Function |
|---|---|
| F1 | Help (all the shortcuts available in the game) |
| F11 | Fullscreen on/off |
| M | Music on/off |
| Esc | Menu / back |

### Campaign map

| Key / mouse | Function |
|---|---|
| Left click | Select an army |
| Right click or drag | Move to a highlighted neighbouring province |
| Tab | Next army ready to move |
| T | Recruit |
| Enter | End turn |
| Wheel, + / − | Zoom towards the cursor |
| WASD / arrows, right or middle drag | Move the camera |
| Home | Full map |
| F5 | Save |

### Battle

| Key / mouse | Function |
|---|---|
| Left click / left drag | Select / box select |
| Double click, Ctrl+click | Select all units of the same type |
| 1 / 2 / 3 · 4 | Infantry / cavalry / artillery · all |
| Right click | Move, or attack if you click an enemy unit |
| A, then click (or Shift + right click) | Attack move: march to the target, fighting along the way |
| Arrows | Direct control of the selected units |
| Space | Charge: the selected units attack the nearest enemy |
| H | Hold: they stop and fire from where they stand |
| Ctrl + 5–9 · 5–9 | Save group · recall group |
| P · F · R | Pause · speed (1× / 2×) · retreat |
| Right drag, minimap | Camera |

At the start of a battle the game selects all of your units.

### Wagon chase

| Key / mouse | Function |
|---|---|
| Right arrow / D / right mouse button (held) | Gallop (uses the horse's stamina) |
| Space / Up arrow / W / left mouse button | Jump. Can be queued by pressing it just before landing. |
| Esc | Give up |

---

## Saving and settings

- The campaign is **saved automatically at the start of every turn**, and you can also save manually from the menu or with **F5**. The **Continue** button then appears on the title screen. The save is deleted when the campaign ends.
- In the **Settings** menu you can adjust the music and effects volume, fullscreen mode, camera movement at the screen edges, and whether key hints are shown.

The files are placed next to the game:

| File | Contents |
|---|---|
| `North_and_South_save.json` | Campaign save |
| `North_and_South_settings.json` | Settings |

---

## Technical background

- **Language and library:** Python, [pygame-ce](https://pyga.me/). There are no other dependencies, not even numpy.
- **Procedural graphics:** every image is drawn from code:
  - the provinces on the map are Voronoi cells distorted with noise;
  - the figures are vector sprites drawn with supersampled anti-aliasing;
  - the wagon chase has its own set of larger figures: a 12-frame gallop, rolling wheels and dust;
  - the landscapes are multi-layered, repeating (parallax) backgrounds.
- **Procedural sound:** the effects and the music are produced at startup by a custom wavetable synthesizer:
  - the music consists of fife, cornet, tuba, horns, snare and bass drum, cymbals and hall reverb;
  - the musket, cannon and sword sounds are made from filtered noise and resonances, with echo.
- **Layered structure** within a single file:
  1. **Game engine:** campaign, battle logic, artificial intelligence, wagon chase (320×200 logical resolution).
  2. **Modern interface:** camera, panels, dialogs, saving, settings, modern battle controls.
  3. **HD layer:** high-resolution map and figures, title and end screens, period sound, HD wagon chase.

  The upper layers extend the lower ones through inheritance, and "plug" themselves into the engine at the end of the file.

---

## Project structure

```
North & South/
├── North_and_South.py        # the complete game (single file)
├── North_and_South.ico       # icon for the Windows and macOS builds
├── North_and_South.spec      # PyInstaller build settings
├── build.txt                 # the build commands
├── requirements.txt          # Python dependency (pygame-ce)
├── screenshots/              # screenshots for the README
│   ├── North_and_South_screenshot_001.png
│   ├── North_and_South_screenshot_002.png
│   ├── North_and_South_screenshot_003.png
│   └── North_and_South_screenshot_004.png
└── README.md
```

---

## Legal notice

This is an **unofficial fan project** inspired by the 1989 game *North & South*. It is **not affiliated** with the creators, publishers or rights holders of the original game. The game uses its own fictional world (factions, provinces, map), and all of its graphics, sounds and music are original, code-generated content. It contains no material from the original game.
