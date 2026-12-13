# 夜间道路低照度图像增强系统

《图像处理与计算机视觉》课程设计。系统在本机运行 Zero-DCE++、SCI、CLAHE 和 Gamma，支持图片增强、多方法对比、逐帧视频增强和批量 ZIP。实验使用 LOLv1 的 15 对测试图和公开夜间道路样本。[项目总入口](handoff/PROJECT_INDEX.md)

## 目录结构

| 路径 | 内容 |
|---|---|
| `code/` | 单图与批量推理、素材准备、PSNR/SSIM、NIQE 和绘图 |
| `demo/` | Gradio 应用和 Windows 双击启动脚本 |
| `data/` | 两份模型权重、LOLv1 和公开道路样本 |
| `results/d1/`、`results/d2/`、`results/d3/` | 单图输出、批量输出和三类指标 |
| `figures/` | 对比图、300 dpi 图表和 Demo 截图 |
| `docs/`、`logs/` | 实验说明和实际运行记录 |
| `handoff/`、`checkpoints/` | 分阶段交接、汇报脚本和冻结记录 |
| `report/` | 课程设计报告审阅版、配图、初稿和生成脚本 |

## Windows 安装

验证环境为 Windows 11、Python 3.12.13、PyTorch 2.9.1、CUDA 12.8 版轮子和 RTX 5080。在 PowerShell 中进入项目根目录，安装 `uv` 后运行以下命令。已配置 CUDA 版 PyTorch 的 `.venv` 可从后两条开始。GPU 路径使用能运行 CUDA 12.8 的 NVIDIA 驱动，PyTorch 轮子包含运行库。

```powershell
uv venv --python 3.12.13 .venv
uv pip install --python .\.venv\Scripts\python.exe torch==2.9.1 torchvision==0.24.1 --index-url https://download.pytorch.org/whl/cu128
uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt
uv pip check --python .\.venv\Scripts\python.exe
```

仅使用 CPU 的机器可将第二条命令的索引换为 `https://download.pytorch.org/whl/cpu`。用以下命令检查当前设备。

```powershell
.\.venv\Scripts\python.exe -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available())"
```

## 权重和数据

首次克隆后，请按下面的来源链接下载两份权重和 LOLv1 测试集。其再分发条款尚未确认，仓库保留下载记录、已有实验结果和图表。`data/shenzhen/` 为组员自摄素材，仅用于本课程作业。

- 将 Zero-DCE++ 官方 Epoch99 权重保存为 `data/zero_dcepp_epoch99.pth`，SCI 官方 CVPR medium 权重保存为 `data/sci_medium.pt`。[权重下载与 SHA-256](docs/d1_data_and_weights.md#权重与校验)
- LOLv1 测试 ZIP 来自公开镜像，包含 15 对低照度与正常曝光图。解压并整理为 `data/lolv1/test/low/`、`data/lolv1/test/high/`，每个目录 15 张同名 PNG。[LOLv1 下载与目录](docs/d1_data_and_weights.md)
- 公开道路组包含 24 张图片和 1 段视频。已有 `data/night_road/` 可直接使用。缺少数据时运行以下命令。[来源清单](data/night_road/sources.csv) · [下载与处理记录](docs/d2_night_samples.md)

```powershell
.\.venv\Scripts\python.exe -u code/prepare_night.py --output data/night_road
```

## 启动 Demo

双击 `demo/run_demo.bat`，默认浏览器会打开本地页面。程序绑定 `127.0.0.1`，从端口 `7860` 起选择可用端口。运行窗口会打印完整地址，按 `Ctrl+C` 退出。启动阶段加载四个方法一次，优先用 CUDA，CUDA 不可用时使用 CPU。

迁移时一起复制 `demo/`、`code/`、`requirements.txt` 和 `data/`。在新机器重建 `.venv`，然后双击启动脚本。内置示例来自 `data/night_road/images/road_001.jpg` 至 `road_003.jpg`、`data/lolv1/test/low/1.png` 和 `179.png`、`data/night_road/videos/road_001.webm`。依赖和素材就绪后可断网演示。[功能与截图](docs/d4_demo.md)

## 命令行推理

```powershell
.\.venv\Scripts\python.exe code/infer.py data/lolv1/test/low/1.png --reference data/lolv1/test/high/1.png --methods zero_dcepp sci clahe gamma --device auto --output-dir results/repro/single --figure results/repro/single/comparison.png
```

处理自有图片时替换第一个路径。`--reference` 可省略。

## 复现 D2 和 D3

准备上述权重和素材后按顺序运行。下列命令把复跑文件集中写入 `results/repro/`。未配 CUDA 的机器可将批量推理命令改为 `--device cpu`，此时测速表中的 CUDA 项为空。

```powershell
.\.venv\Scripts\python.exe -u code/batch_infer.py --device cuda --output results/repro/d2
.\.venv\Scripts\python.exe -u code/evaluate.py --output results/repro/d2 --figures results/repro/figures
.\.venv\Scripts\python.exe -u code/evaluate_noref.py --enhanced results/repro/d2 --output results/repro/d3
.\.venv\Scripts\python.exe -u code/plot_d3.py --d2 results/repro/d2 --d3 results/repro/d3 --figures results/repro/figures
```

第一次计算 NIQE 时 PyIQA 会下载 `niqe_modelparameters.mat` 并缓存，随后可离线评测。绘图使用 Windows 已安装的微软雅黑或黑体。设备、后台负载和首次调用会影响耗时。[D2 实验说明](docs/d2_results.md) · [D3 指标说明](docs/d3_metrics.md)

## 编辑课程报告

请在 [审阅版 Word](report/课程设计报告_审阅版.docx) 上继续编辑，提交前补齐文末姓名、学号并核实分工与 AI 使用说明。编辑后请同步导出 PDF。

制作 10 分钟课程设计 PPT 可参考[审阅版 PDF](report/课程设计报告_审阅版.pdf) 第 6–10 页。第 8–9 页的[坪山实拍对比](report/figures/local.jpg)、[局部放大](report/figures/detail.jpg)和[过度增强案例](report/figures/bad.jpg)可直接插入幻灯片。其他图表见 [figures](figures/)。请保留素材署名，另说明成员分工。坪山实拍为单张 CPU 补测，105.4 帧/秒来自 RTX 5080 处理 854 × 480 视频的独立测试。

以下脚本仅生成旧版初稿，不含审阅版新增实验与分析。如需用已保存的实验结果重新生成 Word，请准备课程答题纸并运行以下命令。命令会覆盖报告初稿。

```powershell
uv run --no-project --with python-docx --with pillow python report/build_report.py --template "路径\课程专用答题纸.docx"
```

## 致谢与许可证

- Zero-DCE++、SCI 和 LOLv1 归属各自作者。各上游代码、权重及数据分别按其来源条款使用。Zero-DCE++ 与 SCI 的权重再分发许可待确认。[方法论文](papers/method-papers.md) · [权重与数据来源](docs/d1_data_and_weights.md)
- NIQE 使用 PyIQA 的实现和作者仓库提供的自然图像统计参数。各 Python 依赖采用其上游许可。[PyIQA 项目](https://github.com/chaofengc/IQA-PyTorch)
- 道路样本逐项记录作者、原题名、来源页、许可及版本。引用截图、对比图和视频时保留相应署名和许可，并说明缩放、裁切、抽帧或增强。对 CC BY-SA 素材发布演绎作品时遵循其许可版本的相同方式共享条款。[逐项来源](data/night_road/sources.csv) · [演示用素材署名](docs/d2_night_samples.md#逐项来源与许可)
