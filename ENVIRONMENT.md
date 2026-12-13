# D1 环境与下载记录

## 本机验证环境

| 项目 | 实测 |
|---|---|
| 系统 | Windows 11，构建 22631 |
| 显卡 | NVIDIA GeForce RTX 5080，16303 MiB，计算能力 12.0 |
| NVIDIA 驱动 | `610.62` |
| Python | `3.12.13`，项目内 `.venv` |
| PyTorch | `2.9.1+cu128` |
| TorchVision | `0.24.1+cu128` |
| CUDA / cuDNN | `12.8` / `9.10.2` |
| NumPy | `2.5.4` |
| Pillow | `13.0.0` |
| OpenCV | `opencv-python-headless==5.1.0.95` |

CUDA 版 PyTorch 安装完成后，通过 GPU 张量计算、四种方法的单图运行和 `uv pip check`。版本与运行输出见 `logs/d1-environment.log` 和 `logs/d1-inference.log`。

## 创建与检查环境

```powershell
uv venv --python 3.12.13 .venv
uv pip install --python .\.venv\Scripts\python.exe torch==2.9.1 torchvision==0.24.1 --index-url https://download.pytorch.org/whl/cu128
uv pip install --python .\.venv\Scripts\python.exe opencv-python-headless==5.1.0.95 numpy==2.5.4 pillow==13.0.0
uv pip check --python .\.venv\Scripts\python.exe
.\.venv\Scripts\python.exe -c "import torch; print(torch.__version__, torch.version.cuda); print(torch.arange(4, device='cuda').square().sum().item())"
```

最后一条命令的实测计算结果为 `14`。建好环境并将下表文件放入相应路径后，执行 [单图命令](PROJECT.md#复跑单图)。

## 数据与权重

| 文件 | 来源 | SHA-256 |
|---|---|---|
| `data/lolv1_test.zip` | [Hugging Face LOLv1 测试集镜像](https://huggingface.co/datasets/okita-souji/LOLv1/resolve/main/test.zip) | `D425CCB38436D2FD4B26783B0FF97B6FC14A34524C1924A7DC62E9C0D9C9F080` |
| `data/zero_dcepp_epoch99.pth` | [Zero-DCE++ 作者仓库 Epoch99.pth](https://github.com/Li-Chongyi/Zero-DCE_extension/blob/09f202b690f82da939b8e6ec8535960ae97ad8bd/Zero-DCE%2B%2B/snapshots_Zero_DCE%2B%2B/Epoch99.pth) | `CA8855B90DF9A80FA4195A831F33D3476B1964F787EB70602797C773067F3B84` |
| `data/sci_medium.pt` | [SCI 作者仓库 CVPR medium.pt](https://github.com/vis-opt-group/SCI/blob/f6f88fd73cd614dbeee17d61a0dbde3678b7e183/CVPR/weights/medium.pt) | `4FF1E7E66E8F18114F790E5085CA4C936F0858E329E7AD1CB65B8AA09A9C6916` |

将 LOLv1 ZIP 解压到 `data/lolv1/`，得到 `data/lolv1/test/low/` 和 `data/lolv1/test/high/`。两个权重按表中的本地文件名保存。可用 `Get-FileHash -Algorithm SHA256 -LiteralPath <文件路径>` 比对校验值。
