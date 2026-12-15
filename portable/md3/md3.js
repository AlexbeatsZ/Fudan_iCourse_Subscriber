// Material 3 front end for the portable iCourse player.
// Preserve earlier playback history and preferences:
// progress/<folder>/<lesson>, duration/<folder>/<lesson>, offset/<folder>/<lesson>, last_played,
// playback_speed, autoplay_next, slide_focus, projection_alignment and icourse_theme (theme.js).

const $ = id => document.getElementById(id);
const icon = name => `<svg aria-hidden="true"><use href="#i-${name}"/></svg>`;
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const collator = new Intl.Collator('zh-CN', { numeric: true });
const video = $('video');
const player = $('playerDialog');

let state = null, renderedStamp = '', loading = false;
let selectedCourse = 'all', sortMode = 'order', filters = new Set();
let course = null, lesson = null, pages = [], cueRows = [], pageRows = [], originalCues = [], activeCue = -1, activePage = -2;
let restored = false, toastTimer, menuTarget = null, alignmentMode = 'video';

// ---- storage (same formats as the classic page) ----
const read = key => { try { return localStorage.getItem(key); } catch { return null; } };
const write = (key, value) => { try { localStorage.setItem(key, value); } catch {} };
const lessonKey = (c, l) => `${c.folder}/${l.name}`;
const seconds = key => Math.max(0, Number(read(key)) || 0);
const position = (c, l) => seconds(`progress/${lessonKey(c, l)}`);
const duration = (c, l) => seconds(`duration/${lessonKey(c, l)}`);
const percent = (c, l) => { const d = duration(c, l); return d ? Math.min(100, position(c, l) / d * 100) : 0; };
const finished = (c, l) => { const d = duration(c, l); return d > 0 && position(c, l) >= d - 15; };
const started = (c, l) => position(c, l) > 0;
function lastPlayed() {
  try {
    const last = JSON.parse(read('last_played') || 'null');
    const c = state?.courses.find(x => x.folder === last?.course_folder);
    const l = c?.lessons.find(x => x.name === last?.lesson_name);
    return l ? { c, l } : null;
  } catch { return null; }
}

// ---- formatting ----
function clock(value) {
  const s = Math.max(0, Math.floor(Number(value) || 0)), h = Math.floor(s / 3600);
  return `${h ? `${h}:` : ''}${String(Math.floor(s / 60) % 60).padStart(h ? 2 : 1, '0')}:${String(s % 60).padStart(2, '0')}`;
}
function dayLabel(date) {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(date || '');
  return m ? `${Number(m[2])}月${Number(m[3])}日` : '';
}
const media = (c, file) => `/media/${c.root}/${encodeURIComponent(c.folder)}/${file.split('/').map(encodeURIComponent).join('/')}`;
const thumbUrl = (c, l) => (l?.thumbnail ? media(c, l.thumbnail) : '');
const thumbHtml = (c, l, eager = false) => thumbUrl(c, l)
  ? `<img src="${esc(thumbUrl(c, l))}" alt="" ${eager ? '' : 'loading="lazy" '}decoding="async">`
  : `<span class="placeholder">${icon('school')}</span>`;
function progressLabel(c, l) {
  const t = position(c, l), d = duration(c, l);
  if (!t) return '尚未开始';
  if (finished(c, l)) return '已看完';
  return `看到 ${clock(t)}${d ? ` / ${clock(d)}` : ''}`;
}
const applyWidths = root => { for (const bar of root.querySelectorAll('[data-width]')) bar.style.width = `${bar.dataset.width}%`; };
const allLessons = () => state.courses.flatMap(c => c.lessons.map(l => ({ c, l })));
const byRecent = (a, b) => (b.l.date || '').localeCompare(a.l.date || '') || collator.compare(b.l.name, a.l.name);

function toast(message) {
  clearTimeout(toastTimer);
  // A manual popover shown last stays above any open modal dialog.
  const bar = $('toast');
  bar.textContent = message;
  try { bar.hidePopover(); } catch {}
  try { bar.showPopover(); } catch {}
  toastTimer = setTimeout(() => { try { bar.hidePopover(); } catch {} }, 4000);
}

