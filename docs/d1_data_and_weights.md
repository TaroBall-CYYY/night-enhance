# D1 数据、权重与单图验证

## 权重与校验

在项目根目录执行下列命令，得到的 SHA-256 与表中一致。

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath data/zero_dcepp_epoch99.pth,data/sci_medium.pt
```

| 本地文件 | 来源仓库 | 下载链接 | 本机复算 SHA-256 |
|---|---|---|---|
| `data/zero_dcepp_epoch99.pth` | [Li-Chongyi/Zero-DCE_extension](https://github.com/Li-Chongyi/Zero-DCE_extension) | [Epoch99.pth](https://raw.githubusercontent.com/Li-Chongyi/Zero-DCE_extension/09f202b690f82da939b8e6ec8535960ae97ad8bd/Zero-DCE%2B%2B/snapshots_Zero_DCE%2B%2B/Epoch99.pth) | `CA8855B90DF9A80FA4195A831F33D3476B1964F787EB70602797C773067F3B84` |
| `data/sci_medium.pt` | [vis-opt-group/SCI](https://github.com/vis-opt-group/SCI) | [CVPR medium.pt](https://raw.githubusercontent.com/vis-opt-group/SCI/f6f88fd73cd614dbeee17d61a0dbde3678b7e183/CVPR/weights/medium.pt) | `4FF1E7E66E8F18114F790E5085CA4C936F0858E329E7AD1CB65B8AA09A9C6916` |

LOLv1 测试集来自 [Hugging Face 镜像](https://huggingface.co/datasets/okita-souji/LOLv1/resolve/main/test.zip)，共 15 对 PNG。`low/` 存低照度输入，`high/` 存同名正常曝光参考图。样本逐对检查过可解码性和尺寸一致性。

```text
data/
├── lolv1/test/
│   ├── low/                 # 15 张低照度输入
│   └── high/                # 15 张同名 GT
├── sci_medium.pt
└── zero_dcepp_epoch99.pth
code/infer.py                # 单图推理
results/d1/                  # 四个方法的原尺寸输出
figures/d1_comparison.png     # 输入、增强结果和 GT
```

## 单图运行与冒烟结果

从项目根目录用 `.venv` 运行。`--reference` 可选，用来在对比图中显示 GT。`--methods` 接受一个或多个方法名。`--output-dir` 与 `--figure` 可覆盖默认输出路径。

```powershell
.\.venv\Scripts\python.exe code/infer.py data/lolv1/test/low/1.png --reference data/lolv1/test/high/1.png --methods zero_dcepp sci clahe gamma --device cuda
```

用 `high/1.png` 与 D1 保存的四份 600 × 400 RGB PNG 计算 PSNR。像素归一化至 `[0, 1]`，以全图三个通道的均方误差计算 `-10 log10(MSE)`。

| 方法 | PSNR（dB） |
|---|---:|
| SCI | 17.65 |
| Zero-DCE++ | 15.11 |
| Gamma | 12.79 |
| CLAHE | 8.71 |

SCI 的 medium 权重主要使用 LOL 和 LSRW 训练，训练图与本测试集是否重叠待确认。[作者说明](https://github.com/vis-opt-group/SCI/blob/f6f88fd73cd614dbeee17d61a0dbde3678b7e183/CVPR/README.md)
