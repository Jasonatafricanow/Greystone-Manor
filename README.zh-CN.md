**中文** | [English](./README.md)

# Greystone Manor (`v5`) — `MR-Mem` Cognitive Game Harness Reference Demo

基于进程内真实 **`MR-Mem`（`TenantTrueSpanPool`, `v0.4.6+`）** 驱动的本地推理游戏基座（Game Harness）与可玩参考实现（《灰石庄园：五日暴雪夜》）。

本仓库的核心目标不是验证“长上下文 Prompt 扮演”，而是验证一个具体工程假设：**当游戏世界的认知事实由多租户、双时态、可治理的本地记忆运行时托管时，推理机制可以直接映射到记忆原语本身，而不必在应用层手工堆砌脆弱的对话状态机。**

- **运行时约束**：纯本地 SQLite（`per_user` 6 分片）、`paid_api: forbidden`、零修改 `MR-Mem` 核心源码。
- **双模响应**：默认进程内状态感知引擎（`< 40ms`，开箱离线可玩）；可选挂载本机 `127.0.0.1` OpenAI 兼容 / Ollama 端点。
- **双语界面（`zh` / `en`）**：内置中英双语实时切换（含序幕、微距勘验、ADV 对话、公证手账、涂黑草稿与 X-Ray 抽屉，切换不重置进度，亦支持 `?lang=en` 直达）。
- **可观测性**：内置 `MR-Mem X-Ray` 抽屉，实时渲染 6 分片四色治理边拓扑（`after` / `updates` / `contradicts` / `forgets`）与 `as_of` 历史切片。

### 实机演示（`forgets` 涂黑 + `[REDACTED]` + `as_of` 时间轴回溯）

![实机演示：封口黑笔涂黑证词 -> 落火漆印 -> 右侧 MR-Mem X-Ray 实时弹出 forgets / [REDACTED] 并拖动 as_of 时间轴](./docs/screenshots/zh_demo_redaction_xray.gif)
*17 秒实机录屏：封口黑笔涂黑马库斯私事 → 落黄铜火漆印 → 右侧 `MR-Mem X-Ray` 实时弹出灰色虚线 `forgets` 边与 `[REDACTED]` 墓碑（`greystone_v3::marcus`）→ 拖动 `as_of` 时间轴回溯（未来块 `N8–N10` 消失、零未来泄漏，而被涂黑的 `N5` 仍维持永久 `[REDACTED]`）。*

| ADV 审讯与实时 `MR-Mem X-Ray` 抽屉 | 2.25× 光学放大镜微距勘验 |
| :---: | :---: |
| ![ADV 审讯与实时 MR-Mem X-Ray 抽屉](./docs/screenshots/zh_adv_xray.jpg) | ![2.25x 光学放大镜](./docs/screenshots/zh_magnifier.jpg) |
| **三笔手账：朱砂红笔 `Claim-Pair` 指证** | **封口黑笔共置涂黑（`forgets`）与火漆印** |
| ![三笔手账红笔矛盾指证](./docs/screenshots/zh_folio_redpen.jpg) | ![封口黑笔涂黑与火漆印](./docs/screenshots/zh_folio_redact.jpg) |

---

## 1. 运行时架构与职责边界

Harness 与 `MR-Mem` 之间维持单向依赖：游戏规则层通过 `TenantTrueSpanPool` 读写记忆，不侵入 `mr_mem` / `mr_mem_aml` 内部实现；世界物理状态（房间、时钟、物证态、公信度）保存在 `world_state.json`，角色主观认知全部落盘至 `minds/` 下的独立 SQLite 分片。

```mermaid
flowchart TB
  subgraph client["前端交互层 (v5_webapp/index.html)"]
    UI1["场景探索 & 2.25× 光学放大镜"]
    UI2["ADV 审讯对话框"]
    UI3["三笔公证手账 (时间轴 / 红笔 / 黑笔 / 快照)"]
    UI4["MR-Mem X-Ray 抽屉 (SVG 拓扑 + as_of)"]
  end

  subgraph harness["Game Harness (v5_webapp/server.py)"]
    H1["HTTP /api/* 路由 & 线程锁 (LiveMRMemGameEngine)"]
    H2["确定性世界层: 时钟 / 8 时段 World Tick / A→A' 守恒 / 裁判规则"]
    H3["异步暗流队列 (_bg_worker): 跨角色移动与耳语落库"]
    H4["双模响应器: 内置状态感知 / 可选 127.0.0.1 本地 LLM"]
  end

  subgraph mrmem["进程内 MR-Mem (TenantTrueSpanPool, 只读引用)"]
    M1["6 个物理隔离租户 SQLite 分片\ngreystone_v3::{victor,clara,evelyn,oliver,grace,marcus}"]
    M2["治理原语: after / updates / contradicts / forgets"]
    M3["检索与巩固: search / session_search / as_of / sleep_prepare"]
  end

  UI1 & UI2 & UI3 --> H1
  H1 --> H2 & H3 & H4
  H2 & H3 & H4 --> M1
  M1 --> M2 & M3
  M3 --> UI4
```

