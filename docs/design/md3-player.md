# Material 3 portable player

Mac and OMEN serve only Material 3 at `http://127.0.0.1:8765/` as of 1.5.0.
Both `/md3` and `/md3/` redirect to the root to preserve preview bookmarks.
The Windows exporter and Mac builder copy `portable/md3/` to `app/md3/` and
remove the obsolete generated `app/index.html`. The separate desktop management
server does not supply any HTML to either deployment.

The Mac server advertises `archiveControls` in `/api/library`. Its toolbar opens
课程资料与同步 with eLearning folder navigation, file links, native opening and
two independent pause/resume/retry controls. Poll `/api/sync` only while open.
Windows has no such extension and must never poll these endpoints. Use the same
request token as the video directory settings for all mutations.

Derived from the Bilibili LAN player's shared MD3 design (its `docs/design/md3-player.md`,
v1.1.0), re-reviewed for courses. Taken over: tokens, shapes, state layers, app bar, drawer,
hero, filter chips, card grid, FAB, snackbar popover, full-screen player dialog, switches and
window-size breakpoints. Not taken over: its brand/seed color, danmaku, comments, deletion,
LAN address dialog and `bili-archive:*` storage.

## Constraints

- Responses for the homepage and static assets send `Content-Security-Policy: default-src 'self'` with
  `style-src 'self'` and `script-src 'self'`: no inline `<style>`, `style="..."` or inline
  script, no external fonts/icons/URLs. Dynamic widths/heights go through CSSOM
  (`data-width`, `--aligned-height`). Icons are an inline SVG sprite (Material Icons paths,
  Apache-2.0). `[hidden]{display:none!important}` must stay.
- The theme is applied before paint by `theme.js` (a file, since inline script is blocked).
- Preserve existing browser storage keys and formats across the migration, including `progress/<folder>/<lesson>`, `duration/...`,
  `offset/...`, `last_played`, `playback_speed`, `autoplay_next`, `slide_focus`,
  `projection_alignment`, `icourse_theme` (`system`/`light`/`dark`). Only the MD3 sort
  choice is new (`icourse:md3-sort`). Origin must stay `127.0.0.1:8765`.
- Progress is written only after metadata is handled for the current lesson (`restored`),
  so a new source's initial time cannot erase the saved position. Duration is cached only
  when finite. "已看完" and progress bars appear only after a duration was observed.
- `test_portable_player` checks the CSP, served assets, no inline style/external URLs, that
  every element id used by `md3.js` exists, and that the shared keys are still used.

## Tokens

MD3 SchemeTonalSpot from seed `#2E6A8E` (material-color-utilities 0.3.0), light / dark:
primary `#246488/#94cdf6`, primary-container `#c8e6ff/#004c6d`, secondary-container
`#d3e5f5/#384956`, tertiary-container `#e9ddff/#4b4163`, surface `#f6f9fe/#101417`,
surface-container low→highest `#f1f4f9…#dfe3e8` / `#181c20…#313539`, outline
`#71787e/#8b9198`. Regenerate all roles together if the seed changes.

## Composition

- Library: app bar (brand, search over course/lesson/date, theme, settings = video
  directory), drawer with 全部课程 + one item per course, hero = `last_played` lesson
  (继续学习/上次观看) or newest recording (最新录制) with play and 图文讲义.
- Overview shows course cards plus the 8 newest lessons. Selecting a course, searching or a
  filter chip (已开始/有字幕) shows a lesson grid; sort chips 课次顺序/最新录制 are hidden
  on the overview. Lesson cards: preview still, 第N节 pill, 字幕 pill, observed duration
  and progress; overflow menu 播放/从头播放/图文讲义. No deletion.
- Player dialog: projection row keeps video and slide side by side (stacked <840px); the
  video stage stays black in both themes. Slide pane has caption, open-full button,
  hover/touch prev/next arrows and click-to-swap. 视频优先/课件优先 is a segmented button
  (`S`). Height alignment, subtitle offset and shortcut help live in the tune menu.
- The content card always occupies a full-width row below the projection and playback controls,
  including on large screens. Tabs 字幕 / 课件 (with thumbnails) / 课次 have independent
  scrollable panels; auto-follow scrolls only the active panel. Clicking a cue or slide
  seeks the shared timeline. Never reserve a side column that shrinks the projection row.
- Lightbox is a dark full-screen dialog with slide arrows, PiP and 52px-class captions.
- Caption sizes follow `player-ui.md` (24px normal, fullscreen clamp; focus caption 32px).
- Shortcuts are the classic set (Space, ←/→ 5s, ↑/↓, F, M, P, S, Z, [, ]); `/` focuses
  search; Esc closes menus/lightbox first, then the player.
- Breakpoints: compact <600, medium <840, expanded <1200, large ≥1200.

## Not done

Dynamic color, ripple animation, keyboard navigation inside menus beyond focus/Escape.
