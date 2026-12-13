# D2 公开夜间道路样本

本机未找到 `data/shenzhen/`，本次使用 Wikimedia Commons 的 24 张夜间道路照片和 1 段柏林 A100 高速公路夜景视频。报告、Demo 和 PPT 统一标为「公开夜间道路样本」，用增强前后对比展示方法效果。

| 本地位置 | 数量 | 处理方式 |
|---|---:|---|
| `data/night_road/images/road_001.jpg` 至 `road_024.jpg` | 24 张 | 获取 Commons 的 960 px 宽缩略图，校正 EXIF 方向，统一转换为 RGB JPEG，长边限制为 1280 px |
| `data/night_road/videos/road_001.webm` | 1 段 | 保留下载的 480p VP9 转码文件。来源页原视频标注时长 11.181 秒。本地视频流可解码 274 帧，854 × 480，25 fps |
| `results/d2/night/<method>_road_001.mp4` | 4 段 | 各方法增强全部 274 帧，输出 854 × 480、25 fps、10.96 秒的无音轨 H.264 MP4 |

下载原始媒体时 Commons 返回 HTTP 429，于是照片改用站点缩略图，视频改用站点提供的 480p 转码。另有一张候选照片无法解析文件页，换成已核实的法兰克福夜景。实际请求地址和处理过程见[来源清单](../data/night_road/sources.csv)与[运行日志](../logs/d2-batch.log)。

## 逐项来源与许可

[来源清单](../data/night_road/sources.csv)逐项记录本地文件名、标题、作者、许可证及版本、许可证链接、来源页、实际下载链接和下载内容的 SHA-256。照片的散列值对应下载的媒体，项目内 JPEG 经过转换。

| 来源页标注的许可 | 数量 |
|---|---:|
| CC BY | 5 |
| CC BY-SA | 13 |
| CC0 | 5 |
| 公有领域 | 2 |
| 合计 | 25 |

道路对比图使用 `road_001.jpg`（Almanta）、`road_002.jpg`（Connor Cunningham）和 `road_003.jpg`（Samuel Omuko），三张均标注 CC BY-SA 4.0。演示视频 `road_001.webm` 的作者为 LarsMueller，来源页标注 CC0。引用道路图时附原题名、作者、来源页和许可，并注明裁缩或增强处理。各文件的完整署名信息见[来源清单](../data/night_road/sources.csv)。
