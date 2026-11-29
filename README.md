# KeyJoy

Keyboard and mouse → virtual Xbox 360 controller, for games that only read a gamepad.

![KeyJoy — Control tab, mapping active](screenshot.png)

KeyJoy listens to your keyboard and mouse and drives a virtual controller through the
[ViGEmBus](https://github.com/ViGEm/ViGEmBus) driver (via the
[`vgamepad`](https://pypi.org/project/vgamepad/) library). Any game that already supports a
gamepad sees ordinary controller input - nothing is read from, injected into, or modified in
the game itself.

> **Important: run the game in Windowed mode** (or Borderless Windowed), not Fullscreen.
> KeyJoy reads your mouse by watching the cursor move on screen. Many fullscreen games lock
> the cursor in place, so the mouse-to-right-stick aiming won't work properly there.

## Download

The easiest way to get KeyJoy is to grab the ready-made `.exe` from the
[Releases page](https://github.com/bananaa099/keyjoy/releases/latest) - no Python or
`pip install` needed. Just download it and run it. Windows will ask for administrator
permission when it starts - that is expected, KeyJoy needs it to install its driver. If the
[ViGEmBus driver](https://github.com/ViGEm/ViGEmBus) is missing, KeyJoy offers to install it
for you the first time (the installer is bundled inside the `.exe`, nothing is downloaded).

## What it does

- **Left stick** - digital, driven by held keys (WASD by default), with diagonal movement
  normalized so it isn't faster than moving in a straight line.
- **Right stick** - analog, driven by mouse movement: sensitivity, a response curve, a
  deadzone, and a short "coast" after the mouse stops, so it behaves like continuous
  camera/aim control rather than a one-shot flick.
- **Buttons / triggers** - any key or mouse button can be bound to any controller button,
  including both triggers.
- **Profiles** - save and load named key/button layouts for different games.
- A pause hotkey (default `F8`) stops mapping instantly without closing the app, and your
  keyboard and mouse keep working normally everywhere else at all times - KeyJoy only adds a
  second, virtual input device, it never captures or blocks the real ones.

## Requirements

- Windows 10/11
- Python 3.11+ with `customtkinter`, `pynput`, `vgamepad`, `pywin32`, `Pillow`
- The [ViGEmBus driver](https://github.com/ViGEm/ViGEmBus/releases). The `.exe` installs it
  for you on first run (it needs administrator rights); when running from source, KeyJoy
  offers the same one-click install if you start it as administrator, otherwise install it
  from the link yourself

## Running from source

```powershell
pip install customtkinter pynput vgamepad pywin32 Pillow
python app.py
```

## Verifying it works

Open `joy.cpl` (Win+R → `joy.cpl`) while KeyJoy is running and mapping is started: a
"Controller (XInput STANDARD GAMEPAD)" device appears, and its Properties → Test page shows
live stick and button input. [hardwaretester.com/gamepad](https://hardwaretester.com/gamepad)
works the same way from a browser, with nothing uploaded anywhere.

## A note on online/competitive play

Converting mouse input into a virtual controller can combine mouse precision with a game's
own controller aim-assist. Several online games treat that combination as against their rules
for competitive integrity (this is why hardware devices like Cronus/XIM exist as their own
controversial category) - check the specific game's rules before using KeyJoy in ranked or
competitive online modes. For single-player, local, or casual play this does not apply.

## Tests

```powershell
python -m unittest discover -s tests -v
```

## Rolling back a change

```powershell
powershell -File tools\backup.ps1 -Name before-something   # snapshot now
powershell -File tools\restore.ps1                          # list snapshots
powershell -File tools\restore.ps1 <snapshot-folder-name>   # restore one
```
