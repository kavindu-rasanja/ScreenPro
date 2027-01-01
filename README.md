# ScreenPro 1.3.0

**Developed by Kavindu Rasanja**

ScreenPro records a display, a visible window or a selected region on Windows. It zooms toward mouse clicks and follows the text caret in supported apps. Click sounds can be adjusted or muted independently of the microphone and system audio.

## Build on Windows

Install Python 3.12 x64 with the Python Launcher and pip. From this directory in Command Prompt, run

```bat
BUILD_EXE.cmd
```

The script installs dependencies into a local virtual environment, runs the automated checks and packages the app. Launch `dist\ScreenPro\ScreenPro.exe` and keep the entire output folder together.

## Record

Select a capture area and choose Original, 9:16, 4:3, 1:1 (4:4) or 16:9. Use **Follow mouse** to pan the crop and **Follow typing** to track the text cursor. Set quality and inputs. Select **Start recording** and press **F9** to stop. Recordings go to the ScreenPro folder under Videos by default. Window capture records visible pixels, so keep the selected window unobstructed.

Low memory mode targets 480p at 15 FPS. Automated tests use simulated inputs. Windows hardware, live devices and performance on 2 GB systems still need verification.

[Windows build and recording guide](GUIDE.md)