// ---- library ----
function renderHero() {
  const last = lastPlayed();
  const pick = last || allLessons().sort(byRecent)[0];
  if (!pick) {
    $('hero').innerHTML = `<div class="hero-body"><span class="assist">课程库</span><h1>${state.courses ? '视频目录暂无课程录像' : '正在读取课程库'}</h1><p class="supporting">请在右上角设置中检查视频目录。</p></div>`;
    return;
  }
  const { c, l } = pick, resume = last && started(c, l) && !finished(c, l), p = percent(c, l);
  const chip = resume ? '继续学习' : last ? '上次观看' : '最新录制';
  const id = esc(lessonKey(c, l));
  $('hero').innerHTML = `<div class="hero-media">${thumbHtml(c, l, true)}<button class="hero-play" data-play="${id}" aria-label="${resume ? '继续播放' : '播放'} ${esc(c.title)} ${esc(l.name)}"><span>${icon('play')}</span></button></div>
    <div class="hero-body"><span class="assist">${chip}</span><span class="hero-course">${esc(c.title)}</span><h1>${esc(l.name)}${l.date ? ` · ${esc(dayLabel(l.date))}` : ''}</h1>
    ${p ? `<div class="hero-progress"><span data-width="${p}"></span></div>` : ''}<span class="supporting">${esc(progressLabel(c, l))}${l.subtitle ? ' · 含字幕' : ' · 暂无字幕'}</span>
    <div class="hero-actions"><button class="filled-button" data-play="${id}">${icon('play')}${resume ? '继续播放' : '播放'}</button><button class="tonal-button" data-handout="${id}">${icon('handout')}图文讲义</button></div></div>`;
  applyWidths($('hero'));
}

function renderNav() {
  const total = state.courses.reduce((n, c) => n + c.lessons.length, 0);
  const items = [{ id: 'all', name: '全部课程', count: total, icon: 'library' },
    ...state.courses.map(c => ({ id: c.folder, name: c.title, count: c.lessons.length, icon: 'book' }))];
  $('courseNav').innerHTML = items.map(x => `<button class="nav-item" data-course="${esc(x.id)}" aria-current="${selectedCourse === x.id}">${icon(x.icon)}<span class="nav-label">${esc(x.name)}</span><span class="nav-count">${x.count}</span></button>`).join('');
  $('libraryCount').textContent = `${state.courses.length} 门课程 · ${total} 节录像`;
  $('libraryPath').textContent = state.settings?.destination || '';
}

function courseCard(c) {
  const last = lastPlayed(), l = last?.c === c ? last.l : c.lessons[0];
  const subtitles = c.lessons.filter(x => x.subtitle).length, begun = c.lessons.filter(x => started(c, x)).length;
  return `<article class="card course-card"><button class="card-action" data-course="${esc(c.folder)}" aria-label="查看课程 ${esc(c.title)}"><span class="thumb">${thumbHtml(c, l)}<span class="pill">${c.lessons.length} 节</span></span>
    <span class="card-footer"><span class="card-text"><span class="card-title">${esc(c.title)}</span><span class="card-sub">${subtitles} 节含字幕${begun ? ` · 已开始 ${begun} 节` : ''}</span></span></span></button></article>`;
}

function lessonCard({ c, l }, showCourse) {
  const p = percent(c, l), id = esc(lessonKey(c, l)), d = duration(c, l);
  const sub = [showCourse ? c.title : '', dayLabel(l.date), finished(c, l) ? '已看完' : started(c, l) ? `看到 ${clock(position(c, l))}` : ''].filter(Boolean).join(' · ');
  return `<article class="card"><button class="card-action" data-play="${id}" aria-label="播放 ${esc(c.title)} ${esc(l.name)}"><span class="thumb">${thumbHtml(c, l)}<span class="pill part">${esc(l.number ? `第${l.number}节` : l.name)}</span>${l.subtitle ? `<span class="pill cc">${icon('subtitles')}字幕</span>` : ''}${d ? `<span class="pill">${clock(d)}</span>` : ''}${p ? `<span class="linear"><span data-width="${p}"></span></span>` : ''}</span></button>
    <div class="card-footer"><div class="card-text"><div class="card-title">${esc(l.name)}</div><div class="card-sub">${esc(sub || '尚未开始')}</div></div>
    <button class="icon-button" data-menu-for="${id}" aria-label="更多操作" aria-haspopup="menu">${icon('more')}</button></div></article>`;
}

function filteredLessons() {
  const q = $('searchInput').value.trim().toLocaleLowerCase();
  let list = allLessons().filter(({ c, l }) => (selectedCourse === 'all' || c.folder === selectedCourse)
    && (!q || `${c.title} ${l.name} ${l.title || ''} ${l.date || ''} ${dayLabel(l.date)}`.toLocaleLowerCase().includes(q))
    && (!filters.has('started') || started(c, l)) && (!filters.has('subtitles') || l.subtitle));
  if (sortMode === 'recent') list.sort(byRecent);
  else list.sort((a, b) => collator.compare(a.c.title, b.c.title) || (a.l.number || 9999) - (b.l.number || 9999) || collator.compare(a.l.name, b.l.name));
  return list;
}

