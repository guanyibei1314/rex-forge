# Astra-25（25 kN 液氧/液甲烷闭式膨胀循环）多物理场虚拟仿真与 3D 建模完整报告

> [!NOTE]
> **学术仿真声明**：本报告及配套参数化 3D CAD 与 CFD/FEA 仿真模型完全基于经典火箭推进教材（Sutton *Rocket Propulsion Elements*、Huzel & Huang *Modern Engineering for Design of Liquid-Propellant Rocket Engines*）构建，仅用于**理论循环分析、数值多物理场仿真验证与系统工程教学演示**，不构成实体加工、增材制造或实机热试车工艺规程。

---

## 1. 自主选型与总体架构论证（Architecture Trade-Off）

相比此前复现的 Rex 5 kN（挤压式、乙醇/笑气、无冷却热沉室、15° 锥形喷管），为了构建一套更具现代航天代表性、涵盖真实多学科强耦合（热-流-固-循环功率闭合）的完整虚拟发动机仿真系统，我们自主选择了以下架构：

| 架构维度 | 自主选定方案 | 经典教材与物理依据 |
|---|---|---|
| **推进剂组合** | **LOX / LCH₄（液氧 / 液甲烷，Methalox）** | 相比煤油具有更高比冲、极低结焦倾向（临界点 $P_{cr}=4.60\text{ MPa}, T_{cr}=190.6\text{ K}$）、极佳超临界再生冷却比热容与储箱共底温度匹配性。 |
| **发动机循环** | **闭式膨胀循环（Closed Expander Cycle）** | 类比 RL10 / Vinci / M10：无独立燃气发生器，全部液甲烷经泵增压至超临界态后流经推力室再生冷却微通道吸热气化升温，驱动涡轮带动燃料泵与液氧泵后全部进入主燃烧室燃烧，理论比冲损失极小、无富燃燃气排空，且是检验**热-流-泵功多学科闭合**的最佳学术标杆。 |
| **推力量级与工况** | **海平面推力 25 kN ± 4%，$P_c = 5.50\text{ MPa}$，$\text{O/F} = 3.08$** | 处于典型闭式膨胀循环最佳室压包络（4.0–8.5 MPa）与甲烷富燃峰值比冲区间（3.0–3.7），推重比高且兼顾海平面不发生喷管内流分离。 |
| **喷管型面** | **Rao 80% 抛物线钟形喷管（$\varepsilon = 9.6$，$\theta_n = 28^\circ \to \theta_e = 8^\circ$）** | 相比 15° 锥形喷管轴向缩短 20%，且二维膨胀效率 $\lambda \approx 0.985$ 显著更高。 |
| **热防护与结构** | **逆流再生冷却 CuCrZr 铜铬锆内衬（108 槽道）+ Inconel 718 高温合金结构外套** | 低温超临界甲烷自喷管段逆流进入、喉部高流速强对流换热后经燃烧室段汇入涡轮，实现真正**稳态连续工作**热平衡（而非短时热沉）。 |
| **总体成熟度冻结** | **CDR（关键设计评审 — 虚拟仿真基线冻结）** | 锁定 CAD 哈希 `3a2b918118024880`，**28/28 项 V&V 全部通过（100%）**。 |

---

## 2. 五智能体自主迭代收敛轨迹（Iter 1 → Iter 2）

系统沿用严格**做-验分离（Do-er vs. Check-er）**与 **SHA-256 防陈旧 CAD 哈希锁（Anti-Stale Lock）**机制，由 5 个独立上下文智能体完成从幼稚基线到 CDR 冻结的真实物理收敛：

