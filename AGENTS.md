# Goal
保留上游完整订阅、转写、OCR、摘要、邮件和前端功能，在 Windows 本地增加视频下载与 PPT 联动回放。
增加 eLearning 文件增量归档：当前课程可配置定时同步，往期课程一次性归档，保留平台文件目录层级并预留通知发送接口。

# Current State
- 2026-12-07: OMEN owns campus download/eLearning polling, local archives
  D:/Videos/Icouse and D:/Documents/Elearning; D:/Videos/.icourse-staging holds
  resumable downloads. Runtime is %LOCALAPPDATA%/iCourse; credentials.dpapi and
  rog/uis-totp.dpapi use this Windows user's DPAPI, without global env changes.
  desktop/install-archive-tasks.ps1 installs only two hidden Interactive tasks:
  logon +1 minute, hourly video and four configured daily eLearning checks, with
  missed-trigger recovery and retries. ROG's three former archive tasks are
  deleted; Downloads/iCourse is retired only after verified handoff. Mac still
  copies OMEN; do not install a duplicate campus crawler there. Read
  docs/design/omen-archive.md before changing task ownership or storage.
上游完整克隆，基于 5492d55，工作分支 feat/local-replay-ppt 与 main 同步。origin 为 AlexbeatsZ/Fudan_iCourse_Subscriber，upstream 为 LeafCreeper/Fudan_iCourse_Subscriber。
已移除 GitHub Actions 中的自动 AI 总结与邮件发送，仅保留 SenseVoice ASR 单行对轴字幕提取与分片入库。定时 cron 设为每日 06:00, 12:00, 18:00, 24:00 (UTC 22, 04, 10, 16)。
本地播放器运行于 http://127.0.0.1:8765/，支持单行字幕分段（subtitle_text）与幻灯片专注模式（Z 放大/S 切换/字幕悬浮）。
eLearning 当前 9 个课程/站点在 ROG 每天四次同步至 OMEN `E:\Documents\Elearning`。2026-09-22 已完成用户选择的 10 门往期课程一次性归档：157 个文件、2,253,721,442 字节，数据库和磁盘逐门一致，无历史断点/转存残留。设计见 [eLearning archive](docs/design/elearning-sync.md)。

当前 7 门订阅课程在 `E:\Videos` 的状态（已 100% 全部就绪）：
- `37113` 物理化学AⅢ: 3/3 节（全部就绪，在 `E:\Videos`）
- `38135` 无机化学: 2/2 节（全部就绪，在 `E:\Videos`）
- `40243` 生物化学B: 2/2 节（全部就绪，在 `E:\Videos`）
- `41642` 科技实用英语写作: 2/2 节（全部就绪，在 `E:\Videos`）
- `38016` 应用化学专业实验: 2/2 节（全部就绪，在 `E:\Videos`）
- `37695` 分子化学原理及应用(H): 4/4 节（全部就绪，在 `E:\Videos`）
- `37543` 计算机在化学中的应用: 2/2 节（全部就绪，在 `E:\Videos`）
全量 17 节录像视频（~33.5 GB）、高精度单行对轴 VTT 字幕、课件切片与时间轴全量入盘，本地播放器可无缝点播。

