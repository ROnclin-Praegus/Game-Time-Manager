# Game Time Manager

<img width="512" height="512" alt="Program_icoon" src="https://github.com/user-attachments/assets/887cc011-d8f0-4e4b-bf43-96b85e23fcf3" />


Game Time Manager is a lightweight, local desktop application built in Python designed to help you track and manage the time you spend playing different games. It acts as an advanced stopwatch that saves your sessions to a database, allowing you to categorize your playtime with custom tags and view your complete gaming history. This is a vibe coded program what started as a joke to a AI to make a stopwatch what turned into motivation to replace my current tracker.

This repository holds two apps:
* `Game-Time-Manager`: the Windows app, with the ready-made `GameTimeManager.exe`.
* `Game-Time-Manager-Companion-App`: the Android app that tracks a session on your phone and sends it to the Windows app, with the ready-made `GameTimeManager-Companion.apk`.

## Features Overview

* **Automatic Steam Game Detection:** Automatically detects when you launch and exit games on Steam. The app retrieves the game name directly from Steam without needing any CMD or PowerShell commands, and can prompt you to track or start/stop automatically. You can toggle this on or off in Settings under "Steam"!
* **Integrated Pre-Game Tracker:** Launch the app with a game name to be greeted by a quick prompt to select tags and start tracking immediately—perfect for integration with game launchers or shortcuts.
* **Live Time Tracking:** Start, pause, and reset a real-time stopwatch directly from the graphical interface.
* **Multiple Timers:** Keep several timers open, each with its own tags, for example one for the main story and one for a DLC. With **One at a time** on, starting one timer pauses the others. Switch it off to let them run together.
* **Crash Recovery:** Open timers are kept in the database and updated every minute while they run. After a crash or power cut they come back paused at the next start, with at most the last minute missing.
* **Tray Icon & Hotkeys:** Switch, pause and save timers from the tray icon. `Ctrl+Shift+F9` switches to the next timer and `Ctrl+Shift+F10` pauses or resumes, also while a game is in front. Change the keys, or let the app keep running in the tray when you close it, in Settings.
* **Backlog:** Mark games as Backlog, Playing, Finished or Dropped, and add games you have not played yet.
* **Hours to Beat:** On the Games page, press **HowLongToBeat**, open the site, and copy the address of the game's page. The app reads the times for the main story, main story and extras, and completionist from that one page, saves them, and shows how far you are. You can also type the hours in. HowLongToBeat does not allow automated reading without permission, so the app only reads a page when you ask for it, and it can stop working when the site changes.
* **Game Names & Custom Tags:** Attach a specific game name to your sessions. Use the built-in "Settings" menu to create, edit, and delete custom tags (e.g., "Ranked", "Casual", "Co-op") and assign them to your entries.
* **Persistent History Log:** All finished sessions are automatically saved to a local SQLite database (`Game Time.db`) and displayed in a neat table within the app.
* **Manual Entry Management:** Forgot to start the timer? You can manually add past sessions, or edit existing ones. The app will automatically calculate the total time between your start and end dates.
* **Statistics:** See your total time and ring charts per game and per tag, filtered by date, game or tag.
* **Games & DLC:** Keep an ordered list of DLC names for each game. For a game that Steam detection has seen, **Get from Steam** lists its DLCs so you can add their names with a click. Wherever you pick tags, the DLCs of that game each get an **any%** and a **100%** button. Sessions are tied to the DLC's name, so you can change the order freely, and renaming a DLC also updates its sessions. Older sessions tagged `DLC 1 - any%` and so on are changed to the DLC's name; the first time, the app keeps a copy of the database as `Game Time before DLC names.db`.
* **Timeline Report:** See when you started, finished and 100%'d a game and its DLCs. For the base game it reads the tags `Base game - any%` and `Base game - 100%`, so create those in Settings first. For DLCs it uses their own any% and 100% tags.
* **Backups:** Back up the database daily, weekly, monthly or by hand, choose how many backups to keep, and restore one from Settings.
* **Neon Gamer Look:** One window with a side menu, a glowing timer and animated charts, in Dark, Light or System mode.
* **Dashboard:** See the running timer, your playtime for today, the last 7 days and all time, and your latest sessions at a glance.
* **Export Functionality:** Export your entire gaming history to a clean, readable text file (`Game_Time_Export.txt`) with a single click.
* **Command Line Interface (CLI) Support:** Control your timer without opening the window! You can start and stop the tracker via terminal commands.
* **Phone Sessions:** Receive sessions from the Android companion app over your home network. Switch it on in Settings under **Phone app** and fill in the address and key shown there on the phone. The phone can also read your games, DLCs and tags.
* **Pizza Button:** A very important, dedicated button to send a Pizza Hawaii to Nicolaï.