### 职责切分原则

| 归属层 | 负责的状态与不变量 | 明确不做 |
| :--- | :--- | :--- |
| **`MR-Mem` 内核** | 角色主观认知存储、物理分片隔离、双时态时间戳（`occurred_at_hint` / `timestamp`）、治理边（`after` / `updates` / `contradicts` / `forgets`）、`[REDACTED]` 共置脱敏、原文 span 溯源、`sleep_prepare` | 不承载物理世界规则、不做剧情节奏收束、不判定胜负结局 |
| **Game Harness (`server.py`)** | 物理世界状态机（房间位置、8 时段 World Tick、`A → A'` 毁证守恒）、`Claim-Pair` 矛盾对裁决、`L0 → L1 → L2` 防线门控、原子快照拷贝（`world_state.json` + `minds/`）、`as_of` 读投影过滤 | 不绕过 `MR-Mem` 在 JSON 中维护第二套角色主观记忆副本 |

---

## 2. `MR-Mem` 原语到游戏机制的映射

下表列出游戏中每个核心交互背后的真实 `MR-Mem` 调用与落库行为：

| `MR-Mem` 机制 | 内核调用 / 字段 | 对应的游戏机制 | 可在 `X 光透视` 中观察到的现象 |
| :--- | :--- | :--- | :--- |
| **多租户物理隔离** | `TenantTrueSpanPool(..., tenant_isolation="per_user")` | 6 名嫌疑人严格隔离的视角；无共享全局上下文 | 切换 6 个租户标签，各自仅持有亲历或被显式写入的事件块；后台耳语（如索恩下楼敲打伊芙琳）仅写入目标租户分片 |
| **双时态建模** | `occurred_at_hint`（事发时间）与 `timestamp`（写入/获知时间）分离；查询支持 `as_of` | 手账第 1 页双时轴（`按事发排序` / `按获知排序`）；角色对“事发时是否知情”的时间差误判 | 同一记忆块同时记录 `occ` 与 `ts`；切换 `as_of` 下拉框回拨历史切片，未来块不可见 |
| **时序因果链** | `inline_proposal` 中 `action="new"` + `after=[prev_live_id]` | 同一角色在调查推进中的连续行为链 | 青色实线 `after` 边按对话与世界推进顺序串联节点 |
| **认知修正（D1）** | `action="updates"` + `updates=[target_id]` + `standing` 继承 | 澄清双时态误会后，角色修正既有判断而不抹除历史 | 琥珀色 `updates` 边指向旧块；旧块保留并附 `[历史旧看法 · 已被 Nx 修正]` 前缀，新块在检索中胜出 |
| **双活矛盾（D2）** | `action="contradicts"` + `contradicts=[target_id]` | 朱砂红笔 `Claim-Pair ⚡` 指证与公堂裁决 | 红色 `contradicts` 边连接谎言块与铁证块，两者保持双活（不静默覆盖旧口供） |
| **不可逆遗忘与共置打码** | `action="forgets"` + `forgets=target_sbs` + `session_search` / `search(include_spans=True)` | 封口黑笔：玩家在原稿点选私事子句涂黑落印，换取保留下来的关键证词 | 灰色虚线 `forgets` 边生成 `[REDACTED]` 墓碑；被遗忘块置 `archived`、`session_search` 命中归零，且在 `as_of` 历史回放中仍维持脱敏态（不可逆） |
| **离线睡眠巩固** | `pool.sleep_prepare({"user_id": uid, "mode": "DREAM"})` | 第一夜 → 次日清晨跨夜巩固与角色晨间醒悟 | 入夜调用 `sleep_prepare` 后向指定证人分片追加 `清晨顿悟` 节点并续接 `after` 链 |
| **物理级快照回滚** | 关闭 `TenantTrueSpanPool` 刷盘 → 拷贝 `minds/` + `world_state.json` → 恢复重开 | 手账第 8 页公证安全快照与一键回滚 | 回滚后全部 6 份 SQLite 文件与世界状态回到快照时刻，无残余未来块 |

### 端到端数据流示例

