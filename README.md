# RexForge — 开源多 Agent 自主硬件研发与 V&V 闭环平台

> *Open-Source Multi-Agent Autonomous Hardware Engineering & Verification/Validation (V&V) Platform — Powered by `build123d`, `OpenFOAM 1912`, `Gmsh 4.12`, `CalculiX 2.21`, `PyVista`, `FastAPI`, and `React / Three.js`.*

**RexForge** 是一套从零构建、100% 开源、物理可验证的多智能体（Multi-Agent）自主硬件工程闭环框架。平台内置**防作弊 V&V 契约引擎**（基于 SHA-256 `cad_hash` 锁自动作废过期 CAD 上的仿真结果，严格执行“执行者”与“审查者”权限隔离）与**可追溯决策树（Decision Tree）**，完整复现并工程化落地了“5 个 AI Agent 无人值守迭代设计液体火箭发动机”的核心范式。

本仓库包含两套经 5 个每轮重置上下文（Fresh Context）的独立 AI Agent 自主迭代并由开源物理求解器端到端验证的液体火箭发动机案例：

1. **🌟 Astra-25 — 25 kN 液氧/液甲烷（LOX / LCH₄）闭式膨胀循环发动机（学术理论与多物理场虚拟仿真）**：
   - 自主选型 **LOX/LCH₄ + 闭式膨胀循环（Closed Expander Cycle）+ Rao 80% 抛物线钟形喷管 + 108 通道 CuCrZr/Inconel 718 逆流再生冷却**，历经 `Iter 1 (CONCEPT · 19/28)` → **`Iter 2 (PDR → CDR · 28/28 PASS)`**（锁定 `cad_hash = 3a2b918118024880`）。
2. **🚀 Rex 5 kN — 5 kN 挤压式乙醇 / 氧化亚氮（Ethanol / N₂O）热沉发动机**：
   - 历经 3 轮真实多学科迭代：`V1 (CONCEPT · 17/32 PASS)` → `V2 (PDR · 30/32 PASS)` → **`V3 (32/32 PASS)`**（锁定 `cad_hash = a0b966a31ae582fb`）。

> **学术仿真声明**：`Astra-25` 及平台内仿真模型基于经典火箭推进教材（Sutton / Huzel & Huang）构建，仅用于理论循环建模、数值多物理场仿真验证与系统工程教学演示。

---

## 🌟 案例一：Astra-25（25 kN LOX/LCH₄ 闭式膨胀循环 · `CDR` · 28/28 全部通过）

![Astra-25 8 部件闭式膨胀循环虚拟 3D 爆炸拆解视图](docs/media_astra/render_exploded.png)

| 工程领域 *(Domain)* | 开源求解器 / 工具链 *(Toolchain)* | Iter 2 实测结果 *(CDR Verified)* | 需求契约 *(Requirement)* |
| :--- | :--- | :--- | :--- |
| **闭式膨胀循环功率闭合**<br>*Closed Expander Power Balance* | 0D/1D 超临界甲烷循环求解器 (`cycle_1d.py`) | 涡轮 **`210.51 kW`** vs 两泵 **`147.17 kW`**，**功率裕度 `1.430×`**，吸热 `2.262 MW`，海平面 **`Isp = 295.91 s`** | 功率裕度 `>= 1.10`、`Isp >= 290 s`、室压 `4.0–8.5 MPa` |
| **Rao 80% 钟形喷管超声速 CFD**<br>*Supersonic Rao Bell & Plume CFD* | OpenFOAM 1912 `rhoPimpleFoam`（喉部加密 + TVD `vanLeer`） | 推力 **`25,311.6 N`**、出口 **`Me = 3.149`**（与 1D 偏差 0.66%）、质量守恒误差 **`1.35%`**、**5 处马赫激波峰** | `24–26 kN`、误差 `<= 6%`、无内流分离、`>= 2` 激波环 |
| **稳态再生冷却热-结构耦合 FEA**<br>*Steady Regen Thermal & MEOP FEA* | Gmsh 4.12 + CalculiX 2.21 `ccx`（3 层共形网格） | CuCrZr 喉部热壁 **`642.1 K`**、Inconel 外套 **`534.8 K`**、MEOP 安全系数 **`3.37`**、通道肋片 FoS **`19.18`** | 热壁 `<= 850 K`、外套 `<= 650 K`、FoS `>= 2.0 / 1.5` |
| **8 部件虚拟 3D CAD 与通道审查**<br>*8-Part Parametric CAD & Audit* | `build123d` (OpenCASCADE) + Forge 审查 | 布尔干涉 **`0.0 mm³`**、估算干重 **`25.94 kg`**（推重比 ~99）、**7/7 通道几何审查 PASS** | 干涉 `<= 1.0 mm³`、重 `<= 62 kg`、视觉核验 PASS |