function renderGrids() {
  if (!state) return;
  const query = $('searchInput').value.trim(), overview = selectedCourse === 'all' && !query && !filters.size;
  const c = state.courses.find(x => x.folder === selectedCourse);
  $('courseSection').hidden = !overview;
  $('sortChips').hidden = overview;
  if (overview) {
    $('courseCount').textContent = `${state.courses.length} 门`;
    $('courseGrid').innerHTML = state.courses.map(courseCard).join('');
    applyWidths($('courseGrid'));
  }
  let list = filteredLessons();
  // On the overview the lesson grid shows the newest recordings across all courses.
  if (overview) list = list.sort(byRecent).slice(0, 8);
  $('lessonTitle').textContent = query ? '搜索结果' : c ? c.title : overview ? '最新课次' : '全部课次';
  $('lessonCount').textContent = overview ? `最近 ${list.length} 节` : `${list.length} 节`;
  $('lessonGrid').innerHTML = list.map(x => lessonCard(x, !c)).join('');
  applyWidths($('lessonGrid'));
  $('emptyState').hidden = list.length > 0;
  if (!list.length) $('emptyState').innerHTML = state.courses.length
    ? '<h3>没有找到匹配的课次</h3><p>换个关键词，或取消筛选条件。</p>'
    : '<h3>还没有课程录像</h3><p>请在设置中选择已有的视频目录，然后刷新课程库。</p>';
}

function renderStatus(error) {
  const el = $('catalogStatus');
  el.classList.toggle('error', !!error);
  el.textContent = error || (state && !state.courses.length ? '视频目录暂无课程录像。请在设置中检查目录。' : '');
  el.hidden = !el.textContent;
}

function renderLibrary() { renderHero(); renderNav(); renderGrids(); renderStatus(); }

async function loadLibrary(force = false) {
  if (loading) return;
  loading = true;
  try {
    const response = await fetch('/api/library', { cache: 'no-store' });
    if (!response.ok) throw new Error();
    const next = await response.json();
    state = next;
    $('materialsButton').hidden = !state.archiveControls;
    const stamp = JSON.stringify(next.courses) + next.settings?.destination;
    if (force || stamp !== renderedStamp) {
      renderedStamp = stamp;
      if (course) course = state.courses.find(c => c.folder === course.folder) || course;
      if (!state.courses.some(c => c.folder === selectedCourse)) selectedCourse = 'all';
      renderLibrary();
      if (player.open) renderLessonList();
    } else renderStatus();
    const hash = /^#watch\/(.+)$/.exec(location.hash);
    if (hash && !player.open) openByKey(decodeURIComponent(hash[1]), { autoStart: false });
  } catch {
    renderStatus('暂时无法连接播放器服务，请重新打开播放器。页面会自动重连。');
  } finally { loading = false; }
}

// ---- player ----
function findByKey(key) {
  for (const c of state?.courses || []) for (const l of c.lessons) if (lessonKey(c, l) === key) return { c, l };
  return null;
}
function openByKey(key, options) { const hit = findByKey(key); if (hit) play(hit.c, hit.l, options); else if (!player.open) history.replaceState(null, '', location.pathname); }
function openHandout(c, l) {
  window.open(`/handout?folder=${encodeURIComponent(c.folder)}&lesson=${encodeURIComponent(l.name)}`, 'icourse-handout');
}
function playerMessage(text) { $('playerMessage').textContent = text; $('playerMessage').hidden = !text; }

function savePosition() {
  if (course && lesson && restored && video.readyState >= 1 && Number.isFinite(video.currentTime)) write(`progress/${lessonKey(course, lesson)}`, video.currentTime);
}

function play(c, l, { autoStart = true, restart = false } = {}) {
  savePosition();
  video.pause();
  course = c; lesson = l; restored = false;
  write('last_played', JSON.stringify({ course_folder: c.folder, lesson_name: l.name, time: Date.now() }));
  const key = lessonKey(c, l), saved = restart ? 0 : position(c, l);
  $('playerCourse').textContent = c.title;
  $('playerTitle').textContent = l.name;
  $('playerMeta').textContent = [dayLabel(l.date), l.title && l.title !== l.date ? l.title : ''].filter(Boolean).join(' · ') || c.title;
  playerMessage('');
  video.replaceChildren();
  video.poster = thumbUrl(c, l);
  video.src = media(c, l.video);
  pages = []; cueRows = []; pageRows = []; originalCues = []; activeCue = -1; activePage = -2;
  $('cuesPanel').replaceChildren(); $('pagesPanel').replaceChildren();
  $('cueCount').textContent = ''; $('pageCount').textContent = '';
  $('slide').removeAttribute('src'); $('slideCaption').textContent = '暂无课件'; $('slideSubtitle').textContent = '';
  $('offset').value = read(`offset/${key}`) || 0;
  const speed = read('playback_speed') || '1';
  $('speed').value = speed; video.playbackRate = Number(speed) || 1;
  setFocusMode(read('slide_focus') === '1');
  video.onloadedmetadata = () => {
    if (lesson !== l) return;
    updatePageButtons();
    if (Number.isFinite(video.duration)) write(`duration/${key}`, video.duration);
    if (saved > 0 && saved < video.duration - 5) { video.currentTime = saved; toast(`从 ${clock(saved)} 继续播放`); }
    restored = true;
    if (restart) savePosition();
    if (autoStart) video.play().catch(() => { if (lesson === l) playerMessage('点击视频上的播放按钮开始观看。'); });
  };
  if (l.subtitle) {
    const track = document.createElement('track');
    Object.assign(track, { kind: 'subtitles', srclang: 'zh', label: '中文字幕', default: true, src: media(c, `${l.name}.vtt`) });
    track.onload = () => {
      if (lesson !== l) return;
      track.track.mode = 'showing';
      originalCues = Array.from(track.track.cues || []).map(cue => ({ cue, start: cue.startTime, end: cue.endTime }));
      const rows = originalCues.map(q => {
        const b = document.createElement('button');
        b.className = 'cue';
        b.innerHTML = `<time>${clock(q.start)}</time><span></span>`;
        b.lastChild.textContent = q.cue.text;
        b.onclick = () => { video.currentTime = q.cue.startTime; };
        return b;
      });
      cueRows = rows;
      $('cuesPanel').replaceChildren(...rows);
      $('cueCount').textContent = `${rows.length} 句`;
      if (!rows.length) $('cuesPanel').innerHTML = '<p class="panel-empty">字幕文件中没有内容。</p>';
      applyOffset(false);
      updateTime();
    };
    video.append(track);
  } else $('cuesPanel').innerHTML = '<p class="panel-empty">本节暂无字幕。字幕文件到达后，重新打开本节即可显示。</p>';
  loadTimeline(c, l);
  renderLessonList();
  if (!player.open) { player.showModal(); document.body.style.overflow = 'hidden'; }
  history.replaceState(null, '', `${location.pathname}#watch/${encodeURIComponent(key)}`);
  updateTime();
}

