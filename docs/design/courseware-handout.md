# Courseware handouts

## Scope and source
Use the archived iCourse screen/courseware timeline and original timed speech.
The current selectable source is screen courseware (课件画面). A future classroom
camera source will be 教室画面 and independently selectable; no camera extraction,
LLM rewriting or invented lecture content is enabled in this implementation.
Review the source project's design contracts before reusing Chaoxing code. Its
interval-overlap assignment is reusable, but iCourse already provides created_sec
on the replay clock: do not copy Chaoxing playback offsets or image dedup rules.

## Alignment
Read the full timeline, including zero, equal timestamps and A-B-A revisits.
Each occurrence runs until the next event; the last includes the transcript tail.
Assign a timed cue exactly once to the occurrence with the greatest overlap,
then the nearest interval. At identical times the last event matches the player.
Preserve all original text, including speech preceding the first screen. The
screen and speech relationship is temporal, not a semantic assertion.
Missing screen data keeps speech separately; missing subtitles show waiting and
are automatically paired on the next independent archive pass.

## Outputs and UI
Generate a small per-lesson .handout.json with input stat signatures. Never hash
whole videos. Serve fresh HTML from /handout using the configured archive only.
Images stay in existing .assets directories. Click cue times to seek the same
lesson in the opener. Word export is on demand and only enabled when screens
and timed speech are available. Escape all source text in HTML; reject traversal.
Normalize platform image bytes through Pillow RGB JPEG with JFIF metadata before
python-docx embedding: some original JPEG files are not recognized by python-docx.

## Validation
Test time zero, revisits, equal timestamps, crossing cues exactly once, speech
without screens, original text and VTT precision, unsafe paths, HTML escaping,
Word contents and real platform images. Render a real Word sample and inspect
its pages. Validate the live player handout, Word download and seek round-trip.

The standard-library portable player can read handouts independently. Word export
is offered only where python-docx and Pillow are present; never display a download
control that only fails because the embedded portable runtime lacks packages.

## December 17 local subtitle fallback
Check advertised campus segments only for a missing VTT. Measure the local
recording with ffprobe. Skip unavailable duration, gaps over 20 minutes or
an ending outside 90 percent to duration plus five seconds. Equal timestamps
from whole-second rounding get a one-second display interval. The cloud ASR
sync still replaces this provisional track. Video transfer continues when
the optional campus timeline is missing. For truncated tracks run SenseVoice
against the full local recording and verify consumed audio before publication.
