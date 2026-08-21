# iNatObsTracker

从 [iNaturalist](https://www.inaturalist.org/) 观察记录生成 KML/KMZ 轨迹。

iNatObsTracker 支持灵活的查询过滤器（用户名、地理圆形、矩形区域、月份、分类群、研究级别）和日期范围，获取观察记录后提取同时包含 GPS 坐标和观察时间的记录，按时间排序生成 KML/KMZ 轨迹文件，可用于 Google Earth、QGIS、奥维地图等软件。

> 📖 **English documentation:** [README.md](README.md)

## 功能

### 查询过滤器

- **按用户**（`--user` / `-u`）：按 iNaturalist 用户名过滤
- **按地理圆形**（`--range` / `-r`）：按中心点 + 半径（km）过滤
- **按矩形区域**（`--bbox` / `-b`）：按西南角 + 东北角坐标过滤
- **按地点 ID**（`--place` / `-p`）：按 iNaturalist 地点 ID 过滤（如 `6907`）
- **按月份**（`--month` / `-m`）：按月份过滤，如 `7,8` 表示 7、8 月
- **按分类**（`--taxon` / `-t`）：智能识别——传数字（如 `343621`）当具体物种 `taxon_id`，传名称（如 `Insecta,Aves`）当 `iconic_taxa` 大类过滤
- **按分类单元 ID**（`--taxon-id`）：按特定分类单元 ID 过滤（如物种/属 ID）
- **按研究级别**（`--quality` / `-q`）：按 `research`（研究级）或 `needs_id` 过滤
- **简易查询**（`--url`）：直接粘贴 iNaturalist 观察列表 URL，自动提取所有参数
- `--user`、`--range`、`--bbox`、`--place` 至少提供一个；所有过滤器可任意组合

### 观察数据

- 直接通过 iNaturalist API 获取 GPS 坐标
- 获取观察时间
- 按时间生成 KML 轨迹（`gx:Track`）
- 为每条观察生成独立标记点
- 支持俗名、学名或两者同时显示
- 支持通过 `locale` 指定俗名语言（默认简体中文）
- 不需要本地物种数据库
- 使用 iNaturalist 官方 API

### 标记点组织与图标

- **分类群子文件夹**：标记点在 `Observations` 下按 `iconic_taxon_name`（Insecta、Aves、Plantae 等）自动分组
- **按分类群颜色区分图标**（7 种颜色）
- **研究级圆形图标**：`quality_grade=research` 的观察使用圆形图标，其余使用空白旗帜图标
- **坐标遮盖标记**：`geoprivacy=obscured` 时，标记点名称前加 `*`

### 标记点描述

每个标记点气泡包含：

- **标题**：俗名（可点击跳转 iNaturalist 物种页）+ 学名 + 研究级别徽章（同一行）
  - 研究级：浅绿背景白字"研究级"
  - 待鉴定：浅黄背景灰字"待鉴定"
  - 随意：灰背景灰字"随意"
- 观察日期（格式 `YYYY-MM-DD HH:MM:SS`）
- 位置描述（`place_guess` 字段，如 "中国北京市海淀区"）
- 位置坐标（纬度, 经度）+ 坐标隐私状态（如有）
- **观察 ID**（可点击跳转到 iNaturalist 原页面）
- **观察者用户名**（可点击跳转到其 iNaturalist 主页）
- **分类学层级树**：从界到种的完整分类链，iNat 风格嵌套缩进显示，每个分类单元可点击跳转；当前物种高亮
- **照片尺寸切换按钮**（4 个：small / medium / large / original）
- **嵌入照片**，点击"查看更多"内联展开（不跳转外部网页）
- **照片版权/署名信息**（去重后小字灰色显示）

### 照片嵌入

- 默认照片尺寸：`large`（`--photos 1`，默认开启）
- 三种照片来源模式（`--mode`）：`online`、`offline`、`mixed`
- 默认只显示第一张，点击"查看更多"内联展开剩余照片
- **照片尺寸切换按钮**：照片上方有 4 个按钮（`small`、`medium`、`large`、`original`），点击可即时切换所有照片尺寸
- 每条观察都显示版权信息（单张或多张照片均显示）

### 输出

- 输出 KMZ 文件，支持嵌入或在线引用照片
- 轨迹（`iNaturalist Track`）默认隐藏，可在图层面板中勾选显示
- 输出文件名根据过滤器和日期范围自动生成

## 快速开始

```bash
pip install requests
```

### 按用户查询

```bash
python iNatObsTracker.py 2026-08-20 2026-08-25 --user taqini
```

### 按地理圆形查询

```bash
python iNatObsTracker.py 2026-08-20 -r 34.5978 113.8550 5.0
```

### 按矩形区域查询

```bash
python iNatObsTracker.py 2026-08-20 -b 34.4557 112.9042 34.5123 112.9668
```

### 按地点 ID 查询

```bash
python iNatObsTracker.py 2026-08-20 -p 6907
```

### 按具体物种查询（`-t` 传数字）

```bash
python iNatObsTracker.py 1999-08-20 2026-08-20 -t 343621 -u taqini
```

`-t` 智能识别：传数字当具体物种 `taxon_id`，传名称（如 `Insecta,Aves`）当 `iconic_taxa` 大类。

### 直接粘贴 iNaturalist URL（自动提取所有参数）

```bash
python iNatObsTracker.py --url "https://www.inaturalist.org/observations?d1=2024-08-07&place_id=6907&user_id=renko30830&iconic_taxa=Aves"
```

### 组合查询

```bash
python iNatObsTracker.py 2020-01-01 2026-12-31 -r 34.5 113.8 50 -m 7,8 -t Insecta,Aves -q research
```

## 查询过滤器

### 必填（至少一个）

| 选项 | 参数 | 说明 |
|------|------|------|
| `-u`, `--user` | `USERNAME` | iNaturalist 用户名 |
| `-r`, `--range` | `LAT LNG RADIUS` | 地理圆形，半径单位 km |
| `-b`, `--bbox` | `SWLAT SWLNG NELAT NELNG` | 矩形区域，西南角 + 东北角 |
| `-p`, `--place` | `PLACE_ID` | iNaturalist 地点 ID（如 `6907`） |

### 可选（可与任意必填过滤器组合）

| 选项 | 参数 | 说明 |
|------|------|------|
| `-m`, `--month` | `MONTHS` | 逗号分隔的月份（1–12），如 `7,8` |
| `-t`, `--taxon` | `TAXA` | 分类过滤：数字（如 `343621`）→ 具体物种 taxon_id；名称（如 `Insecta,Aves`）→ iconic_taxa 大类 |
| `--taxon-id` | `TAXON_ID` | 特定分类单元 ID（物种/属等），如 `1455918` |
| `-q`, `--quality` | `research` / `needs_id` | 研究级别过滤 |
| `--url` | `URL` | 粘贴 iNaturalist 观察列表 URL，自动提取所有参数 |

**`--taxon` 用法：** 传数字（如 `343621`）当具体物种 `taxon_id`；传名称当 `iconic_taxa` 大类，可选值：`Aves`、`Insecta`、`Plantae`、`Fungi`、`Mammalia`、`Reptilia`、`Amphibia`、`Arachnida`、`Mollusca`、`Actinopterygii`、`Protozoa`、`Chromista`

## 日期范围

位置参数。`--url` 提供 `d1`/`d2` 时可省略：

```bash
python iNatObsTracker.py START_DATE [END_DATE]
```

- 单日期：`2026-08-20`（结束日期默认为同一天）
- 范围：`2026-08-13 2026-08-20`

## 照片选项

### `--photos`（默认：`1`）

| 值 | 尺寸 |
|---:|------|
| `0` | 禁用 |
| `1` | large.jpg（默认） |
| `2` | medium.jpg |
| `3` | small.jpg |
| `4` | original.jpg |

### `--mode`（默认：`online`）

| 模式 | 下载 | 首张照片 | 剩余照片 |
|------|------|----------|----------|
| `online` | 不下载 | 在线 URL | 在线 URL |
| `offline` | 全部下载 | 本地 | 本地 |
| `mixed` | 仅首张 | 本地 | 在线 URL |

## 名称显示方式（`--name-mode`，默认：`1`）

| 值 | 显示内容 |
|---:|----------|
| `0` | 俗名 + 学名 |
| `1` | 俗名 |
| `2` | 学名 |

## 语言设置（`--locale`，默认：`zh-CN`）

控制 iNaturalist API 返回的本地化俗名。示例：`zh-CN`、`en-US`、`zh-TW`。

## 分类群颜色对照表

标记点图标按 `iconic_taxon_name` 颜色区分：

| 颜色 | 分类群 |
|------|--------|
| 蓝 | 两栖类、鸟类、辐鳍鱼、哺乳类、爬行类、其他动物 |
| 红 | 软体动物、蛛形纲、昆虫 |
| 绿 | 植物 |
| 粉 | 真菌 |
| 棕 | 色藻界（Chromista） |
| 紫 | 原生动物 |
| 黑 | 未知 |

研究级观察使用**圆形**图标（`wht-circle.png`），其余使用**空白旗帜**图标（`wht-blank.png`）。两种形状均应用对应颜色。

## 其他选项

| 选项 | 说明 | 默认值 |
|------|------|--------|
| `-o`, `--output` | 输出 KMZ 文件名 | 自动生成 |
| `--no-placemarks` | 只生成轨迹，不生成标记点 | 关闭 |
| `--delay` | API 请求间隔（秒） | `0.15` |

## 支持的软件

- Google Earth Pro / Google Earth
- QGIS
- ArcGIS
- 奥维地图（Ovital Map）
- 其他支持 KML/KMZ 的 GIS 软件

## 工作原理

iNatObsTracker 使用 iNaturalist 官方 API（`https://api.inaturalist.org/v1/observations`）。对于每条观察，程序读取：

- `location` — GPS 坐标
- `time_observed_at` — 观察时间
- `taxon.preferred_common_name` — 本地化俗名
- `taxon.name` — 学名
- `taxon.iconic_taxon_name` — 分类群（用于颜色和分组）
- `taxon.min_species_taxon_id` — 物种 ID（用于俗名跳转链接）
- `taxon.ancestor_ids` — 祖先分类单元 ID 列表（用于构建分类学层级树）
- `geoprivacy` — 坐标隐私状态
- `quality_grade` — 研究级别（research / needs_id / casual）
- `place_guess` — 位置描述
- `user.login` — 观察者用户名
- `photos[].attribution` / `photos[].license_code` — 照片版权

获取观察后，程序批量调用 taxa API（`https://api.inaturalist.org/v1/taxa?id=...`）获取所有祖先分类单元的名称、阶元和本地化俗名，用于构建分类学层级树。

只有同时具有 GPS 坐标和观察时间的观察才会被加入轨迹。观察按时间排序后写入 KML `gx:Track`。

## 注意事项

iNatObsTracker 生成的是**基于观察记录的轨迹**，不是实际 GPS 行走轨迹。两条观察之间的连线只是空间上的连接，不代表实际经过的路线。轨迹效果取决于观察数量、空间分布、GPS 坐标精度和时间精度。如需完整的实际移动轨迹，应使用专门的 GPS 轨迹记录工具。

## License

MIT License. Copyright (c) 2026. 详见 [LICENSE](LICENSE)。

## 免责声明

本项目是独立开发的开源工具，与 iNaturalist 没有隶属、合作或官方授权关系。使用本项目时，请遵守 iNaturalist API 的相关使用规范和限制。
