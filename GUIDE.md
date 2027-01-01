# ScreenPro 1.3.1 for Windows

**Developed by Kavindu Rasanja**

[Update ScreenPro](#update-screenpro) · [Build an installer](#build-a-setup-exe-for-another-pc) · [Build the app](#build-the-app) · [Run from source](#run-from-source) · [Record a video](#record-a-video) · [Troubleshooting](#troubleshooting)

## Update ScreenPro

**GitHub source** already includes the 1.3.1 patch. For a fresh copy, select **Code → Download ZIP** on GitHub and extract it. If you have a clean local clone on `main`, open Command Prompt in the repository and run

```bat
git pull --ff-only origin main
```

Rebuild with `BUILD_EXE.cmd` for a portable folder or `BUILD_SETUP.cmd` for an installer. Open **Settings → About** to verify version 1.3.1. The previous square preset is now labeled **1:1**. Choose **3:4** for portrait recording and use **Settings → Auto zoom** to adjust zoom and follow speeds independently.

### Apply the replacement patch

If you received the 1.3.1 patch ZIP, close ScreenPro and back up the existing 1.2.0 or 1.3.0 source folder first. Extract the patch and copy **all its files** into the folder containing `BUILD_EXE.cmd`, replacing matching files. The patch includes complete replacements for changed files and relies on the remaining original files. Do not copy it into an installed app folder or `dist`. A full 1.3.1 source download already contains the patch.

## Build a setup EXE for another PC

On the build PC, install 64-bit Python 3.12 with pip and the Python Launcher, and [Inno Setup 6.3 or newer](https://jrsoftware.org/isdl.php). The first build requires internet access. Close any running copy of ScreenPro. Open Command Prompt in the source folder and run

```bat
BUILD_SETUP.cmd
```

This command calls `BUILD_EXE.cmd`, checks the output, then compiles `ScreenPro.iss`. You do not need a separate build step. If the compiler is in a custom folder, set its path first with a command such as `set "ISCC=D:\Tools\Inno Setup 6\ISCC.exe"`.

Copy **only** `installer\ScreenPro-Setup-1.3.1-x64.exe` to the other Windows 10/11 x64 PC. Run it under the intended Windows account. It installs the app and its runtime libraries under `%LOCALAPPDATA%\Programs\ScreenPro`, adds a Start menu entry and offers an optional desktop shortcut. Python, Inno Setup and a separate FFmpeg executable are not required on the destination PC.

To update an installation, stop recording, exit the app and run the newer setup under the same account. To uninstall, use Windows Settings → Apps → Installed apps. User preferences and recordings are kept separately. The generated installer is unsigned. Test a fresh install, a short recording, playback and uninstall on a second PC before distributing it.

## Build the app

Use 64-bit Windows 10 22H2 or Windows 11 and install [Python 3.12 for Windows](https://www.python.org/downloads/release/python-31210/). Choose the 64-bit installer and include pip and the Python Launcher. The first build requires internet access.

1. Clone the repository or extract the source ZIP into a writable folder.
2. Open the folder containing `BUILD_EXE.cmd` in File Explorer. Type `cmd` in the address bar and press Enter.
3. Run the build script.

```bat
BUILD_EXE.cmd
```

The script creates a local virtual environment, installs dependencies, runs the automated tests and builds the app with PyInstaller. It generates the Windows icon from `logo.svg`. PyAV supplies the FFmpeg libraries, so you do not need to install a separate FFmpeg executable.

When the build finishes, launch ScreenPro from the same Command Prompt.

```bat
dist\ScreenPro\ScreenPro.exe
```

**Keep the entire `dist\ScreenPro` folder together**, including `_internal`. Copy that folder to move the app to another PC. Rebuilding replaces its contents, so save recordings and personal files elsewhere.

## Run from source

Open Command Prompt in the repository root. If the build script has already installed the dependencies, run only the last command.

```bat
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.venv\Scripts\python.exe main.py
```

To test and package an existing environment, close the app and run these commands in order. Resolve any test failures before packaging.

```bat
.venv\Scripts\python.exe -m unittest -v test_screenpro
.venv\Scripts\python.exe build.py
```

## Record a video

1. Choose **Full screen**, **Window** or **Region**. For multiple monitors, choose a display in Full screen mode first. In Region mode, drag to select an area or press Esc to cancel.
2. Choose an aspect ratio, resolution, frame rate and quality. Original keeps the source shape and limits its height. Fixed ratios crop the source and scale the crop to the selected output size. High and Ultra quality usually produce larger files than Balanced or Economy.
3. Turn on **System audio**, **Microphone** or **Webcam** as needed. ScreenPro uses the default Windows audio devices. The first DirectShow camera opens when recording starts and appears in the lower-right corner of the video.
4. Select **Start recording**. The window minimizes. Look for the ScreenPro icon in the system tray.
5. Press **F9** to stop, or right-click the tray icon and choose **Stop recording**. You can also restore the main window and use the stop button.
6. Wait for the saved filename to appear. Select the folder button to find your MP4.

**Window capture records the visible area of the desktop.** Other windows that cover the selected window will appear in the video. Keep the window visible and avoid changing its aspect ratio. Minimizing or closing it stops capture.

Recordings default to `%USERPROFILE%\Videos\ScreenPro`. Change the destination under **Settings → General**. Preferences are stored in `%LOCALAPPDATA%\ScreenPro\settings.json`.

## Choose a frame

The **Aspect ratio** menu below the preview works with Full screen, Window and Region. It is also available in **Settings → Video**. A fixed ratio fills the frame by cropping the top and bottom or sides. Choose Original to keep the entire source visible when zoomed out.

| Aspect ratio | 720p | 1080p | Low memory / 480p |
| --- | --- | --- | --- |
| 9:16 portrait | 720 × 1280 | 1080 × 1920 | 270 × 480 |
| 4:3 | 960 × 720 | 1440 × 1080 | 640 × 480 |
| 3:4 portrait | 540 × 720 | 810 × 1080 | 360 × 480 |
| 1:1 square | 720 × 720 | 1080 × 1080 | 480 × 480 |
| 16:9 landscape | 1280 × 720 | 1920 × 1080 | 832 × 468* |

*For an exact 16:9 frame with even dimensions, the fixed 480p preset uses 832 × 468. Original on a 1920 × 1080 display produces 852 × 480.

**Follow mouse** pans the crop toward the pointer without a click. On an uncropped screen, enable **Settings → Auto zoom → Zoom while moving** to zoom in as the pointer moves. Otherwise, there is no room to pan until you zoom in. Disable Follow mouse for a stationary crop. Turn off click zoom and Follow typing too if you need a completely fixed view.

**Follow typing** gives the text cursor priority over mouse movement until the hold timer ends or you click. For a vertical tutorial, select 9:16 and enable both follow switches. Try typing near the left edge of a document, then click near the right edge to move the view.

## Zoom and typing

In **Settings → Auto zoom**, set **Zoom speed** to control how quickly the image zooms in and out. **Follow speed** controls how quickly the crop pans toward the pointer or typing cursor. Both sliders range from 25% to 250%. Start at 100%. For a slower tutorial, try 65% zoom and 85% follow. For quicker pointer tracking, try 150% follow. Click **Save changes**.

For a 3:4 recording of a single app, choose Window, select the app, choose 3:4 and turn on Follow mouse. Move the pointer inside the visible window. The crop can only pan along axes where it is smaller than the window. Enable Zoom while moving for additional room to pan. At low speeds, a sudden pointer jump can briefly move outside the crop while the frame catches up. The preview follows mouse motion. Typing and click effects are applied during recording.

For smoother motion, start with 30 FPS. Use 60 FPS only if the PC can sustain it. Low memory mode limits capture to 15 FPS. The preview and the recording use separate refresh rates.

Under **Settings → Auto zoom**, enable click zoom and typing follow independently. Set magnification from **1.2× to 4×** and the hold time from **0.5 to 15 seconds**. Select **Save changes**.

For a tutorial, try 2× magnification and a three-second hold. Click a control to zoom in, then type in a text field. Each detected movement of the text cursor restarts the timer. The recording zooms back out after three seconds of inactivity. Your desktop view stays unchanged.

Typing follow uses the position of the text cursor. Moving it with the arrow keys can also move the recorded view. Some editors, games and browser fields do not expose cursor coordinates. Use click zoom in those applications. ScreenPro does not log typed characters, but the recording includes any text visible on screen.

## Click sounds

Open **Settings → Click sound**. Choose Soft pop, Bright ping, Wood tap or Tiny tick. Adjust pitch from 0.5× to 2× and volume from 0% to 100%. Select **Preview sound**, then **Save changes**.

The sound pans left or right with the click position. ScreenPro mixes the effect directly into the recording, even when both audio inputs are off. It does not play the effect through your speakers during capture. To record a silent video, turn off **Add clicks to video**, **Microphone** and **System audio**. Click effects cannot be removed separately after recording.

## Low memory mode

Enable **Settings → Video → Low memory mode** to use 480p, 15 FPS, Economy quality and one video encoder thread. ScreenPro selects this preset by default when Windows reports 2 GB of installed RAM or less. Turn it off to restore the individual video settings.

For lower resource use, turn off the webcam, select a smaller region and close unused applications. You can build on a more powerful computer and copy the output folder to the recording PC.

ScreenPro writes H.264 video and optional AAC audio directly to a fragmented MP4 while recording. Stopping does not require a second encoding pass. A busy system may skip frames. Performance and save times on 2 GB PCs have not been verified.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| Windows cannot find `py` | Install the Python Launcher, reopen Command Prompt and run `py -3.12 -V`. |
| A DLL fails to load | Check the Microsoft Visual C++ 2015–2022 x64 Redistributable. Windows N editions may also need the Media Feature Pack. |
| Audio or camera fails to start | Check Windows privacy settings and default audio devices. Close other apps using the camera. Test each input separately. |
| F9 triggers another action | Stop from the system tray or the main window. |
| Capture is misaligned or blank | Restart after display or scaling changes. Protected video and secure desktops may block capture. |
| Playback or seeking fails | Try a current version of VLC with fragmented MP4 support. |

## Verify a Windows build

The automated tests use simulated video and audio. Live Windows capture, physical devices and the packaged executable still require a Windows test.

Record a 20-second clip in Notepad. Click near both edges, type a sentence and wait longer than the zoom hold time. Stop with F9. Check the saved video for zoom movement, stereo clicks and duration. Repeat with the microphone, system audio and webcam enabled one at a time.

Before distributing binaries, review the license, notice and source distribution requirements for Qt, PySide6, PyAV, FFmpeg, libx264 and other bundled dependencies.