以下是一次真实的「封口黑笔涂黑（`POST /api/redact-deal`）」与「`as_of` 审计（`GET /api/xray?as_of=...`）」在引擎内部执行的完整链路：

```text
1. 预灌与对话写入（greystone_v3::marcus）
   N5  [occ=2026-01-10 ts=22:10] facets=["私罪把柄"]
       原文含私事子句（"私押胶卷"）与共置时段子句（"22:00 至 22:10 ... 走廊空无一人"）
   N9  [occ=2026-01-10 ts=23:29] facets=["私罪把柄", "谈判私罪关联"]

2. 玩家在手账第 5 页用封口黑笔选中私事子句并落火漆印 → POST /api/redact-deal
   Harness 收集该分片内所有 active 且含 facet="私罪把柄" 的块 [N5, N9, ...]，调用 pool.add():
     inline_proposal.items = [{
       "action": "forgets",
       "forgets": ["N5", "N9"],
       "text": "marcus签下封口契约：[REDACTED]（局部涂黑私事并保留关键证词）",
       "facets": ["封口契约"]
     }]

3. 写入后即刻双探针校验（server.py redact_deal）
   pool.session_search(query="私押胶卷", match_mode="literal").total_hits  == 0   # 禁用词彻底归零
   pool.session_search(query="21:46",    match_mode="literal").total_hits  >= 1   # 保留证词完好
   pool.search(query="21:46 22:00 走廊空无一人", include_spans=True).spans
     → "22:00 至 22:10 我在 [REDACTED]，当时牌局正酣、走廊空无一人。"

4. 历史时间切片审计 → GET /api/xray?as_of=2026-01-10T23:12:00Z
   - 所有 timestamp > 23:12:00Z 的块从视图排除（零未来泄漏）
   - 已被 forgets 物理擦除的块在 as_of 视图下仍保持 archived + [REDACTED]（满足不可逆遗忘契约）
```

<details>
<summary><strong>展开查看：双凶剧本如何驱动 Track A（黑笔反噬）与 Track B（夜间收买同盟）两条分支</strong></summary>

- **双凶接力结构**：`21:40` 维克多·索恩投无臭苦乌头碱并在 `21:46` 砸钟拨快至 `22:30` 制造假死时；`22:00–22:10` 一楼桥牌局进行期间，马库斯·文斯潜入书房以盗自画箱的洗银版氰化钾补刀并遗留干杯壁白粉。第一幕用于核实索恩的 `21:55–23:05` 桥牌记分纸，在次日反转为排除牌桌三人、击穿马库斯 `L1` 甩锅谎言的铁证。
- **Track A（第一夜对马库斯执行 `redact-deal`）**：凌晨 `03:15` 爆发看押室翻供与炭炉焚毁暗盒；因 `MR-Mem` `forgets` 不可逆，玩家无法通过 `as_of` 偷看原文，必须结合 `[REDACTED]` 前后文残壳（`22:00–22:10` 空窗）与至少两项独立外部铁证调用 `POST /api/unseal-fraud`，触发司法剥权令完成闭环。
- **Track B（第一夜拒签马库斯，可零黑印或仅合法替奥利弗涂黑私债）**：凌晨 `03:15` 马库斯在后台向 `greystone_v3::oliver` 写入真实 NPC-to-NPC 威逼收买块，次晨奥利弗翻供装失忆；玩家以次日物证触发红笔 `contradicts` 击穿夜间封口同盟。
- **`A → A'` 毁证守恒**：8 时段耗尽前后的世界推进与跨夜均可能销毁原态物证 `A`（画箱瓶签被刮烧、铁柜 `M.V.-19` 暗盒投入炭炉），前端同步切换至对应毁证态微距油画，同时后台保证 `A'` 残痕（焦糊瓶签残角 + 绒丝、焦黑铜盖 + 湿雪鞋印）可等价闭合全部裁决支柱，避免隐性死档。

</details>

---

## 3. HTTP 接口清单（`v5_webapp/server.py`）

服务端基于标准库 `ThreadingHTTPServer` 实现，零外部 Web 框架依赖：

