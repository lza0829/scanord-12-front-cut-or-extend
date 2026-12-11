# 场序 scanord

扫描线时序控制器（行/场同步 · 消隐 · 有效像素窗）。

合取：波形仿真过 ∧ 中途清场 ∧ 肩宽装载 ∧ 综合无锁存 ∧ 双册对读 ∧ 并跑区分 ∧ 坐标对拍 ∧ **前肩归类两面不变量**。

```sh
docker compose up -d --build
# 观测 http://127.0.0.1:9700
# API   http://127.0.0.1:14700/api/health
```

体量：多模块 RTL、多套激励、23 份夹具、30 策略空桩、12 页中文观测（右侧索引杂志栏，非双槽换皮）。

## 前肩归类：cut 即灭 / extend 仍算有效（全仓唯一口径）

行计数器段顺序固定为 `sync(行同步) → back(后肩) → active(有效) → front(前肩) → total`。
后肩结束处就是窗口起点 `h_sync + h_back`（旧规矩），**两种归类下都不移动**；
邻路槽乙旁路在后肩一侧的窗口起点读数恒为 `4+3=7`，不得被本路串改。

前肩段内携带原始有效标记，有两种**互斥相反**的归类，全仓（React 有效窗格、消隐肩宽、
坐标校尺、通关总页、邻签禁串、FastAPI、Python harness、RTL、合取闸）只跟随同一个持久化选择，
绝不在长前肩与零前肩样本之间临时改换原则：

| 面 | 含义 | RTL `mode_cut` | wide_porch（h_sync4+h_back5+h_active16+**h_front4**） | front_zero（h_front=0） |
| --- | --- | --- | --- | --- |
| `cut` 即灭 | 前肩段内有效标记强制置无效，有效拍只计 `h_active` | 1 | **16** | **16** |
| `extend` 仍算有效 | 前肩段内有效标记保持有效，有效拍计 `h_active+h_front` | 0 | **20** | **16** |

长样两面之差恰为一整段前肩（`20-16=4`）；零前肩对照两面同值（均为 16）。
切换到另一面后结果必须对调；选择写入 `policies/front_class.selection`（原子替换），
冷启动后的全新进程仍读到同一面；台账镜像在 `data/runs/front_class_state.json`，
切换流水在 `data/runs/front_class_switch.log`。优先级：显式参数 > 环境变量
`SCANORD_FRONT_MODE` > 选择文件 > 默认 `cut`（与全部既有夹具和 RTL 默认行为一致）。

### 命令行

```sh
python3 -m harness.front_class status --json     # 当前面 + 两面矩阵 + 不变量
python3 -m harness.front_class read-mode        # 只打印 cut/extend（冷启动探针）
python3 -m harness.front_class set extend         # 切换并持久化（接受中文：即灭/仍算有效）
python3 -m harness.front_class counts wide_porch --json
python3 -m harness.front_class matrix --json
python3 -m harness.front_class check             # 不变量闸，打印 FRONT_CLASS_CHECK_PASS
```

### HTTP API

- `GET /api/front-class`：当前模式、两面矩阵、不变量、选项与长样逐拍格子。
- `POST /api/front-class`，body `{"mode": "cut"|"extend"|"即灭"|"仍算有效"}`：切换并持久化，返回同一载荷。
- `GET /api/window`：除通用 `title/summary/lines/table/ok` 外，额外返回 `grid`（逐拍格子，
  前肩格 `lit` 随归类翻转）；`/api/porch`、`/api/coords`、`/api/suite` 的有效集合行共用同一口径。

前端顶栏有全局「前肩归类」分段开关；切换成功后广播 `scanord:front-mode-changed`，
所有 GET 页（含有效窗格逐拍格）自动重取，消隐肩宽/邻签禁串/通关总页自动重跑汇总。

### RTL 与验收

- `rtl/front_class.v`：纯组合 `de_adj = de_raw & ~(in_front & mode_cut)`（无锁存，可综合）。
- `rtl/scan_core.v` 参数 `FRONT_CUT`（默认 `1'b1`=即灭），把前肩段（行前肩 ∧ 场有效纵窗）
  注入分类器；默认面下与历史 `de_raw` 逐拍一致，既有 TB 的 128 有效像素契约不变。
- `tb/tb_front_class.v`：叶子 8 组合真值表 + cut/extend 双核 3000 拍监控，
  证明 cut 面前肩命中全灭、extend 面前肩全保留、两面后肩起点都被观测到。

```sh
sh scripts/run_front.sh     # RTL 前肩激励 + verify_front_class.py + unittest
sh scripts/run_conj.sh      # 全合取（含 run_front 与 yosys 综合净室），结尾 ALL_CONJ_PASS
```

`scripts/verify_front_class.py` 逐项验收：16↔20 互斥且 Δ=4、零样同值 16、CLI 切换与
冷启动新进程读数、双线程邻签两种模式下 `slot_b/probe.txt` 的 `window_start_h=7`、
各页面载荷跟随、RTL 日志 `FRONT_RTL_PASS`，收尾恢复起始归类并打印 `FRONT_CLASS_PASS`。

## 目录约定

- `harness/front_class.py`：前肩归类唯一裁决（几何、计数、逐拍格子、矩阵、不变量、API/CLI 载荷）。
- `policies/front_class.selection`：持久化选择（冷启动权威）；`policies/front_cut|front_extend/axes.txt`：两面分叉/不变项说明。
- `data/fixtures/wide_porch`：长前肩样本（h_front=4，16/20 对调）；`data/fixtures/front_zero`：零前肩对照（两面同 16）。
- `backend/app/main.py`：FastAPI 控制面（`/api/front-class` 等）；`frontend/`：React + Vite 杂志栏观测台。
