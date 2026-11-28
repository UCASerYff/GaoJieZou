# 旧足迹副本的一次性清理门禁

此门禁在[足迹和列车迁入](footprints-retirement-contract.md)完成后使用。它是一项单独授权的维护操作。产品启动、更新器、安装器和两个应用都没有清理入口。仓库中的测试只模拟证据、变更和删除决定。当前仍保留实际旧资料。

## 确认唯一目录

| 平台 | 只接受的旧目录 |
| --- | --- |
| Windows | 由当前 Windows 账号的 `FOLDERID_RoamingAppData` 解析 `GaoSeries/Rhythm/Integration/Modules/Footprints`。从进程和目录句柄核对当前用户 SID、卷及文件 ID。 |
| macOS | 用已验证的团队 `5G96498KGJ` 的 App Group `5G96498KGJ.com.gaojiezou.rhythm` 解析当前账号共享根，再定位 `Integration/Modules/Footprints`。从进程和目录描述符核对当前 UID、设备和 inode。 |

清理工具只使用平台解析的路径。测试根、环境变量、手选路径、命令行路径和回执中的 `source` 都不能决定删除位置。逐级绑定从账号根到旧目录的身份，拒绝符号链接、junction、重解析点、意外挂载点、所有者不符及身份不稳定的对象。清单中的普通文件也须拒绝额外硬链接。保留父目录、`Integration/authority.json`、Health、SharedSleep、搞节奏主资料、搞行程当前资料及其他用户资料。旧目录缺失时报告无目标，目录里有无法解释的对象时停止。

## 生成只读计划

1. 核实两端实际安装的产品身份、版本与已批准的发行产物。macOS 核实 bundle ID、批准的 Apple Development 签名 Team ID `5G96498KGJ`、代码签名完整性与相关组件。Windows 从各项目可信的正式 GitHub Release 取得已批准的 MSI SHA-256 并重新计算，同包提取的 EXE 要与实际安装并正常启动的 EXE 逐字节一致。核对 Windows Installer 中的产品标识、版本、安装登记与该启动路径。记录 MSI 和 EXE 的实际 Authenticode 状态，存在签名时核验其完整性、信任链和已批准发布者。正式发行物允许未签名，仍须满足前述所有身份和本机功能验证。仅有版本号、文件名、构建日志或回执不足以放行。搞节奏安装必须完整退役旧足迹和列车入口、原写入帮助程序及相关小组件。搞行程的正式入口必须能使用本机已迁入的足迹、照片和列车。
2. 启动已核实安装身份的搞行程新进程，走实际资料打开与列车入口。回读在磁盘上的实际目标资料库，核对目标归档、可见旧到访 ID、原引用和字节、按内容寻址的原照片，以及目标保留进度或导入状态的来源。绑定当前接收库身份、已读目标状态摘要、已核实的应用安装身份和本平台独立 v2 回执的字节摘要。核对顶层 `sourceEvidence` 为 `sqlite`。Windows 的 `source` 须与独立解析的旧数据库路径相同。macOS 的 `source` 和 `sourceFormat` 均须为 `GaoJieZou.mac.sqlite.items`，`sourcePath` 须与已签名验证器独立解析的标准旧 SQLite 绝对路径相同。归档回执的 `sourcePath: null` 仅用于迁入。核对平台、完整源行指纹、到访、附件和嵌套 `train` 的 `sourceSHA256`、`receiverBaselineSHA256`、`archiveVerified`、`available` 及 `outcome`。起点摘要须与接收方的持久化起点一致，另核对当前可玩的进度及其来源。合法缺失源列车时，须验证当前源确实缺失，回执显式包含 `sourceSHA256: null` 和 `outcome: no-source-train`，且接收方独立列车入口可用。任何待解决的双端进度冲突都停止清理。`verified-import` 可以用于迁入，永久清理仍须取得当前实际旧源的 SQLite 证据。
3. 正常退出两端应用及任何可能读写该旧目录的旧进程、组件或维护任务，确认新运行时不会重新接管此目录。在平台可执行且可验证的排他条件下，逐项读取旧树身份、相对名、长度及 SHA-256，检查源数据库、现存 WAL/SHM 和各照片登记原件。校验数据库内容使用包含所有已提交 WAL 页的单一一致快照。能在受限临时内存中重建该快照时，先绑定源数据库和现存辅助文件的原始摘要，再在私有内存中打开 SQLite。源上的 SQLite 读取如果会创建或修改 WAL/SHM，则停止。不要用 `immutable=1` 忽略 WAL，不在源运行 checkpoint、恢复或修补，不留额外资料副本。非空 rollback journal、未知文件或未解释的照片必须先核实，不能悄悄排除。对未关联但登记在索引的照片做与已关联原件相同的验证。
4. 比较同一源快照得出的完整行指纹、到访 ID、每个附件原始 ID 与字节和列车源 SHA，确认与目标归档、接收库的持久化读取和 v2 回执吻合。列车独立源 SHA 用各平台迁入契约对应的编码。锁定完整文件清单、两端身份、目标状态、v2 回执和当前账号的目录身份，形成单次计划。对外只报告核验状态、数量及必要的摘要。业务内容、文件名和资料副本不写入日志。