## Requirements

To run the Game Time Manager just run it...

To run the Game Time Manager source files, you only need the following:

* **Python 3.x** installed on your system.
* **PySide6** (Qt) to draw and show the windows: `pip install PySide6-Essentials`

Then run `python Game-Time-Manager/Source/GameTimeManager.py`. To run the tests, run `python -m unittest` in the `Game-Time-Manager/Source` folder.

To build the Android app, use JDK 17, the Android SDK and Gradle 8.10.2, and run `gradle assembleRelease` in the `Game-Time-Manager-Companion-App` folder.

## How to Run

### 1. Graphical Interface (GUI)
Simply double-click the `GameTimeManager.exe`, or run the following command in your terminal:
```bash
GameTimeManager
```

### 2. Automatic Steam Detection (Zero Commands Needed)
Open the app, open **Settings** in the side menu, and switch on **Enable Steam detection** under **Steam**.
* When you launch any Steam game, the app detects it and opens the Pre-Game Tracker prompt (or starts automatically based on your preference).
* When you close the game, it will automatically save all timers of that game, unless you turn that off under **Steam**.

### 3. Integrated Launcher (Pre-Game Tracker via CLI)
To use the app as a prompt when launching a game, run:
```bash
GameTimeManager "Your Game Name"
```
This will open a small "Pre-Game Tracker" window asking if you want to track time for that game.

### 4. Command Line (CLI) Usage
You can start and stop the timer using your terminal (CMD, PowerShell, etc.). If the app is already open, the terminal will silently communicate with it!

To start the timer immediately:
```bash
GameTimeManager start "game name" "Tag1, Tag2"
```

Only tags that already exist in Settings, and those of the game's DLCs such as `Nightreign - any%`, are used; other tags are ignored.

Starting the same game with other tags adds a timer next to the open one. Starting another game saves the open timers first.

To stop and save all open timers:
```bash
GameTimeManager stop
```

### 5. Phone API
Off by default. While **Receive sessions from the phone app** is on and the app is open (or in the tray), it listens on port 8080. Windows may ask once whether to allow this; allow it on private networks only. The connection is not encrypted, so use it on your own network and do not open the port on your router.

Every request needs the header `Authorization: Bearer <key>`.
* `GET /api/status` answers `{"status": "ok"}`.
* `GET /api/library` answers `{"games": [{"name": "Hades", "dlcs": ["..."]}], "tags": ["Solo"]}` with all games, their DLCs in your order, and the general tags. A session of a DLC is tagged `<DLC name> - any%` or `<DLC name> - 100%`. It is always the full list, so the phone can replace its own.
* `POST /api/time-entries` takes a JSON array of sessions and answers `{"saved": ["<id>", ...]}` with every session that is stored. A session that is sent again is not stored twice. A session that is not valid is left out of the answer. A request can be up to 1 MB.

```json
[{"id": "<UUID>", "game_name": "Hades", "tags": "Solo, Co-op", "start_time": "31/12/2026 20:00:00", "end_time": "31/12/2026 21:30:00", "total_time": "01:15:00.00"}]
```

## Disclaimer

This program/project was written entirely using AI. No warranties are provided regarding its functionality or performance. I am a solo person with little to no coding experience, driven by a passion for "100%ing" games and tracking playtime.
