# RexForge — 开源多 Agent 自主硬件研发与 V&V 闭环平台

> *Open-Source Multi-Agent Autonomous Hardware Engineering & Verification/Validation (V&V) Platform — Powered by `build123d`, `OpenFOAM 1912`, `Gmsh 4.12`, `CalculiX 2.21`, `PyVista`, `FastAPI`, and `React / Three.js`.*

**RexForge** 是一套从零构建、100% 开源、物理可验证的多智能体（Multi-Agent）自主硬件工程闭环框架。平台内置**防作弊 V&V 契约引擎**（基于 SHA-256 `cad_hash` 锁自动作废过期 CAD 上的仿真结果，严格执行“执行者”与“审查者”权限隔离）与**可追溯决策树（Decision Tree）**，完整复现并工程化落地了“5 个 AI Agent 无人值守迭代设计液体火箭发动机”的核心范式。

本项目已通过 5 个每轮重置上下文（Fresh Context）的独立 Agent，端到端完成了 **Rex 5 kN 挤压式乙醇 / 氧化亚氮（Ethanol / N₂O）液体火箭发动机** 的自主设计与物理验证——历经 **3 轮真实多学科迭代**：

`V1 (CONCEPT · 17/32 PASS)` → `V2 (PDR · 30/32 PASS)` → `V3 (CDR → READY_FOR_HOTFIRE · 32/32 PASS)`（锁定几何哈希 `cad_hash = a0b966a31ae582fb`）。

![Rex 5kN 7 组件 3D B-Rep 爆炸装配视图](projects/rex_5kn/runs/iter_003/renders/render_exploded.png)

---

## 核心验证成果（Iteration 3 · `READY_FOR_HOTFIRE` · 32/32 全部通过）

| 工程领域 *(Domain)* | 开源求解器 / 工具链 *(Toolchain)* | 最终实测结果 *(Verified Result)* | 需求契约 *(Requirement)* |
| :--- | :--- | :--- | :--- |
| **超音速推力与尾焰马赫环**<br>*Supersonic Thrust & Mach Diamonds* | OpenFOAM 1912 `rhoPimpleFoam` | 推力 **`5026.6 N`**、出口 `Me = 2.43`、**2 个清晰马赫环**、质量守恒误差 `4.13%` | `4750–5250 N`、`>= 2` 马赫环、误差 `<= 8%` |
| **7 孔同轴喷注器 3D 流场**<br>*7-Element Coaxial Injector CFD* | OpenFOAM 1912 `simpleFoam`（68,136 单元） | 压降刚度 **`19.01% Pc`**、7 孔流量不均匀度 **`3.71%`**（307 步收敛） | 刚度 `14–32% Pc`、不均匀度 `<= 5.0%` |
| **MEOP 静力结构强度**<br>*Structural FEA (1.25× Pc)* | Gmsh 4.12 + CalculiX 2.21 `ccx` | 外壳 FoS **`14.20`**、法兰 **`2.60`**、喷注盘 **`2.10`**、密封面张开 **`0.0069 mm`** | 安全系数 `FoS >= 2.0`、变形 `<= 0.08 mm` |
| **12 秒热沉瞬态传热**<br>*12s Heat-Sink Transient Thermal* | CalculiX 2.21 `*HEAT TRANSFER` (Bartz) | 喉部紫铜 **`909.8 K`**、铝合金外壳 **`393.9 K`**、O 形圈槽 **`426.9 K`** | `<= 920 K` / `<= 430 K` / `<= 460 K` |
| **3D 参数化 CAD 与 3 轴 CNC / BOM**<br>*Parametric CAD, DFM & Cost* | `build123d` (OpenCASCADE) + Forge 审查 | 布尔干涉 **`0.000 mm³`**、干重 **`17.09 kg`**、**10/10 DFM**、BOM **`$2,483.88`** | 干涉 `<= 0.5 mm³`、重 `<= 24 kg`、成本 `<= $2,500` |

| OpenFOAM 超音速喷管与尾焰马赫环 *(Mach Diamonds)* | OpenFOAM 3D 7 孔同轴喷注器流线 *(3D Streamlines)* |
| :---: | :---: |
| ![Mach Diamonds](projects/rex_5kn/runs/iter_003/cfd_nozzle/mach_diamonds.png) | ![Injector Streamlines](projects/rex_5kn/runs/iter_003/cfd_injector/injector_streamlines.png) |