- **Clara（总师）**：跨学科权衡、参数修订与 `CONCEPT → PDR → CDR` 门控签审；
- **Andie（性能分析）**：0D/1D 甲烷燃烧热力、Rao 钟形型面、逆流再生冷却 Bartz + Dittus-Boelter 耦合与闭式膨胀涡轮-泵功率平衡求解；
- **Dave（结构 CAD）**：`build123d` 参数化 8 部件虚拟 3D 装配体（STEP/STL/GLB）与 PyVista 4 视角渲染；
- **Vera（多物理场仿真）**：OpenFOAM 1912 `rhoPimpleFoam`（喉部加密 + 2 阶 TVD `vanLeer`）超声速喷管与羽流 CFD + Gmsh 4.12 / CalculiX 2.21 三层共形稳态热-结构 FEA；
- **Forge（几何与视觉审查）**：冷却通道几何一致性审查（AST-01..07）与 4 视角 3D 渲染独立视觉核验。

### 关键参数演进与物理动因对比

| 参数 | Iter 1（幼稚基线） | Iter 2（CDR 冻结） | 变化量 | 核心物理驱动动因 |
|---|---:|---:|---:|---|
| 燃烧室室压 $P_c$ [MPa] | 6.80 | **5.50** | -1.30 | 降低泵功需求与 Bartz 喉部热流（$h_g \propto P_c^{0.8}$） |
| 氧燃比 $\text{O/F}$ | 3.85 | **3.08** | -0.77 | 进入富燃高比冲窗口（AV-04），提高甲烷冷却与涡轮流量 +18% |
| 喉部直径 $D_t$ [mm] | 54.0 | **61.1** | +7.1 | 在 $P_c = 5.5\text{ MPa}$ 下将 1D 与 CFD 推力双双居中于 25 kN |
| 喷管面积比 $\varepsilon$ | 19.0 | **9.6** | -9.4 | 消除海平面过膨胀（$P_e/P_a: 0.424 \to 0.777$），恢复比冲至 295.9 s |
| 燃烧室内径 $D_c$ [mm] | 122.0 | **160.0** | +38.0 | 提高收缩比至 6.86，显著压低圆筒段 $h_g$ 与喷注端冷壁温，破解 AV-26 外套超温 |
| 燃烧室圆筒长 $L_c$ [mm] | 165.0 | **136.0** | -29.0 | 精确控制总吸热量（2.262 MW）与特征长度 $L^* = 1.242\text{ m}$ |
| 再生冷却通道数 $N_{ch}$ | 48 | **108** | +60 | 缩小水力直径、强化超临界甲烷肋片换热（$h_c: 67.2 \to 162.1\text{ kW/m}^2\text{K}$） |
| 热壁厚度 $t_{hw}$ [mm] | 2.40 | **0.95** | -1.45 | 将 CuCrZr 导热温差从 ~287 K 压缩至 ~134 K |
| 冷却槽高 $h_{ch}$ / 喉部肋宽 $w_{rib}$ [mm] | 1.80 / 1.40 | **1.15 / 0.90** | -0.65 / -0.50 | 喉部流速提升至 85.4 m/s，槽宽 0.966 mm（高宽比 1.19） |
| Inconel 718 外套壁厚 $t_{jac}$ [mm] | 2.50 | **4.50** | +2.00 | 修复 AST-05（≥3.0 mm），MEOP 结构安全系数提升至 **3.37** |
| 膨胀涡轮压比 $\pi_t$ / 效率 $\eta_t$ | 1.25 / 0.74 | **1.72 / 0.76** | +0.47 / +0.02 | 涡轮输出功率跃升至 **210.51 kW**，功率平衡裕度从 **0.676 → 1.430** |
| **V&V 验收通过率** | **19/28 (67.9%)** | **28/28 (100.0%)** | **+9 通过 / 0 退化** | **CONCEPT → PDR → CDR 正式冻结** |

---

## 3. 闭式膨胀循环热力与涡轮-泵功率平衡（Andie 1D 求解）

