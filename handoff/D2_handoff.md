# D2 组内交接

## 做了什么

在 RTX 5080 上跑完 Zero-DCE++、SCI、CLAHE 和 Gamma 四种方法。用 LOLv1 的 15 对低照度图和参考图算出 PSNR、SSIM，并分别记录 CUDA 和 CPU 路径的单图耗时。另准备 24 张公开夜间道路图片和 1 段短视频，生成四套静态图结果、四份增强视频和两张对比图。

## 产出文件

| 想看什么 | 去哪里找 |
|---|---|
| D1 权重来源、SHA-256 和第一张图的验证 | [D1 数据与权重](../docs/d1_data_and_weights.md) · [D1 交接](D1_handoff.md) |
| 可放进报告的实验设置和指标表 | [D2 实验记录](../docs/d2_results.md) · [汇总 CSV](../results/d2/lol_metrics_summary.csv) |
| 报告与 PPT 对比图 | [LOLv1 三图对比](../figures/d2_lol_grid.png) · [公开夜间道路三图对比](../figures/d2_night_grid.png) |
| 10.96 秒增强视频 | [Zero-DCE++](../results/d2/night/zero_dcepp_road_001.mp4) · [SCI](../results/d2/night/sci_road_001.mp4) · [CLAHE](../results/d2/night/clahe_road_001.mp4) · [Gamma](../results/d2/night/gamma_road_001.mp4) |
| 视频输入和素材署名 | [道路源视频](../data/night_road/videos/road_001.webm) · [素材说明](../docs/d2_night_samples.md) · [逐项来源](../data/night_road/sources.csv) |
| 原尺寸输出和逐图数据 | `results/d2/lol/<method>/` · `results/d2/night/<method>/` · [逐图指标](../results/d2/lol_metrics_per_image.csv) · [逐图测速](../results/d2/timings_per_image.csv) |
| 如何复跑和检查进度 | [复跑命令](../docs/d2_results.md#复跑) · [运行日志](../logs/d2-batch.log) · [P1 检查点](../checkpoints/P1.md) |

## 已知问题

- 深圳实拍素材待补。本轮道路图与视频在报告和 PPT 中统一标为「公开夜间道路样本」。
- Commons 原始媒体返回 HTTP 429，下载改用照片缩略图和 480p 视频。四份增强视频均为无音轨 H.264 MP4，可与源视频对照。
- LOLv1 的 PSNR 和 SSIM 排名不同。SCI medium 的训练样本与 LOLv1 测试集是否重叠待确认。

## 下一步

- **甲 · D3**。对公开夜间道路输入和四种方法输出计算 NIQE，整理 PSNR、SSIM、NIQE 与测速图表，保留单图结果和指标口径。
- **丙 · D4**。复用 `code/infer.py` 实现图片和视频的上传、增强及前后对比，并用本轮道路源视频验证逐帧输出。两张对比图和四份增强视频可用于课程设计报告与 PPT。