| OpenFOAM Rao 80% 钟形喷管与羽流马赫云图 *(Rao Bell CFD)* | CalculiX 稳态逆流再生冷却温度场 *(Steady Regen Thermal FEA)* |
| :---: | :---: |
| ![Astra-25 Mach Diamonds](docs/media_astra/mach_diamonds_rao.png) | ![Astra-25 Thermal FEA](docs/media_astra/astra_fea_thermal_steady.png) |

| 8 部件虚拟 3D 等轴测装配 *(Virtual 3D Isometric)* | 1/2 轴向剖视图 *(CuCrZr Liner + Inconel Jacket Cutaway)* |
| :---: | :---: |
| ![Astra-25 Isometric](docs/media_astra/render_isometric.png) | ![Astra-25 Cutaway](docs/media_astra/render_cutaway.png) |

### Astra-25 CAD 与仿真报告直达 *(Astra-25 Virtual CAD & Simulation Reports)*
- **完整中文仿真与 V&V 验收报告**：[`docs/astra_25kn_simulation_report.md`](docs/astra_25kn_simulation_report.md)
- **自包含离线 3D CAD & 多物理场交互浏览器（下载后本地浏览器双击即开）**：[`docs/astra_25kn_cad_sim_explorer.html`](docs/astra_25kn_cad_sim_explorer.html)
- **完整归档包（3.98 MB，含 8 部件 STEP/STL/GLB、7 张高清图与全部 JSON）**：[`projects/astra_25kn/astra_25kn_sim_and_cad.zip`](projects/astra_25kn/astra_25kn_sim_and_cad.zip)
- **8 部件 STEP 文件目录**：[`projects/astra_25kn/runs/iter_002/cad/step/`](projects/astra_25kn/runs/iter_002/cad/step/) | **整机 GLB**：[`assembly.glb`](projects/astra_25kn/runs/iter_002/cad/glb/assembly.glb)

---

## 🚀 案例二：Rex 5 kN（挤压式乙醇 / N₂O · Iteration 3 · 32/32 全部通过）

![Rex 5kN 7 组件 3D B-Rep 爆炸装配视图](projects/rex_5kn/runs/iter_003/renders/render_exploded.png)

| 工程领域 *(Domain)* | 开源求解器 / 工具链 *(Toolchain)* | 最终实测结果 *(Verified Result)* | 需求契约 *(Requirement)* |
| :--- | :--- | :--- | :--- |
| **超音速推力与尾焰马赫环**<br>*Supersonic Thrust & Mach Diamonds* | OpenFOAM 1912 `rhoPimpleFoam` | 推力 **`5026.6 N`**、出口 `Me = 2.43`、**2 个清晰马赫环**、质量守恒误差 `4.13%` | `4750–5250 N`、`>= 2` 马赫环、误差 `<= 8%` |
| **7 孔同轴喷注器 3D 流场**<br>*7-Element Coaxial Injector CFD* | OpenFOAM 1912 `simpleFoam`（68,136 单元） | 压降刚度 **`19.01% Pc`**、7 孔流量不均匀度 **`3.71%`**（307 步收敛） | 刚度 `14–32% Pc`、不均匀度 `<= 5.0%` |
| **MEOP 静力结构强度**<br>*Structural FEA (1.25× Pc)* | Gmsh 4.12 + CalculiX 2.21 `ccx` | 外壳 FoS **`14.20`**、法兰 **`2.60`**、喷注盘 **`2.10`**、密封面张开 **`0.0069 mm`** | 安全系数 `FoS >= 2.0`、变形 `<= 0.08 mm` |
| **12 秒热沉瞬态传热**<br>*12s Heat-Sink Transient Thermal* | CalculiX 2.21 `*HEAT TRANSFER` (Bartz) | 喉部紫铜 **`909.8 K`**、铝合金外壳 **`393.9 K`**、O 形圈槽 **`426.9 K`** | `<= 920 K` / `<= 430 K` / `<= 460 K` |
| **3D 参数化 CAD 与 DFM / BOM**<br>*Parametric CAD, DFM & Cost* | `build123d` (OpenCASCADE) + Forge 审查 | 布尔干涉 **`0.000 mm³`**、干重 **`17.09 kg`**、**10/10 DFM**、BOM **`$2,483.88`** | 干涉 `<= 0.5 mm³`、重 `<= 24 kg`、成本 `<= $2,500` |