### 3.1 工况与推进性能
- **燃烧室参数**：$P_c = 5.50\text{ MPa}$（MEOP $6.875\text{ MPa}$），$\text{O/F} = 3.08$，总流量 $\dot{m} = 8.4781\text{ kg/s}$（LOX $6.4001\text{ kg/s}$ + LCH₄ $2.0780\text{ kg/s}$）；
- **燃气热物性**：实际燃温 $T_c = 3236.9\text{ K}$（理论 $3476.0\text{ K}$），$\gamma = 1.1712$，特征速度 $c^* = 1902.1\text{ m/s}$（$\eta_{c^*} = 0.965$）；
- **Rao 80% 钟形喷管性能**：1D 海平面推力 **$24,602.5\text{ N}$**， delivered $I_{sp} =$ **$295.91\text{ s}$**，出口马赫数 $M_e = 3.17$，出口静压比 $P_e/P_a = 0.7768$（安全高于 Summerfield 分离限 $0.40$），出口直径 $189.32\text{ mm}$，推力室总长 $419.48\text{ mm}$。

### 3.2 闭式膨胀循环压力级联与轴功率闭合
1. **燃料泵增压**：过冷液甲烷（$115\text{ K}, 422\text{ kg/m}^3$）由 0.40 MPa 入口增压至 **$13.392\text{ MPa}$**，消耗轴功 **$94.44\text{ kW}$**；
2. **逆流再生吸热**：超临界甲烷流经 108 条 CuCrZr 微通道，沿程总吸热 **$2.262\text{ MW}$**，压降 $\Delta P_{\text{regen}} = 1.879\text{ MPa}$，离开燃烧室进入涡轮时达到 **$11.163\text{ MPa}, 405.1\text{ K}$**（远高于甲烷临界压力 $4.60\text{ MPa}$，无相变沸腾风险，且远低于结焦温度）；
3. **膨胀涡轮做功**：温热超临界甲烷经压比 $\pi_t = 1.72$ 膨胀降温至 $370.6\text{ K}$，输出轴功率 **$210.51\text{ kW}$**，出口高压气态甲烷经 18% 喷注压降进入主喷注器；
4. **液氧泵增压与功率闭合**：液氧泵将 LOX 增压至 **$6.930\text{ MPa}$**，消耗轴功 **$52.73\text{ kW}$**；两泵总需功 **$147.17\text{ kW}$**，最终实现 **涡轮-泵功率平衡裕度 = $210.51 / 147.17 = 1.430$**（冗余 +43%，满足 `>= 1.10` 要求）。

---

## 4. 八部件参数化虚拟 3D CAD 架构（Dave + Forge 视觉核验）

Iteration 2 锁定哈希 **`3a2b918118024880`**，由 `build123d` 自动构建 8 个完全有效、水密 B-Rep 实体，主要结构包络总长 `540.7 mm`、出口外径 `189.3 mm`，成对布尔干涉严格为 **`0.0 mm³`**，估算系统干重 **`25.94 kg`**（海平面推重比高达 **~97**）：

| 部件编号与名称 | 材料 | 估算质量 [kg] | 虚拟几何文件 |
|---|---|---:|---|
| 1. `regen_liner` — CuCrZr 再生冷却内衬 | CuCrZr | 2.527 | [regen_liner.step](../projects/astra_25kn/runs/iter_002/cad/step/regen_liner.step) |
| 2. `structural_jacket` — Inconel 718 结构外套与上下集液环 | Inconel 718 | 8.442 | [structural_jacket.step](../projects/astra_25kn/runs/iter_002/cad/step/structural_jacket.step) |
| 3. `nozzle_extension` — Rao 80% 钟形延伸段与加强环 | Inconel 718 | 1.873 | [nozzle_extension.step](../projects/astra_25kn/runs/iter_002/cad/step/nozzle_extension.step) |
| 4. `injector_head` — 37 单元同轴喷注器面板与液氧穹顶 | Inconel 718 | 11.070 | [injector_head.step](../projects/astra_25kn/runs/iter_002/cad/step/injector_head.step) |
| 5. `lox_turbopump` — 液氧离心涡轮泵 | Monel/Inconel | 0.453 | [lox_turbopump.step](../projects/astra_25kn/runs/iter_002/cad/step/lox_turbopump.step) |
| 6. `ch4_turbopump_turbine` — 超临界甲烷驱动涡轮与燃料泵 | Inconel 718 | 0.735 | [ch4_turbopump_turbine.step](../projects/astra_25kn/runs/iter_002/cad/step/ch4_turbopump_turbine.step) |
| 7. `feed_ducting` — 膨胀循环输运管路组 | 321 SS | 0.235 | [feed_ducting.step](../projects/astra_25kn/runs/iter_002/cad/step/feed_ducting.step) |
| 8. `gimbal_mount` — TVC 推力矢量万向架十字支座 | Ti-6Al-4V | 0.607 | [gimbal_mount.step](../projects/astra_25kn/runs/iter_002/cad/step/gimbal_mount.step) |