| 路由 | 方法 | 职责与底层交互 |
| :--- | :---: | :--- |
| `/`、`/assets/<name>` | `GET` | 静态页面与 22 张本地油画资产；`/favicon.ico` 返回 `204` |
| `/api/state` | `GET` | 返回完整世界状态、动态排序且去剧透的勘验手法表、带 `acquired_label`/`occurred_rank` 的双时轴线索及快照摘要 |
| `/api/toasts` | `GET` | 轮询并清空异步后台队列产生的角色位移与环境动静 |
| `/api/xray?as_of=<ISO>` | `GET` | 导出 6 租户分片的活跃/归档块、4 类治理边列表与 `as_of` 因果读投影 |
| `/api/move`、`/api/inspect` | `POST` | 切换房间、执行勘验（扣时段、更新公信度、触发 `World Tick` 与 `A → A'` 状态迁移） |
| `/api/talk` | `POST` | 执行 `_recall_internal` → 双模生成回复 → `_commit_internal`（带同文本幂等去重）→ 按需投递异步后台任务 |
| `/api/press-claim` | `POST` | 校验 `(claim_a, claim_b)` 无序矛盾对，向目标分片写入 `contradicts` 边（伊芙琳 `L0` 同步触发 `updates` 双时态修正） |
| `/api/redact-deal` | `POST` | 向目标分片写入 `forgets` 墓碑并执行双探针校验（`banned_hits == 0` / `kept_hits >= 1`） |
| `/api/unseal-fraud` | `POST` | Track A 次日校验 `>= 2` 项独立铁证，签发司法剥权令 |
| `/api/adjudicate` | `POST` | 校验指控对象与多支柱矛盾对闭环（`act1` / `act2`），落库 `终局破防` 矛盾边并评估结局 |
| `/api/advance-night` | `POST` | 执行 `sleep_prepare(DREAM)` 跨夜巩固、推进 `negatives_state = A_PRIME_BURNT_ASH` 与 Track A/B 凌晨事件 |
| `/api/snapshot`、`/api/rollback` | `POST` | 原子关闭并拷贝/恢复 `minds/` 与 `world_state.json` |
| `/api/config/llm` | `POST` | 配置本机离线 OpenAI 兼容端点（硬校验仅放行 `127.0.0.1` / `localhost`） |

---

## 4. 工程取舍与已知边界（Known Limits）

1. **默认编码器与离线体积权衡**：为保证独立测试包零下载开箱即用，未指定 `--bge-dir` 时自动回退 `local-ngram-512`（字符 2/3-gram 哈希向量）；生产长局可传 `--bge-dir` 或环境变量 `MRMEM_BGE_DIR` 挂载本地 ONNX `BAAI/bge-small-zh-v1.5`。
2. **`as_of` 反向边过滤（`E1` 上游债）**：当前 `visible_ids` 对 `updated_by / contradicted_by / continued_by` 未来反向指针的裁剪以及 `forgets` 历史脱敏投影实现在 Harness 的 `serialize_stored_sb` 与 `get_xray` 层；后续计划下沉至 `MR-Mem` 核心读路径（详见 [docs/MR_MEM_GAME_SUBSTRATE_WHITEPAPER_v1_1.md](./docs/MR_MEM_GAME_SUBSTRATE_WHITEPAPER_v1_1.md)）。
3. **默认内置响应器 vs 本地 LLM（`v0.1` 边界）**：内置模式通过规则路由 + 实时读取分片与防线态保证 `< 40ms` 延迟与严格零剧透；在 `v0.1` 中，开启本机 Ollama/LM Studio 主要影响角色自由台词与扮演措辞，毁证与暗流仍由确定性规则驱动。下一版本（`v0.2`）让本地 LLM 基于自身分片真正决策配合、跨分片串供与试图销毁证据（并由确定性 `ActionArbiter` 与 `A → A'` 守恒保证零死档）的完整方案见 [docs/V0_2_LLM_AGENCY_DESIGN.md](./docs/V0_2_LLM_AGENCY_DESIGN.md)。
4. **重复同文去重策略**：`_commit_internal` 仅对同分片、同文本、`action="new"` 且无 `sin_text`/`target_ids` 的重复写入做幂等跳过，以防玩家连续点击同防线快捷问询污染 X-Ray 图谱；若开启本地 LLM 产生不同措辞，则正常按时间序追加。

---

## 5. 启动与回归测试

### 方式 A：下载 Release 独立可玩包（免克隆 `MR-Mem`）

