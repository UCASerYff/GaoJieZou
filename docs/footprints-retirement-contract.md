# 搞节奏足迹与旅行列车迁入契约

本页适用于搞节奏 Windows 4.14+8、macOS 4.14 build 16 的完整退役候选。公开的搞行程 1.02 可回读旧足迹和照片。它的 v1 回执不能证明列车已迁入并可继续游玩。接收端应完成下列 v2 验收后再安排退役发布。

## 来源与只读规则

| 平台 | 旧资料目录 | 1.02 目标归档键 |
| --- | --- | --- |
| Windows | `%APPDATA%/GaoSeries/Rhythm/Integration/Modules/Footprints`。隔离夹具可通过 `GAOJIEZOU_DATA_DIR` 改节奏根。 | `imports.rhythmWindows` |
| macOS | 用团队 `5G96498KGJ` 的共享组 `5G96498KGJ.com.gaojiezou.rhythm` 解析容器，再定位 `Integration/Modules/Footprints`。签名接收端也支持用户手动选此目录。 | `imports.rhythmMac` |

目录中的 `footprints.sqlite` 采用 schema 1。表定义为 `items(kind TEXT NOT NULL, id TEXT NOT NULL, payload BLOB NOT NULL, PRIMARY KEY(kind,id))`。Win 旧版可能以 SQLite TEXT 或 BLOB 存 JSON。以 SQLite 的一致只读快照取 `kind,id,payload`，包括已提交而未 checkpoint 的 WAL。源数据库、辅助文件、`Photos` 和共享 authority 留在原路径。缺库、未知 schema、损坏及挂起的维护状态需要显式失败并允许重试。验收对比旧资料和附件摘要，不运行会写旧库的旧程序。

源行主要有 `meta/main`、`city`、`visit`、`trip`、`photo`。保留原 ID 的大小写及完整记录，目标显示 ID 沿用 `rhythm:<小写旧 ID>`。到访日期独立表示为 `{precision,year?,month?,day?}`，precision 为 `unknown|year|month|day`。把到访的 `tripID`、`photoIDs` 和 `cityID` 保留为原引用，与目标本机的行程关联分别存储。Mac 目标历史记录使用 `legacy.id`，Windows 使用 `legacy.sourceId`。源附件在同级 `Photos`，按已登记的文件名、SHA-256 和长度校验原件，保留已有索引中的关联及未关联原件。Mac 旧文件名为 `<UUID>.jpg`。Windows 应接受旧索引存在的 JPEG、PNG、HEIC 等原件。目标原件继续由 `attachments/<sha256>` 寻址。合成夹具同时含已关联照片和未关联照片。