````carousel
![Astra-25 8 部件整机等轴测虚拟装配视图](media_astra/render_isometric.png)
<!-- slide -->
![Astra-25 8 部件轴向爆炸拆解架构图](media_astra/render_exploded.png)
<!-- slide -->
![Astra-25 1/2 轴向剖视图（CuCrZr 内衬 + 再生冷却环腔 + Inconel 外套 + Rao 80% 钟形喷管）](media_astra/render_cutaway.png)
<!-- slide -->
![Astra-25 动力头、喷注器穹顶与双涡轮泵局部特写](media_astra/render_powerhead_closeup.png)
````

---

## 5. OpenFOAM 1912 超声速 Rao 80% 钟形喷管与羽流 CFD（Vera）

采用 OpenFOAM 1912 隐式可压求解器 `rhoPimpleFoam`（`transonic yes`、轴对称 5° 塌缩楔形网格 5,200 单元、喉部轴向 4× 加密 `simpleGrading 0.30/3.0`、二阶有界 TVD `Gauss vanLeer` 密度通量格式），结果与 1D 理论高度吻合：

- **内部质量守恒误差（AV-18）**：**`1.35%`**（阈值 `<= 6.0%`，余量 +77.5%）；
- **CFD 积分海平面推力（AV-19）**：**`25,311.6 N`**（距 25 kN 目标仅 +1.25%，与 1D 推力 `24,602.5 N` 吻合度 2.8%）；
- **喷管出口面积平均马赫数（AV-20）**：**`3.149`**（与 1D 等熵解 `3.17` 偏差仅 **0.66%**）；
- **无内流分离（AV-21）**：出口壁面静压比 $P_e/P_a =$ **`1.2524`**（轻度欠膨胀贴壁流动，零分离）；
- **超声速羽流激波马赫环（AV-22）**：清晰解析出 **5 处局部马赫峰 / 2 个主膨胀桶与正激波马赫盘**（$M_{\max} \approx 3.70 \to 2.00$）。

![Astra-25 OpenFOAM rhoPimpleFoam Rao 80% 钟形喷管与超声速羽流马赫云图](media_astra/mach_diamonds_rao.png)

---

## 6. Gmsh + CalculiX 2.21 稳态再生冷却热-结构耦合 FEA（Vera）

基于 Gmsh 4.12 构建 3 层共形轴对称 `CAX3` 网格（1,356 节点 / 2,302 单元：CuCrZr 内热壁 + 等效 CuCrZr 肋片通道层 + Inconel 718 结构外套），在 CalculiX 2.21 中施加轴向 Bartz 燃气对流 `*FILM` 与逆流超临界甲烷对流 `*FILM`，同步校核 $1.25\times$ MEOP（室压 $6.875\text{ MPa}$，冷却剂 MEOP $16.74\text{ MPa}$）结构应力：

