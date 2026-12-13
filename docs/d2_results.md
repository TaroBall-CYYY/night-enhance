# D2 批量增强与基础指标

## 方法

- **Zero-DCE++**。网络为每个颜色通道估计像素级调整曲线并迭代增强。本项目加载官方 Epoch99 权重，在缩小后的图像上估计曲线参数，再在原分辨率应用曲线。[方法论文和权重](../papers/method-papers.md) · [D1 权重记录](d1_data_and_weights.md)
- **SCI**。SCI 估计像素级照明，使用输入与照明的逐像素比值恢复亮度。本项目加载官方 medium 权重，推理使用照明估计模块。[方法论文](../papers/method-papers.md) · [D1 权重记录](d1_data_and_weights.md)
- **CLAHE**。先将 RGB 转换到 Lab，在 L 通道分块均衡直方图，通过裁剪限制局部对比度增益。本项目使用 `clipLimit=2.0`、`tileGridSize=(8, 8)`，再转回 RGB。[实现](../code/infer.py)
- **Gamma**。对每个 RGB 通道的归一化像素值应用幂律变换 `y=x^γ`。本实验固定 `γ=0.45`，用 8 位查找表逐像素处理。[实现](../code/infer.py)

## 实验设置

- LOLv1 使用全部 15 对 600 × 400 测试图，逐张与同名正常曝光参考图评分。scikit-image 0.26.0 的 `peak_signal_noise_ratio` 和 `structural_similarity` 接收归一化至 `[0, 1]` 的 RGB 像素，`data_range=1.0`，SSIM 使用 `channel_axis=-1`，其余参数保留默认值。SD 为 15 张图的样本标准差。[评估脚本](../code/evaluate.py)
- 公开夜间道路样本含 24 张图和 1 段视频。道路静态图有 11 种分辨率，长边为 960–1280 px。道路素材无成对参考图，D2 用于定性对比和测速，NIQE 留给 D3。[素材记录](d2_night_samples.md)
- GPU 为 RTX 5080，CPU 为 AMD Ryzen 7 9800X3D，PyTorch 与 OpenCV 各设置 4 个 CPU 线程。两个深度模型用 CUDA 生成实验输出，同时在 CPU 上另测单图耗时。CLAHE 和 Gamma 使用 CPU。按方法、设备和输入分辨率预热 3 次，每张图计时一次，CUDA 计时前后同步。计时覆盖增强调用及其数据传输和输出转换，文件读写与视频编解码位于计时区间之外。[批量脚本](../code/batch_infer.py) · [环境记录](../ENVIRONMENT.md) · [批量日志](../logs/d2-batch.log)

## LOLv1 指标

| 方法 | PSNR（dB，均值 ± SD） | SSIM（均值 ± SD） |
|---|---:|---:|
| Zero-DCE++ | **15.3550** ± 4.6594 | 0.57255 ± 0.12708 |
| SCI | 14.8538 ± 4.4251 | 0.52741 ± 0.14028 |
| CLAHE | 9.1323 ± 2.9591 | 0.35651 ± 0.11354 |
| Gamma | 13.3799 ± 4.2410 | **0.59480** ± 0.12616 |

[逐图指标 CSV](../results/d2/lol_metrics_per_image.csv) · [指标与测速汇总 CSV](../results/d2/lol_metrics_summary.csv)

## 单图测速

各列单位为 ms/张，表内为算术均值。逐图 CSV 记录每次测量的分辨率，汇总 CSV 保留样本数、分辨率列表、均值和标准差。

| 方法 | LOLv1 CUDA | LOLv1 CPU | 夜间道路 CUDA | 夜间道路 CPU |
|---|---:|---:|---:|---:|
| Zero-DCE++ | 2.539 | 4.458 | 6.388 | 12.761 |
| SCI | 1.311 | 2.741 | 3.754 | 10.895 |
| CLAHE | — | 1.405 | — | 4.155 |
| Gamma | — | 0.900 | — | 3.701 |

[逐图测速 CSV](../results/d2/timings_per_image.csv)

## 对比图与观察

- [LOLv1 对比图](../figures/d2_lol_grid.png)展示 `1.png`、`179.png`、`547.png` 的输入、四种方法和参考图。
- [公开夜间道路对比图](../figures/d2_night_grid.png)展示 `road_001.jpg`、`road_002.jpg`、`road_003.jpg` 的输入和四种方法。[署名与许可](d2_night_samples.md#逐项来源与许可)
- [源视频](../data/night_road/videos/road_001.webm)与增强视频可同屏展示。[Zero-DCE++](../results/d2/night/zero_dcepp_road_001.mp4) · [SCI](../results/d2/night/sci_road_001.mp4) · [CLAHE](../results/d2/night/clahe_road_001.mp4) · [Gamma](../results/d2/night/gamma_road_001.mp4)

1. 在本次 LOLv1 15 对测试图上，Zero-DCE++ 的平均 PSNR 最高，Gamma 的平均 SSIM 最高。
2. 本机相同数据集内，两种深度方法在 CUDA 上的平均单图耗时均低于各自的 CPU 路径。SCI 在两组输入上的平均 CUDA 耗时均低于 Zero-DCE++。
3. `road_001.jpg` 中，SCI 增强后的车道区域更亮，路面纹理变淡。该现象来自单图对比。

SCI medium 主要使用 LOL 和 LSRW 训练，与本次 LOLv1 测试集的样本重叠情况待确认。[权重记录及作者说明](d1_data_and_weights.md)

## 复跑

在 `night-enhance` 根目录执行。用已有 `.venv` 和已准备好的 `data/night_road/` 时，可直接从批量推理命令开始。需要重建环境时先按项目环境记录安装 D1 的依赖，再安装 D2 新增的两个依赖。[环境记录](../ENVIRONMENT.md)

```powershell
uv pip install --python .\.venv\Scripts\python.exe scikit-image==0.26.0 imageio-ffmpeg==0.6.0
.\.venv\Scripts\python.exe -u code/prepare_night.py --output data/night_road
.\.venv\Scripts\python.exe -u code/batch_infer.py --device cuda
.\.venv\Scripts\python.exe -u code/evaluate.py
```

有深圳素材时可用 `code/prepare_night.py --local data/shenzhen --output data/shenzhen_prepared` 生成单独的结果目录。后续批量推理使用 `--night-dir data/shenzhen_prepared` 并指定新的 `--output` 保存实验。[素材脚本](../code/prepare_night.py)
