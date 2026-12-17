# Actions replay probe

The scheduled `discover` job checks the encrypted data branch and subscribed
recordings before loading ASR/OCR models. A successful probe publishes
`needed=true` or `needed=false`; a failed probe must publish neither.

The job passes its repository `GITHUB_TOKEN` to `cloud_database`. The bearer
header is attached only to the `api.github.com` commit lookup, never to the
archive download or university requests. Local public-repository callers may
continue without a token.

Retry the entire probe at most three times, with 5/10 second delays, for
timeouts, connection failures, non-JSON responses, HTTP 408/429/5xx transient
statuses, or HTTP 403 explicitly marked as rate limited. Close the school
session after every attempt. Authentication/permission errors and persistent
failures remain failures. Only a 404 from the data-branch commit endpoint
counts as first run; an archive 404 must fail.

Log the operation before each remote phase. Error summaries include exception
type, HTTP status and host; never print response bodies, bearer headers,
signed URLs, query strings or CAS tickets.

Manual dispatch normally forces processing as before. Set boolean
`probe_only=true` to validate real login, encrypted database loading and course
enumeration without forcing ASR. Scheduled behavior is unchanged.

The September 16 run #2 lost its job logs, so its exact historical cause is
unknown. Runs #23 and #80 failed after successful login with only `HTTPError`
logged. Anonymous GitHub access and lack of retries are confirmed code gaps;
the old logs do not identify their exact HTTP status or failing service.

On October 17, manual dispatch returned HTTP 422, `Actions has been disabled
for this repository`, even though the repository Actions permissions endpoint
reported `enabled=true` and the workflow reported `state=active`. The signed-in
Actions page explained that GitHub had automatically disabled workflows on this
fork to reduce wasted compute. Re-enable through its explicit confirmation
button; the page confirmed `Actions Enabled` and accepted probe run #90.

Verification on October 17: main's 21 focused tests passed; after merging the
same fix into the Mac development branch, its 30 affected tests passed. Live
[probe #90](https://github.com/AlexbeatsZ/Fudan_iCourse_Subscriber/actions/runs/38997702926)
completed successfully in 2m55s, authenticated to iCourse, loaded the encrypted
cloud database, checked all seven courses and reported `needed=true`. The ASR
job was skipped intentionally because `probe_only=true`.

[Normal run #91](https://github.com/AlexbeatsZ/Fudan_iCourse_Subscriber/actions/runs/38997984175)
was then dispatched to resume pending processing. Its discovery, processing and
encrypted database deployment jobs completed successfully. The following
[normal run #92](https://github.com/AlexbeatsZ/Fudan_iCourse_Subscriber/actions/runs/39141217962)
also completed all three stages successfully.

## Recovering a stalled schedule

On October 21 (America/New_York), the workflow was `active` and a fresh
[read-only probe #93](https://github.com/AlexbeatsZ/Fudan_iCourse_Subscriber/actions/runs/39716340304)
successfully logged in, loaded the encrypted database and checked all seven
courses. However, the last recorded `schedule` event was October 14 at
19:58 UTC; subsequent successful runs were manual dispatches. Manual success
therefore does not verify automatic scheduling.

GitHub documents changing the cron expression as a recovery action when a
scheduled workflow stops despite remaining enabled. Re-register the existing
times with `0 4-22/6 * * *`, equivalent to `0 4,10,16,22 * * *`: 04:00,
10:00, 16:00 and 22:00 UTC (12:00, 18:00, 24:00 and 06:00 Beijing time).
This is a recovery attempt; the provider's internal reason for the scheduling
gap is unknown, and an actual subsequent `schedule` run is required to confirm
recovery. See [GitHub's workflow troubleshooting guide](https://docs.github.com/en/actions/how-tos/troubleshoot-workflows#scheduled-workflow-stopped-running).

## Missing replays (`no_video`)

A lecture can be listed with playback before its video URL is published. Each
attempt records `error_stage = 'no_video'`. With four runs a day, the shared
three-error limit abandoned such lectures within about 18 hours, and the probe
never requested another run for them (2026-11-02: 生物化学B 10-29 here and a
friend's 10-27 lecture were both dropped this way).

`src/data/retry.py` is the single policy used by the probe, `main.py` and
`Database.get_unprocessed_lectures`: other failures keep the three-attempt
limit; `no_video` is retried on every run until 7 days after the lecture date,
then skipped. Keep these three call sites on the same helper.

## December 7 recovery
The fork was automatically disabled again after the November 11 schedule. The
Actions UI explicitly reported this, and re-enabling returned Actions Enabled.
Real probe 47788453376 succeeded. Keep the existing four daily cron times.
Database publication now uses the built-in github.token and a normal child
commit of the fetched data tip. Push normally; never rewrite published history.
Concurrent publication fails safely instead of replacing a newer subscription.

## Bounded ASR publication
Scheduled checks process at most four pending lectures per run. Single Run can
select max_lectures (0 means all). Bound the pending list before starting audio
prefetch so omitted lectures do not consume bandwidth or hold shutdown open.
This lets a backlog publish completed subtitles without waiting for every course.
The original December 7 full backfill remains valid and may continue concurrently.

## Schedule registration and hour-boundary load
After restoring the fork, register cron as 17 4,10,16,22 * * *. This preserves
four runs per day at six-hour intervals but moves them seventeen minutes after
the previous hour. GitHub documents elevated scheduling load at hour boundaries,
including delayed or dropped jobs. Beijing times are06:17/12:17/18:17/00:17.
Require a real schedule event for acceptance; manual dispatch is insufficient.

## December 7 acceptance boundary at 10:30 UTC
Single Run47793589011 succeeded, published data7acfd7e4 as a normal child of
7143bf7d, and Mac/OMEN each fetched the new subtitle. English lesson7 now has
44screens/1343VTTcues and a ready handout. Full backfill47788871485 continues.
No new schedule event was observed through10:30UTC, including after registering
minute17. Natural trigger recovery remains unverified; workflow active status
and the successful dispatch are not evidence of a natural schedule run.

## December 17 recovery
Scheduled runs resumed December 7 through December 10. No later natural run
was observed before this repair. Re-register the same four UTC triggers with
17 4-22/6 * * *. Verify from a new schedule event. Run 50107752988 failed on
the first course and passed discovery on retry. The original exception category
was lost. Propagate transient course errors into the existing retry loop and
include the exception type for other failures without exposing URLs.