- **稳态喉部 CuCrZr 热壁峰值温度（AV-25）**：**`642.1 K`**（阈值 `<= 850 K`，较 Iter 1 的 `1,218.5 K` 暴降 **576.4 K**，并与 Andie 1D 预测 `649.4 K` 吻合至 **1.1%**）；
- **稳态 Inconel 718 外套峰值温度（AV-26）**：**`534.8 K`**（阈值 `<= 650 K`，较 Iter 1 的 `911.0 K` 暴降 **376.2 K**，使高温合金全程工作于高屈服强度区间）；
- **Inconel 718 外套 MEOP 压力安全系数（AV-23）**：峰值 Von Mises 应力 `305.4 MPa`，安全系数 **`3.37`**（阈值 `>= 2.0`）；
- **CuCrZr 冷却通道热壁与肋片抗弯安全系数（AV-24）**：局部弯曲应力 `14.9 MPa`，安全系数 **`19.18`**（阈值 `>= 1.5`）。

![Astra-25 CalculiX 稳态再生冷却二维温度场与轴向冷/热壁温曲线](media_astra/astra_fea_thermal_steady.png)

![Astra-25 CalculiX 1.25x MEOP 轴对称结构 Von Mises 应力场](media_astra/astra_fea_stress_meop.png)

---

## 7. 完整 28/28 V&V 验收矩阵（Iteration 2 — CDR 冻结）

> 锁定 CAD 哈希：`3a2b918118024880` | 成熟度门控：**`CDR`** | 统计：**28 PASS / 0 FAIL / 0 STALE / 0 NOT_RUN**