## 清理前重新核对

清理需要对该计划的单独明确授权。授权后，重新解析当前账号的唯一目录身份，并再次核实已安装产品、退出状态、维护状态、实际接收库和 v2 回执、源数据库一致快照与全部文件的身份和摘要。对比先前的完整计划，变化时作废，重走只读验收和授权。源路径相同、当前读到的记录数相同、或者存在成功回执，都不替代重新核对。接收端若在实际回读后确认退出，其磁盘状态须与已回读状态完全一致。

重检、目录绑定与最终清理须处在一个实际可执行、可验证的隔离窗口中。Windows 使用经过验证的、不跟随重解析点的打开方式，按已校验的句柄及文件 ID 执行；macOS 使用固定父目录及子目录描述符、逐级 `openat`/`fstatat` 和相对操作。平台实现必须防住取证后路径置换、父目录替换、晚到写入、进程重启或文件被换成链接。旧写入程序是否遵守新的锁需要实测。当前的进程枚举、单次 stat 或应用自行加的 advisory lock 无法单独证明排他。若无法锁定真实命名空间及相关进程，停止在只读计划阶段。清理只作用于计划中原有的旧树对象，运行中若发现变更立即停止。发生部分失败时报告实际剩余状态，不自动扩大范围、重试或恢复；再次执行前须重新只读核验。

## 验证范围

运行 `python -B -m unittest discover -s Tests -p test_footprints_cleanup_gate.py` 检查合成门禁。样机只处理内存数据，覆盖批准与否决、Windows 未签名正式包的完整身份链及已存在的签名、Mac 原签名、v1/归档证据、冲突、回执与活跃库不一致、错账号或父级、链接、额外资料、源 SQLite/WAL/照片替换与核对后竞态。真实安装身份、排他窗口和安全删除需要各平台的实际实现与隔离验收。此仓库没有实机删除工具。尚存的实际旧目录要等上述证据齐备且用户明确执行。

### Windows 只读证据核对

`windows/tools/footprints_cleanup_guard.py` 是独立维护工具，直接运行只显示能力与未核验状态。显式 `--read-current-user` 才会从 Windows Known Folder 解析当前调用者的两端资料，核对源树、接收库和 v2 回执。参数不接受路径覆盖或删除选项。输出仅有状态码、数量和摘要。就算资料吻合，结果仍为 `eligibleForDeletion: false`。

工具打开并固定本地 Windows 目录和文件句柄，拒绝重解析点、多个硬链接、旧树中的未知项与 NTFS 命名数据流。用原句柄二次核对身份和 SHA-256。SQLite 从内存字节镜像重建最后已提交 WAL 页，直接做 `quick_check` 并取旧表记录，无需在源打开 SQLite 或生成辅助文件。这里的读句柄允许其他进程写入，复核用来发现变化。正式执行仍需独立核对当前 SID 与源所有者、实际发布和安装证据、真实接收应用回读、两端退出及平台排他条件。[Windows 文件句柄](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew) · [SQLite WAL 格式](https://www.sqlite.org/fileformat2.html#the_write_ahead_log)

`python -B -m unittest discover -s Tests -p test_windows_footprints_cleanup_guard.py` 只创建合成目录，用真实 Windows 句柄和 SQLite/WAL 数据核对内容、拒绝竞态和不安全文件，并单独模拟受控清理。测试中的逐项删除仅作用于测试自己创建的隔离目录。
