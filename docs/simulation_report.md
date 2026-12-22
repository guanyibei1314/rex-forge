# Rex 5 kN 液体火箭发动机 — 完整 CAD 工程清单与多物理场仿真报告

> **文档编号**：`REX-5KN-CDR-ITER003`  
> **锁定几何哈希（`cad_hash`）**：`a0b966a31ae582fb`  
> **当前工程门禁状态**：`READY_FOR_HOTFIRE`（`CONCEPT → PDR → CDR → READY_FOR_HOTFIRE`，32/32 V&V **100% PASS**）  
> **推进剂 / 工况**：挤压式 95%+ 乙醇（C₂H₅OH）/ 氧化亚氮（N₂O），$P_c = 2.90\text{ MPa}$，$O/F = 3.52$，海平面推力 $5.0\text{ kN}$，燃烧时长 $12\text{ s}$（无再生冷却热沉结构）

---

## 一、3D CAD 制造文件清单（OpenCASCADE B-Rep）

全部 7 个核心零部件由 `build123d` 参数化 B-Rep 内核生成，通过两两布尔交集干涉检测（**总干涉体积 `0.000 mm³`**），满足 **100% 3 轴 CNC 铣削 / 数控车削** 加工工艺，可直接导入 SolidWorks / Fusion 360 / FreeCAD / Mastercam 进行编程加工。

> [!TIP]
> **一键打包文件（含全部 STEP / STL / GLB / 渲染图 / CFD 与 FEA 报告，4.95 MB）**：  
> [rex_5kn_iter003_cad_and_reports.zip](../projects/rex_5kn/rex_5kn_iter003_cad_and_reports.zip)

### 1.1 逐件 STEP / GLB / STL 清单

| # | 组件名称 | 材料 | 成品质量 | STEP（CNC 制造） | GLB（3D 装配） |
| :-: | :--- | :--- | ---: | :--- | :--- |
| 1 | **Outer Chamber-Nozzle Housing**（外壳与前法兰） | 6061-T6 铝合金 | 4.478 kg | [outer_housing.step](../projects/rex_5kn/runs/iter_003/cad/step/outer_housing.step) | [outer_housing.glb](../projects/rex_5kn/runs/iter_003/cad/glb/outer_housing.glb) |
| 2 | **Heat-Sink Chamber Liner**（厚壁热沉内衬） | C11000 ETP 紫铜 | 9.064 kg | [chamber_liner.step](../projects/rex_5kn/runs/iter_003/cad/step/chamber_liner.step) | [chamber_liner.glb](../projects/rex_5kn/runs/iter_003/cad/glb/chamber_liner.glb) |
| 3 | **Thrust Mount Flange**（蓝色推力架安装法兰） | 6061-T6 铝合金 | 0.342 kg | [thrust_mount_flange.step](../projects/rex_5kn/runs/iter_003/cad/step/thrust_mount_flange.step) | [thrust_mount_flange.glb](../projects/rex_5kn/runs/iter_003/cad/glb/thrust_mount_flange.glb) |
| 4 | **7-Element Injector Manifold Plate**（喷注分配盘） | 6061-T6 铝合金 | 2.186 kg | [injector_plate.step](../projects/rex_5kn/runs/iter_003/cad/step/injector_plate.step) | [injector_plate.glb](../projects/rex_5kn/runs/iter_003/cad/glb/injector_plate.glb) |
| 5 | **7× Coaxial Injector Posts**（1+6 同轴喷注管） | C36000 易切黄铜 | 0.034 kg | [coaxial_elements.step](../projects/rex_5kn/runs/iter_003/cad/step/coaxial_elements.step) | [coaxial_elements.glb](../projects/rex_5kn/runs/iter_003/cad/glb/coaxial_elements.glb) |
| 6 | **Oxidizer Manifold Dome Cap**（氧化剂集液腔端盖） | 6061-T6 铝合金 | 0.792 kg | [oxidizer_dome.step](../projects/rex_5kn/runs/iter_003/cad/step/oxidizer_dome.step) | [oxidizer_dome.glb](../projects/rex_5kn/runs/iter_003/cad/glb/oxidizer_dome.glb) |
| 7 | **Fasteners & Copper/Viton Seals**（10×M6 螺栓 + 密封） | Gr 12.9 + Cu/Viton | 0.197 kg | [fasteners_and_seals.step](../projects/rex_5kn/runs/iter_003/cad/step/fasteners_and_seals.step) | [fasteners_and_seals.glb](../projects/rex_5kn/runs/iter_003/cad/glb/fasteners_and_seals.glb) |
| **Σ** | **完整总装（Dry Mass / Envelope）** | 总长 `299.39 mm` × 最大耳距 `256.0 mm` | **17.091 kg** | [manifest.json](../projects/rex_5kn/runs/iter_003/cad/manifest.json) | [assembly.glb](../projects/rex_5kn/runs/iter_003/cad/glb/assembly.glb) |