async function loadTimeline(c, l) {
  let list = [];
  try { const r = await fetch(media(c, `${l.name}.assets/timeline.json`)); if (r.ok) list = await r.json(); } catch {}
  if (lesson !== l) return;
  pages = Array.isArray(list) ? list.filter(p => p && Number.isFinite(Number(p.time)) && p.file) : [];
  pageRows = pages.map((p, i) => {
    const b = document.createElement('button');
    b.className = 'cue page';
    b.innerHTML = `<img class="page-thumb" src="${esc(media(c, `${l.name}.assets/${p.file}`))}" alt="" loading="lazy" decoding="async"><span class="page-text"><span>课件 ${i + 1}</span><time>${clock(p.time)}</time></span>`;
    b.onclick = () => { if (canSeekPage(i)) { video.currentTime = pages[i].time; updateTime(); } };
    return b;
  });
  $('pagesPanel').replaceChildren(...pageRows);
  $('pageCount').textContent = pages.length ? `${pages.length} 页` : '';
  if (!pages.length) $('pagesPanel').innerHTML = '<p class="panel-empty">本节没有课件时间轴。</p>';
  updateTime();
}

function renderLessonList() {
  if (!course) return;
  const index = course.lessons.findIndex(x => x.name === lesson?.name);
  $('lessonTabCount').textContent = `${course.lessons.length} 节`;
  $('lessonsPanel').innerHTML = course.lessons.map((l, i) => `<button class="list-item" data-play="${esc(lessonKey(course, l))}" aria-current="${i === index}"><span class="lead">${l.number || i + 1}</span><span class="li-text"><span class="li-head">${esc(l.name)}${l.date ? ` · ${esc(dayLabel(l.date))}` : ''}</span><span class="li-sub">${esc(progressLabel(course, l))}${l.subtitle ? '' : ' · 暂无字幕'}</span></span></button>`).join('');
  $('previousLesson').disabled = index <= 0;
  $('nextLesson').disabled = index < 0 || index >= course.lessons.length - 1;
}
function neighbor(step) { const i = course?.lessons.findIndex(x => x.name === lesson?.name) ?? -1; return i >= 0 ? course.lessons[i + step] : undefined; }

function closePlayer() {
  savePosition();
  video.pause();
  if (document.pictureInPictureElement) document.exitPictureInPicture().catch(() => {});
  video.removeAttribute('src'); video.replaceChildren(); video.load();
  lesson = null; course = null; restored = false;
  closePlaybackMenu();
  if ($('lightbox').open) $('lightbox').close();
  if (player.open) player.close();
  document.body.style.overflow = '';
  history.replaceState(null, '', location.pathname);
  if (state) renderLibrary();
}

function applyOffset(store = true) {
  const d = Number($('offset').value) || 0;
  for (const q of originalCues) { q.cue.startTime = Math.max(0, q.start + d); q.cue.endTime = Math.max(q.cue.startTime + .01, q.end + d); }
  if (store && course && lesson) write(`offset/${lessonKey(course, lesson)}`, d);
}

function currentPage() { let i = -1; pages.forEach((p, n) => { if (p.time <= video.currentTime) i = n; }); return i; }
function canSeekPage(i) { return video.readyState >= 1 && i >= 0 && i < pages.length && pages[i].time <= video.duration; }
function updatePageButtons() {
  const i = currentPage();
  for (const prefix of ['slide', 'lightbox']) { $(`${prefix}Prev`).disabled = !canSeekPage(i - 1); $(`${prefix}Next`).disabled = !canSeekPage(i + 1); }
}
function turnPage(step) { const i = currentPage() + step; if (canSeekPage(i)) { video.currentTime = pages[i].time; updateTime(); } }