旧内置城市应由搞行程自己的安装资源解析。以下冻结目录提供旧 ID 与地点字段的兼容参考，SHA-256 为 `1b2d0d90c3004184c83b6ffc0aeb86ee6bbafa6367783fd127ecfc7dc9cb4470`。切换后测试在未保留旧搞节奏程序包的情况下导入含内置城市的资料。[旧 Mac 地名目录](https://github.com/UCASerYff/GaoJieZou/blob/49d98e1beab7f780e4ee2301055c6ca9fb0e3f56/Integrated/Footprints/Resources/Geography.json)

## 列车状态

列车的源是旧 SQLite 的 `items(kind='meta', id='main').payload.train`。保留完整原始对象和以下可用状态。

| 字段 | 语义 |
| --- | --- |
| `materials`、`lifetimeMaterials`、`cruiseCount` | 当前物资、终身结算总量、完成的巡游数。归档时保持原值。 |
| `carriageLevels`、`carriageOrder` | 各车厢等级和原顺序。车厢键是 `sleeper`、`dining`、`observation`、`garden`、`library`。 |
| `claimedVisitIDs`、`claimedCityIDs`、`claimedPhotoIDs`、`claimedTripIDs`、`claimedNoteIDs` | 已结算来源 ID。继续保留凭据，重导和重启不得重复发放物资。 |
| `lastCruiseAt?`、`routeCityID`、`currentStation?` | 上次巡游资格时间、已选择的路线城市、当前车站快照。 |
| `journey?` | `id`、`origin`、`destination`、`startedAt`、`arrivesAt`、`reward`、`completed`。已出发但未完成的巡游按原时刻继续，并最多结算一次。 |

车站快照保留 `id,name,english,aliases,countryID,provinceID,province,continent,longitude,latitude,isCustom`。Windows 列车时间使用自 2001-01-01T00:00:00Z 起的 Cocoa 秒，可带小数。正式 macOS 4.13 build 15 使用 `JSONEncoder.dateEncodingStrategy = .iso8601`，将 `lastCruiseAt`、`journey.startedAt` 和 `journey.arrivesAt` 作为 ISO 8601 字符串随元数据写入 SQLite。Mac 接收端兼容有无小数秒的 ISO 8601 字符串以及旧档中的 Cocoa 秒。核对摘要时保留原始 JSON 表示。 [4.13 的日期编码](https://github.com/UCASerYff/GaoJieZou/blob/49d98e1beab7f780e4ee2301055c6ca9fb0e3f56/Integrated/Footprints/Shared/Repository.swift#L6-L7) · [SQLite 写入](https://github.com/UCASerYff/GaoJieZou/blob/49d98e1beab7f780e4ee2301055c6ca9fb0e3f56/Integrated/Footprints/Shared/Repository.swift#L166-L183)

已经手工导入过的用户可从经过摘要校验的 1.02 归档原始 `rows` 补种列车。Windows 用 `payloadBase64` 解码，Mac 用 `payload` 解码。没有旧包无需重装。若归档后旧端仍可能使用，能读取原路径时应额外核对当前源。

接收端为列车保存上次确认的源摘要及写入目标时的进度标识。同源重跑保持目标进度。仅目标玩过时保留目标。仅源变更且目标仍等于首次写入的原始进度时可更新。两端都变更则把两份状态完整保留并报告冲突，等待用户决策。冲突时禁止新增成功回执、覆盖任一状态、或把物资与已领凭据相加。空对象、缺失、未知字段和非法结构须区分，不能把解码失败当作零进度。

## v2 回执

各平台写独立的 `footprints-windows-handoff-v2.json` 或 `footprints-mac-handoff-v2.json`，保留既有 v1 文件。先持久化目标资料，重新打开并核对可见记录、原件及列车状态，再以原子替换写入回执。以下为验证所需字段。

| 字段 | 验证要求 |
| --- | --- |
| `schemaVersion`、`platform` | 整数 `2`，平台为 `windows` 或 `mac`。 |
| `sourceEvidence` | `sqlite` 或 `verified-import`，明确当前证据来自只读旧库还是已核验 1.02 归档。 |
| `source` | Windows 为归档记录的原 SQLite 规范化绝对路径。Mac 为 `GaoJieZou.mac.sqlite.items`。清理预检独立解析并验证当前用户的标准源目录。仅归档回执中的历史来源信息不能证明现有物理目录。 |
| `sourceFormat`、`sourcePath` | Mac 特有。格式固定为 `GaoJieZou.mac.sqlite.items`。当前 SQLite 证据记录规范绝对路径，已核验归档证据写入 JSON `null`。 |
| `fingerprint` | 旧资料归档完整行的 SHA-256，复用各平台 1.02 算法。Windows 对按 `kind,id` 排序的 `{kind,id,storage,payloadBase64}` 数组做 ASCII 紧凑 JSON，字段按上述次序。Mac 复用 1.02 对 `{kind,id,payload}` 的排序键 JSON 编码。 |
| `footprintFingerprint` | Mac 额外沿用 1.02 的足迹指纹，只在 `meta/main` 排除 `train` 和 `modifiedAt`。本字段不可代替完整源或列车指纹。Windows 不包含此字段。 |
| `visitIds`、`assets` | 已在重开的目标库核对的显示 ID 及照片 `{name,sha256,size}`。 |
| `train.sourceSHA256` | 源 train JSON 对象独立 SHA-256。Windows 使用 `json.dumps(train, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)` 后编码 ASCII。Mac 使用 `JSONSerialization` 的 `[.sortedKeys, .withoutEscapingSlashes, .fragmentsAllowed]`。仅在源元数据合法缺少 train 时用 JSON `null`。 |
| `train.receiverBaselineSHA256` | 接收端落盘时记录的列车起点摘要。验收另读接收端当前游戏状态，已玩进度可与起点不同。 |
| `train.archiveVerified`、`train.available`、`train.outcome` | 前两项是布尔值且均为 `true`。归档与源摘要一致且接收端列车入口可用。迁入结果为 `seeded` 或 `retained`。仅在源元数据合法缺少 train 时用 `no-source-train`，并验证接收端独立列车入口可用。 |

接收端使用 `gaoxingcheng://footprints/train`，冷启动与已有实例都进入同一列车入口。搞节奏保留自身节奏和健康协议。退役版无旧足迹或列车运行时、转发层、专用小组件和接收端硬依赖。v2 回执用于迁入验收和发布决策。

Windows 和原签名 Mac 分别验证两种更新顺序、丢图后修复、失败重试、重复迁入、旧程序退出和接收端重启、当前巡游续跑及一次性奖励。还需验证只保留 1.02 归档后的补种、旧库新写入造成的冲突和保留两端数据。Mac 另测旧足迹 Widget 的精确注销及现役 Widget 保留。只使用合成资料和隔离用户验收。

正式源只在实机预检与单独的明确执行时考虑清理。`verified-import`、v1、冲突、源目录或文件标识变化、未知条目和重解析点均禁止删除。两端退出且受系统排他保护后，按当前用户标准路径逐项复核原 SQLite 与已提交 WAL、列车、照片、目录和文件身份。Health、SharedSleep、authority、SourceArchives、节奏本库及其共同父目录均在清理范围之外。清理流程独立于应用、升级及卸载。

Windows 的安装身份由可信正式 GitHub Release 的 SHA-256、MSI 内载荷与实际安装 EXE 的字节比对、Windows Installer 登记及实际功能验收共同绑定。记录 Authenticode 实际状态，存在签名时必须验签。macOS 使用原团队 `5G96498KGJ` 的 Apple Development 签名。具体复核顺序见[一次性清理门禁](footprints-cleanup.md)。

以下命令生成包含合成照片、内置城市、四种日期精度、旧行程关联和未结算巡游的 schema 1 测试库。目标路径必须尚不存在。默认固定钟用于确定性测试，实机验证未到站的巡游可用 `--cocoa-now` 传入当前 Cocoa 秒作为样本时钟。选择 `--platform mac` 时写入与 4.13 一致的 ISO 8601 日期。

```sh
python3 Tests/make_footprints_retirement_fixture.py /path/to/new-fixture --platform windows --with-wal
```

在 Windows 可用搞行程源码目录复跑双方互操作。该脚本在临时目录用 1.02 正式提交生成原归档，再用提供的接收端验证新版回执、重启回查、一次性结算、无旧目录的补种和双端进度冲突。

```powershell
python -B Tests/verify_footprints_receiver_windows.py C:\path\to\GaoXingCheng
```