### 1.2 四视角 CAD 视觉质检渲染图（Forge 独立签核）

![整机等轴测视图 — 300mm 紧凑包络 + 蓝色推力安装耳板 + 10×M6 螺栓法兰](../projects/rex_5kn/runs/iter_003/renders/render_isometric.png)

![7 组件轴向爆炸装配视图 — 外壳 / 紫铜热沉内衬 / 推力安装法兰 / 喷注盘 / 7 根黄铜同轴管 / 氧化剂端盖 / 密封螺栓](../projects/rex_5kn/runs/iter_003/renders/render_exploded.png)

![轴向 1/2 剖切视图 — 喉部 42.4 mm 厚铜热沉 + 光滑收敛扩张型面 + 全贯通螺栓堆叠](../projects/rex_5kn/runs/iter_003/renders/render_cutaway.png)

![7 单元同轴喷注器局部剖切特写 — 4.10 mm 氧化剂孔 + 0.55 mm 乙醇环缝 + O 形圈密封槽](../projects/rex_5kn/runs/iter_003/renders/render_injector_closeup.png)

### 1.3 冻结几何与工况参数表（[design_params.json](../projects/rex_5kn/runs/iter_003/design_params.json)）

| 参数分组 | 参数项 | 最终值 | 参数分组 | 参数项 | 最终值 |
| :--- | :--- | ---: | :--- | :--- | ---: |
| **推进工况** | 室压 $P_c$ / MEOP | `2.90 MPa` / `3.625 MPa` | **热沉与壳体** | 内衬材料 / 圆柱段壁厚 | `C11000_Cu` / `4.05 mm` |
| **推进工况** | 混合比 $O/F$ (N₂O/Ethanol) | `3.52` | **热沉与壳体** | 喉部径向铜壁厚 | `42.40 mm` |
| **推进工况** | 额定燃烧时长 $t_b$ | `12.0 s` | **热沉与壳体** | 外壳材料 / 壁厚 | `6061_T6_Al` / `15.5 mm` |
| **燃烧室喷管** | 燃烧室内径 $D_c$ / 圆柱长 $L_c$ | `116.0 mm` / `90.0 mm` | **法兰与紧固** | 法兰外径 / 厚度 / 螺栓节圆 | `212.0` / `14.5` / `196.0 mm` |
| **燃烧室喷管** | 喉径 $D_t$ / 扩张比 $\epsilon$ | `39.4 mm` / `5.30` | **法兰与紧固** | 紧固件规格 | `10 × M6` ISO 4762 Gr 12.9 |
| **燃烧室喷管** | 出口内径 $D_e$ / 喷管总长 | `90.71 mm` / `218.44 mm` | **同轴喷注器** | 单元数 / 分布圆半径 | `7 (1+6)` / `24.0 mm` |
| **燃烧室喷管** | 收敛半角 / 扩张半角 / 喉部圆角 | `50.0°` / `20.0°` / `R58.0 mm` | **同轴喷注器** | 氧化剂孔径 / 壁厚 / 燃料环缝 | `4.10` / `1.00` / `0.55 mm` |
| **端盖与密封** | 氧化剂入口径 / 端盖壁厚 | `28.0 mm` / `5.0 mm` | **端盖与密封** | 喷注盘厚 / 喷注管长 / O圈槽 | `22.0` / `28.0` / `4.8×2.6 mm` |

---

## 二、0D/1D 推进热力与 Bartz 传热计算报告（Andie）

原始数据：[propulsion_1d.json](../projects/rex_5kn/runs/iter_003/propulsion_1d.json)

