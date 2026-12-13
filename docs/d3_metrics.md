# D3 指标与图表

## 指标与设置

| 指标 | 含义 | 方向 |
|---|---|---|
| PSNR | 从增强图与正常曝光参考图之间的像素均方误差得到，单位 dB | 越高表示像素误差越小 |
| SSIM | 根据局部亮度、对比度和结构比较增强图与参考图 | 越高表示结构相似性越强 |
| NIQE | 比较单张图的局部亮度统计与自然图像统计模型 | 越低表示越接近该统计模型 |

PSNR 和 SSIM 沿用 D2 的 scikit-image 0.26.0 配对评分，LOLv1 每种方法 15 张，RGB `[0,1]`，分辨率 600 × 400。D3 使用 PyIQA 0.1.17 的 `create_metric('niqe', device='cpu')`，CPU 设 4 线程。输入为按原分辨率解码、归一化到 `[0,1]` 的 RGB，PyIQA 默认转 YIQ 亮度并使用原版自然图像参数。夜间道路共 120 条分数，包括 24 张原图和四种输出。LOLv1 共 90 条，包括每组 15 张低照度原图、四种输出和正常曝光参考图。图中误差棒为样本标准差。[配对评测设置](d2_results.md) · [逐图 NIQE](../results/d3/niqe_per_image.csv) · [NIQE 汇总](../results/d3/niqe_summary.csv)

首次下载的 `niqe_modelparameters.mat` 的 SHA-256 为 `FA2AA4D12DD9595C3FB6BF8B4E1A15C79D5D1469238D0901C88DEAD195BE578D`。[PyIQA 参数源](https://huggingface.co/chaofengc/IQA-PyTorch-Weights/resolve/main/niqe_modelparameters.mat) · [评测日志](../logs/d3-metrics.log)

## 实验总表

| 方法 | PSNR（dB）↑ | SSIM ↑ | NIQE（LOL）↓ | NIQE（夜间）↓ | GPU ms ↓ | CPU ms ↓ |
|---|---:|---:|---:|---:|---:|---:|
| Zero-DCE++ | **15.3550** | 0.57255 | 7.7921 | **3.3436** | 2.539 | 4.458 |
| SCI | 14.8538 | 0.52741 | 7.8276 | 3.6599 | **1.311** | 2.741 |
| CLAHE | 9.1323 | 0.35651 | 7.2684 | 3.4808 | — | 1.405 |
| Gamma | 13.3799 | **0.59480** | **7.1964** | 3.4654 | — | **0.900** |

表内均为均值，粗体标记四种方法中的最优值。耗时为 RTX 5080 与 Ryzen 7 9800X3D 上的 LOLv1 单图增强耗时，包含增强调用与数据传输。破折号表示未测该路径。[可复制总表](../results/d3/metrics_table.md) · [D2 测速口径](d2_results.md#单图测速)

## 图表

| 文件 | 图中内容 |
|---|---|
| [PSNR/SSIM 柱状图](../figures/d3_psnr_ssim_bar.png) | LOLv1 四种方法的配对指标与样本标准差 |
| [NIQE 柱状图](../figures/d3_niqe_bar.png) | 两套数据的 NIQE，斜纹为原图，LOLv1 另含正常曝光参考图 |
| [CPU/GPU 单图测速](../figures/d3_speed_bar.png) | LOLv1 和道路图的平均耗时，虚线为 40 ms/张 |
| [夜间道路局部放大](../figures/d3_detail_crop.png) | `road_001` 同一处受路灯照明的路面，观察亮度与纹理 |
| [视频三帧对比](../figures/d3_video_frames.png) | 原始视频及四种增强版本，取第 50、125、200 帧，索引从 0 起，对应 2、5、8 秒 |

## 观察

1. LOLv1 的 PSNR 均值以 Zero-DCE++ 的 15.3550 dB 最高，SSIM 均值以 Gamma 的 0.59480 最高。配对指标给出的排序不同。
2. 公开道路组的四种方法均使平均 NIQE 低于原图的 3.8738，Zero-DCE++ 平均为 3.3436，在本组四种方法中最低。
3. LOLv1 的正常曝光参考图平均 NIQE 为 4.6339，低照度原图为 6.7493。Gamma 的 7.1964 是四种方法中最低。四种增强结果的均值均高于低照度原图。
4. `road_001` 的 SCI 输出使路灯照亮的路面更亮，该区域的细碎纹理更淡。总体指标宜结合局部图一起解读。
5. 在本轮两组静态图上，SCI 平均 CUDA 耗时均低于 Zero-DCE++，Gamma 平均 CPU 耗时均最低。各已测路径的单图均值低于 40 ms，视频端到端性能见 Demo 实测。[Demo 测试](d4_demo.md)

## 局限性

- SCI 使用官方预训练权重，训练数据与 LOLv1 测试集的关系未核实。
- 道路实测为 24 张公开样本，无配对参考图。NIQE 的自然图像统计口径可能与夜间场景的曝光、纹理和视觉可见度不一致。抽帧图用于观察单帧亮度，时序稳定性待独立评估。
- PSNR、SSIM 和 NIQE 的误差棒反映样本离散程度。结论基于本轮样本和硬件设置。[D2 实验说明](d2_results.md)