function follow(row, panel) {
  if (!row || panel.hidden) return;
  if (row.offsetTop < panel.scrollTop || row.offsetTop + row.offsetHeight > panel.scrollTop + panel.clientHeight) panel.scrollTop = row.offsetTop - panel.clientHeight / 2;
}

function updateTime() {
  if (!lesson) return;
  updatePageButtons();
  const t = video.currentTime;
  $('sessionClock').textContent = `${clock(t)} / ${Number.isFinite(video.duration) ? clock(video.duration) : '—'}`;
  savePosition();
  const p = currentPage(), box = $('lightbox').open;
  if (p !== activePage) {
    pageRows.forEach((r, i) => r.classList.toggle('active', i === p));
    activePage = p;
    follow(pageRows[p], $('pagesPanel'));
  }
  if (p >= 0) {
    const src = media(course, `${lesson.name}.assets/${pages[p].file}`), caption = `课件 ${p + 1} · ${clock(pages[p].time)}`;
    if ($('slide').getAttribute('src') !== src) { $('slide').src = src; if (box) $('lightboxImage').src = src; }
    $('slideCaption').textContent = caption;
    if (box) $('lightboxCaption').textContent = caption;
  } else {
    $('slide').removeAttribute('src');
    $('slideCaption').textContent = pages.length ? '此时间暂无课件' : '暂无课件';
    if (box) { $('lightboxImage').removeAttribute('src'); $('lightboxCaption').textContent = '此时间暂无课件'; }
  }
  const ci = originalCues.findIndex(q => t >= q.cue.startTime && t < q.cue.endTime);
  if (ci !== activeCue) {
    cueRows.forEach((r, i) => r.classList.toggle('active', i === ci));
    activeCue = ci;
    follow(cueRows[ci], $('cuesPanel'));
    const text = ci >= 0 ? originalCues[ci].cue.text : '';
    $('slideSubtitle').textContent = text;
    if (box) $('lightboxSubtitle').textContent = text;
  }
}

// ---- projection layout ----
function alignSurfaces() {
  const grid = $('projection'), img = $('slide'), useVideo = alignmentMode === 'video';
  const ratio = useVideo ? video.videoWidth / video.videoHeight : img.naturalWidth / img.naturalHeight;
  const width = useVideo ? $('videoStage').clientWidth : Math.max(0, $('slideFrame').clientWidth - 24);
  const ok = Number.isFinite(ratio) && ratio > 0 && width > 0;
  grid.classList.toggle('aligned', ok);
  if (ok) grid.style.setProperty('--aligned-height', `${Math.round(Math.min(width / ratio, window.innerHeight * .58))}px`);
  $('alignVideo').setAttribute('aria-pressed', String(useVideo));
  $('alignSlide').setAttribute('aria-pressed', String(!useVideo));
}
function setFocusMode(focus) {
  $('projection').classList.toggle('focus-slide', focus);
  $('focusVideo').setAttribute('aria-pressed', String(!focus));
  $('focusSlide').setAttribute('aria-pressed', String(focus));
  write('slide_focus', focus ? '1' : '0');
  alignSurfaces();
}
const toggleFocus = () => setFocusMode(!$('projection').classList.contains('focus-slide'));
function openLightbox() {
  if (!$('slide').getAttribute('src')) return;
  $('lightboxImage').src = $('slide').src;
  $('lightboxCaption').textContent = $('slideCaption').textContent;
  $('lightboxSubtitle').textContent = $('slideSubtitle').textContent;
  $('lightbox').showModal();
  updatePageButtons();
}
async function togglePip() {
  try {
    if (document.pictureInPictureElement) await document.exitPictureInPicture();
    else if (video.readyState > 0) await video.requestPictureInPicture();
  } catch { toast('当前浏览器无法开启画中画'); }
}
function videoFullscreen() {
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  else (video.requestFullscreen ? video.requestFullscreen() : $('videoStage').requestFullscreen()).catch(() => {});
}

// ---- menus ----
function placeMenu(menu, anchor) {
  const rect = anchor.getBoundingClientRect();
  menu.hidden = false;
  const w = menu.offsetWidth, h = menu.offsetHeight;
  menu.style.left = `${Math.max(8, Math.min(window.innerWidth - w - 8, rect.right - w))}px`;
  menu.style.top = `${rect.bottom + h + 8 > window.innerHeight ? Math.max(8, rect.top - h - 4) : rect.bottom + 4}px`;
}
function openCardMenu(button) { menuTarget = button.dataset.menuFor; placeMenu($('cardMenu'), button); $('cardMenu').querySelector('button').focus(); }
function closeCardMenu() { $('cardMenu').hidden = true; menuTarget = null; }
function closePlaybackMenu() { $('playbackMenu').hidden = true; $('playbackMenuButton').setAttribute('aria-expanded', 'false'); }
function setDrawer(open) {
  $('navDrawer').classList.toggle('open', open);
  $('drawerScrim').hidden = !open;
  $('drawerToggle').setAttribute('aria-expanded', String(open));
}
function selectTab(name) {
  for (const tab of ['cues', 'pages', 'lessons']) {
    $(`${tab}Tab`).setAttribute('aria-selected', String(tab === name));
    $(`${tab}Panel`).hidden = tab !== name;
  }
  if (name === 'cues') follow(cueRows[activeCue], $('cuesPanel'));
  if (name === 'pages') follow(pageRows[activePage], $('pagesPanel'));
  if (name === 'lessons') $('lessonsPanel').querySelector('[aria-current="true"]')?.scrollIntoView({ block: 'nearest' });
}