| 物理量 | 数值 | 单位 | 备注 / 工程解读 |
| :--- | ---: | :--- | :--- |
| 理论燃烧温度 $T_{c,\text{ideal}}$ / 实际交付 $T_c$ | `2621.7` / `2316.5` | K | $\eta_{c^*} = 0.94$；富燃 $O/F=3.52$ 较化学当量降约 415 K |
| 燃气比热比 $\gamma$ / 平均摩尔质量 $M_w$ | `1.2296` / `24.25` | — / g·mol⁻¹ | 气体常数 $R = 342.89\text{ J/(kg·K)}$，$c_p = 1836.3\text{ J/(kg·K)}$ |
| 交付特征速度 $c^*$ | `1510.6` | m/s | 理论 $1607.0\text{ m/s}$ |
| 总质量流量 $\dot{m}$ ($\dot{m}_{\text{ox}}$ / $\dot{m}_{\text{fuel}}$) | `2.3406` (`1.8228` / `0.5178`) | kg/s | 12 s 推进剂总消耗 `28.09 kg` |
| 1D 海平面推力 $F_{1D}$ / 比冲 $I_{sp}$ | `4819.0` / `209.95` | N / s | 交付推力系数 $C_F = 1.363$（含 20° 锥形发散损失） |
| 特征长度 $L^*$ / 收缩比 $A_c/A_t$ | `1.010` / `8.67` | m / — | 大收缩比显著降低燃烧室筒段对流换热 |
| 1D 出口马赫数 $M_e$ / 出口压比 $P_e/P_a$ | `2.884` / `0.7901` | — / — | 适度过膨胀且远高于 Summerfield 分离极限（0.40） |
| 1D 氧化剂压降 $\Delta P_{\text{ox}} / P_c$ | `0.481 MPa` (`16.59%`) | % | $v_{\text{ox}} = 25.29\text{ m/s}$，$v_{\text{fuel}} = 8.16\text{ m/s}$，$J = 0.105$ |
| Bartz 喉部峰值换热系数 $h_{g,\text{peak}}$ / 热流 $q_{\text{peak}}$ | `5420.2` / `8.932` | W/(m²·K) / MW/m² | 喉部绝热恢复温度 $T_{aw} = 2298.0\text{ K}$ |

---

## 三、OpenFOAM 1912 超音速喷管与尾焰马赫环 CFD 报告（Vera）

- **求解器配置**：`OpenFOAM 1912 rhoPimpleFoam`（跨/超音速隐式 `PIMPLE` + 二阶 TVD `limitedLinear` + 坍缩轴对称 5° 楔形网格，`4,422` 结构化六面体/棱柱单元，推进至 `t = 0.0026 s` 稳态，最终连续性残差 `1.95e-8`）。
- **原始报告**：[nozzle_cfd_summary.json](../projects/rex_5kn/runs/iter_003/cfd_nozzle/nozzle_cfd_summary.json)

![OpenFOAM rhoPimpleFoam 超音速尾焰马赫环与中心轴马赫数分布](../projects/rex_5kn/runs/iter_003/cfd_nozzle/mach_diamonds.png)

| 验证项 | OpenFOAM 实测值 | 需求契约 | 余量 / 结论 |
| :--- | ---: | :--- | :--- |
| **VV-14 质量流量守恒误差** | `4.13 %`（喉部 `2.2439` vs 1D `2.3406 kg/s`） | `<= 8.0 %` | **PASS**（+48.4%） |
| **VV-15 CFD 海平面推力** | **`5026.6 N`** | `4750 – 5250 N` | **PASS**（距 5 kN 仅偏差 +0.53%） |
| **VV-16 喷管出口马赫数 $M_e$** | `2.426` | `2.1 – 3.6` | **PASS** |
| **VV-17 喷管无内部分离 ($P_e/P_a$)** | `1.184` | `0.45 – 1.80` | **PASS**（轻度欠膨胀，喷管内全附着超音速流） |
| **VV-18 尾焰马赫环数量** | **`2` 个清晰激波单元** | `>= 2 cells` | **PASS**（峰值位于 `x = 338.1 mm (M=3.14)` 与 `x = 592.0 mm (M=2.19)`） |

---

## 四、OpenFOAM 1912 3D 7 孔同轴喷注器流场 CFD 报告（Vera）

- **求解器配置**：`Gmsh 4.12` 曲率加密 3D 四面体流道网格（`68,136` 单元）+ `OpenFOAM 1912 simpleFoam`（3D `k-epsilon` RANS，307 步完全收敛，最终速度/压力残差 `< 2.5e-6`，全局连续性误差 `4.78e-6`，直接基于 `outlet.vtp` 边界面片做面积加权流量积分）。
- **原始报告**：[injector_cfd_summary.json](../projects/rex_5kn/runs/iter_003/cfd_injector/injector_cfd_summary.json)