| OpenFOAM 超音速喷管与尾焰马赫环 *(Mach Diamonds)* | OpenFOAM 3D 7 孔同轴喷注器流线 *(3D Streamlines)* |
| :---: | :---: |
| ![Mach Diamonds](projects/rex_5kn/runs/iter_003/cfd_nozzle/mach_diamonds.png) | ![Injector Streamlines](projects/rex_5kn/runs/iter_003/cfd_injector/injector_streamlines.png) |

| CalculiX 1.25× MEOP 静力结构应力云图 *(Structural FEA)* | CalculiX 12 秒瞬态传热温升云图 *(12s Thermal FEA)* |
| :---: | :---: |
| ![Structural FEA](projects/rex_5kn/runs/iter_003/fea/fea_stress_cutaway.png) | ![Thermal FEA](projects/rex_5kn/runs/iter_003/fea/fea_thermal_12s.png) |

- **Rex 5 kN 完整仿真报告**：[`docs/simulation_report.md`](docs/simulation_report.md)
- **Rex 5 kN 离线 3D 交互浏览器**：[`docs/rex_5kn_cad_sim_explorer.html`](docs/rex_5kn_cad_sim_explorer.html)
- **Rex 5 kN 归档包（4.95 MB）**：[`projects/rex_5kn/rex_5kn_iter003_cad_and_reports.zip`](projects/rex_5kn/rex_5kn_iter003_cad_and_reports.zip)

---

## 5-Agent 多学科协同架构 *(5-Agent Hardware Engineering Architecture)*

平台将**设计与建模（Do-er）**和**仿真与审查（Check-er）**严格解耦，杜绝单个 AI “自己批改自己作业”：

1. **Clara — 总师 *(Chief Engineer)***：负责顶层需求分解、跨学科多目标权衡、迭代修订与 `CONCEPT → PDR → CDR` 门禁签批。
2. **Andie — 分析工程师 *(Analysis Engineer)***：负责 0D/1D 燃烧热力、Rao 钟形型面、逆流再生冷却与涡轮-泵功率平衡初算（[`rex_forge/astra/cycle_1d.py`](rex_forge/astra/cycle_1d.py)、[`rex_forge/tools/propulsion_1d.py`](rex_forge/tools/propulsion_1d.py)）。
3. **Dave — 设计工程师 *(Design Engineer)***：负责基于 `build123d` (OpenCASCADE B-Rep) 的参数化多部件 3D CAD 实体生成、STEP/STL/GLB 导出与干涉检查（[`rex_forge/astra/cad_builder.py`](rex_forge/astra/cad_builder.py)、[`rex_forge/tools/cad_builder.py`](rex_forge/tools/cad_builder.py)）。
4. **Vera — 仿真验证工程师 *(Verification & Simulation Engineer)***：独立运行 `OpenFOAM 1912` 与 `CalculiX 2.21`，忠实记录物理验证结论（[`rex_forge/astra/sim_openfoam.py`](rex_forge/astra/sim_openfoam.py)、[`rex_forge/astra/sim_calculix.py`](rex_forge/astra/sim_calculix.py)）。
5. **Forge — 几何与视觉审查官 *(5th Agent: Audit & Visual Inspector)***：独立执行冷却通道几何一致性 / DFM 审查并视觉核验 4 视角 3D 渲染图（[`rex_forge/astra/dfm_audit.py`](rex_forge/astra/dfm_audit.py)）。

---

## 目录结构 *(Repository Structure)*

