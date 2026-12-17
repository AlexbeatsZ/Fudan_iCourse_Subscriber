# Mac independent campus archive

## Ownership
Mac and OMEN independently fetch the same subscriptions from the university.
Mac never needs OMEN or ROG to be online for a scheduled campus run. The previous
SFTP replication implementation remains a manual legacy tool; its LaunchAgents
are replaced with macos.archive workers. ROG download/transfer/poll tasks stay
retired. No host proxy, shell, runtime or system environment changes are needed.

## Native storage
Application Support/iCourse stores settings, journals, locks and cloud subtitles.
Library/Logs/iCourse stores worker logs; Library/Caches/iCourse/staging is the
video fallback. The existing ~/Movies/icouse and ~/Documents/Elearning archives
and their identities stay in place. Player state is copied from legacy source
local-data/mac only if the new destination does not exist.
School account, password and TOTP are saved together in the login Keychain using
keyring's explicit native macOS backend. Never use a plaintext fallback. A
one-time SSH handoff reads OMEN's DPAPI only on OMEN; values pass privately in
memory over authenticated SSH and are saved directly to Keychain on Mac.
Import the eLearning SQLite journal via SQLite backup; normalize relative paths
and adopt only existing files whose receipt size matches, recording Mac stats.
Future platform versions and local edits retain the normal download checks.

## Scheduling
Existing com.meta.icourse.player/videos/elearning labels are retained. Campus
workers run at login and check all subscribed items. Video checks hourly;
eLearning checks every six hours; errors retry after 15 minutes. Sleep pauses
execution naturally; wake and login recover overdue checks. Worker controls
pause/resume/retry in the local player. Pause terminates the child while keeping
validated partial downloads. SIGTERM also forwards termination through cleanup
to the active child before the worker exits; per-kind OS locks prevent concurrent writers.
The downloader's queue lock and eLearning journal lock add command-level safety.
Completed campus checks refresh cloud subtitles and courseware alignment models.
No automatic station message, email or generated summary is sent.

## Acceptance
Use existing project dependencies only. Verify Keychain roundtrip, real campus
logins, complete 7-course replay enumeration and 9-course eLearning pass, journal
adoption, existing media preservation, no SSH in worker commands, live player and
LaunchAgent arguments. A real reboot is a separate physical observation.

## Historical off-campus Canvas address (December 7)
On the Mac, elearning.fudan.edu.cn resolves to 10.108.70.66 outside the
campus. Direct CAS times out. Use the existing WebVPN login and encode only
validated Canvas URLs for requests, pagination and downloads. IDP primitives
remain shared; Windows direct access stays compatible. This changes only the
application transport and never the host proxy. Real Mac pass: all 9 courses,
91 unchanged files, zero downloads and errors after journal adoption.

## December 17 Canvas transport
Try direct CAS first. A direct request now reaches Canvas and its signed OBS
redirect. WebVPN returned SignatureDoesNotMatch for three current attachments.
When a network failure or a missing CAS context prevents direct login, clear
session state and try WebVPN within the same three-attempt budget. Preserve
TLS checks and host validation. Never retry explicit credential rejection as
a missing context or change host networking.
