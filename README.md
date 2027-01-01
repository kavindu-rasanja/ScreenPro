# ScreenPro 1.3.1

**Developed by Kavindu Rasanja**

ScreenPro records a display, a visible window or a selected region on Windows. It zooms toward mouse clicks and follows the text caret in supported apps. Click sounds can be adjusted or muted independently of the microphone and system audio.

Version 1.3.1 adds 3:4 portrait recording, separate zoom and follow speeds, and a Windows installer build script. The [update guide](GUIDE.md#update-screenpro) covers both Git and replacement files.

## Build a Windows installer

Install 64-bit Python 3.12 and [Inno Setup 6.3 or newer](https://jrsoftware.org/isdl.php). Run `BUILD_SETUP.cmd` in the source folder. Transfer `installer\ScreenPro-Setup-1.3.1-x64.exe` to the destination PC. See the [installer instructions](GUIDE.md#build-a-setup-exe-for-another-pc).

## Build on Windows

Install Python 3.12 x64 with the Python Launcher and pip. From this directory in Command Prompt, run

```bat
BUILD_EXE.cmd
```

The script installs dependencies into a local virtual environment, runs the automated checks and packages the app. Launch `dist\ScreenPro\ScreenPro.exe` and keep the entire output folder together.

## Record

Select a capture area and choose Original, 9:16, 4:3, 3:4, 1:1 or 16:9. Use **Follow mouse** to pan the crop and **Follow typing** to track the text cursor. Adjust **Zoom speed** and **Follow speed** in Settings → Auto zoom. Set quality and inputs. Select **Start recording** and press **F9** to stop. Recordings go to the ScreenPro folder under Videos by default. Window capture records visible pixels, so keep the selected window unobstructed.

Low memory mode targets 480p at 15 FPS. Automated tests use simulated inputs. Windows hardware, live devices and performance on 2 GB systems still need verification.

[Windows build and recording guide](GUIDE.md)
