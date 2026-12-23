**中文** | [English](./README.md)

# Greystone Manor (`v5`) — `MR-Mem` 认知游戏基座参考实现

**一款纯本地可玩的本格推理游戏（《灰石庄园：五日暴雪夜》）：6 名嫌疑人物理隔离、零共享上下文，每一句口供、谎言指证、认知修正与不可逆黑笔涂黑，全部实时运行在真实 [`MR-Mem`](https://github.com/Jasonatafricanow/MR-Mem) 记忆原语之上。**

### 实机演示（`forgets` 涂黑 + `[REDACTED]` + `as_of` 时间轴回溯）

![实机演示：封口黑笔涂黑证词 -> 落火漆印 -> 右侧 MR-Mem X-Ray 实时弹出 forgets / [REDACTED] 并拖动 as_of 时间轴](./docs/screenshots/zh_demo_redaction_xray.gif)
*17 秒实机录屏：封口黑笔涂黑马库斯私事 → 落黄铜火漆印 → 右侧 `MR-Mem X-Ray` 实时弹出灰色虚线 `forgets` 边与 `[REDACTED]` 墓碑（`greystone_v3::marcus`）→ 拖动 `as_of` 时间轴回溯（未来块 `N8–N10` 消失、零未来泄漏，而被涂黑的 `N5` 仍维持永久 `[REDACTED]`）。*

| ADV 审讯与实时 `MR-Mem X-Ray` 抽屉 | 2.25× 光学放大镜微距勘验 |
| :---: | :---: |
| ![ADV 审讯与实时 MR-Mem X-Ray 抽屉](./docs/screenshots/zh_adv_xray.jpg) | ![2.25x 光学放大镜](./docs/screenshots/zh_magnifier.jpg) |
| **三笔手账：朱砂红笔 `Claim-Pair` 指证** | **封口黑笔共置涂黑（`forgets`）与火漆印** |
| ![三笔手账红笔矛盾指证](./docs/screenshots/zh_folio_redpen.jpg) | ![封口黑笔涂黑与火漆印](./docs/screenshots/zh_folio_redact.jpg) |

---

## 为什么做这个参考实现（纯 Prompt 扮演 vs 认知记忆引擎）

大多数“AI 推理游戏”把整个剧本塞进一段超长系统 Prompt，祈祷模型不要串台剧透或自相矛盾。**Greystone Manor** 验证了一个具体工程假设：**当游戏角色的认知由多租户、双时态、可治理的本地 SQLite 记忆运行时（`MR-Mem` `TenantTrueSpanPool`, `v0.4.6+`）托管时，核心推理玩法可以直接映射到记忆原语本身。**

| 脆弱的纯 Prompt AI 扮演 | Greystone Manor + `MR-Mem`（`v0.4.6+`） | 可观测验证点 |
| :--- | :--- | :--- |
| **NPC 频繁剧透自己没见过的线索** | **6 个物理隔离 SQLite 租户分片**（`per_user`），角色间零共享全局上下文。 | `X 光透视` 抽屉实时切换 6 分片 |
| **事发时间与获知时间糊成一团** | **双时态建模**（`occurred_at_hint` vs `timestamp` + `as_of` 切片）驱动手账双时轴与时间差误判。 | 拖动 `as_of` 历史时间切片 |
| **拆穿谎言要么覆盖旧口供、要么失忆** | **双活 `contradicts` + `updates` 治理边**：谎言与铁证并存（`Claim-Pair`），旧判断可追溯不抹除。 | 红色矛盾边 & 琥珀色修正边 |
| **所谓的“遗忘”靠提示词很容易被套出来** | **不可逆 `forgets` + 共置 `[REDACTED]` 脱敏**：涂黑词在 `session_search` 字面命中归零，回拨 `as_of` 仍保持脱敏。 | `POST /api/redact-deal` 双探针即刻校验 |
| **强依赖付费云端 API 且延迟高** | **100% 本地离线、`< 40ms` 内置状态感知引擎**（可选挂本机 `127.0.0.1` Ollama/LM Studio），中英双语免重置实时切换。 | Release 独立可玩包 + 16 项真 `MR-Mem` 回归 |

---

## 30 秒开玩

### 方式 A：下载 Release 独立可玩包（免克隆 `MR-Mem`）

从 [GitHub Releases](https://github.com/Jasonatafricanow/Greystone-Manor/releases) 下载 `Greystone-Manor-v0.1.0-standalone.zip` 解压后启动：

```bash
pip install -r requirements.txt

# Windows 双击 v5_webapp/start_v5_game.bat
# Linux / macOS:
bash v5_webapp/start_v5_game.sh
```

浏览器打开 `http://127.0.0.1:8765`（中文）或 `http://127.0.0.1:8765/?lang=en`（英文），游戏内随时无损切换双语。

### 方式 B：从源码运行与 16 项全分支回归

需要 Python `3.12+`、`numpy>=1.26,<3` 与本地只读 [MR-Mem](https://github.com/Jasonatafricanow/MR-Mem) 仓库（无需 Qdrant、无需外网）：

```bash
git clone https://github.com/Jasonatafricanow/MR-Mem.git
git clone https://github.com/Jasonatafricanow/Greystone-Manor.git
cd Greystone-Manor
pip install -r requirements.txt

python3 v5_webapp/server.py --host 127.0.0.1 --port 8765   # 自动探测 ../MR-Mem
python3 engine/self_test_v3_all_branches.py                # 16 项真 MR-Mem 分支与回滚回归
```

---

## 在 `MR-Mem X-Ray` 里你能亲眼看到什么

- **四色治理拓扑**：青色 `after` 时序链、琥珀色 `updates` 认知修正、红色双活 `contradicts` 矛盾对、灰色虚线不可逆 `forgets` 涂黑墓碑。
- **双轨真实分支**：第一夜替马库斯落黑印（Track A）触发不可逆涂黑反噬；拒签（Track B）触发跨夜 `sleep_prepare(DREAM)` 与马库斯向奥利弗分片写入真实威逼块。
- **`A → A'` 毁证守恒与原子快照回滚**：即便物证在跨夜被烧毁，残痕 `A'` 仍可等价闭合裁决支柱（零死档）；手账第 8 页快照原子刷盘/恢复全部 6 份 SQLite 分片与 `world_state.json`。

---

## 坦诚边界（`v0.1`）与技术文档

在 `v0.1` 中，挂载本机 `127.0.0.1` Ollama / LM Studio 主要驱动 1920 年代角色自由台词措辞，毁证与暗流仍由确定性规则控制（完全由记忆驱动的 LLM 自主行为设计在 `v0.2` 方案中）。默认启动使用零下载 `local-ngram-512`（可传 `--bge-dir` 挂载本地 ONNX BGE 模型）。

| 文档 | 内容 |
| :--- | :--- |
| [docs/TECHNICAL_REFERENCE.md](docs/TECHNICAL_REFERENCE.md) | 完整 Mermaid 架构、8 类记忆原语映射表、端到端 `forgets`/`as_of` 执行链路、14 个 HTTP 接口清单、工程取舍、1,500+ 步 CU 盲测台账与目录结构 |
| [docs/MR_MEM_GAME_SUBSTRATE_WHITEPAPER_v1_1.md](docs/MR_MEM_GAME_SUBSTRATE_WHITEPAPER_v1_1.md) | 架构白皮书 v1.1 与实测账本 |
| [docs/V0_2_LLM_AGENCY_DESIGN.md](docs/V0_2_LLM_AGENCY_DESIGN.md) | 规划中的 `v0.2` 记忆驱动 NPC 自主决策与 `ActionArbiter` 方案 |
| [docs/SCRIPT_BIBLE_V3_BORROWED_CLOCK.md](docs/SCRIPT_BIBLE_V3_BORROWED_CLOCK.md) | 完整双轨剧本时间轴（含剧透） |
| [CU_PLAYTEST_TASK_BRIEF.md](CU_PLAYTEST_TASK_BRIEF.md) | 零剧透 Computer Use 盲测清单 |

MIT 许可 — 见 [LICENSE](LICENSE)。
