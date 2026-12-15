# Mac iCourse

Mac independently downloads the subscribed iCourse recordings, screen courseware
and eLearning files. OMEN and ROG need not be online. Existing videos remain in
`~/Movies/icouse`; materials remain in `~/Documents/Elearning`.

Run `macos/启动播放器.command` to open `http://127.0.0.1:8765/`.
The Material 3 toolbar opens **课程资料** for local files, campus check results
and pause/resume/retry controls. To refresh only the player, run
`.venv/bin/python -m macos.build` followed by
`launchctl kickstart -k gui/$(id -u)/com.meta.icourse.player` in the checkout.
Video checks run hourly; eLearning checks every six hours. Login checks recover
missed work, and failures retry after 15 minutes. Normal sleep is allowed.

Open **图文讲义** in a lecture to read screen images with original timed speech.
Click a cue to seek the original video. Download Word when both images and
subtitles are available. Missing subtitles are paired automatically after the
cloud produces them. Current mode is **课件画面**; classroom camera/board input
is reserved for a future implementation.

## Setup and maintenance

Use the existing project `.venv` and install `requirements-archive.txt` there.
School credentials and TOTP are stored with the native login Keychain backend.
Do not use plaintext credential files or change global environment/proxy settings.
Mac eLearning uses the existing university WebVPN because Canvas can resolve to
a campus-private address off campus.

Run `.venv/bin/python -m macos.install` to build the shared player and install the
three existing task-owned user LaunchAgents. Runtime settings/state are in
`~/Library/Application Support/iCourse`, logs in `~/Library/Logs/iCourse`, and
resumable video staging in `~/Library/Caches/iCourse/staging`.

The old `macos.sync` SFTP tool remains available for explicit manual recovery;
launchd no longer runs it. Read `docs/design/mac-independent-archive.md` and
`docs/design/courseware-handout.md` before changing ownership or alignment.
