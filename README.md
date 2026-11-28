# 搞节奏

独立 macOS 应用，包含专注、睡眠、习惯、健康、游戏场景和 WidgetKit 小组件。

当前退役候选源码为 macOS V4.14（build 16）和 Windows 4.14+8。今天、节奏、健康和乐园四个工作台提供统一记录入口。最新正式包参见发布页。

## 下载与安装

从发布页选择 macOS 版本的 `GaoJieZou-<版本>.zip` 和同名 `.sha256` 文件。仓库保存源码，安装包作为 Release 附件单独发布。 [发布页](https://github.com/UCASerYff/GaoJieZou/releases)

1. 支持 macOS 14 或更高版本、Apple Silicon；暂未提供 Intel 版本。
2. 解压 ZIP，将 `搞节奏.app` 拖入“应用程序”文件夹。
3. 如果 macOS 拦截打开，请先确认软件来源，再进入“系统设置 → 隐私与安全性”，允许该应用打开。发行包使用 Apple Development 签名，未做 Apple 公证。
4. 安装后运行一次，再从系统小组件列表添加本应用的小组件。整合版的小组件需要重新添加。

核验 V4.13 安装包可在文件所在目录运行 `shasum -a 256 -c GaoJieZou-4.13.zip.sha256`。其他版本使用对应的校验文件。

## 功能

- 今天、节奏、健康和乐园四个工作台。节奏通知与健康深链继续有效。
- 专注计时、手动睡眠、习惯、琐事、目标、统计及统一轻卡片记录窗口。
- 健康今日、全部记录、统计趋势和快速事项；全部记录支持类型、时间与搜索筛选。
- 关闭窗口后专注继续在后台运行；点击 Dock 图标或按 ⌘0 重新打开。⌘Q 会保存并暂停专注后退出；锁屏和系统睡眠仍按原规则暂停。
- 农场、牧场、钓鱼、图鉴和荒岛集中放入乐园。
- 从菜单或 ⌘, 打开设置，提供外观、模块设置和现用资料目录入口。
- 提供本应用对应的桌面/通知中心小组件。

## 用户数据、附件与隐私

源码及安装包不包含个人记录、账户配置、健康数据、私人附件、API 密钥、浏览器会话或用户备份。新电脑首次打开时创建自己的资料库；GitHub 下载不包含任何本机资料。

- 业务数据目录：`~/Library/Application Support/GaoSeries/Rhythm/`。
- 数据库或小组件镜像：`~/Library/Group Containers/5G96498KGJ.com.gaojiezou.rhythm/`。
- 设置保存在本应用的 UserDefaults 域；凭据由 macOS 钥匙串管理。
- 公开安装包会删除本机编译路径、源文件索引及扩展属性，再重新签名。签名证书的公开身份信息随软件发布，签名私钥不在仓库或安装包中。

真实业务历史完整保留。界面采用分页或归档减轻加载；游戏事件最多保留 300 条、抽取记录最多 200 条，累计收益、余额、保底计数、库存与游戏进度独立保存。

## 现用资料与升级

4.14 退役候选移除足迹、旅行列车及足迹专用小组件。升级保留原库、照片和列车存档。 [迁入契约](#footprints-retirement-contract) · [macOS 退役验收](#macos-footprints-retirement) · [一次性清理门禁](#footprints-cleanup)

升级或替换应用程序不会删除业务历史、余额、库存、游戏进度、设置和附件；数据格式不变时继续使用原路径和钥匙串凭据。

V4.12 不提供或生成完整资料备份、模块备份和每日自动快照，也不会在启动时应用待恢复任务。健康与足迹保存只提交现用数据库和组件镜像；CSV、JSON 阅读导出保持可用。设置中的目录按钮只打开已经存在的目录，不会把缺失目录当成空白库创建。

## 从源码构建

需要完整 Xcode、Python 3 和 Apple Silicon Mac。默认脚本使用项目配置的开发签名身份；自行构建需使用自己的 Apple Development 证书，并相应调整签名团队、App Group 权限及小组件工程配置。

```sh
./scripts/build.sh
./scripts/package.sh
```

已激活的整合资料直接沿用原路径，V4.12 安装不运行迁移、快照或恢复步骤。不要用合成测试计划安装到真实资料目录。

通过环境变量 `GAO_SIGNING_IDENTITY` 可指定签名证书。修改团队后也需调整 `scripts/install.sh` 中的团队检查。`dist/` 存放本地发行 ZIP 和校验文件，不提交到 Git；上传到 GitHub Releases。

- `Sources/`、`Shared/`（如有）与 `Module.swift`：业务和游戏逻辑。
- `GameWorld/` 与 `Resources/`：场景、模型、贴图和其他资源。
- `Host/`：独立入口、设置和联动服务。
- `WidgetExtension/`：小组件；`Tests/`：回归验证。

## 版本更新

版本以 `Info.plist` 为准。后续功能改动仅更新受影响的应用，默认版本 +0.01、构建号 +1。只读核验用户资料后安装新程序并检查记录、附件和游戏进度，成功后清理旧程序、旧安装包、中间构建与已识别备份；不创建更新备份或回滚副本。程序资源与用户资料须分别处理，不能用清理构建目录的方式删除现用数据。

第三方组件和资源保留各自许可，详情见 `Resources/` 中的许可、来源说明与补丁记录。

<a name="footprints-retirement-contract"></a>

## 搞节奏足迹与旅行列车迁入契约

本页适用于搞节奏 Windows 4.14+8、macOS 4.14 build 16 的完整退役候选。公开的搞行程 1.02 可回读旧足迹和照片。它的 v1 回执不能证明列车已迁入并可继续游玩。接收端应完成下列 v2 验收后再安排退役发布。

### 来源与只读规则

| 平台 | 旧资料目录 | 1.02 目标归档键 |
| --- | --- | --- |
| Windows | `%APPDATA%/GaoSeries/Rhythm/Integration/Modules/Footprints`。隔离夹具可通过 `GAOJIEZOU_DATA_DIR` 改节奏根。 | `imports.rhythmWindows` |
| macOS | 用团队 `5G96498KGJ` 的共享组 `5G96498KGJ.com.gaojiezou.rhythm` 解析容器，再定位 `Integration/Modules/Footprints`。签名接收端也支持用户手动选此目录。 | `imports.rhythmMac` |

目录中的 `footprints.sqlite` 采用 schema 1。表定义为 `items(kind TEXT NOT NULL, id TEXT NOT NULL, payload BLOB NOT NULL, PRIMARY KEY(kind,id))`。Win 旧版可能以 SQLite TEXT 或 BLOB 存 JSON。以 SQLite 的一致只读快照取 `kind,id,payload`，包括已提交而未 checkpoint 的 WAL。源数据库、辅助文件、`Photos` 和共享 authority 留在原路径。缺库、未知 schema、损坏及挂起的维护状态需要显式失败并允许重试。验收对比旧资料和附件摘要，不运行会写旧库的旧程序。

源行主要有 `meta/main`、`city`、`visit`、`trip`、`photo`。保留原 ID 的大小写及完整记录，目标显示 ID 沿用 `rhythm:<小写旧 ID>`。到访日期独立表示为 `{precision,year?,month?,day?}`，precision 为 `unknown|year|month|day`。把到访的 `tripID`、`photoIDs` 和 `cityID` 保留为原引用，与目标本机的行程关联分别存储。Mac 目标历史记录使用 `legacy.id`，Windows 使用 `legacy.sourceId`。源附件在同级 `Photos`，按已登记的文件名、SHA-256 和长度校验原件，保留已有索引中的关联及未关联原件。Mac 旧文件名为 `<UUID>.jpg`。Windows 应接受旧索引存在的 JPEG、PNG、HEIC 等原件。目标原件继续由 `attachments/<sha256>` 寻址。合成夹具同时含已关联照片和未关联照片。

旧内置城市应由搞行程自己的安装资源解析。以下冻结目录提供旧 ID 与地点字段的兼容参考，SHA-256 为 `1b2d0d90c3004184c83b6ffc0aeb86ee6bbafa6367783fd127ecfc7dc9cb4470`。切换后测试在未保留旧搞节奏程序包的情况下导入含内置城市的资料。[旧 Mac 地名目录](https://github.com/UCASerYff/GaoJieZou/blob/49d98e1beab7f780e4ee2301055c6ca9fb0e3f56/Integrated/Footprints/Resources/Geography.json)

### 列车状态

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

### v2 回执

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

Windows 的安装身份由可信正式 GitHub Release 的 SHA-256、MSI 内载荷与实际安装 EXE 的字节比对、Windows Installer 登记及实际功能验收共同绑定。记录 Authenticode 实际状态，存在签名时必须验签。macOS 使用原团队 `5G96498KGJ` 的 Apple Development 签名。具体复核顺序见[一次性清理门禁](#footprints-cleanup)。

以下命令生成包含合成照片、内置城市、四种日期精度、旧行程关联和未结算巡游的 schema 1 测试库。目标路径必须尚不存在。默认固定钟用于确定性测试，实机验证未到站的巡游可用 `--cocoa-now` 传入当前 Cocoa 秒作为样本时钟。选择 `--platform mac` 时写入与 4.13 一致的 ISO 8601 日期。

```sh
python3 Tests/make_footprints_retirement_fixture.py /path/to/new-fixture --platform windows --with-wal
```

在 Windows 可用搞行程源码目录复跑双方互操作。该脚本在临时目录用 1.02 正式提交生成原归档，再用提供的接收端验证新版回执、重启回查、一次性结算、无旧目录的补种和双端进度冲突。

```powershell
python -B Tests/verify_footprints_receiver_windows.py C:\path\to\GaoXingCheng
```

<a name="macos-footprints-retirement"></a>

## 搞节奏 macOS 4.14 build 16 足迹退役验收

现行工作台为今天、节奏、健康、乐园。旧足迹和旅行列车入口及小组件已从当前构建移除。搞节奏在收到自身 scheme 下无法识别的 URL 时保留当前页面。健康别名、节奏和健康小组件继续使用原 bundle 身份。

新包的 Frameworks 和 PlugIns 各有两个子组件。构建、打包和候选验证同时检查组件清单和 Mach-O 链接。安装器只在验证已有正式安装时接受旧三组件布局。它按旧包内的确切路径、bundle ID 和版本注销扩展，然后在替换后只登记节奏和健康扩展。

升级与卸载继续保留旧足迹 SQLite、WAL、照片、列车和 WidgetData。共享 App Group 及 authority 原件保持原位。运行时可读取含健康单键或原健康与足迹双键的有效 v1 权威清单，共享睡眠仍使用原路径。历史恢复源代码保留给离线验收。

原签名 Mac 上用隔离资料分别验收从旧三组件安装升级、首次安装和当前两组件重装。记录新旧签名与 Widget 登记，冷启动和已有主窗分别核对节奏及健康链接，检查旧足迹链接不改变当前页面，并核对健康、共享睡眠和原足迹资料摘要。接收端列车迁入和资料回查按[足迹与旅行列车迁入契约](#footprints-retirement-contract)独立验收。

<a name="footprints-cleanup"></a>

## 旧足迹副本的一次性清理门禁

此门禁在[足迹和列车迁入](#footprints-retirement-contract)完成后使用。它是一项单独授权的维护操作。产品启动、更新器、安装器和两个应用都没有清理入口。仓库中的测试只模拟证据、变更和删除决定。当前仍保留实际旧资料。

### 确认唯一目录

| 平台 | 只接受的旧目录 |
| --- | --- |
| Windows | 由当前 Windows 账号的 `FOLDERID_RoamingAppData` 解析 `GaoSeries/Rhythm/Integration/Modules/Footprints`。从进程和目录句柄核对当前用户 SID、卷及文件 ID。 |
| macOS | 用已验证的团队 `5G96498KGJ` 的 App Group `5G96498KGJ.com.gaojiezou.rhythm` 解析当前账号共享根，再定位 `Integration/Modules/Footprints`。从进程和目录描述符核对当前 UID、设备和 inode。 |

清理工具只使用平台解析的路径。测试根、环境变量、手选路径、命令行路径和回执中的 `source` 都不能决定删除位置。逐级绑定从账号根到旧目录的身份，拒绝符号链接、junction、重解析点、意外挂载点、所有者不符及身份不稳定的对象。清单中的普通文件也须拒绝额外硬链接。保留父目录、`Integration/authority.json`、Health、SharedSleep、搞节奏主资料、搞行程当前资料及其他用户资料。旧目录缺失时报告无目标，目录里有无法解释的对象时停止。

### 生成只读计划

1. 核实两端实际安装的产品身份、版本与已批准的发行产物。macOS 核实 bundle ID、批准的 Apple Development 签名 Team ID `5G96498KGJ`、代码签名完整性与相关组件。Windows 从各项目可信的正式 GitHub Release 取得已批准的 MSI SHA-256 并重新计算，同包提取的 EXE 要与实际安装并正常启动的 EXE 逐字节一致。核对 Windows Installer 中的产品标识、版本、安装登记与该启动路径。记录 MSI 和 EXE 的实际 Authenticode 状态，存在签名时核验其完整性、信任链和已批准发布者。正式发行物允许未签名，仍须满足前述所有身份和本机功能验证。仅有版本号、文件名、构建日志或回执不足以放行。搞节奏安装必须完整退役旧足迹和列车入口、原写入帮助程序及相关小组件。搞行程的正式入口必须能使用本机已迁入的足迹、照片和列车。
2. 启动已核实安装身份的搞行程新进程，走实际资料打开与列车入口。回读在磁盘上的实际目标资料库，核对目标归档、可见旧到访 ID、原引用和字节、按内容寻址的原照片，以及目标保留进度或导入状态的来源。绑定当前接收库身份、已读目标状态摘要、已核实的应用安装身份和本平台独立 v2 回执的字节摘要。核对顶层 `sourceEvidence` 为 `sqlite`。Windows 的 `source` 须与独立解析的旧数据库路径相同。macOS 的 `source` 和 `sourceFormat` 均须为 `GaoJieZou.mac.sqlite.items`，`sourcePath` 须与已签名验证器独立解析的标准旧 SQLite 绝对路径相同。归档回执的 `sourcePath: null` 仅用于迁入。核对平台、完整源行指纹、到访、附件和嵌套 `train` 的 `sourceSHA256`、`receiverBaselineSHA256`、`archiveVerified`、`available` 及 `outcome`。起点摘要须与接收方的持久化起点一致，另核对当前可玩的进度及其来源。合法缺失源列车时，须验证当前源确实缺失，回执显式包含 `sourceSHA256: null` 和 `outcome: no-source-train`，且接收方独立列车入口可用。任何待解决的双端进度冲突都停止清理。`verified-import` 可以用于迁入，永久清理仍须取得当前实际旧源的 SQLite 证据。
3. 正常退出两端应用及任何可能读写该旧目录的旧进程、组件或维护任务，确认新运行时不会重新接管此目录。在平台可执行且可验证的排他条件下，逐项读取旧树身份、相对名、长度及 SHA-256，检查源数据库、现存 WAL/SHM 和各照片登记原件。校验数据库内容使用包含所有已提交 WAL 页的单一一致快照。能在受限临时内存中重建该快照时，先绑定源数据库和现存辅助文件的原始摘要，再在私有内存中打开 SQLite。源上的 SQLite 读取如果会创建或修改 WAL/SHM，则停止。不要用 `immutable=1` 忽略 WAL，不在源运行 checkpoint、恢复或修补，不留额外资料副本。非空 rollback journal、未知文件或未解释的照片必须先核实，不能悄悄排除。对未关联但登记在索引的照片做与已关联原件相同的验证。
4. 比较同一源快照得出的完整行指纹、到访 ID、每个附件原始 ID 与字节和列车源 SHA，确认与目标归档、接收库的持久化读取和 v2 回执吻合。列车独立源 SHA 用各平台迁入契约对应的编码。锁定完整文件清单、两端身份、目标状态、v2 回执和当前账号的目录身份，形成单次计划。对外只报告核验状态、数量及必要的摘要。业务内容、文件名和资料副本不写入日志。

### 清理前重新核对

清理需要对该计划的单独明确授权。授权后，重新解析当前账号的唯一目录身份，并再次核实已安装产品、退出状态、维护状态、实际接收库和 v2 回执、源数据库一致快照与全部文件的身份和摘要。对比先前的完整计划，变化时作废，重走只读验收和授权。源路径相同、当前读到的记录数相同、或者存在成功回执，都不替代重新核对。接收端若在实际回读后确认退出，其磁盘状态须与已回读状态完全一致。

重检、目录绑定与最终清理须处在一个实际可执行、可验证的隔离窗口中。Windows 使用经过验证的、不跟随重解析点的打开方式，按已校验的句柄及文件 ID 执行；macOS 使用固定父目录及子目录描述符、逐级 `openat`/`fstatat` 和相对操作。平台实现必须防住取证后路径置换、父目录替换、晚到写入、进程重启或文件被换成链接。旧写入程序是否遵守新的锁需要实测。当前的进程枚举、单次 stat 或应用自行加的 advisory lock 无法单独证明排他。若无法锁定真实命名空间及相关进程，停止在只读计划阶段。清理只作用于计划中原有的旧树对象，运行中若发现变更立即停止。发生部分失败时报告实际剩余状态，不自动扩大范围、重试或恢复；再次执行前须重新只读核验。

### 验证范围

运行 `python -B -m unittest discover -s Tests -p test_footprints_cleanup_gate.py` 检查合成门禁。样机只处理内存数据，覆盖批准与否决、Windows 未签名正式包的完整身份链及已存在的签名、Mac 原签名、v1/归档证据、冲突、回执与活跃库不一致、错账号或父级、链接、额外资料、源 SQLite/WAL/照片替换与核对后竞态。真实安装身份、排他窗口和安全删除需要各平台的实际实现与隔离验收。此仓库没有实机删除工具。尚存的实际旧目录要等上述证据齐备且用户明确执行。

#### Windows 只读证据核对

`windows/tools/footprints_cleanup_guard.py` 是独立维护工具，直接运行只显示能力与未核验状态。显式 `--read-current-user` 才会从 Windows Known Folder 解析当前调用者的两端资料，核对源树、接收库和 v2 回执。参数不接受路径覆盖或删除选项。输出仅有状态码、数量和摘要。就算资料吻合，结果仍为 `eligibleForDeletion: false`。

工具打开并固定本地 Windows 目录和文件句柄，拒绝重解析点、多个硬链接、旧树中的未知项与 NTFS 命名数据流。用原句柄二次核对身份和 SHA-256。SQLite 从内存字节镜像重建最后已提交 WAL 页，直接做 `quick_check` 并取旧表记录，无需在源打开 SQLite 或生成辅助文件。这里的读句柄允许其他进程写入，复核用来发现变化。正式执行仍需独立核对当前 SID 与源所有者、实际发布和安装证据、真实接收应用回读、两端退出及平台排他条件。[Windows 文件句柄](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew) · [SQLite WAL 格式](https://www.sqlite.org/fileformat2.html#the_write_ahead_log)

`python -B -m unittest discover -s Tests -p test_windows_footprints_cleanup_guard.py` 只创建合成目录，用真实 Windows 句柄和 SQLite/WAL 数据核对内容、拒绝竞态和不安全文件，并单独模拟受控清理。测试中的逐项删除仅作用于测试自己创建的隔离目录。

## V4.12 足迹页顶部对齐

修正足迹模块切换时的顶部细微跳动。收紧地图页纵向间距，保持五个模块顶部位置一致。全部业务记录、庄园进度、设置与小组件保留。

## V4.01

修复关闭主窗口导致退出、专注中断的问题。关闭窗口后保留应用和计时进程，可由 Dock 或“文件 → 显示搞节奏”（⌘0）重开主窗口。明确退出时由应用层结算并保存，无窗口时同样有效；锁屏、熄屏和系统睡眠的暂停策略保持不变。

数据格式与路径不变。历史升级命令已经停用；当前版本只读核验资料，不创建更新快照或恢复副本。

运行 `./scripts/test_background_focus.sh` 验证无窗口计时、系统暂停/恢复、退出保存和重启恢复；测试只使用临时资料。

## V4.02 睡眠互通

在搞健康或搞节奏任一侧录入睡眠，另一侧自动显示，无需重复录入。两边运行时通过本机通知即时同步，并每 15 秒补查；关闭后下次打开同步历史和小组件。共享历史保存在健康 App Group 的 `SharedSleep/sleep-records.sqlite`，其余资料路径不变。历史 ID、睡眠时长、牧场结算标记全部保留，避免重复发奖；搞健康删除的睡眠也同步删除，已获得的奖励保留。搞健康新录入的有效睡眠在搞节奏同步时按原有手动睡眠规则补结算一次牧场。

## V4.03 菜单栏常驻

顶部菜单栏新增“节奏”图标，可查看后台状态、暂停/继续专注及显示主窗口。生命周期持续禁止自动终止，覆盖关闭窗口、待机和专注暂停阶段；显式退出、系统注销/关机以及锁屏休眠策略保持正常。重开主窗口的动作从实际窗口视图获取。

本地诊断日志位于 `~/Library/Logs/GaoJieZou/`，仅记录启动、退出、窗口和计时状态类型，限制容量并轮转，不记录业务标题。用以区分正常退出、退出请求来源与上次未正常结束。数据格式和路径不变。

## V4.04 补打卡

在「日常打卡」点击「补打卡」，默认查看昨天，也可选择更早日期，补记当天已安排且目标已创建的项目。完成记录归入所选日期，月历、完成率、连续打卡和 CSV 导出同步反映结果。每个项目每天只发一次金币；取消后再次打卡不会重复领奖。未来日期不允许补记，保存失败会恢复操作前状态。数据格式、资料路径和钥匙串服务不变。

## V4.05 睡眠录入秒开与预热优化

修复「睡眠计时」模块中点击「记录睡眠」首次弹出耗时较长的问题。手动录入睡眠界面重构为轻量高效的面板布局，移除了原生 Grouped Form 在模态弹窗中的重复尺寸测算与布局抖动；将系统日期格式化器改为全局基于语言复用与静态缓存，并稳定了日期选择器的有效区间约束。应用启动时在空闲周期自动完成预热，首次点开即可丝滑秒开。数据格式、资料路径及跨应用共享睡眠协议完全保持不变。

## V4.06 消除弹窗调度延迟与高频刷新隔离

彻底修复「睡眠计时」模块中点击「记录睡眠」弹出界面偶发严重延迟（十余秒）的底层根因。原实现中折叠面板内的睡眠计时器被包裹在每秒触发的 `TimelineView` 中动态变更 `DatePicker` 的有效时间区间与双向绑定，导致 AppKit 在调度模态 Sheet 呈现事务时与活跃的控件每秒重绘发生竞争与延迟；同时牧场动物面板与专注作物面板优化为仅在实际计时中才挂载每秒时间线刷新，非计时阶段完全静态渲染。此外将弹窗呈现路由迁移为与其他模块对齐的数据驱动枚举模式（`SleepSheetRoute`），彻底消除了弹窗调度超时与卡顿，实现毫秒级即时弹出。数据格式、资料路径与跨应用共享睡眠完全兼容不变。

## V4.07 手动录入弹窗应用内零延迟重构

针对 macOS 底层 AppKit 在弹出系统级物理 Sheet 子窗口时触发跨进程辅助功能树（`AccessibilityViewGraph`）构建超时导致首开 9 秒延迟的顽疾，重构为极致轻量的应用内现代浮动模态遮罩层（In-Window Modal Overlay）。彻底绕开 AppKit 的 `SheetBridge` 与子窗口物理会话阻塞，使点击「记录睡眠」首开即以首帧（约 20 毫秒）极速渲染展开，彻底消灭任何可感知的等待时间（真·零延迟）。支持完整的 ESC 快捷键关闭、点击半透明毛玻璃蒙层关闭、回车保存以及取消操作；完整恢复标准就寝日期选择器（`DatePicker`）。用户数据格式、资料路径及跨应用共享睡眠协议完全兼容且保持不变。


## V4.08 小组件同步

修复主库成功但镜像失败后丢失刷新待办的问题；后台闲置、唤醒、跨日及下次启动会重试。主库保存失败时取消正常退出以保留内存中的活动进度。小组件读取带校验和、资料时间与生成时间的原子快照，异常时保留有效旧快照或明确提示不可用，不读取其他备用目录或伪造零值。提前准备多日午夜时间线，活动专注按真实时间区间显示。

小组件与跨应用睡眠同步继续沿用原资料路径及 SharedSleep 协议。桌面显示、跨日及睡醒后的实际刷新须在系统会话中核对。

## V4.09 长期目标编辑

修复已有长期目标首次打开编辑表单时，标题、日期等输入栏可能未正确回填的问题。每次打开均以当次目标初始化独立草稿，保存沿用原目标 ID，取消不写入记录。资料格式、奖励与共享睡眠协议不变。

## V4.11 晨光工作台

五个顶部工作台重新组织全部业务，记录窗口统一为轻卡片布局。健康新增全部记录、类型筛选与搜索，乐园保留六个游戏入口。

## V4.10 健康与旅行足迹整合

健康记录、事项、趋势、小岛，旅行地图、旅行历史、照片和列车，以及对应组件整合到同一个宿主。迁移保留原 ID、附件、进度和偏好；共享睡眠由单一权威保存，沿用删除墓碑与奖励去重记录。

健康与足迹的功能直接放在主侧栏，荒岛生活、旅行列车与原奖励游戏同级。各游戏沿用原存档和独立货币。

迁移工具分为计划、准备、严格核验和激活；资料未激活时模块不会创建空白库替代原资料。Darwin 元数据复制使用显式、按计划绑定的精确政策，三份私有 SQL 临时库保留原 quarantine 字节。公开源码和发行附件不包含本机迁移计划、收据、原始元数据、个人资料或恢复副本。

## Windows 版

Windows 10/11 x64 版提供后台计时、系统提醒和五个桌面小组件。节奏资料继续使用 schema 11，健康和共同睡眠使用本机 SQLite。安装、构建与平台差异见 [Windows 版说明](windows/README.md)。
