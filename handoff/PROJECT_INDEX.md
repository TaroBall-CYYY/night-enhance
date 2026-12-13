# 课程项目总入口 · D1 到 D6

写报告或 PPT 可从[组员交接和现场演示脚本](D3_D4_handoff.md)开始。复现或部署可从[项目 README](../README.md)开始。

| 阶段 | 文档、代码、结果和图表 |
|---|---|
| **D1 数据、素材与环境** | [项目记录](../PROJECT.md)和[环境记录](../ENVIRONMENT.md)记录早期环境与单图入口。[权重与数据](../docs/d1_data_and_weights.md)列来源、哈希、目录和冒烟结果。[infer.py](../code/infer.py)实现单图推理，[models.py](../code/models.py)定义两种网络。原尺寸输出在 `results/d1/`，另有[D1 对比图](../figures/d1_comparison.png)、[方法论文](../papers/method-papers.md)、[D1 环境日志](../logs/d1-environment.log)、[D1 推理日志](../logs/d1-inference.log)、[D1 交接](D1_handoff.md)及[P0](../checkpoints/P0.md)。 |
| **D2 批量推理与配对指标** | [素材记录](../docs/d2_night_samples.md)与[来源 CSV](../data/night_road/sources.csv)记录公开样本和许可。[prepare_night.py](../code/prepare_night.py)准备素材，[batch_infer.py](../code/batch_infer.py)在 `results/d2/lol/` 和 `results/d2/night/` 生成图片与 MP4，[evaluate.py](../code/evaluate.py)生成[逐图 PSNR/SSIM](../results/d2/lol_metrics_per_image.csv)、[指标与测速汇总](../results/d2/lol_metrics_summary.csv)和对比图。[逐图测速](../results/d2/timings_per_image.csv)记录每次计时。图表为[LOLv1 三图](../figures/d2_lol_grid.png)、[道路三图](../figures/d2_night_grid.png)。[D2 实验报告](../docs/d2_results.md)、[D2 交接及视频入口](D2_handoff.md)、[日志](../logs/d2-batch.log)和[P1](../checkpoints/P1.md)记录复跑与验收。 |
| **D3 指标与图表** | [NIQE 评估脚本](../code/evaluate_noref.py)产生[逐图 NIQE](../results/d3/niqe_per_image.csv)和[NIQE 汇总](../results/d3/niqe_summary.csv)。[绘图脚本](../code/plot_d3.py)产生[指标总表](../results/d3/metrics_table.md)、[PSNR/SSIM](../figures/d3_psnr_ssim_bar.png)、[NIQE](../figures/d3_niqe_bar.png)、[测速](../figures/d3_speed_bar.png)、[路面特写](../figures/d3_detail_crop.png)和[视频三帧](../figures/d3_video_frames.png)。[D3 结果说明](../docs/d3_metrics.md)与[指标日志](../logs/d3-metrics.log)记录方法、观察和复现情况。 |
| **D4 Demo** | [app.py](../demo/app.py)提供本地四页应用和内置示例，[run_demo.bat](../demo/run_demo.bat)双击启动。[功能及实测](../docs/d4_demo.md)列出截图和测试条件。[图片](../figures/d4_demo_image.png)、[多方法](../figures/d4_demo_compare.png)、[视频](../figures/d4_demo_video.png)、[批量](../figures/d4_demo_batch.png)为各页运行截图。[测试日志](../logs/d4-demo-test.log)与[P2](../checkpoints/P2.md)记录验收与冻结。 |
| **D5 设计报告** | 待组员编写。建议直接用[报告素材清单](D3_D4_handoff.md#报告可直接用的素材清单)和[D3 实验总表](../results/d3/metrics_table.md)填充实验及系统章节。 |
| **D6 源码与运行说明** | [README](../README.md)含安装、权重和示例、启动和完整复跑命令。[项目依赖](../requirements.txt)固定实测所用包版本。[独立目录验证日志](../logs/d4-demo-test.log)记录从空目录部署及推理结果。 |