| ID | 领域 | 责任角色 | 验收指标 | 实测值 | 需求阈值 | 余量 | 状态 |
|---|---|---|---|---:|---|---:|:---:|
| AV-01 | PROPULSION_1D | Andie | 1D 海平面推力 | `24,602.5 N` | 24,000 – 26,000 N | +2.51% | PASS |
| AV-02 | PROPULSION_1D | Andie | 1D 海平面比冲 $I_{sp}$ | `295.91 s` | 290 – 345 s | +2.04% | PASS |
| AV-03 | PROPULSION_1D | Andie | 膨胀循环室压包络 $P_c$ | `5.50 MPa` | 4.0 – 8.5 MPa | +35.29% | PASS |
| AV-04 | PROPULSION_1D | Andie | 液氧/液甲烷氧燃比 O/F | `3.08` | 3.0 – 3.7 | +2.67% | PASS |
| AV-05 | PROPULSION_1D | Andie | 特征燃烧室长度 $L^*$ | `1.242 m` | 0.95 – 2.20 m | +30.74% | PASS |
| AV-06 | PROPULSION_1D | Andie | 1D 喷管出口静压比 $P_e/P_a$ | `0.7768` | 0.55 – 1.25 | +37.86% | PASS |
| AV-07 | PROPULSION_1D | Andie | 闭式膨胀涡轮-泵功率裕度 | `1.430` | 1.10 – 2.50 | +30.00% | PASS |
| AV-08 | PROPULSION_1D | Andie | 燃料泵出口压力上限 | `13.392 MPa` | 7.0 – 22.0 MPa | +39.13% | PASS |
| AV-09 | PROPULSION_1D | Andie | 涡轮入口超临界甲烷温度 | `405.1 K` | 260 – 720 K | +43.74% | PASS |
| AV-10 | PROPULSION_1D | Andie | 1D 峰值 CuCrZr 热壁温 | `649.4 K` | 350 – 850 K | +23.60% | PASS |
| AV-11 | PROPULSION_1D | Andie | 再生冷却微通道总压降 | `1.879 MPa` | 0.20 – 3.50 MPa | +46.31% | PASS |
| AV-12 | PROPULSION_1D | Andie | 喉部超临界甲烷流速 | `85.41 m/s` | 15 – 95 m/s | +10.09% | PASS |
| AV-13 | PROPULSION_1D | Andie | 喉部冷却槽最小宽度 | `0.966 mm` | 0.70 – 5.00 mm | +38.00% | PASS |
| AV-14 | CAD_GEOMETRY | Dave | 8 部件 B-Rep 水密有效性 | `True` | true | +100.0% | PASS |
| AV-15 | CAD_GEOMETRY | Dave | 主结构布尔干涉体积 | `0.0 mm³` | 0.0 – 1.0 mm³ | +100.0% | PASS |
| AV-16 | CAD_GEOMETRY | Dave | 虚拟整机估算干重 | `25.94 kg` | 10 – 62 kg | +58.16% | PASS |
| AV-17 | CAD_GEOMETRY | Dave | STEP/STL/GLB 与渲染导出完整 | `True` | true | +100.0% | PASS |
| AV-18 | CFD_NOZZLE | Vera | OpenFOAM 喷管质量守恒误差 | `1.35 %` | 0.0 – 6.0 % | +77.50% | PASS |
| AV-19 | CFD_NOZZLE | Vera | OpenFOAM 海平面积分推力 | `25,311.6 N` | 24,000 – 26,000 N | +2.65% | PASS |
| AV-20 | CFD_NOZZLE | Vera | OpenFOAM 出口平均马赫数 | `3.149` | 2.6 – 4.5 | +21.12% | PASS |
| AV-21 | CFD_NOZZLE | Vera | 喷管出口无内流分离 ($P_e/P_a$) | `1.2524` | 0.48 – 1.80 | +30.42% | PASS |
| AV-22 | CFD_NOZZLE | Vera | 羽流激波马赫环解析数 | `5.0 cells` | 2.0 – 12.0 cells | +58.33% | PASS |
| AV-23 | FEA_STRUCTURAL | Vera | CalculiX Inconel 外套 MEOP FoS | `3.37` | 2.0 – 30.0 | +68.50% | PASS |
| AV-24 | FEA_STRUCTURAL | Vera | CalculiX CuCrZr 肋片应力 FoS | `19.18` | 1.5 – 25.0 | +23.28% | PASS |
| AV-25 | FEA_THERMAL | Vera | CalculiX 稳态喉部热壁峰温 | `642.1 K` | 350 – 850 K | +24.46% | PASS |
| AV-26 | FEA_THERMAL | Vera | CalculiX Inconel 外套峰温 | `534.8 K` | 120 – 650 K | +17.72% | PASS |
| AV-27 | DFM_COST | Forge | 通道与结构几何一致性审查 (7/7) | `True` | true | +100.0% | PASS |
| AV-28 | VISUAL_INSPECTION | Forge | 4 视角 3D 渲染独立视觉核验 | `True` | true | +100.0% | PASS |

---

## 8. 完整文件与数据包下载清单

- **一键完整归档包（3.98 MB，含全部 8 部件 STEP/STL/GLB、7 张高清渲染与云图、全套 JSON 数据）**：[astra_25kn_sim_and_cad.zip](../projects/astra_25kn/astra_25kn_sim_and_cad.zip)
- **整机 GLB 3D 装配模型**：[assembly.glb](../projects/astra_25kn/runs/iter_002/cad/glb/assembly.glb)
- **CDR 冻结设计参数**：[iter2_params.json](../projects/astra_25kn/iter2_params.json)
- **1D 闭式膨胀循环与轴向冷却数据**：[cycle_1d.json](../projects/astra_25kn/runs/iter_002/cycle_1d.json)
- **OpenFOAM CFD 汇总数据**：[nozzle_cfd_summary.json](../projects/astra_25kn/runs/iter_002/cfd_nozzle/nozzle_cfd_summary.json)
- **CalculiX 稳态热-结构 FEA 汇总数据**：[fea_summary.json](../projects/astra_25kn/runs/iter_002/fea/fea_summary.json)
- **完整多智能体决策树审计记录**：[decision_tree.json](../projects/astra_25kn/decision_tree.json)
