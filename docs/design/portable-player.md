# Portable local player

## Scope and deployment
- OMEN playback is independent of the development checkout. Deployment: `%LOCALAPPDATA%\Programs\iCourse Player` (1.5.0).
- Keep the Material 3 playback controls: media seeking, subtitle/PPT timeline, focus/lightbox, PiP, keyboard shortcuts, speed, autoplay and resume.
- Standalone server and exporter: `portable/player.py`, `portable/export_player.py`. Python standard library only; bundle official Python 3.13.16 Windows x64 embeddable runtime. No installed Python, virtual environment, account, AI/model dependency or remote download worker is needed.
- The single Material 3 page at `/` ships from `app/md3/`. See [md3-player.md](md3-player.md). Preview bookmarks redirect to the root.
- Update an existing deployment while stopped. Replace `app/player.py`, `app/md3/`, README and deployment metadata, remove the generated `app/index.html` and retain settings, launcher, runtime and data.
- OMEN archives files independently. The player reads existing media and has no scheduled tasks or download worker.

## Storage and identity
- Default library: `D:\Videos\Icouse`. Read existing course directories, MP4, VTT, lesson metadata, `.assets/timeline.json` and slide images without copying or editing them.
- Preserve course folder, lesson stem, root index 0 and `http://127.0.0.1:8765/`. Existing browser localStorage progress and preferences remain available in the same browser/profile/origin. Browser profiles are not exported.
- `settings.json` only contains destination and port. `data` contains server logs. Runtime, server, page, launchers and documentation all live under the deployment directory.
- Launch via `播放器.vbs` with no console; readiness, exact executable/script and deployment identity are checked before opening the browser. Activate it again to stop this deployment. A session mutex serializes repeated activations. Browser closure alone does not stop the server. `start-player.ps1 -Stop` remains an explicit shutdown entry.

## Validation
- `uv run --no-project --python ..\.venv\Scripts\python.exe python -m unittest test_portable_player -v`.
- Run the exported server with its embedded runtime; inspect real course catalog, MP4 206 ranges, VTT, slide timeline/images, service reuse and stop/restart. Confirm process executable and deployment path are inside the portable folder.
- Export: `uv run --no-project --python ..\.venv\Scripts\python.exe python portable\export_player.py "C:\Portable Programs\iCourse Player" --runtime-archive "C:\Users\Meta\AppData\Local\Temp\.agents\icourse-player-deploy\python-3.13.16-embed-amd64.zip"`.