![OpenFOAM simpleFoam 68,136 单元 3D 7 孔同轴喷注器流线](../projects/rex_5kn/runs/iter_003/cfd_injector/injector_streamlines.png)

### 7 单元逐孔流量分配实测表

| 喷注单元 | Center | Outer-1 | Outer-2 | Outer-3 | Outer-4 | Outer-5 | Outer-6 | **均值 / 最大偏差** |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| **质量流量 (kg/s)** | `0.2637` | `0.2524` | `0.2531` | `0.2489` | `0.2570` | `0.2528` | `0.2521` | `0.2543 kg/s` / **`3.71 %`** |

- **VV-19 求解收敛性**：`PASS`（307 iterations）
- **VV-20 3D 喷注压降刚度**：**`19.01 % Pc`**（$\Delta P = 0.5514\text{ MPa}$，位于 `14–32%` 黄金稳定区，抑制低频喘振）→ **PASS**
- **VV-21 7 单元流量不均匀度**：**`3.71 %`**（较 Iter 2 的 71.5% 断崖式改善，优于 `<= 5.0%` 指标）→ **PASS**

---

## 五、CalculiX 2.21 结构静力（MEOP）与 12s 瞬态传热 FEA 报告（Vera）

- **网格与求解器**：`Gmsh 4.12` 共形轴对称双材料界面网格（`1,126` 节点，`2,059` 个 `CAX3` 单元，含紫铜内衬与 6061-T6 铝合金外壳干滑配合接触热阻）+ `CalculiX 2.21 (ccx)` `*STATIC`（1.25× MEOP = `3.625 MPa`）与 `*HEAT TRANSFER`（0 → 12.0 s 瞬态，14 个时间步零回退）。
- **原始报告**：[fea_summary.json](../projects/rex_5kn/runs/iter_003/fea/fea_summary.json)

### 5.1 MEOP 静力结构分析（VV-22 ~ VV-26）

![CalculiX 2.21 1.25x MEOP 结构 Von Mises 应力剖面云图](../projects/rex_5kn/runs/iter_003/fea/fea_stress_cutaway.png)

| 验证项 | 关键载荷 / 应力 | 实测结果 | 需求阈值 | 结论 |
| :--- | :--- | ---: | :--- | :---: |
| **VV-22 外壳结构安全系数** | 峰值 Von Mises `14.79 MPa`（6061-T6 热态屈服 `210 MPa`） | **`14.20 FoS`** | `>= 2.0` | **PASS** |
| **VV-23 喷注盘结构安全系数** | 压差弯曲峰值 `100.19 MPa`（含 7 孔削弱系数） | **`2.10 FoS`** | `>= 2.0` | **PASS** |
| **VV-24 螺栓法兰安全系数** | 法兰弯曲 `80.92 MPa (FoS=2.60)` / 10×M6 螺栓 `336.1 MPa (FoS=2.89)` | **`2.60 FoS`** | `>= 2.0` | **PASS** |
| **VV-25 螺栓预紧防分离裕度** | 总预紧力 / MEOP 端盖静水载荷 | **`1.88 ratio`** | `>= 1.5` | **PASS** |
| **VV-26 法兰密封面轴向张开变形** | O 形圈密封槽处最大轴向位移 | **`0.0069 mm`** | `<= 0.08 mm` | **PASS** |

### 5.2 12 秒瞬态传热分析（VV-27 ~ VV-29）

![CalculiX 2.21 12 秒瞬态传热温度云图与温升曲线](../projects/rex_5kn/runs/iter_003/fea/fea_thermal_12s.png)

| 燃烧时间 $t$ (s) | 0.5 s | 1.75 s | 3.75 s | 5.75 s | 7.75 s | 9.75 s | **12.0 s（关机）** | 安全限值 | 结论 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | :---: |
| **喉部紫铜内壁峰值 (K)** | 471.7 | 605.0 | 699.8 | 763.2 | 815.3 | 861.9 | **`909.8 K`** | `<= 920 K` | **PASS** (`VV-27`) |
| **外壳 6061-T6 外壁峰值 (K)** | 295.0 | 295.3 | 300.0 | 312.6 | 332.9 | 359.3 | **`393.9 K`** | `<= 430 K` | **PASS** (`VV-28`) |
| **O 形圈密封槽温度 (K)** | 295.1 | 297.5 | 312.6 | 336.3 | 364.1 | 393.5 | **`426.9 K`** | `<= 460 K` | **PASS** (`VV-29`) |

---