// ---- events ----
document.addEventListener('click', event => {
  const t = event.target;
  const menuButton = t.closest('[data-menu-for]');
  if (menuButton) { event.stopPropagation(); if (!$('cardMenu').hidden && menuTarget === menuButton.dataset.menuFor) closeCardMenu(); else openCardMenu(menuButton); return; }
  const action = t.closest('[data-menu]');
  if (action) {
    const hit = findByKey(menuTarget); closeCardMenu();
    if (hit) action.dataset.menu === 'handout' ? openHandout(hit.c, hit.l) : play(hit.c, hit.l, { restart: action.dataset.menu === 'restart' });
    return;
  }
  if (!$('cardMenu').hidden && !t.closest('#cardMenu')) closeCardMenu();
  if (!$('playbackMenu').hidden && !t.closest('#playbackMenu, #playbackMenuButton')) closePlaybackMenu();
  const playButton = t.closest('[data-play]');
  if (playButton) { openByKey(playButton.dataset.play); return; }
  const handout = t.closest('[data-handout]');
  if (handout) { const hit = findByKey(handout.dataset.handout); if (hit) openHandout(hit.c, hit.l); return; }
  const courseButton = t.closest('[data-course]');
  if (courseButton) {
    selectedCourse = courseButton.dataset.course;
    renderNav(); renderGrids(); setDrawer(false);
    if (!courseButton.closest('#navDrawer')) document.getElementById('lessonSection').scrollIntoView({ block: 'start', behavior: 'smooth' });
    return;
  }
  const sortChip = t.closest('[data-sort]');
  if (sortChip) {
    sortMode = sortChip.dataset.sort; write('icourse:md3-sort', sortMode);
    for (const c of document.querySelectorAll('[data-sort]')) c.setAttribute('aria-checked', String(c === sortChip));
    renderGrids();
  }
  const filterChip = t.closest('[data-filter]');
  if (filterChip) {
    const name = filterChip.dataset.filter;
    if (filters.has(name)) filters.delete(name); else filters.add(name);
    filterChip.setAttribute('aria-pressed', String(filters.has(name)));
    renderGrids();
  }
});

sortMode = read('icourse:md3-sort') === 'recent' ? 'recent' : 'order';
for (const c of document.querySelectorAll('[data-sort]')) c.setAttribute('aria-checked', String(c.dataset.sort === sortMode));
$('themeSelect').value = window.icourseTheme?.get() || 'system';
$('themeSelect').addEventListener('change', () => window.icourseTheme?.set($('themeSelect').value));
$('drawerToggle').addEventListener('click', () => setDrawer(!$('navDrawer').classList.contains('open')));
$('drawerScrim').addEventListener('click', () => setDrawer(false));
window.addEventListener('scroll', () => document.querySelector('.top-app-bar').classList.toggle('scrolled', scrollY > 4), { passive: true });
window.addEventListener('resize', () => { closeCardMenu(); closePlaybackMenu(); alignSurfaces(); });
$('searchInput').addEventListener('input', renderGrids);
$('refreshButton').addEventListener('click', async () => {
  $('refreshButton').classList.add('busy');
  await loadLibrary(true);
  $('refreshButton').classList.remove('busy');
  toast(state ? `课程库已刷新：${state.courses.length} 门课程` : '刷新失败，请检查播放器是否在运行');
});

$('settingsButton').addEventListener('click', () => {
  $('settingsForm').elements.destination.value = state?.settings?.destination || '';
  $('settingsDialog').showModal();
});
$('cancelSettings').addEventListener('click', () => $('settingsDialog').close());
$('settingsForm').addEventListener('submit', async event => {
  event.preventDefault();
  $('saveSettings').disabled = true;
  try {
    await requestJSON('/api/settings', { destination: $('settingsForm').elements.destination.value });
    $('settingsDialog').close();
    toast('视频目录已保存');
    await loadLibrary(true);
  } catch (error) { toast(error.message); }
  finally { $('saveSettings').disabled = false; }
});

