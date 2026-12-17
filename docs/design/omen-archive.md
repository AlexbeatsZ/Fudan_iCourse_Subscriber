# OMEN local course archive

## Ownership
OMEN downloads the subscribed iCourse recordings and screen images and archives
eLearning files directly to its own D: disk. ROG has no download, transfer or
eLearning polling task and retains no Downloads/iCourse media after handoff.
The Mac now independently polls the campus with its own credentials and archive;
see mac-independent-archive.md. GitHub ASR production
is a separate pipeline; moving the downloader does not repair its scheduling.

## Storage and authentication
- Source: C:/Users/Meta/source/repos/icourse; use its isolated .venv.
- Video archive: D:/Videos/Icouse; staging: D:/Videos/.icourse-staging.
- Material archive: D:/Documents/Elearning.
- Runtime: %LOCALAPPDATA%/iCourse. Existing rog/ internal runtime name remains
  for settings, cloud subtitle cache and queue-lock compatibility; elearning/
  owns its journal, settings, staging and worker log.
- School credentials: credentials.dpapi under the runtime root; UIS TOTP seed:
  rog/uis-totp.dpapi. Both use the actual Windows user's DPAPI. Do not copy a
  DPAPI ciphertext between computers. Migration decrypts only on the old host,
  uses an authenticated encrypted handoff and encrypts again on the new host.
- Existing environment credentials remain a compatibility input. setup now
  writes application-scoped DPAPI, without changing HKCU Environment or PATH.
- Local paths must not open an OMEN SMB session. Campus HTTP requests retain
  the existing task-local direct-connect behavior; no host proxy changes.

## Scheduling and restart recovery
desktop/install-archive-tasks.ps1 installs only iCourse Download and eLearning
Sync. Both run in the existing Meta Interactive session, one minute after logon.
iCourse additionally checks hourly; eLearning retains its four daily configured
times. StartWhenAvailable catches missed triggers; IgnoreNew and process locks
prevent overlapping workers. Failed tasks retry three times at 15-minute intervals.
This is logon recovery, not an unattended service before Windows user login.
The existing portable player, port 8765 and drive tasks are not replaced.

Each run enumerates all subscribed replay identities and verifies completed
receipts, rather than selecting only today's lectures. Missing or incomplete
items are retried. Preserve a validated .part/receipt after interruption; the
existing range downloader decides whether it can safely resume. Retain completed
media if publication fails. Defer platform can_watch=false and check again later.
Keep lesson identity and image occurrences, including zero time and A-B-A revisits.

## Migration acceptance
Use SQLite backup for the eLearning journal while no polling writer is active.
Keep stable filenames, subscriptions and history. Compare the former ROG staging
manifest with the actual local archive, copy missing items and verify sizes and
completed video receipts before removing the old ROG directory. Preserve a
different same-name sidecar until its semantic identity has been reviewed.
Use no routine full-library hashes. Validate both real school logins, a complete
incremental eLearning pass, replay backlog inspection, task results and Mac's
source manifest. A physical reboot remains a separate acceptance observation.

## Reuse boundary
Review this document and the source project's docs/design contracts before reusing
code. Do not copy another platform's authentication, IDs or time offset behavior.
The next requested feature is screen/courseware image plus original timed speech
handouts. Classroom-camera input is later and independently selectable; it is not
part of this host migration.

## December 17 cache access
An elevated SSH run published both cloud cache files from a private temporary
directory. On OMEN Python 3.12.12, owner Administrators and OWNER RIGHTS left
the limited task unable to read the version file. Stage the decrypted database,
version and rollback copy beside the destination on Windows before replacement.
Keep the parent private to the user. For old inaccessible caches, check parent
ACLs first and restore inheritance only for cloud.db and cloud-version.json.
Verify with the actual Limited task.
