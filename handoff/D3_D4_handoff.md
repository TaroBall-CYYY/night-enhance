# D3、D4、D6 组内交接

D3 完成 210 条 NIQE、四方法指标总表和 5 张 300 dpi 图。D4 完成四个 Demo 页面及 4 张运行截图。D6 完成 README、依赖清单，并在独立目录重建环境，复跑单图、D2 和 D3。Demo 已冻结（M3），后续只修 bug。[检查点](../checkpoints/P2.md)

## 报告可直接用的素材清单

| 素材 | 建议放在哪里 | 文件 |
|---|---|---|
| LOLv1 15 对 600 × 400 测试图，公开道路图 24 张和视频 1 段，素材与设备口径 | 第 3 章「实验设置」 | [D2 实验说明](../docs/d2_results.md) · [道路素材与署名](../docs/d2_night_samples.md) |
| PSNR、SSIM、两组 NIQE 和两种设备的单图耗时 | 第 4 章「定量比较」主表 | [指标总表](../results/d3/metrics_table.md) |
| PSNR、SSIM 的均值和样本标准差 | 第 4 章「LOLv1 配对评估」 | [PSNR/SSIM 图](../figures/d3_psnr_ssim_bar.png) |
| 道路原图 NIQE 3.8738，Zero-DCE++ 3.3436。LOLv1 低照度原图 6.7493，正常曝光参考图 4.6339 | 第 4 章「无参考评估」 | [NIQE 图](../figures/d3_niqe_bar.png) · [指标口径](../docs/d3_metrics.md) |
| CPU 和 CUDA 耗时、40 ms 参考线 | 第 4 章「性能」 | [测速图](../figures/d3_speed_bar.png) · [逐图测速](../results/d2/timings_per_image.csv) |
| `road_001` 路面纹理、视频相同时间点的增强结果 | 第 4 章「局部与视频案例」 | [局部放大](../figures/d3_detail_crop.png) · [视频抽帧](../figures/d3_video_frames.png) |
| 图片滑块、多方法网格、并排视频、批量 ZIP | 第 5 章「系统实现与演示」，PPT 可选两张主图留足显示面积 | [图片截图](../figures/d4_demo_image.png) · [多方法截图](../figures/d4_demo_compare.png) · [视频截图](../figures/d4_demo_video.png) · [批量截图](../figures/d4_demo_batch.png) |
| 实机测试，视频 274 帧、2.60 秒、105.4 帧/秒，条件及计时范围 | 第 5 章「功能测试」 | [Demo 测试说明](../docs/d4_demo.md) |

报告中保留「SCI 使用官方预训练权重，训练数据与 LOLv1 测试集的关系未核实」。素材涉及 `road_001` 时署名 Almanta，CC BY-SA 4.0。视频署名 LarsMueller，CC0。原题名、链接、版本及其他样本署名见[来源清单](../data/night_road/sources.csv)。

## 现场演示脚本（2 分 40 秒）

上台前双击 `demo/run_demo.bat`。打开页面，运行一次「道路 01」预热，保留项目文件和四张截图作备用。

| 时间 | 操作 | 讲稿 |
|---|---|---|
| 0:00–0:35 | 打开「图片增强」，保持 Zero-DCE++，点击「道路 01」并横向拖动滑块 | 这是公开夜间道路样本。滑块左侧是输入，右侧是增强图。可以观察暗处路面和路灯附近的亮度变化。 |
| 0:35–1:15 | 切到「多方法对比」，点「一键道路示例」 | 同一张图跑四种方法。SCI 让受光路面更亮，也让部分细纹理变淡。配对指标和道路 NIQE 的数据放在实验结果页。 |
| 1:15–2:05 | 切到「视频增强」，点「一键视频示例」，播放同步并排视频 | 左右播放同一原始帧和增强帧。页面提供独立的增强 MP4，底部的处理帧率包括解码、增强和输出编码。 |
| 2:05–2:40 | 切到「批量处理」，点「一键载入 5 张示例」，展示 ZIP | 相同方法可以批量处理图片。示例包含三张道路图和两张 LOLv1 图，输出为可下载的 PNG 压缩包。 |

视频页面临时无法播放时，直接切 PPT 使用[三帧图](../figures/d3_video_frames.png)或[预生成增强视频](../results/d2/night/zero_dcepp_road_001.mp4)。

## 组员下一步

无深圳实拍素材，建议题目去掉「深圳」或在汇报前补拍。报告和 PPT 的样本页继续标为「公开夜间道路样本」。按本页分章用图并统一正文、PPT 和讲稿中的素材名称。[项目总入口](PROJECT_INDEX.md)