## 六、3 轴 CNC DFM 工艺审查与原型 BOM 成本报告（Forge — 第 5 Agent）

原始数据：[dfm_report.json](../projects/rex_5kn/runs/iter_003/dfm/dfm_report.json)

### 6.1 10 项 3 轴 CNC / 车削工艺规则（VV-30：10/10 PASS）
- `DFM-01` 最小结构壁厚：`4.05 mm`（≥ 4.0 mm）✅
- `DFM-02` 标准公制螺栓：`M6` ISO 4762 ✅
- `DFM-03` 套筒扳手径向净空：`11.30 mm`（≥ 2.0 mm）✅
- `DFM-04` 法兰螺栓边距：`8.00 mm`（≥ 7.5 mm / 1.25d）✅
- `DFM-05` 螺栓圆周间距：`61.6 mm`（≥ 15.0 mm / 2.5d）✅
- `DFM-06` 同轴喷注孔深径比：`L/D = 6.8, ID = 4.10 mm`（≤ 12.0，普通麻花钻车床可钻）✅
- `DFM-07` 喷注管壁厚与环缝公差：`wall = 1.00 mm, gap = 0.55 mm` ✅
- `DFM-08` 喷注孔最小筋宽：`16.80 mm`（≥ 3.0 mm）✅
- `DFM-09` 喷管内镗刀可达性（零倒扣）：`conv = 50.0°, div = 20.0°` ✅
- `DFM-10` 装配零干涉：`0.000 mm³` ✅

### 6.2 逐件原型 BOM 与机加工成本明细（VV-31：`$2,483.88 <= $2,500` PASS）

| 组件 | 材料 | 成品质量 | 毛坯质量 | 原料成本 | CNC 工时 / 加工费（\$85/h） | 小计 | 占比 |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Heat-Sink Liner** | C11000 ETP Cu | 9.064 kg | 27.99 kg | \$517.82 | 4.80 h / \$408.00 | **\$925.82** | 37.3% |
| **Outer Chamber-Nozzle Housing** | 6061-T6 Al | 4.478 kg | 23.45 kg | \$199.29 | 4.20 h / \$357.00 | **\$556.29** | 22.4% |
| **7-Element Injector Manifold Plate** | 6061-T6 Al | 2.186 kg | 3.86 kg | \$32.85 | 3.40 h / \$289.00 | **\$321.85** | 13.0% |
| **Oxidizer Manifold Dome Cap** | 6061-T6 Al | 0.792 kg | 6.47 kg | \$54.96 | 2.80 h / \$238.00 | **\$292.96** | 11.8% |
| **7× Coaxial Injector Posts** | C36000 Brass | 0.034 kg | 1.16 kg | \$16.31 | 1.76 h / \$149.60 | **\$165.91** | 6.7% |
| **Thrust Mount Flange** | 6061-T6 Al | 0.342 kg | 3.18 kg | \$27.06 | 1.60 h / \$136.00 | **\$163.06** | 6.6% |
| **Fasteners & Copper/Viton Seals** | Gr 12.9 + Cu/Viton | 0.197 kg | — | \$58.00 | 0.00 h / \$0.00 | **\$58.00** | 2.3% |
| **总计** | — | **17.093 kg** | **66.11 kg** | **\$906.29** | **18.56 h / \$1,577.60** | **\$2,483.88** | **100%** |

---

## 七、热试车（Hot-Fire）标定重点关注项（Clara 总师批注）

> [!WARNING]
> **以下 4 项均已通过 CDR，但余量较窄，建议作为首轮热试车测控与 0D/1D 系数标定的核心关注点**：
> 1. **`VV-27` 12s 喉部最高温（`909.8 K` vs `920 K`，余量 `10.2 K`）**：12s 末段温升斜率约 `21 K/s`，热试车应采用阶梯试车策略（`3s → 6s → 12s`）并埋设喉部热电偶实测校验 Bartz 液膜修正因子。
> 2. **`VV-23` 喷注盘安全系数（`2.10` vs `2.00`，余量 `+5.0%`）**：热试车前必须完成 `1.25× MEOP (3.625 MPa)` 冷水压静力试压。
> 3. **`VV-18` 马赫环数量（`2` cells，位于下限）**：高速摄影记录尾焰激波结构并结合室压传感器反推实际 $C_F$ 与出口压力比。
> 4. **`VV-31` 预算余量（`\$2,483.88` vs `\$2,500`，余量 `\$16.12`）**：下发 CNC 加工单前需锁定紫铜棒料报价。
