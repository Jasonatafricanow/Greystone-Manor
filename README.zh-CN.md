**中文** | [English](./README.md)

# Greystone Manor (`v0.2`) — `Mind-Runtime` (`MR`) + `MR-Mem` 认知游戏基座

**一款纯本地可玩的本格推理游戏（《灰石庄园：五日暴雪夜》）：6 名嫌疑人物理隔离、零共享上下文，每一句口供、谎言指证、不可逆黑笔涂黑、步进情绪演化与受目击阻拦的隐秘毁证意图，全部实时运行在进程内真实 [`MR-Mem`](https://github.com/Jasonatafricanow/MR-Mem) + [`Mind-Runtime`](https://github.com/Jasonatafricanow/Mind-Runtime) 原语之上。**

### 实机演示（`forgets` 涂黑 + `[REDACTED]` + `as_of` 时间轴回溯）

![实机演示：封口黑笔涂黑证词 -> 落火漆印 -> 右侧 MR-Mem X-Ray 实时弹出 forgets / [REDACTED] 并拖动 as_of 时间轴](./docs/screenshots/zh_demo_redaction_xray.gif)
*17 秒实机录屏：封口黑笔涂黑马库斯私事 → 落黄铜火漆印 → 右侧 `MR-Mem X-Ray` 实时弹出灰色虚线 `forgets` 边与 `[REDACTED]` 墓碑（`greystone_v3::marcus`）→ 拖动 `as_of` 时间轴回溯（未来块 `N8–N10` 消失、零未来泄漏，而被涂黑的 `N5` 仍维持永久 `[REDACTED]`）。*

### 双页签 `MR` 情绪与意图实时透视仪（`v0.2`）

![双页签 X-Ray：Mind-Runtime 快慢态情绪、稳态门控 H6 与意图生命周期](./docs/screenshots/zh_mr_xray.jpg)
*右侧 `MR 情绪与意图` 实时监控（`greystone_marcus`）：大厅内试探画箱触发 `tamper_cloakroom_trunk`，因林登在场落入可重估 `deferred(witness_present)`；林登步入地下酒窖后，由 `ON_CONTEXT_CHANGE` 自动唤醒完成 `deferred → candidate → allowed → completed(tamper_a_prime_executed)`。*

| ADV 审讯与实时 `MR-Mem X-Ray` 抽屉 | 2.25× 光学放大镜微距勘验 |
| :---: | :---: |
| ![ADV 审讯与实时 MR-Mem X-Ray 抽屉](./docs/screenshots/zh_adv_xray.jpg) | ![2.25x 光学放大镜](./docs/screenshots/zh_magnifier.jpg) |
| **三笔手账：朱砂红笔 `Claim-Pair` 指证** | **封口黑笔共置涂黑（`forgets`）与火漆印** |
| ![三笔手账红笔矛盾指证](./docs/screenshots/zh_folio_redpen.jpg) | ![封口黑笔涂黑与火漆印](./docs/screenshots/zh_folio_redact.jpg) |

---

## 为什么做这个参考实现（纯 Prompt 扮演 vs 记忆 + 心智双运行时）

大多数“AI 推理游戏”把整个剧本塞进一段系统 Prompt，祈祷模型不要串台或崩人设。**Greystone Manor (`v0.2`)** 在进程内只读挂载了两套本地引擎——**`MR-Mem`（`TenantTrueSpanPool`, `v0.4.6+`）** 托管多租户双时态记忆，**`Mind-Runtime`（`MR-Core`）** 托管步进情绪、稳态门控与可重估意图——并由确定性 **`ActionArbiter`** 裁决全部世界后果：

| 脆弱的纯 Prompt AI 扮演 | Greystone Manor `v0.2`（`MR` + `MR-Mem`） | 可观测验证点 |
| :--- | :--- | :--- |
| **NPC 频繁剧透自己没见过的线索** | **6 个物理隔离 SQLite 租户分片**（`per_user`），角色间零共享全局上下文。 | `X 光透视 → MR-Mem 记忆分片` 实时切 6 分片 |
| **空口奉承就能套出核心立场** | **`SalienceThresholdPolicy`（`H6` 门控）**：无实证奉承只产生 `FAST_ONLY`/`REJECT`，绝不改动慢态 `player_trust`。 | `CHECK 03`（6 角色 60 轮空口奉承 → `0` 次慢态变更） |
| **事发时间与获知时间糊成一团** | **双时态记忆**（`occurred_at_hint` vs `timestamp` + `as_of`）+ **行动步进虚拟时钟 `GameClock`**（空闲零墙钟衰减）。 | 拖动 `as_of` 滑块；空等时情绪漂移严格为 `0.0` |
| **拆穿谎言要么覆盖旧口供、要么失忆** | **双活 `contradicts` + `updates` 治理边**：谎言与铁证并存（`Claim-Pair`），旧判断可追溯不抹除。 | 红色矛盾边 & 琥珀色修正边 |
| **所谓的“遗忘”靠提示词很容易套出来** | **不可逆 `forgets` + `[REDACTED]`**：字面检索归零、回拨 `as_of` 仍脱敏，且真实切断马库斯胁迫奥利弗的把柄（`leverage_redacted_refused`）。 | `/api/redact-deal` 双探针 + `CHECK 05` |
| **毁证和串供靠固定回合硬编码** | **可重估 `IntentEngine` + `ActionArbiter`**：林登在场时毁证转 `DEFERRED`，离房由 `ON_CONTEXT_CHANGE` 唤醒，死守大厅则由 `IntentScheduler.tick()` 到期 `EXPIRED`。 | `X 光透视 → MR 情绪与意图` 实时状态链 |
| **强依赖付费云端 API** | **100% 本地离线（`paid_api: forbidden`）**，`< 40ms` 离线单步；可选挂本机 `127.0.0.1` Ollama/LM Studio，幻觉 SB 0 重试降级 `TYPED_MAPPING`。 | Release 独立包 + `16` 项 v3 + `9` 项 v0.2 回归 |

---

## 30 秒开玩

### 方式 A：下载 Release 独立可玩包（免克隆上游仓库）

从 [GitHub Releases](https://github.com/Jasonatafricanow/Greystone-Manor/releases) 下载 `Greystone-Manor-v0.2.0-standalone.zip`（已内置只读 `vendor/MR-Mem` + `vendor/Mind-Runtime`），解压后启动：

```bash
pip install -r requirements.txt

# Windows 双击 v5_webapp/start_v5_game.bat
# Linux / macOS:
bash v5_webapp/start_v5_game.sh
```

浏览器打开 `http://127.0.0.1:8765`（中文）或 `http://127.0.0.1:8765/?lang=en`（英文），游戏内随时无损切换双语。

### 方式 B：从源码运行与双套件回归验证

需要 Python `3.12+`、`numpy>=1.26,<3` 与本地只读 [MR-Mem](https://github.com/Jasonatafricanow/MR-Mem)、[Mind-Runtime](https://github.com/Jasonatafricanow/Mind-Runtime) 仓库（无需 Qdrant、无需外网）：

```bash
git clone https://github.com/Jasonatafricanow/MR-Mem.git
git clone https://github.com/Jasonatafricanow/Mind-Runtime.git
git clone https://github.com/Jasonatafricanow/Greystone-Manor.git
cd Greystone-Manor
pip install -r requirements.txt

python3 v5_webapp/server.py --host 127.0.0.1 --port 8765   # 自动探测 ../MR-Mem 与 ../Mind-Runtime
python3 engine/self_test_v3_all_branches.py                # 16 项真 MR-Mem 分支与回滚回归
python3 engine/test_v02_mr_agency.py                       # 9 项真 MR + MR-Mem 对抗不变量验证
```

---

## 在双页签 `X-Ray` 里你能亲眼看到什么

- **Tab 1 — `MR-Mem 记忆分片`**：四色治理拓扑（`after` 时序链、`updates` 认知修正、双活 `contradicts` 矛盾对、灰色虚线不可逆 `forgets` 涂黑墓碑）+ 可拖动 `as_of` 双时态时间轴。
- **Tab 2 — `MR 情绪与意图`（严格只读）**：角色固定性格 `BehavioralDisposition`、快态（`ContinuousReturnToBaseline`）与慢态（`Accumulator` / `EventOnly`）实时仪表、`Appraisal` 路由与降级标牌、`Homeostasis` 门控判决（`FAST_ONLY` / `SLOW_ACCEPT` / `REJECT`），以及锚定 `MR-Mem` `cited_sb_ids` 的完整意图生命周期链路。
- **崩溃安全快照与回滚**：手账第 8 页快照将 `world_state.json`、`mr_state.json` 与全部 6 份 WAL SQLite 分片写入暂存目录并生成 SHA-256 `manifest.json` 原子切换，通过单调 `state_epoch` 拦截回滚前在途 `_bg_worker` 脏写，并跨池缓存只读编码器（Windows NTFS 实测基线 `~49ms`、10× 分片扩容 `~53ms`）。

---

## 坦诚边界（`v0.2`）与技术文档

- **本机 LLM 模式（仅限 `127.0.0.1`）**：可选挂载 Ollama / LM Studio 驱动自由对话（经 `DeterministicExpressionGuardChain` 时代防泄漏拦截）、歧义门控 `AppraisalPath.LLM`（经上游 `SemanticAppraisalProducer` 校验 `trusted_evidence_pool`，幻觉 SB 引用 0 重试单次降级为确定性 `TYPED_MAPPING`）及隐秘意图台词润色。
- **可解性与编码器**：两幕硬可解性与角色性格参数结构性解耦（纯物证可解内核 + `A → A'` 守恒，`BehavioralDisposition` 四角点 + 20 组扰动 `24/24` 通关）。默认启动使用零下载 `local-ngram-512`（可传 `--bge-dir` 挂载本地 ONNX BGE 模型）。

| 文档 | 内容 |
| :--- | :--- |
| [docs/V0_2_LLM_AGENCY_DESIGN.md](docs/V0_2_LLM_AGENCY_DESIGN.md) | `v0.2` 进程内 `Mind-Runtime` + `MR-Mem` + `ActionArbiter` 架构、幻觉降级、长期 `DEFERRED` 清理、代际围栏快照与参数不变性规范 |
| [docs/TECHNICAL_REFERENCE.md](docs/TECHNICAL_REFERENCE.md) | 完整 Mermaid 架构、8 类记忆原语映射表、端到端 `forgets`/`as_of` 执行链路、14 个 HTTP 接口清单、工程取舍、1,500+ 步 CU 盲测台账与目录结构 |
| [docs/MR_MEM_GAME_SUBSTRATE_WHITEPAPER_v1_1.md](docs/MR_MEM_GAME_SUBSTRATE_WHITEPAPER_v1_1.md) | 架构白皮书 v1.1 与实测账本 |
| [docs/SCRIPT_BIBLE_V3_BORROWED_CLOCK.md](docs/SCRIPT_BIBLE_V3_BORROWED_CLOCK.md) | 完整双轨剧本时间轴（含剧透） |
| [CU_PLAYTEST_TASK_BRIEF.md](CU_PLAYTEST_TASK_BRIEF.md) | 零剧透 Computer Use 盲测清单 |

MIT 许可 — 见 [LICENSE](LICENSE)。