```text
rex-forge/
├── rex_forge/
│   ├── core/            # SQLite 工程账本、SHA-256 防陈旧 V&V 契约引擎、决策树构建器
│   ├── astra/           # Astra-25 (25 kN LOX/LCH4 闭式膨胀循环) 1D/CAD/CFD/FEA/Ledger/CLI
│   ├── tools/           # Rex 5 kN 0D/1D 推进、build123d CAD、OpenFOAM CFD、CalculiX FEA、DFM/BOM
│   ├── orchestrator/    # 5-Agent 角色协议、Fresh Context 打包器、可插拔 Subagent/OpenAI/Ollama Runner
│   ├── api/server.py    # FastAPI 后端（账本、决策树、3D GLB、仿真云图接口）
│   └── cli.py           # 统一命令行工具 `rex-forge`
├── projects/
│   ├── astra_25kn/      # Astra-25 闭式膨胀循环：requirements.yaml、ledger.db、Iter 1–2 CAD 与仿真
│   └── rex_5kn/         # Rex 5 kN 挤压式热沉：requirements.yaml、ledger.db、Iter 1–3 CAD 与仿真
├── docs/                # 两套完整中文仿真报告（MD）与离线 3D 交互浏览器（HTML）
├── web/                 # React + Vite + TypeScript + Three.js 交互式 Web 控制台
└── tests/               # 12 项自动化单元与集成测试（pytest，覆盖 Astra-25 + Rex 5kN）
```

---

## 快速开始 *(Quick Start)*

```bash
# 1. 安装开源工程求解器（Ubuntu 24.04）
sudo apt-get update && sudo apt-get install -y openfoam calculix-ccx gmsh xvfb

# 2. 创建 Python 虚拟环境并安装 rex-forge，运行全部 12 项自动化测试
python3 -m venv .venv && .venv/bin/pip install -e .
.venv/bin/pytest tests/ -v

# 3. 查看 Astra-25（28/28 CDR）与 Rex 5 kN（32/32）V&V 契约状态
.venv/bin/python -m rex_forge.astra.cli status
.venv/bin/rex-forge status

# 4. 构建并启动交互式 3D Web 控制台（FastAPI + React/Three.js）
(cd web && npm install && npm run build)
.venv/bin/uvicorn rex_forge.api.server:app --host 0.0.0.0 --port 8000
```

---

## English Overview

**RexForge** is a fully open-source multi-agent autonomous engineering & V&V simulation platform built with `build123d` (OpenCASCADE), `OpenFOAM 1912` (`rhoPimpleFoam` + `simpleFoam`), `Gmsh 4.12`, `CalculiX 2.21`, `PyVista`, `FastAPI`, and `React + Three.js`. It enforces cryptographic `cad_hash` anti-stale verification locks and strict Do-er vs. Check-er separation across 5 specialized agents (**Clara**, **Andie**, **Dave**, **Vera**, and **Forge**). Demonstrated end-to-end on two complete liquid rocket engine simulation projects:
- **Astra-25 (25 kN LOX/LCH₄ Closed Expander Cycle — Textbook Academic Simulation)**: Rao 80% parabolic bell nozzle, 108-channel counter-flow CuCrZr/Inconel 718 regenerative cooling, and closed turbopump power balance — autonomously converging from `19/28` (`CONCEPT`) to **`28/28` PASS (`CDR` frozen, `cad_hash = 3a2b918118024880`)** with `25,311.6 N` OpenFOAM thrust (`1.35%` mass conservation error, `Me = 3.149`), `1.430×` turbine-to-pump power margin (`210.51 kW / 147.17 kW`), `642.1 K` steady throat wall & `534.8 K` Inconel jacket temperature (`FoS = 3.37`), and `0.0 mm³` interference across 8 virtual CAD subassemblies.
- **Rex 5 kN (Pressure-Fed Ethanol/N₂O)**: Autonomously converging from `17/32` (`CONCEPT`) to `30/32` (`PDR`) to **`32/32` PASS** with `5026.6 N` CFD thrust, 2 supersonic Mach diamonds, `3.71%` 7-element injector maldistribution, `FoS >= 2.10` at 1.25× MEOP, and `909.8 K` 12s peak throat temperature.
