# Goal
归档复旦 iCourse 录像、课件画面和原始语音转写，以及 eLearning 文件。
Mac 与 OMEN 各自定时抓取，保留各自已有资料。实现课件画面与讲解对齐的图文讲义。
当前只做课件画面模式；未来教室画面（板书）可独立选择或组合。

# Current State
- 仓库 AlexbeatsZ/Fudan_iCourse_Subscriber；Mac `/Users/meta/Developer/icourse`，
  分支 feat/local-replay-ppt，与 main 集成。Windows 源码在
  `C:/Users/Meta/source/repos/icourse`。不从历史文档恢复 ROG 下载任务。
- 2026-12-07: OMEN 自行抓取至 D:/Videos/Icouse、D:/Documents/Elearning，
  暂存 D:/Videos/.icourse-staging；运行状态 %LOCALAPPDATA%/iCourse。
  凭据/TOTP 用当前 Windows 用户 DPAPI。两个任务登录后 +1 分钟补查，
  录像每小时、资料每日四次，支持错过触发恢复和失败重试。
- ROG 的 iCourse Download/iCourse Transfer/eLearning Sync 已删除。
  Downloads/iCourse 在 101 节录像及 13669 个来源文件对齐后已移除。
- Mac 已改为独立校园抓取，LaunchAgent 名称 player/videos/elearning 保持。
  录像每小时、资料每六小时；登录立即检查，失败 15 分钟后重试。
  数据 ~/Library/Application Support/iCourse，日志 ~/Library/Logs/iCourse，
  视频暂存 ~/Library/Caches/iCourse/staging；账号/密码/TOTP 在 login Keychain。
  录像 ~/Movies/icouse、资料 ~/Documents/Elearning；旧 SFTP 仅保留为手工工具。
- 12 月 7 日 Mac 真实 iCourse/TOTP 登录和 7 门订阅巡检通过；eLearning 经校园 WebVPN
  检查 9 门课程，91 unchanged/0 errors。导入 253 条已有文件收据，避免重下。
- 2026-12-17 两端均有 114 节录像、114 份 VTT 与讲义，当前资料 98 份，含历史共 260 份。
  播放器工具栏“图文讲义”可阅读、点击时间回到录像、按需下载 Word。
  以 iCourse timeline.json 事件配对 VTT；保留零秒和回翻，字幕仅分配一次。
- 云端仍用 SenseVoice ASR/OCR，不调用 LLM 总结或发送邮件。
  2026-12-07 GitHub Actions 页面确认 fork 被自动停用，已重新启用；
  真实巡检 47788453376 成功，单课 47793589011 成功发布并被 Mac/OMEN 取回；英文第7节 44 图/1343 条字幕讲义已 ready。后续恢复情况见 Active Work。
  每日四次 cron 17 4-22/6 * * *，UTC 04:17/10:17/16:17/22:17；data 现用普通推送延续历史。
- 保留其他用户/独立配置的云数据库隔离：指定 cloud_config 时只用其仓库和
  解密配置，不回退到机主仓库或学校凭据。见现有数据库回归测试。

- 2026-12-15 播放器 1.5.0 已部署 Mac 与 OMEN。唯一界面 Material 3 在 /，
  旧 /md3/ 书签跳至 /。共用 portable/md3，构建至 app/md3，删除旧 app/index.html。
  部署当日两端各 7 门 112 节。Mac 顶栏“课程资料”含 eLearning 浏览与独立抓取控制。
  仅更新 Mac 播放器时运行 .venv/bin/python -m macos.build 后执行
  launchctl kickstart -k gui/$(id -u)/com.meta.icourse.player，不重启抓取任务。

# Active Work
- 12 月 7 至 10 日有自然触发，随后再次停调。12 月 17 日重登记等价 cron，待观察新 schedule。
  云端补跑 50107752988 独立于本地验收，可用 gh run view 查询。旧全量补跑 47788871485 已失败。
- 实际关机/重新登录后的自然恢复另行观察，不为验收强制重启设备。

# Build / Run / Test
- 项目隔离环境依赖：`uv pip install --python .venv/bin/python -r requirements-archive.txt`。
  云端完整 ASR 使用 requirements.txt；不更改全局 Python/PATH/代理。
- Mac 部署：`.venv/bin/python -m macos.install`，然后运行
  `macos/启动播放器.command`；本地 http://127.0.0.1:8765/。
- Windows：desktop/install-archive-tasks.ps1；播放器在
  `%LOCALAPPDATA%/Programs/iCourse Player`，保持现有启动器和端口。
- 图文配对：`python -m courseware_handout <视频根目录>`；Word 在网页按需生成。
- 回归：`python -m unittest test_courseware_handout test_mac_archive test_mac_sync
  test_portable_player test_elearning test_omen_archive test_check_new_replays
  test_replay_library test_icourse_video_url test_downloader_diagnostics
  tests.test_totp_login -q`。加入 test_asr_batch 后 Mac 96 项通过，1 项 Windows DPAPI 跳过。
- 云端只读：`gh workflow run check.yml --ref main -f probe_only=true`。

# Durable Lessons
- WebVPN 成功响应不一定建立有效会话；保持有上限的重新登录及会话验证。
- Mac 优先直连 Canvas，连接或认证上下文失败时再用应用级 WebVPN。后者可能破坏 OBS 下载签名。
- OMEN 普通权限任务读取 cloud.db 和 cloud-version.json。发布和回滚需继承目标目录 ACL。
- 本地缺字幕时用 ffprobe 时长核对学校时间轴，云端 ASR 仍优先。不完整的平台字幕不写入。
- created_sec 是录像秒数，零秒有效；不能把 OCR 去重结果当完整翻页时间轴。
- WebVPN 编码过的课件 URL 用 get_raw，不能重复编码。
- 平台部分 JPEG 缺少 JFIF/EXIF，Word 嵌图前须规范化；原课件不改写。
- 跨平台导入 eLearning 收据时规范化相对路径，核对大小并使用本机 mtime。
- 不把 Windows 交互映射盘可见性当作任务账号可达性；本地 D: 不打开 SMB。

# Docs Index
- docs/design/omen-archive.md：OMEN 归档、DPAPI、任务及恢复。
- docs/design/mac-independent-archive.md：Mac 独立抓取、Keychain、WebVPN、调度。
- docs/design/courseware-handout.md：课件讲解配对、网页、Word 和缺失数据处理。
- docs/design/actions-probe.md：云端巡检、停调恢复与发布。
- docs/design/elearning-sync.md：增量资料归档和历史课程边界。
- docs/design/mac-offline-sync.md：已退役的 SFTP 调度及兼容工具。
- docs/design/md3-player.md：便携播放器 Material 3 前端、CSP、共用存储键。
- docs/design/portable-player.md、player-ui.md、swiss-player.md：便携部署及历史界面说明。
