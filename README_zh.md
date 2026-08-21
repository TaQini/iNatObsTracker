# iNatObsTracker

从 [iNaturalist](https://www.inaturalist.org/) 观察记录生成 KML 轨迹。

iNatObsTracker 可以根据指定的 iNaturalist 用户名和日期范围获取观察记录，提取同时包含 GPS 坐标和观察时间的记录，并按照观察时间排序生成 KML 轨迹文件，可用于 Google Earth、QGIS 等软件。

> 📖 **English documentation:** [README.md](README.md)

## 功能

- 根据 iNaturalist 用户名查询观察记录

- 支持指定开始日期和结束日期

- 直接通过 iNaturalist API 获取 GPS 坐标

- 获取观察时间

- 按观察时间生成 KML 轨迹

- 为每条观察记录生成独立的 KML 标记点

- 支持俗名、学名或两者同时显示

- 支持通过 `locale` 指定俗名语言

- 默认使用简体中文俗名

- 不需要本地物种数据库

- 使用 iNaturalist 官方 API

- 不抓取 iNaturalist 观察详情网页，因此不会依赖网页 HTML 结构

- 按分类群（iconic_taxon_name）自动建立子文件夹分组

- 标记点图标按分类群颜色区分

- 描述中显示 geoprivacy 坐标隐私状态

- 输出 KMZ 文件，支持嵌入或在线引用照片

### 📷 观察照片嵌入

支持将 iNaturalist 观察照片嵌入或引用到 KMZ 文件中，可直接在 Google Earth、奥维地图等支持 KMZ 的软件中查看。

**显示方式：** 默认只显示第一张照片，点击 **"查看更多"** 可在标记点气泡内内联展开剩余照片，无需跳转到外部网页。

**照片尺寸**（`--photos`，默认 `1`）：

- `--photos 1`：large.jpg（默认）
- `--photos 2`：medium.jpg
- `--photos 3`：small.jpg
- `--photos 4`：original.jpg
- `--photos 0`：不使用照片

**照片来源模式**（`--mode`，默认 `online`）：

| 模式 | 下载 | 首张照片 | 剩余照片 |
|------|------|----------|----------|
| `online` | 不下载 | 在线 URL | 在线 URL |
| `offline` | 全部下载 | 本地 | 本地 |
| `mixed` | 仅首张 | 本地 | 在线 URL |

## 示例

以下为 iNatObsTracker 生成的 iNaturalist 观察轨迹，通过谷歌地球/奥维地图打开后的效果：

![iNatObsTracker google earth](google_earth.png)

![iNatObsTracker ovital](ovital_map.jpg)

## 环境要求

- Python 3.8+

- `requests`

安装依赖：

```bash

pip install requests

```

## 安装

```bash

git clone https://github.com/YOUR_USERNAME/iNatObsTracker.git

cd iNatObsTracker

pip install -r requirements.txt

```

也可以直接安装：

```bash

pip install requests

```

## 基本用法

```bash

python iNatObsTracker.py 用户名 开始日期 结束日期

```

例如：

```bash

python iNatObsTracker.py taqini 2026-08-20 2026-08-25

```

默认生成：

```text

taqini_2026-08-20_2026-08-25.kmz

```

## 名称显示方式

使用 `--name-mode` 控制 KML 和终端中显示的物种名称。

### 1：俗名

```bash

python iNatObsTracker.py taqini 2026-08-20 2026-08-25 --name-mode 1

```

例如：

```text

树麻雀

```

### 2：学名

```bash

python iNatObsTracker.py taqini 2026-08-20 2026-08-25 --name-mode 2

```

例如：

```text

Passer montanus

```

### 0：俗名 + 学名

```bash

python iNatObsTracker.py taqini 2026-08-20 2026-08-25 --name-mode 0

```

例如：

```text

树麻雀 | Passer montanus

```

参数对应关系：

| 参数值 | 显示内容 |

|------:|----------|

| `0` | 俗名 + 学名 |

| `1` | 俗名 |

| `2` | 学名 |

默认：

```text

--name-mode 1

```

## 语言设置

使用 `--locale` 控制 iNaturalist API 返回的本地化俗名。

默认：

```text

zh-CN

```

### 简体中文

```bash

python iNatObsTracker.py taqini 2026-08-20 2026-08-25 --locale zh-CN

```

### 英文

```bash

python iNatObsTracker.py taqini 2026-08-20 2026-08-25 --locale en-US

```

### 繁体中文

```bash

python iNatObsTracker.py taqini 2026-08-20 2026-08-25 --locale zh-TW

```

程序使用 iNaturalist API 返回的：

```text

taxon.preferred_common_name

```

作为俗名，因此不需要额外维护物种名称数据库。

## GPS 坐标

程序直接读取 iNaturalist observation 中的 `location` 字段。

例如：

```json

{

    "location": "34.5295916667,113.0052833333"

}

```

对应：

```text

Latitude:  34.5295916667

Longitude: 113.0052833333

```

只有同时存在：

```text

GPS 坐标

+

观察时间

```

的 observation 才会被加入轨迹。

## 观察时间

程序优先读取：

```text

time_observed_at

```

例如：

```text

2026-08-20T08:31:25+08:00

```

然后按照观察时间从早到晚排序。

## KML 输出

生成的 KMZ 包含一个按时间排序的：

```text

gx:Track

```

每个轨迹点包含：

- 观察时间

- 纬度

- 经度

同时，默认还会为每条 observation 创建独立的 KML `Placemark`，并按分类群（`iconic_taxon_name`，如 Insecta、Aves、Plantae）**自动建立子文件夹分组**。

每个标记点包含：

- 物种名称

- observation ID

- 观察时间

- 纬度

- 经度

- 坐标隐私状态（geoprivacy，如有）

- 对应的 iNaturalist observation 链接

- 嵌入照片（默认显示首张，点击"查看更多"展开剩余）

标记点图标**按分类群颜色区分**：

| 颜色 | 分类群 |
|------|--------|
| 蓝 | 两栖类、鸟类、辐鳍鱼、哺乳类、爬行类、其他动物 |
| 红 | 软体动物、蛛形纲、昆虫 |
| 绿 | 植物 |
| 粉 | 真菌 |
| 棕 | 色藻界（Chromista） |
| 紫 | 原生动物 |
| 黑 | 未知 |

## 支持的软件

生成的 KML 可以使用以下软件打开：

- Google Earth Pro

- Google Earth

- QGIS

- ArcGIS

- 其他支持 KML 的 GIS 软件

## 命令行参数

完整格式：

```text

python iNatObsTracker.py USERNAME START_DATE END_DATE [OPTIONS]

```

### `--locale`

设置 iNaturalist API 使用的语言区域。

默认：

```text

zh-CN

```

例如：

```bash

--locale en-US

```

### `--name-mode`

设置名称显示方式：

```text

0 = 俗名 + 学名

1 = 俗名

2 = 学名

```

默认：

```text

1

```

### `--photos`

照片尺寸。默认：`1`（large）。

```text

0 = 禁用

1 = large.jpg

2 = medium.jpg

3 = small.jpg

4 = original.jpg

```

### `--mode`

照片来源模式。默认：`online`。

| 模式 | 行为 |
|------|------|
| `online` | 全部使用 iNaturalist 在线 URL，不下载 |
| `offline` | 下载所有照片到 KMZ，全部使用本地路径 |
| `mixed` | 仅下载首张照片，剩余使用在线 URL |

### `-o` / `--output`

指定输出 KMZ 文件名。

例如：

```bash

python iNatObsTracker.py \

    taqini \

    2026-08-20 \

    2026-08-25 \

    -o birding_track.kmz

```

### `--no-placemarks`

只生成轨迹，不生成每条 observation 的独立标记点。

```bash

python iNatObsTracker.py \

    taqini \

    2026-08-20 \

    2026-08-25 \

    --no-placemarks

```

### `--delay`

设置 API 请求之间的等待时间。

默认：

```text

0.15 秒

```

例如：

```bash

python iNatObsTracker.py \

    taqini \

    2026-08-20 \

    2026-08-25 \

    --delay 0.5

```

## 常用示例

### 简体中文俗名

```bash

python iNatObsTracker.py \

    taqini \

    2026-08-20 \

    2026-08-25

```

### 简体中文俗名 + 学名

```bash

python iNatObsTracker.py \

    taqini \

    2026-08-20 \

    2026-08-25 \

    --locale zh-CN \

    --name-mode 0

```

### 英文俗名

```bash

python iNatObsTracker.py \

    taqini \

    2026-08-20 \

    2026-08-25 \

    --locale en-US \

    --name-mode 1

```

### 只显示学名

```bash

python iNatObsTracker.py \

    taqini \

    2026-08-20 \

    2026-08-25 \

    --name-mode 2

```

### 指定输出文件

```bash

python iNatObsTracker.py \

    taqini \

    2026-08-20 \

    2026-08-25 \

    -o my_birding_track.kmz

```

## 工作流程

```text

iNaturalist Observations

          |

          v

    iNatObsTracker

          |

          v

 GPS + Observation Time

          |

          v

       KML Track

          |

          v

 Google Earth / QGIS / Ovital Map

```

## 工作原理

iNatObsTracker 使用 iNaturalist 官方 API 获取 observation 数据。

对于每条 observation，程序主要读取：

```text

location

time_observed_at

taxon.preferred_common_name

taxon.name

```

其中：

- `location`：GPS 坐标

- `time_observed_at`：观察时间

- `taxon.preferred_common_name`：本地化俗名

- `taxon.name`：学名

例如：

```json

{

    "location": "34.5295916667,113.0052833333",

    "time_observed_at": "2026-08-20T08:31:25+08:00"

}

```

程序只将同时具有 GPS 和观察时间的 observation 加入轨迹，然后按照观察时间排序，并写入 KML `gx:Track`。

## 为什么需要 iNatObsTracker？

iNaturalist 非常适合记录生物观察，但 observation 记录本身并不是连续 GPS 轨迹。

iNatObsTracker 可以将一次野外调查或观鸟活动中的多个 observation 按照时间和空间位置连接起来，从而得到一个基于 observation 的时间序列轨迹。

适用于：

- 观鸟活动

- 生物多样性调查

- 野外科学调查

- 自然观察

- 野外路线回溯

- observation 空间分布可视化

- 将物种记录与地理轨迹结合

## 注意事项

iNatObsTracker 生成的是**基于 observation 的轨迹**，不是实际 GPS 行走轨迹。

例如实际行走路线可能是：

```text

A ----------------------------- B

 \                             /

  \                           /

   \--------- C -------------/

```

而 observation 轨迹可能只有：

```text

A ----------------------------- B

```

因此，两条 observation 之间的连线只是空间上的连接，并不代表用户实际经过的路线。

轨迹效果取决于：

- observation 数量

- observation 的空间分布

- observation GPS 坐标精度

- observation 时间精度

如果需要完整的实际移动轨迹，应使用专门的 GPS 轨迹记录工具。

## API

本项目使用 iNaturalist 官方 API：

```text

https://api.inaturalist.org/v1/observations

```

程序不抓取单条 iNaturalist observation 网页，而是直接使用 API 获取数据。

## 项目结构

```text

iNatObsTracker/

├── iNatObsTracker.py

├── README.md

├── README_zh-CN.md

├── requirements.txt

├── LICENSE

└── .gitignore

```

## License

MIT License

Copyright (c) 2026

详见 [LICENSE](LICENSE)。

## Disclaimer

本项目是独立开发的开源工具，与 iNaturalist 没有隶属、合作或官方授权关系。

使用本项目时，请遵守 iNaturalist API 的相关使用规范和限制。