| CalculiX 1.25× MEOP 静力结构应力云图 *(Structural FEA)* | CalculiX 12 秒瞬态传热温升云图 *(12s Thermal FEA)* |
| :---: | :---: |
| ![Structural FEA](projects/rex_5kn/runs/iter_003/fea/fea_stress_cutaway.png) | ![Thermal FEA](projects/rex_5kn/runs/iter_003/fea/fea_thermal_12s.png) |

---

## CAD 图纸与仿真报告直达 *(CAD & Simulation Reports)*

- **完整正式 CAD 清单与多物理场仿真报告** *(Full Simulation & V&V Report)*：[`docs/simulation_report.md`](docs/simulation_report.md)
- **离线单文件 3D CAD & 仿真交互浏览器** *(Standalone Interactive 3D HTML Viewer — 下载后本地浏览器双击即可 360° 旋转/爆炸/剖切)*：[`docs/rex_5kn_cad_sim_explorer.html`](docs/rex_5kn_cad_sim_explorer.html)
- **一键打包下载（4.95 MB，含全部 STEP / STL / GLB / 渲染图 / CFD 与 FEA 报告）**：[`projects/rex_5kn/rex_5kn_iter003_cad_and_reports.zip`](projects/rex_5kn/rex_5kn_iter003_cad_and_reports.zip)
- **7 组件可制造 3D STEP 实体文件** *(CNC-Ready STEP Parts, Iteration 3)*：[`projects/rex_5kn/runs/iter_003/cad/step/`](projects/rex_5kn/runs/iter_003/cad/step/)
  - `outer_housing.step`（6061-T6 铝合金外壳与前法兰）
  - `chamber_liner.step`（C11000 紫铜厚壁热沉内衬）
  - `thrust_mount_flange.step`（蓝色推力架安装耳板法兰）
  - `injector_plate.step`（7 孔同轴喷注分配盘）
  - `coaxial_elements.step`（7 根 C36000 黄铜同轴喷注管）
  - `oxidizer_dome.step`（氧化剂集液腔端盖）
  - `fasteners_and_seals.step`（10×M6 12.9 级内六角螺栓与铜/Viton 密封件）
- **完整 3D 总装模型 (GLB)**：[`projects/rex_5kn/runs/iter_003/cad/glb/assembly.glb`](projects/rex_5kn/runs/iter_003/cad/glb/assembly.glb)

---

## 5-Agent 多学科协同架构 *(5-Agent Hardware Engineering Architecture)*

平台将**设计与建模（Do-er）**和**仿真与制造审查（Check-er）**严格解耦，杜绝单个 AI “自己批改自己作业”：

1. **Clara — 总师 *(Chief Engineer)***：负责顶层需求分解、跨学科多目标权衡（热沉 × 成本 × 推力 × 加工性）、迭代指令下发，以及 `CONCEPT → PDR → CDR → READY_FOR_HOTFIRE` 门禁签批。
2. **Andie — 分析工程师 *(Analysis Engineer)***：负责 0D/1D 乙醇/N₂O 燃烧热力计算、喷管型面、Bartz 对流换热曲线与同轴喷注压降初算（[`rex_forge/tools/propulsion_1d.py`](rex_forge/tools/propulsion_1d.py)）。
3. **Dave — 设计工程师 *(Design Engineer)***：负责基于 `build123d` (OpenCASCADE B-Rep) 的 7 组件参数化 3D CAD 实体生成、STEP/STL/GLB 导出及两两布尔干涉检查（[`rex_forge/tools/cad_builder.py`](rex_forge/tools/cad_builder.py)）。
4. **Vera — 仿真验证工程师 *(Verification & Simulation Engineer)***：独立运行 `OpenFOAM 1912`（`rhoPimpleFoam` 马赫环 + `simpleFoam` 3D 喷注器）与 `CalculiX 2.21`（MEOP 静力 + 12s 瞬态传热），忠实记录 `VV-14..VV-29` 物理验证结论（[`cfd_openfoam.py`](rex_forge/tools/cfd_openfoam.py)、[`fea_calculix.py`](rex_forge/tools/fea_calculix.py)）。
5. **Forge — 制造工艺、成本与视觉审查官 *(5th Agent: DFM, BOM Cost & Visual Inspector)***：独立执行 10 项 3 轴 CNC/车削工艺检查、逐件毛坯与工时 BOM 核算，并亲自审查 4 视角 3D 渲染图后签发 `VV-30..VV-32`（[`dfm_inspector.py`](rex_forge/tools/dfm_inspector.py)、[`renderer.py`](rex_forge/tools/renderer.py)）。

