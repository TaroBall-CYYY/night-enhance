# 深圳夜间道路低照度图像增强程序

## D1 交付

在 RTX 5080 上使用一对 LOLv1 测试图 `1.png`，跑通 Zero-DCE++、CLAHE、Gamma 和 SCI。输入、参考图和四份原尺寸增强图均为 600 × 400 的 RGB 图像。LOLv1 测试集已验收 15 对同名、同尺寸、可解码的 PNG。

| 内容 | 路径 |
|---|---|
| 单图推理入口 | [code/infer.py](code/infer.py) |
| 模型定义 | [code/models.py](code/models.py) |
| 低照度图与参考图 | `data/lolv1/test/low/`、`data/lolv1/test/high/` |
| 四份原尺寸增强图 | `results/d1/` |
| 对比图 | [figures/d1_comparison.png](figures/d1_comparison.png) |
| 环境、下载来源与校验值 | [ENVIRONMENT.md](ENVIRONMENT.md) |
| 五篇方法论文 | [papers/method-papers.md](papers/method-papers.md) |
| D1 验收记录 | [checkpoints/P0.md](checkpoints/P0.md) |

## 复跑单图

在 Windows PowerShell 中进入 `night-enhance`，按 [环境记录](ENVIRONMENT.md) 准备依赖、数据和权重后运行：

```powershell
.\.venv\Scripts\python.exe code/infer.py data/lolv1/test/low/1.png --reference data/lolv1/test/high/1.png --methods zero_dcepp clahe gamma sci --device cuda
```

`--reference` 指定对比图中的 GT。`--device auto` 自动选择设备。缺少 SCI 权重时，在 `--methods` 中保留 `zero_dcepp clahe gamma`。自选图片可通过 `--output-dir` 和 `--figure` 指定输出位置。

![LOLv1 测试样本 1 单图增强对比](figures/d1_comparison.png)

图 D1-1　LOLv1 测试样本 `1.png`。第一行依次为低照度输入、Zero-DCE++、CLAHE，第二行依次为 Gamma（γ = 0.45）、SCI（medium）、正常曝光参考图（GT）。对比图等比例缩放预览，单方法 PNG 保留原尺寸。

## 方法配置与 D2 衔接

| 方法 | D1 配置 |
|---|---|
| Zero-DCE++ | 作者发布的 Epoch99 权重，缩放因子 12。先在右侧和底部复制边缘像素补齐尺寸，增强后裁回输入尺寸。 |
| CLAHE | 转到 Lab 色彩空间，仅增强 L 通道。`clipLimit=2.0`，`tileGridSize=(8, 8)`。 |
| Gamma | 对 RGB 通道应用 `I_out = I_in^0.45`，其中像素值归一化到 `[0, 1]`。 |
| SCI | 作者发布的 CVPR medium 权重，使用增强分支计算照度。 |

D2 用相同的 15 对 LOLv1 样本计算 Zero-DCE++、CLAHE 和 Gamma 的 PSNR/SSIM。解码结果统一为 RGB 并归一化到 `[0, 1]`，计算时设 `data_range=1.0`。SCI 的 medium 权重主要使用 LOL 和 LSRW 训练，具体训练样本与本测试集的重叠情况待确认。[SCI 作者说明](https://github.com/vis-opt-group/SCI/blob/f6f88fd73cd614dbeee17d61a0dbde3678b7e183/CVPR/README.md)

深圳道路实景图待确认。D1 对比图的场景和来源均按 LOLv1 标注。
