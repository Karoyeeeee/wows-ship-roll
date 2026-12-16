# 战舰世界 · 组队抽船

在线版：<https://karoyeeeee.github.io/wows-ship-roll/>

单文件网页小程序。直接双击 `index.html` 可以抽船；如果需要本机自动更新数据，请双击 `打开抽船.bat`。要让所有玩家自动拿到最新船池，请发在线版链接（见下文“云端自动更新”）。

作者：来自B站：[蠢蠢欲动的太阳1](https://space.bilibili.com/6177822?spm_id_from=333.1007.0.0)

![桌面端预览](preview.png)

（预览为默认的直营服模式；把服务器下拉框切到「国服」即会切换为国服船池和国服本地化名称。）

主播模式：抽到船后逐个揭晓配件与舰长加点。

![主播模式预览](preview-streamer.png)

CS 开箱式抽取动画（约 6 秒）：

![CS 开箱式抽取动画](preview-reel.png)

## 功能

- 等级 1–11 可多选（默认全选，包含 11 级超战舰）。
- 舰种可多选：驱逐舰 DD、巡洋舰 CA、战列舰 BB、航空母舰 CV、潜艇 SS。
- 船池类型可多选：**银币船 / 金币船 / 特种船**（默认全选，可分别勾选；对应关系见「船池与数据」）。
- F 技能：不限 / 有 / 无。
- 雷达：不限 / 有 / 无。
- 点击「抽一艘」，从当前筛选后的船池中随机抽取一艘；再次点击可以继续抽。每次抽取相互独立，可重复抽到同一艘。
- 抽船动画为 CS 开箱式横向滑轨（约 6 秒），停稳后揭晓结果；系统开启「减少动态效果」时会跳过动画。
- 每艘船都带有浩舰 WoWSDB 的稀有度（普通 / 特殊 / 稀有 / 史诗 / 传奇）。稀有度只用于卡面和结果展示，**不参与也不改变抽取概率**。
- 主播模式：可单独开关「随机配件」和「随机舰长加点」。抽到船后，配件按该船可用的槽位逐个随机揭晓；舰长加点按该舰种的技能树逐个随机揭晓，并尽可能用满 21 点。主播模式开关会记在浏览器本地。
- 筛选条件和主播模式设置会记在浏览器本地，重新打开时自动恢复；点「重置」只重置筛选条件，不会改动主播模式。
- 可读取直营服账号（亚/欧/美）和国服账号的港口：输入游戏昵称或 4 位以上数字账号 ID。昵称按所选服务器搜索；账号 ID 会自动识别所属服务器。读取后船池自动限定为「账号拥有的船 ∩ 对应服务器船池」，状态条会显示账号 ID 和数量。
- 服务器下拉框直接决定当前船池：亚/欧/美使用直营服船池，国服使用国服船池；切换会清空当前抽出的结果。已读取账号时，账号拥有的船会按切换后的船池重新取交集，状态条会标出账号服务器和当前船池。
- 账号会记在浏览器本地，下次打开自动重新读取港口；自动读取失败或没有可用账号船池时默认禁止抽船，可重试、使用上次缓存（见下）或点「清除」回到全船池模式。
- 搜索新账号或切换到另一个账号失败时，不会继续拿之前账号的船池抽船；之前读取的船池会立即停用，界面会明确提示并禁止抽船。重新读取成功后才能继续抽。
- 直营服账号读取后，如果发现和游戏里的港口不一致，可点「同步船池」打开 Wargaming / Yuyuko 授权页；授权完成后回到本页重新点「读取账号」即可刷新 Yuyuko 的港口缓存。国服暂不支持这个网页授权，需要先通过 Yuyuko 的国服同步渠道同步。
- 搜索和读取港口都会并发尝试多个 Yuyuko 接口入口（`api` / `v3-api` / `recent`，以及 8890 端口）；单条线路超时不会卡住整个读取，哪条先返回有效结果就用哪条。等待超过 8 秒时，状态栏会提示正在等其他线路响应。
- 如果所有线路都失败，但本地保存过该账号上次成功读取的港口快照，会显示「用缓存」按钮。点击后才使用快照，并明确标出缓存时间和「可能不是最新」；不会自动悄悄使用旧数据。
- 同名或相近昵称会列出候选账号，必须手动选择，不会自动猜一个。
- 未读取账号时仍可使用对应服务器的全船池（直营服或国服），界面会提示「可能包含未拥有的船」。
- 桌面和手机自适应；抽船时有 CS 开箱式横向滑轨动画，主播模式下再逐个揭晓配件和舰长加点。
- 自动更新：本机用 `打开抽船.bat` 启动时会检查浩舰版本，必要时自动刷新船池、稀有度、技能、配件、F/雷达数据并重建 `index.html`；公网版由 GitHub Actions 定时更新并部署。详见下面两节。

## 云端自动更新（GitHub Pages）

- 把本 `抽船` 文件夹的内容作为 GitHub 仓库根目录，开启 GitHub Pages（Build and deployment → Source 选 **GitHub Actions**）。公开仓库可以使用免费 Pages 和 Actions。
- 仓库 Settings → Actions → General → Workflow permissions 需要允许 **Read and write permissions**，否则工作流无法把更新后的船池提交回仓库；当前仓库已设置。
- 工作流在 `.github/workflows/update-pages.yml`。它每天 UTC 19:23（北京时间次日 03:23）自动运行，也可以在 GitHub Actions 页面手动 Run workflow；push 到 `main` 时会运行一次。
- 工作流步骤：
  1. 运行 `python src/auto_update.py --once --force-ships`；
  2. 检查浩舰 ASIA 版本：变化时刷新 Yuyuko 直营服/国服船池、直营服白名单、浩舰稀有度 / 技能树 / F-雷达 / 配件，并重新生成 `index.html`；
  3. 数据有变化时提交回仓库；
  4. 把 `index.html` 部署到 GitHub Pages。
- 玩家不需要再接收新文件：发给他们 Pages URL，每次打开或刷新就是最新船池。当前在线地址：<https://karoyeeeee.github.io/wows-ship-roll/>。
- 这套云端流程不依赖本机客户端，也不依赖本机 Python。F / 雷达标记改成从浩舰 `get-ship-detail` 的 `specials` / `ability` 在线生成；当前 974 艘船的结果与之前从本机 `GameParams.data` 提取的结果一致（详见“船池与数据”）。
- 免费方案需要公开仓库（GitHub Pages 和 Actions 在公开仓库上免费）；私有仓库的 Pages 可能需要付费计划且 Actions 分钟数有限。
- 如果使用自己的域名，可在仓库 Pages 设置里绑定，然后给玩家新域名。工作流本身不需要改。

## 本机自动更新

- 入口是 `打开抽船.bat`：它会先运行 `src/auto_update.py --once`。检查浩舰 iWarship ASIA 数据库版本和本地数据是否过期；发现变化后自动抓取数据、重建 `index.html`，再打开页面。
- 启动器随后会用一个无窗口后台进程继续检查（默认每 30 分钟一次）。后台进程会一直存在到当前 Windows 登录会话结束，或使用 `停止后台自动更新.bat` 停止；下次运行 `打开抽船.bat` 会重新启动。目前后台进程只随启动器启动，未注册 Windows 启动项。
- 后台完成重建后，**已经打开的网页不会自动刷新**，需要重新打开或按 F5 才能用上新数据。
- 具体触发条件：
  - 浩舰 ASIA 的 `versionId` / 游戏版本变化：刷新 Yuyuko 直营服/国服船池、直营服白名单，刷新浩舰稀有度 / 技能树 / F-雷达 / 配件，重建。
  - 默认每天至少刷新一次 Yuyuko 船池：`src/direct_ships.json`（直营服）、`src/cn_ships.json`（国服）或 `src/wg_ship_ids.json` 任意一个超过 `shipRefreshHours` 小时就会刷新，以便接到版本更新后稍晚才到的舰船记录。`--force-ships` 可以无条件刷新船池（GitHub Actions 每日任务用）。
  - 构建输入（数据 + 前端源码）指纹和 `ships.json` 中的指纹不一致时，自动重建。
- 配置在 `auto_update_config.json`：`enabled`（总开关）、`checkIntervalSeconds`（后台检查间隔）、`shipRefreshHours`（每日船池刷新间隔）、`backgroundEnabled`（启动器是否拉起后台监视）。
- 日志在 `auto_update.log`。只检查状态不修改文件可运行 `python src/auto_update.py --check`；强制刷新一次可以运行 `python src/auto_update.py --force`。
- 如果 Python 不在 DSH 运行时里也不在 PATH，可以先设置环境变量 `WOWS_ROLL_PYTHON` 指向可用的 `python.exe`，再运行 `打开抽船.bat`。
- **范围说明**：浏览器不能改写本地 HTML，浩舰页面也不允许任意来源直接跨域抓取，所以本机自动更新由脚本更新这个文件夹里的 `index.html`。把单独的本地 `index.html` 发给别人，那个副本不会自己变；要所有人自动拿最新船池，请发 GitHub Pages 的在线链接（或使用整套脚本）。本机脚本使用本机 Python 运行时（`打开抽船.bat` 会自动寻找本机 DSH 运行时，其他电脑需要自行确保有 Python 3.10+）。

## 船池与数据

- 数据日期：2026-12-15（直营服与国服快照均为该日期）。
- 舰船列表：Yuyuko 战舰世界开放接口 v3 的 `encyclopedia/ship/search`。直营服使用 `server=asia`（亚/欧/美三服当前列表一致，1095 条）；国服使用 `server=cn`（当前也是 1095 条）。两套列表当前是**同一批 shipId**，但国服池使用国服本地化名称（`nameCn360`），直营服池使用标准中文名（`nameCn`）。
- 已与莱斯塔服列表比对：两服共用 772 艘，直营服专属 323 艘，莱斯塔专属 244 艘。两套船池都排除了莱斯塔专属船；直营服池只接受直营服白名单，共用船采用直营服（WG）记录。
- F / 雷达标记：浩舰 iWarship WoWSDB 的 `get-ship-detail`：F 取 `specials.rageMode` / `specials.burstMode`，雷达取 `ability.rls`。对当前 974 艘船，结果与之前从本机直营服客户端 `GameParams.data` 提取的结果逐舰一致（69 艘 F / 82 艘雷达）。`src/flags.json`、`src/refresh_flags_from_client.py`、`src/extract_flags.py` 保留为可选的本机客户端校验方式，日常自动更新和云端流程不再依赖客户端。
- 稀有度 / 舰长技能树 / 每艘船可装配件 / F-雷达标记：浩舰 iWarship WoWSDB，版本 `0.15.11.0`（versionId 453），数据页面 <https://iwarship.net/wowsdb/index>。由 `src/refresh_iwarship.py` 抓取，分别保存为 `src/iwarship_rarity.json`、`src/iwarship_skills.json`、`src/iwarship_equipment.json`、`src/iwarship_flags.json`；抓取日期 2026-12-15。
  - 两套池子各 974 艘：普通 408、特殊 245、稀有 234、史诗 78、传奇 9。浩舰的 `Uncommon` 显示为「特殊」。
  - 舰长技能树：潜艇 20 个技能，驱逐舰/巡洋舰/战列舰各 24 个，航空母舰 23 个；技能按所在行消耗 1–4 点。使用各舰种的标准技能树，不含特定特殊舰长才有的独有技能。随机加点时先计算不超过 21 点的最大可达总点数，再随机生成一套达到该点数的技能组合；当前五个舰种树都能正好达到 21 点。
  - 配件：按每艘船详情页的 `modernization` 抓取，当前 974 艘均有可用槽位（1–6 个），配件目录共 90 项，其中 8 项特殊升级、34 项独有升级。
  - 以上四项均不参与抽船概率计算；稀有度只用于展示，配件和技能是在船抽出来之后再分别随机。
- **直营服船池 974 艘、国服船池 974 艘**（两池当前舰船 ID 相同）；每套池子都有 **F 69 艘**、**有雷达 82 艘**、两者都有 9 艘。
- 船池类型按 Yuyuko 的 `group` 归类（`ships.json` 里每艘船新增 `category` 字段）：
  - **银币船 432**：`upgradeable` 382、`start` 13、`superShip` 23、`earlyAccess` 8、`experimental` 6（超战、抢先体验和试验型按科技树经济计算）。
  - **金币船 421**：`special` 392、`specialUnsellable` 15、`premium` 14。
  - **特种船 121**：`ultimate` 121（都是 X 级）。
  - Yuyuko 的 `group` 名称和玩家俗称不是一一对应：例如 `special` 在数据里是普通加值船（金币船），`ultimate` 是 X 级资源/活动特种船；没有匹配到的未知分组会暂归特种船并在构建时打印警告。
- 11 级（超战舰）在直营服与国服列表中各有 27 条：23 条 `superShip` 和 1 条 `earlyAccess`（Z-57）已入池；奥斯瓦尔德·伯尔克（`demoWithoutStats`）以及 2 条测试/占位记录（`demoWithoutStats-pt`、`unavailable-pt`，无图且无舰船索引）仍按既有规则排除。因此两套池子各新增 24 艘 11 级战舰。

每套船池排除的 121 条：

| 原因 | 数量 |
| --- | ---: |
| 辅助舰 Auxiliary | 1 |
| 旧版 preserved、clan/event 方括号重复体、测试/未实装（demo/*-pt、unavailable-pt、disabled-pt、coopOnly 等，其中 3 条为 11 级记录） | 119 |
| 当前游戏数据 / 浩舰索引里查不到的舰船（Noord-Brabant / 北布拉班特） | 1 |

说明：

- **有 F**：带有 F 键特殊能力，即作战指令（Combat Instructions，GameParams 里是 `RageMode`）或替代射击模式（Alternative Fire Modes，`SwitchableModeArtilleryModule`）。本工具从浩舰 `specials` 的 `rageMode` / `burstMode` 判断。
- **有雷达**：带监视雷达消耗品（Surveillance Radar）。本工具从浩舰 `ability` 的 `rls` 判断；与本地 GameParams 的雷达消耗品检测结果一致。
- 每套 974 艘中保留科技树、金币/特种、B/联动/金色等变体，以及 `earlyAccess`（8 艘）和 `experimental`（6 艘）；如果以后想排除这些分组，可在 `src/build.py` 的过滤规则里再加条件。
- 船舰图片使用 Yuyuko 的 CDN，读取账号港口也需要访问 Yuyuko 接口：筛选和抽船逻辑本身内嵌、不需要联网，但图片需要联网；没网时图片会显示占位图，已保存的账号港口无法刷新，可以点「清除」回到全船池模式，或者在之前成功读取过的前提下使用「用缓存」。
- **账号港口数据**来自 Yuyuko 的 `/public/wows/account/ships`（直营服账号用 `server=asia/eu/na`，国服账号用 `server=cn`），只接受 `serverType=WG` 的舰船，并按舰船 ID 与对应服务器的船池取交集。没有使用包含历史战绩的 `/account/ship/info/list`，因为那个接口会包含已经卖掉/不在当前港口的船。
- 账号港口是 Yuyuko 公开接口的缓存数据，刚买/卖船后可能不会立刻更新；需要以接口刷新后的数据为准。直营服账号可通过界面的「同步船池」打开 Wargaming 授权页，刷新 Yuyuko 的港口缓存；国服账号暂不支持网页授权。
- Yuyuko 的港口返回里可能带有 `preserved` 旧版本历史记录（接口字段 `dataStatus=2`），它们不在当前 974 艘船池中。读取后会显示「港口 X 艘 · 本池可用 Y 艘（另有 N 艘未入池）」；抽船只使用当前船池中的船。
- **国服港口同步**：Yuyuko 的国服港口数据来自国服侧的同步渠道（例如浏览器插件抓取国服军械库/日志后回传）。只有已经同步过港口的国服账号才能稳定读到完整港口；未同步的账号可能返回空数组，本工具会提示读不到国服港口数据。本工具本身不实现国服军械库登录或上传。
- **线路与缓存**：搜索使用 5 个入口（`https://api.wows.shinoaki.com`、`https://v3-api.wows.shinoaki.com`、`https://recent.wows.shinoaki.com`、`https://api.wows.shinoaki.com:8890`、`https://v3-api.wows.shinoaki.com:8890`），港口读取再增加 `https://recent.wows.shinoaki.com:8890`。每条入口单独超时（搜索 30 秒、港口 60 秒），并发取最快有效结果。全部失败时，界面会提供「用缓存」按钮；缓存保存在浏览器 `localStorage` 的 `wows-roll-port-cache-v1` 中，含账号标识（服务器/accountId/昵称）、舰船 ID/索引、港口数量和读取时间，最多保留 20 个账号。缓存可能过期，尤其是刚买/卖船后。
- 账号服务器支持亚服、欧服、美服（直营服，共用直营服船池）以及国服（国服船池）；不支持莱斯塔账号。

## 文件

| 文件 | 说明 |
| --- | --- |
| `index.html` | 成品；CSS、JS、舰船数据全部内嵌，可以直接发给别人静态使用；本机自动更新只维护这一份，公网版由工作流部署 |
| `.github/workflows/update-pages.yml` | GitHub Actions：定时检查数据、重建并用 GitHub Pages 发布 |
| `打开抽船.bat` | 先自动检查/更新数据，再启动后台检查器并用默认浏览器打开小程序 |
| `停止后台自动更新.bat` | 通知本机后台检查进程退出（下次运行启动器会再启动） |
| `auto_update_config.json` | 自动更新配置（开关、检查间隔、每日船池刷新间隔、后台监视开关） |
| `ships.json` | 处理后的双船池数据（`ships` = 直营服 974 艘，`cnShips` = 国服 974 艘，另含技能树和配件表）；`meta.sourceDigest` 是构建输入指纹 |
| `preview.png` | 桌面端预览图（默认直营服） |
| `preview-reel.png` | CS 开箱式抽取动画截图 |
| `preview-streamer.png` | 主播模式：随机配件 + 21 点舰长加点结果截图 |
| `src/build.py` | 生成脚本；会把源码 + 数据指纹写入输出 |
| `src/auto_update.py` | 自动检查版本、刷新数据、重建；支持 `--check` / `--watch` / `--stop` / `--force` / `--force-ships` |
| `src/source_digest.py` | 计算数据 + 前端源码的组合指纹 |
| `src/refresh_direct_ships.py` | 刷新直营服舰船库；默认写 `src/direct_ships.json`，`--mirror` 可镜像给本机战绩插件 |
| `src/refresh_iwarship.py` | 刷新浩舰稀有度 / 技能树 / 配件 / F-雷达；全部成功后才一起落盘 |
| `src/direct_ships.json` | 直营服舰船库快照（Yuyuko `server=asia`） |
| `src/iwarship_rarity.json` | 浩舰稀有度快照 |
| `src/iwarship_skills.json` | 浩舰舰长技能树快照 |
| `src/iwarship_equipment.json` | 浩舰每艘船可装配件快照 |
| `src/iwarship_flags.json` | 浩舰 F/雷达标记快照（specials / ability） |
| `src/wows_client.py` | 可选：读取本机 WoWS 客户端版本和路径 |
| `src/refresh_flags_from_client.py` | 可选：从本机客户端提取 F / 雷达标记（wowsunpack + GameParams） |
| `src/extract_flags.py` | 可选：从 `GameParams.data` 手动提取 F/雷达标记 |
| `src/flags.json` | 可选的本机客户端 GameParams 标记（自动更新和构建目前使用 `iwarship_flags.json`） |
| `src/wg_ship_ids.json` | 直营服舰船 ID 白名单、与莱斯塔服的共用/专属比对结果 |
| `src/refresh_wg_ids.py` | 刷新直营服白名单 |
| `src/cn_ships.json` | 国服舰船库快照（Yuyuko `server=cn`，含 `nameCn` 和 `nameCn360`） |
| `src/refresh_cn_ships.py` | 刷新国服舰船库快照 |
| `src/core.js` | 筛选 / 等概率抽取 / 21 点技能树随机组合核心逻辑 |
| `src/app.js` / `src/style.css` / `src/index.template.html` | 前端源码 |

## 重新生成

现在不需要手动跑完整流程：自动更新器和 GitHub Actions 会按版本变化完成下面的步骤。

```text
python src/auto_update.py           # 检查一次并更新；等价于 --once
python src/auto_update.py --check   # 只看状态
python src/auto_update.py --force   # 强制刷新一次（会重新抓浩舰配件，较慢）
python src/auto_update.py --once --force-ships  # 无条件刷新 Yuyuko 船池（云端每日任务用）
```

或者直接双击 `打开抽船.bat`（会先检查再打开，并启动后台监视器）。

手工重建 / 单独刷新时：

```text
python src/refresh_direct_ships.py --mirror ..\wows-plugin\data\ships.json
python src/refresh_wg_ids.py --out src/wg_ship_ids.json
python src/refresh_cn_ships.py --out src/cn_ships.json
python src/refresh_iwarship.py --all-site-ships
python src/build.py
```

`build.py` 会读取 `src/direct_ships.json`、`src/cn_ships.json`、`src/iwarship_flags.json`、`src/wg_ship_ids.json`，以及 `src/iwarship_rarity.json`、`src/iwarship_skills.json`、`src/iwarship_equipment.json`，重新写出 `ships.json` 与 `index.html`。`--mirror` 是可选的；没有 `wows-plugin` 目录也不影响本工具。

补充：

- `refresh_iwarship.py` 会从浩舰首页读取当前 `ASIA` 的 `versionId` 和游戏版本；稀有度和 F/雷达来自 `get-ship-detail`，技能树来自 `/skill`，配件页逐舰抓取（默认 3 并发）。首次需要几分钟，页面会缓存到系统临时目录 `iwarship-detail-cache/<versionId>/` 以便重跑。稀有度、技能树、F/雷达、配件全部成功后才一起写入；任何配件页失败都会返回非零状态并保留上一套文件，重跑即可复用缓存。国服池按相同 `shipIndexId` 共用这些数据。
- `wows_client.py`、`refresh_flags_from_client.py`、`extract_flags.py`、`flags.json` 是可选的客户端 GameParams 校验路径，不影响自动更新、构建或云端流程。需要本机客户端对照时可用 `--game-dir` 指定客户端目录。
- 本机 `打开抽船.bat` 仍可启动后台监视器；如果不需要，把 `auto_update_config.json` 里的 `backgroundEnabled` 设为 `false`。