$('closePlayer').addEventListener('click', closePlayer);
player.addEventListener('cancel', event => { event.preventDefault(); if (!$('playbackMenu').hidden) closePlaybackMenu(); else closePlayer(); });
// Browsers may close a modal without a cancel event (repeated Esc); still release the lesson.
player.addEventListener('close', () => { if (lesson) closePlayer(); });
$('handoutButton').addEventListener('click', () => { if (course && lesson) openHandout(course, lesson); });
$('previousLesson').addEventListener('click', () => { const l = neighbor(-1); if (l) play(course, l); });
$('nextLesson').addEventListener('click', () => { const l = neighbor(1); if (l) play(course, l); });
$('restartLesson').addEventListener('click', () => { video.currentTime = 0; savePosition(); video.play().catch(() => {}); });
$('pipButton').addEventListener('click', togglePip);
$('lightboxPip').addEventListener('click', togglePip);
$('videoFullscreen').addEventListener('click', videoFullscreen);
$('focusVideo').addEventListener('click', () => setFocusMode(false));
$('focusSlide').addEventListener('click', () => setFocusMode(true));
$('slideFrame').addEventListener('click', toggleFocus);
$('zoomSlide').addEventListener('click', openLightbox);
$('closeLightbox').addEventListener('click', () => $('lightbox').close());
for (const prefix of ['slide', 'lightbox']) for (const [dir, step] of [['Prev', -1], ['Next', 1]])
  $(`${prefix}${dir}`).addEventListener('click', event => { event.stopPropagation(); turnPage(step); });
$('playbackMenuButton').addEventListener('click', () => {
  if (!$('playbackMenu').hidden) { closePlaybackMenu(); return; }
  placeMenu($('playbackMenu'), $('playbackMenuButton'));
  $('playbackMenuButton').setAttribute('aria-expanded', 'true');
});
$('offset').addEventListener('change', () => applyOffset());
alignmentMode = read('projection_alignment') === 'slide' ? 'slide' : 'video';
for (const [id, mode] of [['alignVideo', 'video'], ['alignSlide', 'slide']])
  $(id).addEventListener('click', () => { alignmentMode = mode; write('projection_alignment', mode); alignSurfaces(); });
new ResizeObserver(() => alignSurfaces()).observe($('projection'));
$('slide').addEventListener('load', alignSurfaces);
video.addEventListener('loadedmetadata', alignSurfaces);
$('speed').addEventListener('change', () => { const sp = Number($('speed').value) || 1; video.playbackRate = sp; write('playback_speed', String(sp)); });
$('autoplay').checked = read('autoplay_next') !== '0';
$('autoplay').addEventListener('change', () => write('autoplay_next', $('autoplay').checked ? '1' : '0'));
for (const tab of ['cues', 'pages', 'lessons']) $(`${tab}Tab`).addEventListener('click', () => selectTab(tab));

video.addEventListener('timeupdate', updateTime);
video.addEventListener('playing', () => playerMessage(''));
video.addEventListener('pause', savePosition);
video.addEventListener('seeked', updateTime);
video.addEventListener('error', () => { if (lesson && video.getAttribute('src')) playerMessage('视频无法播放。请确认文件仍在视频目录中，或关闭后重新打开本节。'); });
video.addEventListener('ended', () => {
  savePosition();
  const next = neighbor(1);
  if ($('autoplay').checked && next) { toast(`本节已播完，自动连播下一节：${next.name}`); play(course, next); }
  else { toast(next ? '本节已播完' : '本课程录像已全部播放完毕'); renderLessonList(); }
});
window.addEventListener('pagehide', savePosition);
document.addEventListener('visibilitychange', () => { if (document.hidden) savePosition(); });

// The handout window seeks the lesson it was opened for.
window.addEventListener('message', event => {
  const d = event.data;
  if (event.origin !== location.origin || d?.type !== 'icourse-handout-seek' || !Number.isFinite(d.time) || d.time < 0) return;
  if (course?.folder === d.folder && lesson?.name === d.lesson) { video.currentTime = d.time; window.focus(); }
});

document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && !$('cardMenu').hidden) { closeCardMenu(); return; }
  if (event.target.closest?.('input:not([type=checkbox]),select,textarea')) return;
  if (!player.open) { if (event.key === '/' && !document.querySelector('dialog[open]')) { event.preventDefault(); $('searchInput').focus(); } return; }
  if (event.altKey || event.ctrlKey || event.metaKey) return;
  const box = $('lightbox').open;
  const keys = {
    Space: () => (video.paused ? video.play().catch(() => {}) : video.pause()),
    ArrowLeft: () => { video.currentTime = Math.max(0, video.currentTime - 5); },
    ArrowRight: () => { video.currentTime = Math.min(video.duration || 0, video.currentTime + 5); },
    ArrowUp: () => { video.volume = Math.min(1, video.volume + .1); },
    ArrowDown: () => { video.volume = Math.max(0, video.volume - .1); },
    KeyF: videoFullscreen,
    KeyM: () => { video.muted = !video.muted; },
    KeyP: togglePip,
    KeyS: toggleFocus,
    KeyZ: () => (box ? $('lightbox').close() : openLightbox()),
    BracketLeft: () => $('previousLesson').click(),
    BracketRight: () => $('nextLesson').click(),
  };
  const handler = keys[event.code];
  if (handler) { event.preventDefault(); handler(); }
});