### 多轮自主收敛历程 *(Autonomous Convergence Summary)*

| 迭代轮次 | 门禁阶段 | 锁定 `cad_hash` | V&V 通过率 | 核心演进说明 |
| :---: | :---: | :---: | :---: | :--- |
| **Iter 1** | `CONCEPT` | `2f52f40e416d08f6` | `17 / 32` (53.1%) | 朴素基线暴露 15 项缺陷：推力不足（3533 N）、过膨胀、O/F=5.8 导致薄铜 12s 烧穿（1311 K）、喷注不均（11.5%）、BOM 超支（`$2,510.56`） |
| **Iter 2** | **`PDR`** | `6360eb5dcd2b007a` | `30 / 32` (93.8%) | Clara 改用大收缩比短腔（`Dc=116, Lc=90`）+ 富燃 `O/F=3.52` + 喉部 42.4 mm 厚铜热沉 + 15.5 mm 铝外壳屏蔽，一次闭合 13 项阻断；仅剩 3D 喷注压降与不均度未过 |
| **Iter 3** | **`READY_FOR_HOTFIRE`** | `a0b966a31ae582fb` | **`32 / 32` (100%)** | 冻结已验证热沉/喷管，升级 Gmsh 曲率加密并对喷注器外科手术式调优（入口 `22→28 mm`、孔径 `3.95→4.10 mm`、管长 `34→28 mm`、分布圆 `28→24 mm`），零回归闭合全部 32 项 V&V |

---

## 目录结构 *(Repository Structure)*

```text
rex-forge/
├── rex_forge/
│   ├── core/            # SQLite 工程账本、SHA-256 防陈旧 V&V 契约引擎、决策树构建器
│   ├── tools/           # 0D/1D 推进、build123d CAD、OpenFOAM CFD、CalculiX FEA、DFM/BOM、PyVista 渲染
│   ├── orchestrator/    # 5-Agent 角色协议、Fresh Context 打包器、可插拔 Subagent/OpenAI/Ollama Runner
│   ├── api/server.py    # FastAPI 后端（账本、决策树、3D GLB、仿真云图接口）
│   └── cli.py           # 统一命令行工具 `rex-forge`
├── projects/rex_5kn/    # Rex 5 kN 实战项目：requirements.yaml、ledger.db、Iter 1–3 全套 CAD 与仿真结果
├── docs/                # 完整中文仿真报告（simulation_report.md）与离线 3D 交互浏览器（HTML）
├── web/                 # React + Vite + TypeScript + Three.js 交互式 Web 控制台
└── tests/               # 8 项自动化单元与集成测试（pytest）
```

---

## 快速开始 *(Quick Start)*

```bash
# 1. 安装开源工程求解器（Ubuntu 24.04）
sudo apt-get update && sudo apt-get install -y openfoam calculix-ccx gmsh xvfb

# 2. 创建 Python 虚拟环境并安装 rex-forge，运行 8 项自动化测试
python3 -m venv .venv && .venv/bin/pip install -e .
.venv/bin/pytest tests/ -v

# 3. 查看当前 Rex 5 kN 32 项 V&V 契约状态
.venv/bin/rex-forge status

# 4. 构建并启动交互式 3D Web 控制台（FastAPI + React/Three.js）
(cd web && npm install && npm run build)
.venv/bin/uvicorn rex_forge.api.server:app --host 0.0.0.0 --port 8000
```

---

## English Overview

**RexForge** is a fully open-source multi-agent autonomous hardware engineering and V&V platform built with `build123d` (OpenCASCADE), `OpenFOAM 1912` (`rhoPimpleFoam` + `simpleFoam`), `Gmsh 4.12`, `CalculiX 2.21`, `PyVista`, `FastAPI`, and `React + Three.js`. It enforces cryptographic `cad_hash` anti-stale verification locks and strict Do-er vs. Check-er separation across 5 specialized agents (**Clara**, **Andie**, **Dave**, **Vera**, and **Forge**). Demonstrated end-to-end on the **Rex 5 kN pressure-fed Ethanol/N₂O liquid rocket engine**, autonomously converging from `17/32` (`CONCEPT`) to `30/32` (`PDR`) to **`32/32` PASS (`READY_FOR_HOTFIRE`)** with `5026.6 N` CFD thrust, 2 supersonic Mach diamonds, `3.71%` 7-element injector maldistribution, `FoS >= 2.10` at 1.25× MEOP, `909.8 K` 12s peak throat temperature, 10/10 3-axis CNC DFM rules, and `$2,483.88` prototype BOM cost.
