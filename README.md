# Solar System Orbit Simulator — Workstream A: Planets & Moon Ephemeris Pipeline

太阳系行星及卫星轨道模拟器 **Workstream A（行星内核管线）** 的独立实现。严格遵循 Coordinator 锁定的接口契约、坐标系、物理单位与 NAIF ID 映射，确保通过人工门卫审查。

## 锁定约定（Coordinator Locked Contract）

| 约定项 | 锁定值 | 说明 |
| --- | --- | --- |
| 数据源 | JPL DE440s (`de440s.bsp`) | 覆盖 **1849–2150**，来源：[NAIF Generic Kernels](https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/) |
| 坐标框架 | `ECLIPJ2000` | J2000 平黄道坐标系（Skyfield 对应 [`ecliptic_J2000_frame`](https://rhodesmill.org/skyfield/api.html)） |
| 坐标原点 | `SSB`（NAIF ID `0`） | 太阳系质心（Solar System Barycenter） |
| 位置 / 速度单位 | `m` / `m/s` | 3 维 `np.float64` 向量 |
| 历元输入 | UTC 字符串 | 严格支持 `"YYYY-MM-DD"` 或 `"YYYY-MM-DDTHH:MM:SS"` |
| 后端优先级 | `pykep` 优先，回退 `Skyfield` | `create_backend()` 自动尝试 `pykep`，不可用时无缝回退至 `Skyfield`，接口完全不变 |
| 内核管理 | `kernels/` 加入 `.gitignore` | 内核文件不提交仓库，由 `scripts/download_kernels.py` 或 CI 缓存下载 |

### 锁定 NAIF ID 映射与质心（Barycenter）说明

对外接口严格接收以下 10 个锁定 NAIF ID（绝不修改）：

| 天体 | 对外锁定 NAIF ID | `de440s.bsp` 内部查询 Segment ID | 说明 |
| --- | :---: | :---: | --- |
| 太阳 (Sun) | `"10"` | `10` | 直接体心段 |
| 水星 (Mercury) | `"199"` | `199` | 直接体心段 |
| 金星 (Venus) | `"299"` | `299` | 直接体心段 |
| 地球 (Earth) | `"399"` | `399` | 直接体心段 |
| 月球 (Moon) | `"301"` | `301` | 直接体心段 |
| 火星 (Mars) | `"499"` | `4` | 行星系统质心（Mars Barycenter） |
| 木星 (Jupiter) | `"599"` | `5` | 行星系统质心（Jupiter Barycenter） |
| 土星 (Saturn) | `"699"` | `6` | 行星系统质心（Saturn Barycenter） |
| 天王星 (Uranus) | `"799"` | `7` | 行星系统质心（Uranus Barycenter） |
| 海王星 (Neptune) | `"899"` | `8` | 行星系统质心（Neptune Barycenter） |

> **显式质心说明**：JPL `de440s.bsp`（14 segments）仅提供火星及外行星的**行星系统质心段**（`4, 5, 6, 7, 8`），不包含 `499–899` 单体段或卫星段。代码内部在查询 `de440s.bsp` 时将 `"499"`–`"899"` 映射至 `4`–`8` 并附有显式注释——因为本模拟器渲染的是行星绕太阳系质心（SSB）的轨道，而非卫星相对于母行星的位置；同时对外契约仍严格锁定为 `"499"`–`"899"`。

> **关于 `pykep` 与 `spiceypy` 的技术备注**：Coordinator 约定优先使用 `pykep`（ESA 轨道力学库，其 SPICE 功能通过 `pykep.util.load_spice_kernel` / `pykep.planet.spice` 提供，[esa/pykep #58](https://github.com/esa/pykep/issues/58)），主要通过 conda-forge 分发；NAIF SPICE Toolkit 的独立 Python 封装则是 `spiceypy`（[NAIF Links](https://naif.jpl.nasa.gov/naif/links.html)）。本实现未擅自替换为 `spiceypy`，而是严格按约定保留 `pykep` 优先 + `Skyfield` 回退链路。

## 快速开始

```bash
# 1. 安装包与 Skyfield 回退后端（以及测试依赖）
pip install -e ".[dev]"

# （可选）若环境已配置 conda-forge，可安装 pykep 作为优先后端：
# 此适配器使用 PyKEP 2.x 的 util 和 planet.spice 接口。
# 3.x 改用了 utils 和 udpla。如无兼容版本，保留 Skyfield 即可。
# conda install -c conda-forge 'pykep>=2,<3'

# 2. 从 NAIF 下载并缓存 de440s.bsp 到 kernels/（已加入 .gitignore）
python scripts/download_kernels.py

# 3. 运行门卫契约测试、单元测试及 DE440s 集成测试
pytest
```

## 接口示例

```python
from ephemeris_pipeline import BODY_NAIF_IDS, BodyState, EphemerisBackend, create_backend

backend: EphemerisBackend = create_backend()  # 优先 pykep，不可用时自动回退 Skyfield
earth: BodyState = backend.state(BODY_NAIF_IDS["earth"], "2026-11-21T00:00:00")

print("Position (m, ECLIPJ2000, SSB):", earth.position_m, earth.position_m.dtype)
print("Velocity (m/s, ECLIPJ2000, SSB):", earth.velocity_ms, earth.velocity_ms.dtype)
```

## 目录结构

```text
.
├── .github/workflows/ci.yml        # GitHub Actions CI（pykep 优先、Skyfield 回退、DE440s 缓存与集成测试）
├── .gitignore                      # 忽略 kernels/ 与 *.bsp 内核文件
├── pyproject.toml                  # 包配置与可选依赖
├── scripts/
│   └── download_kernels.py         # NAIF de440s.bsp 下载与 DAF/SPK 校验缓存脚本
├── src/ephemeris_pipeline/
│   ├── constants.py                # 锁定坐标系、单位、NAIF ID 及显式质心映射
│   ├── epoch.py                    # 严格 UTC 历元解析与 1849–2150 覆盖范围校验
│   ├── interface.py                # EphemerisBackend 抽象类与 BodyState(float64) 契约
│   ├── factory.py                  # pykep 优先 -> Skyfield 回退工厂
│   └── backends/
│       ├── pykep_backend.py        # pykep SPICE 后端
│       └── skyfield_backend.py     # Skyfield (ecliptic_J2000_frame) 回退后端
└── tests/
    ├── test_contract_gatekeeper.py # 人工门卫契约校验（坐标系、单位、NAIF ID、签名、.gitignore）
    ├── test_epoch.py               # UTC 历元格式与边界测试
    ├── test_backends.py            # pykep/Skyfield 后端与自动回退单元测试
    └── test_integration_de440s.py  # 真实 DE440s 内核物理合理性集成测试
```