// Mac archive controls are enabled by /api/library only on the Mac server.
async function requestJSON(url, data) {
  const response = await fetch(url, data === undefined ? {} : {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Course-Token': state.token },
    body: JSON.stringify(data),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || '请求失败');
  return result;
}

const archive = $('archiveDialog');
let syncTimer, statusRequest = 0, folderRequest = 0;
for (const section of $('syncStatus').children) {
  section.insertAdjacentHTML('beforeend', '<p class="supporting">读取中…</p><div><button class="text-button" disabled>暂停</button><button class="text-button" disabled>立即检查</button></div>');
  const [toggle, retry] = section.querySelectorAll('button');
  const change = async action => {
    statusRequest++;
    section.dataset.busy = 'true';
    toggle.disabled = retry.disabled = true;
    try {
      await requestJSON('/api/sync', { kind: section.dataset.sync, action });
      if (action === 'retry') toast('已请求立即检查');
    } catch (error) { toast(error.message); }
    finally { delete section.dataset.busy; refreshSync(); }
  };
  toggle.onclick = () => change(toggle.dataset.action);
  retry.onclick = () => change('retry');
}

async function refreshSync() {
  clearTimeout(syncTimer);
  if (!archive.open) return;
  const request = ++statusRequest;
  try {
    const status = await requestJSON('/api/sync');
    if (request !== statusRequest) return;
    for (const section of $('syncStatus').children) {
      if (section.dataset.busy) continue;
      const s = status[section.dataset.sync];
      const [toggle, retry] = section.querySelectorAll('button');
      toggle.textContent = s.paused ? '继续' : '暂停';
      toggle.dataset.action = s.paused ? 'resume' : 'pause';
      toggle.disabled = false;
      retry.disabled = s.paused || s.phase === 'checking';
      const last = s.last_success ? '上次成功 ' + new Date(s.last_success * 1000).toLocaleString() : '';
      section.querySelector('p').textContent = [s.paused ? '已暂停' : s.message, last].filter(Boolean).join('\n');
    }
  } catch {
    if (request !== statusRequest) return;
    for (const section of $('syncStatus').children) {
      section.querySelector('p').textContent = '暂时无法读取同步状态';
      for (const button of section.querySelectorAll('button')) button.disabled = true;
    }
  } finally {
    if (archive.open && request === statusRequest) syncTimer = setTimeout(refreshSync, 3000);
  }
}

function fileSize(bytes) {
  const unit = Math.min(3, Math.floor(Math.log2(Math.max(1, bytes)) / 10));
  return (bytes / 1024 ** unit).toFixed(unit ? 1 : 0) + ' ' + ['B', 'KB', 'MB', 'GB'][unit];
}

async function openFolder(path = '') {
  const request = ++folderRequest;
  const list = $('materialsList');
  $('materialsPath').textContent = path || 'eLearning 课程资料';
  $('materialsUp').hidden = !path;
  $('materialsUp').onclick = () => openFolder(path.split('/').slice(0, -1).join('/'));
  list.textContent = '读取中…';
  try {
    const result = await requestJSON('/api/materials?path=' + encodeURIComponent(path));
    if (request !== folderRequest) return;
    list.replaceChildren();
    for (const item of result.files) {
      const row = document.createElement('div');
      if (item.directory) {
        const button = document.createElement('button');
        button.className = 'material-folder';
        button.innerHTML = icon('folder') + '<span>' + esc(item.name) + '</span>' + icon('right');
        button.onclick = () => openFolder(item.path);
        row.append(button);
      } else {
        const link = document.createElement('a');
        link.textContent = item.name;
        link.href = '/materials/' + item.path.split('/').map(encodeURIComponent).join('/');
        link.className = 'text-link';
        link.target = '_blank';
        link.rel = 'noopener';
        const size = document.createElement('small');
        size.textContent = fileSize(item.size);
        row.append(link, size);
        if (/\.(pdf|pptx?|docx?|xlsx?|txt|png|jpe?g)$/i.test(item.name)) {
          const open = document.createElement('button');
          open.className = 'text-button';
          open.textContent = '在本机打开';
          open.onclick = () => requestJSON('/api/materials/open', { path: item.path }).catch(error => toast(error.message));
          row.append(open);
        }
      }
      list.append(row);
    }
    if (!result.files.length) list.textContent = '此目录暂无已归档文件';
    list.scrollTop = 0;
  } catch (error) { if (request === folderRequest) list.textContent = error.message; }
}

$('materialsButton').onclick = () => {
  archive.showModal();
  refreshSync();
  openFolder();
};
$('closeArchive').onclick = () => archive.close();
archive.onclose = () => { clearTimeout(syncTimer); statusRequest++; folderRequest++; };

await loadLibrary(true);
setInterval(() => { if (!document.hidden) loadLibrary(); }, 15000);
