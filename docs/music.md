# Add Music in Files

Right-click blank space in `~/Music` or any nested folder and choose **Add music**. A selected folder under Music also has this action. It is hidden for other locations, remote folders, and symbolic links that resolve outside Music.

Paste an HTTPS YouTube video or playlist link, then press **Add**. The monochrome transparent dialog shows the current track, playlist position, download progress, and MP3 conversion. **Close** dismisses the success screen. Error screens offer **Retry**, **Change link**, and **Close**. Cancel stops the download and conversion process; completed tracks stay available and partial downloads can resume on retry.

Files save directly in the folder used for the action. Titles and video IDs form filenames, so different videos with the same title remain separate, and retries reuse existing downloads. Existing MP3s are not overwritten. A playlist continues past unavailable entries, then reports any failures instead of claiming complete success. Single-video links containing a playlist parameter download that playlist; use a link without `list=` for one video.

The UI uses GTK3 dark transparent surfaces, reflective edges, and no background blur. Audio conversion uses FFmpeg; it cannot improve the source audio quality. No browser cookies, account sign-in, or credentials are collected. Public downloads can fail if a video requires authentication, is unavailable, or YouTube changes its service.

## Install separately

Tested on Ubuntu 22.04 / Files 42 / GNOME X11. Install these system packages once:

```bash
sudo apt install python3-nautilus python3-gi python3-cairo ffmpeg
```

A current supported JavaScript runtime is recommended for YouTube extraction. This setup uses Node.js 22. The installer downloads the official yt-dlp Linux x86_64 standalone release and checks its published SHA-256 checksum. This is a separate optional installer; running the main desktop installer does not download it automatically.

```bash
python3 music/install.py
nautilus -q
```

Reopen Files. Restarting Files closes its existing windows, so finish any file dialogs first. A login session restart also loads the extension.

User files installed:

- `~/.local/share/glass-add-music/`: app, stylesheet, backend and downloaded binary.
- `~/.local/share/nautilus-python/extensions/glass-add-music.py`: menu provider.
- `~/.local/bin/glass-add-music`: command-line launcher.

The command-line equivalent is `glass-add-music --folder "$HOME/Music"`. Running `python3 music/install.py` again refreshes the app and yt-dlp. The binary is not committed to the repository. Download only media you have permission to save.

To uninstall, remove the three installed paths above and restart Files. Downloaded music is kept. Nothing modifies the Shell extensions, blur settings, boot menu, or existing terminal configuration.

## Verification

```bash
python3 -m unittest discover -s music/tests -v
```

The tests validate folder boundaries, symlink escape rejection, accepted links, command argument handling, and an actual local HTTP audio download plus FFmpeg conversion duplicate handling, two-track playlist progress, and cancellation. A live public YouTube download was also tested during installation. Its media and network metadata are not included in this repository.
