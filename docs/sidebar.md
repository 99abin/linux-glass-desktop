# Right-edge music sidebar

Move the pointer to the right edge of the primary screen to reveal the music button. The tiny corner gaps keep the existing top bar and dock independent. The music button sits below the top bar. This extension does not reserve screen space or change the other bars.

Hover the music button to open the music list. Playlist folders appear first with folder icons; individual songs saved directly in Music appear below with music-note icons and their track titles. A song's Play button starts only that song immediately. Hovering a playlist's triangle **does not open a menu**: click the triangle for **Play** and **Shuffle play**, then click the desired action. Click the three-dot button to open a song panel to the left of the playlist list. Its header shows the playlist name, an Add Music icon on the left, and the song count with a music-note icon on the right. Click a song's triangle to start the playlist at that song and continue in oldest-added order. The header's Add Music button opens the existing dialog with that playlist folder as the destination. Clicking the same three-dot button again closes the song panel. Individual song entries also have a one-song panel; Add Music there targets that song's parent folder.

While a track is loaded, revealing the sidebar also shows its title, seek slider, elapsed/total time, shuffle, previous, play/pause, next and repeat controls. Hover the music button and the playback card slides to the left of the playlist panel. Opening its song panel moves the playback card farther left so the panels stay separate. Repeat cycles off → whole playlist → current track. Previous restarts a track after the first three seconds; otherwise it selects the previous track.

Panels stay open while the pointer is over the music button, playback card, playlists, song panel, action menu or the small gaps between them. Leaving the whole group waits 650 ms, then slides all visible panels together off the right edge over 260 ms; music continues. Returning during the slide reverses it smoothly. Returning to the right edge reveals the controls again, including when playback is paused. Hiding the sidebar retains the loaded playlist, current track, playback position, shuffle and repeat settings; press Play in the playback card to resume from that position. Overview and the lock screen hide the sidebar.

## Music folders

Each visible immediate subfolder of `~/Music` becomes a playlist. Its supported audio files are collected recursively and played oldest-added first across the entire playlist, including nested folders. Ordering uses filesystem creation time when available, otherwise file modification time; filenames break timestamp ties. Moving an existing file may retain its original creation time, so historical folder-entry dates cannot always be recovered. Shuffle play still randomizes this order. Empty playlist folders appear and report that they have no supported audio yet. Audio files directly inside Music appear as separate song rows instead of a generic Music entry. Their three-dot buttons show a one-song panel; playlist three-dot buttons show all songs in that playlist. Hidden folders and files outside Music reached through symbolic links are excluded.

Playlists refresh whenever you open the playlist panel. Files added through the existing **Add music** action appear on the next refresh; changing files does not interrupt the current playback queue. Supported filename extensions include MP3, M4A/AAC, Ogg/Opus, FLAC and WAV; actual decoding depends on installed GStreamer codecs. Embedded track titles take priority over filenames. List titles are read with FFprobe and cached until a file changes; if no title is available, the filename without its extension is used.

The UI uses the existing charcoal transparency and shaded reflection rim, with monochrome icons and no background blur. Playback runs in a separate Python/GStreamer session service so it survives hiding the sidebar or restarting GNOME Shell.

## Install on another device

Tested with GNOME Shell 42 on X11 / Ubuntu 22.04. From the repository:

```bash
sudo apt install python3-gi gir1.2-gstreamer-1.0 gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-ugly gstreamer1.0-pulseaudio ffmpeg
python3 sidebar/install.py
```

New GNOME extensions require discovery at Shell startup. On X11, use **Alt+F2**, type `r`, and press Enter; logging out and back in also works. The main full-desktop installer includes this sidebar and its service. Terminal-only installation does not install it.

Installed locations:

- `~/.local/share/gnome-shell/extensions/glass-music-sidebar@local/`: the native sidebar UI.
- `~/.local/share/glass-music-sidebar/`: playback service and library indexer.
- `~/.local/share/dbus-1/services/org.abin.GlassMusic.service`: session-bus activation; no root or background network service is required.

Disable the UI with `gnome-extensions disable glass-music-sidebar@local`; this does not stop existing music. Pause first if desired. A service started by the sidebar exits at logout. The full desktop installer's backup/restore includes the sidebar files and the enabled-extension setting.

For troubleshooting, `gnome-extensions info glass-music-sidebar@local` should show ENABLED. Playback diagnostics are available through the local session bus:

```bash
gdbus call --session --dest org.abin.GlassMusic --object-path /org/abin/GlassMusic --method org.abin.GlassMusic.GetState
```

That output contains local playlist paths and track titles; do not publish it without reviewing it.

## Validation

```bash
python3 -m unittest discover -s sidebar/tests -v
node sidebar/tests/test_sidebar_transitions.js
```

Tests exercise folder indexing, nested tracks, symlink boundaries, shuffle/repeat queues, and real GStreamer MP3 title extraction, pause/resume, seeking and track changes, starting from a selected song while retaining the remaining playlist, and the Add Music destination. Test playback uses a silent sink. Transition regression checks cover reopening paused playback and moving the card during its fade-in. X11 input regions explicitly follow the reveal animations, keeping the visible panels clickable.