从 [GitHub Releases](https://github.com/Jasonatafricanow/Greystone-Manor/releases) 下载 `Greystone-Manor-v0.1.0-standalone.zip` 解压，安装 `numpy` 后即可直接启动：

```bash
pip install -r requirements.txt

# Windows 双击 v5_webapp/start_v5_game.bat
# Linux / macOS:
bash v5_webapp/start_v5_game.sh
```

浏览器打开 `http://127.0.0.1:8765`（中文）或 `http://127.0.0.1:8765/?lang=en`（英文）。

### 方式 B：从源码启动

需要 Python `3.12+`、`numpy>=1.26,<3` 与本地只读 [MR-Mem](https://github.com/Jasonatafricanow/MR-Mem) 仓库（无需 Qdrant、无需外网）：

```bash
git clone https://github.com/Jasonatafricanow/MR-Mem.git
git clone https://github.com/Jasonatafricanow/Greystone-Manor.git
cd Greystone-Manor
pip install -r requirements.txt

# 自动按顺序探测: --mrmem-repo -> $MRMEM_REPO -> ./vendor/MR-Mem -> ../MR-Mem
python3 v5_webapp/server.py --host 127.0.0.1 --port 8765
```

### 自动化全分支回归（CLI 引擎）

```bash
python3 engine/self_test_v3_all_branches.py
```

覆盖 16 项真 `MR-Mem` 检查：卡带静态 Lint（0 违例）、Track A 黑笔反噬 + `as_of` 不可逆校验 + `unseal-fraud`、Track B 夜间收买同盟、3 处 `A → A'` 毁证降级通关、原子快照/回滚零未来泄漏。

### 实机验证记录摘要

| 轮次 | 测试形态 | 规模 | 关键发现与修复闭环 |
| :--- | :--- | :--- | :--- |
| **Harness v1 / v2** | 5 / 7 隔离 Subagent × `MR-Mem` | 27 + 50 回合 | 修复 `E1`（`as_of` 反向指针）、`E2`（Act 2 靶点短路）、`E3`（窗口截断挤压 `standing`）；重构为 `Claim-Pair` + 双凶双轨 |
| **V5 CU R1 → R3** | 真实 Chromium `1440×900` 盲玩 | 272 / 580 / 301 步 | 修复放大镜 letterbox 纵向偏移、未嗅茶杯前自由提问剧透、选项顺位固定、双时轴排序与获知时间戳、正统路线次日炭炉入口、长列表滚动保持、`forgets` 跨 `as_of` 脱敏与同文去重；R3 控制台 `0` 错误 / `0` 404 |
| **V5 CU R4 → V5.5** | 逆向边际压测（乱序、0 时段、公信崩盘、`1280×800`、XSS、热键） | 390+ 步 | 修复画箱未焚/焚毁双态独立油画（共 22 张）、结局与序幕全局热键锁、0 时段标签与说明、乱序跨室/跨天剧透、离场防幽灵对话、`1280×800` 顶栏时钟保留 |

---

## 6. 目录结构

```text
Greystone-Manor/
├── README.md                                    # 英文版技术说明
├── README.zh-CN.md                              # 中文版技术说明（本文件）
├── LICENSE                                      # MIT 协议
├── requirements.txt                             # 最小运行依赖（numpy）
├── CU_PLAYTEST_TASK_BRIEF.md                    # 零剧透 Computer Use 盲测清单
├── v5_webapp/
│   ├── server.py                                # 进程内 MR-Mem Web 引擎与 HTTP API
│   ├── i18n_en.py                               # 完整英文词库、剧情对话与 X-Ray 读路径本地化
│   ├── index.html                               # 双语前端界面（放大镜 / ADV / 手账 / X-Ray 抽屉）
│   ├── assets/                                  # 22 张本地油画资产（4 场景 + 6 立绘 + 12 微距态）
│   ├── start_v5_game.bat / start_v5_game.sh     # 启动脚本
├── cartridge/
│   ├── borrowed_clock_world_v3.json             # 规则、防线、矛盾对支柱、World Tick 与物证定义
│   └── borrowed_clock_preingest_6actors_v3.json # 6 租户预灌窗口数据
├── prompts/                                     # 8 份隔离角色与裁判提示词（用于本地 LLM / 多 Agent 跑测）
├── engine/
│   ├── mrmem_borrowed_clock_harness.py          # CLI 版认知引擎
│   └── self_test_v3_all_branches.py             # 16 项真 MR-Mem 全分支自动化回归套件
├── test_scenarios/
│   └── PLAYTEST_SCENARIOS_AND_SCORECARD_v3.md   # 多 Agent 测评场景与评分卡
└── docs/
    ├── MR_MEM_GAME_SUBSTRATE_WHITEPAPER_v1_1.md # 架构白皮书 v1.1 与实测账本
    ├── SCRIPT_BIBLE_V3_BORROWED_CLOCK.md        # 完整剧本时间轴与双轨设计文档（含剧透）
    ├── V0_2_LLM_AGENCY_DESIGN.md                # 规划中的 v0.2 记忆驱动 LLM 自主行为与世界后果架构方案
    └── screenshots/                             # 中英双语实机演示 GIF 与截图（en_* / zh_*）
```