# Active Work
- 2026-10-17: `9029ce8` 已推送 main；修复已合入 feat/local-replay-ppt（`b57685e`），相关测试 main 21 项、工作分支 30 项通过。GitHub 自动停用了 fork 工作流，已在网页重新启用。真实巡检 #90 成功（2m55s）：复旦登录、云端数据库解密、7 门课程检查通过，needed=true。已启动正式工作流 #91（38997984175）；ASR/数据更新尚未验收完成。巡检使用 GitHub 自带令牌，临时 HTTP/连接/非 JSON 故障最多尝试 3 次，持续故障保持失败；错误仅记录状态码和主机。新增 `probe_only`，默认手动强制处理行为保留。设计：[Actions probe](docs/design/actions-probe.md)。截图 #2（2026-09-16）的日志已不可用，历史根因未知；#23/#80 为登录成功后的 HTTPError，旧日志没有状态码。
- 2026-09-19: added hover/focus/touch PPT previous/next controls (including lightbox), synchronized video seeking and bottom alignment space.
- 2026-09-19: PPT captions now appear only in slide-focus mode and fullscreen lightbox; normal split view hides the caption strip entirely.
- 2026-09-19: black minimal study workspace replaces blue card UI; unified video/PPT, shared toolbar, full-width transcript, secondary action menus and real resume progress. Enlarged captions retained; early-load resume overwrite fixed. Design: [player UI](docs/design/player-ui.md). Desktop/narrow layouts, subtitle seek, 34 PPT events, speed and reload/resume checked; 13 tests passed.
- 2026-09-19: migrating download execution to ROG, GitHub retains recognition. See [ROG library design](docs/design/rog-library.md) before modifying storage/subtitle/scheduling. Credentials are ROG user environment variables FUDAN_STUID/FUDAN_UISPSW; never commit values. replay_library.py and desktop/ implement course folders, 第01节 naming, staging/verified transfer, VTT and local app.
- Timed transcript persistence, merge and shard roundtrip added; 13 focused tests passed. Live deployment/old-library migration/cloud backfill acceptance in progress.
- 2026-09-19: 精简 GitHub Actions 工作流与本地任务：彻底停用自动 AI 总结（LLM）与邮件发送（SMTP），仅保留视频巡检、ASR 语音转录生成单行对轴字幕（SenseVoice）与 PPT 课件提取。
- 2026-09-19: 定时调度调整为每天 4 次，对应北京时间 06:00, 12:00, 18:00, 24:00（UTC 22:00, 04:00, 10:00, 16:00），cron 为 `0 4,10,16,22 * * *`。
- 固化订阅课程清单（共 7 门，写入代码与日志，防止 GitHub Secrets 变更限制导致编号遗失）：
  1. `40243`: 生物化学B（周二/周四6-8节，共16节，已回放2节：657466, 662070）
  2. `38135`: 无机化学（共16节，已回放2节：654850, 660009）
  3. `37695`: 分子化学原理及应用(H)（共32节，已回放4节：654365, 654364, 658821, 658822）
  4. `37543`: 计算机在化学中的应用（共31节，已回放2节：654197, 658557）
  5. `37113`: 物理化学AⅢ（共24节，已回放3节：653729, 656695, 659248）
  6. `38016`: 应用化学专业实验（共16节，已回放2节：654719, 659884）
  7. `41642`: 科技实用英语写作（共11节，已回放2节：742683, 742890）
- 2026-09-20: 部署 ROG 持久断点续传器与自动跨机同步通道（persistent_downloader.py），所有完成课次即时拉取 SenseVoice 字幕并同步至 OMEN `E:\Videos`。
- 2026-09-22: eLearning 当前课程轮询、公告/讯息事件队列、可恢复文件发布和历史课程一次性归档完成；历史 10 门经真实下载及三轮断点续传验收，当前定时订阅未被历史课程污染。

# Build / Run / Test
Actions 巡检回归：`python -m unittest test_check_new_replays test_local_replay test_replay_library -v`。线上只读巡检：`gh workflow run check.yml --ref main -f probe_only=true`；此模式仍真实登录、解密云端数据库并枚举课程，只跳过后续强制 ASR。
项目上一级的 uv 环境已有 requests、pycryptodome。运行 `..\.venv\Scripts\python.exe local_replay.py --help`。
完整上游依赖见 requirements.txt，新增下载入口只需 requests、pycryptodome。
测试：`..\.venv\Scripts\python.exe -m unittest test_local_replay -v`。
eLearning 测试：`..\.venv\Scripts\python.exe -X utf8 -m unittest test_elearning -v`（8 项）；操作说明见 [ELEARNING.md](ELEARNING.md)。

# Durable Lessons
本机环境代理 7897 曾导致 WebVPN TLS EOF；同一 URL 用 requests trust_env=False 直连正常返回 302 登录跳转。本地入口默认直连 WebVPN，支持 --proxy 显式覆盖。不能据脚本代理失败推断用户浏览器或 WebVPN 网站不可用。
WebVPN 偶尔会在票据请求返回 HTTP 200 后仍未形成可用会话；上游主流程按 10 次重新登录处理，本地入口保持相同上限。
平台 created_sec 是 PPT 相对视频秒数。时间 0 有效；回翻页需要保留多次时间事件，不能直接使用 OCR 去重后的集合。
PPT API 可能返回已经过 WebVPN 编码的图片 URL；此时必须使用 get_raw，不能再次 get_vpn_url 编码。
一次性 eLearning 历史归档必须与当前课程 `sync` 分开执行；使用 `sync && archive` 会在前者出现暂时性文件传输错误时完全跳过历史归档。验收需同时对齐平台文件数、SQLite 记录、目标盘文件/字节与暂存残留。

# Docs Index
- `docs/design/omen-archive.md`: current OMEN ownership, local storage, DPAPI,
  scheduling, shutdown recovery, handoff acceptance and future handout boundary.
