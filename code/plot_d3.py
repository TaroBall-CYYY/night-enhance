"""Build D3 report figures and the Markdown summary from D2 and D3 data."""

import argparse
import csv
import os
from pathlib import Path

import imageio_ffmpeg
import matplotlib
matplotlib.use('Agg')
from matplotlib import font_manager
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from batch_infer import METHODS
from infer import PROJECT_ROOT, read_rgb

COLORS = dict(zero_dcepp='#2271a7', sci='#bf5e35', clahe='#457862', gamma='#795493',
              input='#858b91', high='#405069')
LABELS = dict(zero_dcepp='Zero-DCE++', sci='SCI', clahe='CLAHE', gamma='Gamma', input='原图', high='参考图')


def read_csv(path: Path) -> list[dict]:
    with path.open(newline='', encoding='utf-8-sig') as file:
        return list(csv.DictReader(file))


def set_style() -> None:
    installed = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
    for filename in ('msyh.ttc', 'simhei.ttf'):
        path = installed / filename
        if path.is_file():
            font_manager.fontManager.addfont(path)
            family = font_manager.FontProperties(fname=path).get_name()
            break
    else:
        family = font_manager.findfont('Microsoft YaHei', fallback_to_default=False)
        family = font_manager.FontProperties(fname=family).get_name()
    plt.rcParams.update({'font.family': family, 'font.size': 10, 'text.color': '#23313d',
                         'axes.labelcolor': '#334a57', 'axes.titlecolor': '#162b39',
                         'axes.spines.top': False, 'axes.spines.right': False, 'axes.spines.left': False,
                         'axes.edgecolor': '#c5d1d9', 'axes.axisbelow': True, 'axes.unicode_minus': False,
                         'xtick.color': '#354956', 'ytick.color': '#354956', 'savefig.facecolor': 'white'})


def bars(ax, methods, values, deviations, title, units, digits):
    colors = [COLORS[method] for method in methods]
    rects = ax.bar([LABELS[method] for method in methods], values, color=colors, width=.63,
                  yerr=deviations, capsize=4, error_kw={'ecolor': '#263947', 'lw': 1.1})
    ax.set(title=title, ylabel=units, ylim=(0, 1.23 * max(v + d for v, d in zip(values, deviations, strict=True))))
    ax.grid(axis='y', color='#e1e9ed')
    for rect, value, deviation in zip(rects, values, deviations, strict=True):
        ax.annotate(f'{value:.{digits}f}', (rect.get_x() + rect.get_width() / 2, value + deviation),
                    xytext=(0, 5), textcoords='offset points', ha='center', fontsize=9)
    return rects


def save(fig, path):
    fig.savefig(path, dpi=300)
    plt.close(fig)
    print(f'Saved {path.name} at 300 dpi')


def plot_full_reference(d2, figures):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.25), layout='constrained')
    for ax, field, title, units, digits in zip(axes, ('psnr_db', 'ssim'),
            ('峰值信噪比（PSNR）', '结构相似性（SSIM）'), ('dB', 'SSIM'), (2, 3), strict=True):
        bars(ax, METHODS, [float(d2[m][f'{field}_mean']) for m in METHODS],
             [float(d2[m][f'{field}_std']) for m in METHODS], title, units, digits)
    fig.suptitle('LOLv1 配对评估 · 15 对图 · 均值 ± 样本标准差', fontsize=14, fontweight='bold')
    save(fig, figures / 'd3_psnr_ssim_bar.png')


def plot_niqe(niqe, figures):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.3), layout='constrained', sharey=True)
    upper = []
    for ax, dataset, title, methods in zip(axes, ('night', 'lol'), ('公开夜间道路 · 24 张', 'LOLv1 · 15 对'),
            (('input', *METHODS), ('input', *METHODS, 'high')), strict=True):
        means = [float(niqe[dataset, m]['niqe_mean']) for m in methods]
        deviations = [float(niqe[dataset, m]['niqe_std']) for m in methods]
        bars(ax, methods, means, deviations, title, 'NIQE', 2)[0].set_hatch('///')
        upper.append(ax.get_ylim()[1])
    axes[0].set_ylim(0, max(upper))
    fig.suptitle('无参考图像质量 · NIQE 越低越好 · 斜纹为原图基线', fontsize=14, fontweight='bold')
    save(fig, figures / 'd3_niqe_bar.png')


def plot_speed(d2, figures):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), layout='constrained', sharey=True)
    for ax, dataset, title in zip(axes, ('lol', 'night'), ('LOLv1 · 600 × 400', '公开夜间道路 · 24 张'), strict=True):
        for index, method in enumerate(METHODS):
            for device, offset, hatch in (('cpu', -.16, ''), ('cuda', .16, '///')):
                cell = d2[method][f'{dataset}_{device}_ms_mean']
                if cell:
                    value = float(cell)
                    ax.bar(index + offset, value, width=.30, color=COLORS[method], hatch=hatch,
                           edgecolor='white' if hatch else COLORS[method])
                    ax.text(index + offset, value + .9, f'{value:.1f}', ha='center', fontsize=9)
        ax.axhline(40, color='#ca5549', linestyle='--', linewidth=1.25)
        ax.annotate('40 ms / 25 fps', (.98, 40), xycoords=('axes fraction', 'data'),
                    xytext=(0, 5), textcoords='offset points', ha='right', color='#934639', fontsize=9)
        ax.set(title=title, ylabel='平均耗时（ms/张）', ylim=(0, 49),
               xticks=range(len(METHODS)), xticklabels=[LABELS[m] for m in METHODS])
        ax.grid(axis='y', color='#e1e9ed')
    fig.suptitle('单张增强耗时 · 实色 CPU · 斜纹 CUDA', fontsize=14, fontweight='bold')
    save(fig, figures / 'd3_speed_bar.png')


def image_panel(ax, image, method):
    ax.imshow(image, interpolation='nearest')
    ax.set_axis_off()
    ax.set_title(LABELS[method], color=COLORS[method], fontweight='bold', loc='left', pad=5)


def plot_detail(data, d2, figures):
    original = read_rgb(data / 'images/road_001.jpg')
    box = tuple(round(fraction * size) for fraction, size in zip((.12, .61, .62, .87), original.size * 2, strict=True))
    fig, axes = plt.subplots(1, 5, figsize=(14, 2.7), layout='constrained')
    for ax, method in zip(axes, ('input', *METHODS), strict=True):
        image = original if method == 'input' else read_rgb(d2 / 'night' / method / 'road_001.png')
        image_panel(ax, image.crop(box), method)
    fig.suptitle('公开夜间道路 · road_001 路面纹理局部放大', fontsize=14, fontweight='bold')
    fig.supxlabel('原图：Almanta · CC BY-SA 4.0 · 局部裁切及增强', fontsize=9)
    save(fig, figures / 'd3_detail_crop.png')
    print(f'road_001 crop bounds (x1,y1,x2,y2): {box}')


def extract_frames(path, indices):
    result = {}
    reader = imageio_ffmpeg.read_frames(str(path))
    try:
        metadata = next(reader)
        for index, pixels in enumerate(reader):
            if index in indices:
                result[index] = Image.frombytes('RGB', metadata['size'], pixels)
            if index == max(indices):
                break
    finally:
        reader.close()
    if set(result) != set(indices):
        raise ValueError(f'Missing selected frames in {path}')
    return result, metadata['fps']


def plot_video(data, d2, figures):
    indices = (50, 125, 200)
    fig, axes = plt.subplots(len(indices), 5, figsize=(14, 7.1), layout='constrained')
    for column, method in enumerate(('input', *METHODS)):
        path = data / 'videos/road_001.webm' if method == 'input' else d2 / 'night' / f'{method}_road_001.mp4'
        frames, fps = extract_frames(path, indices)
        for row, index in enumerate(indices):
            ax = axes[row, column]
            image_panel(ax, frames[index], method)
            if column == 0:
                ax.text(.03, .07, f'{index / fps:.1f} s', color='white', transform=ax.transAxes,
                        bbox={'facecolor': '#172b3c', 'edgecolor': 'none', 'pad': 4})
    fig.suptitle('柏林 A100 夜间道路 · 同帧增强对比', fontsize=14, fontweight='bold')
    fig.supxlabel('源视频：LarsMueller · CC0', fontsize=9)
    save(fig, figures / 'd3_video_frames.png')
    print(f'Video zero-based frame indices: {indices}')


def write_metrics_table(path, d2, niqe):
    columns = [
        ({m: d2[m]['psnr_db_mean'] for m in METHODS}, max, 4),
        ({m: d2[m]['ssim_mean'] for m in METHODS}, max, 5),
        ({m: niqe['lol', m]['niqe_mean'] for m in METHODS}, min, 4),
        ({m: niqe['night', m]['niqe_mean'] for m in METHODS}, min, 4),
        ({m: d2[m]['lol_cuda_ms_mean'] for m in METHODS}, min, 3),
        ({m: d2[m]['lol_cpu_ms_mean'] for m in METHODS}, min, 3),
    ]
    best_values = [pick(float(value) for value in cells.values() if value) for cells, pick, _ in columns]
    lines = ['# 课程设计实验指标总表', '',
             '| 方法 | PSNR（dB）↑ | SSIM ↑ | NIQE（LOL）↓ | NIQE（夜间）↓ | GPU ms ↓ | CPU ms ↓ |',
             '|---|---:|---:|---:|---:|---:|---:|']
    for method in METHODS:
        fields = []
        for (cells, _, digits), best in zip(columns, best_values, strict=True):
            value = cells[method]
            text = f'{float(value):.{digits}f}' if value else '—'
            fields.append(f'**{text}**' if value and float(value) == best else text)
        lines.append(f'| {LABELS[method]} | ' + ' | '.join(fields) + ' |')
    lines += ['', '各列均为均值，粗体表示四种增强方法中的最优值。测速为 LOLv1 600 × 400 静态图的单图增强耗时，破折号表示该路径未测。', '']
    path.write_text('\n'.join(lines), encoding='utf-8')
    print(f'Saved {path.name}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--d2', type=Path, default=PROJECT_ROOT / 'results/d2')
    parser.add_argument('--d3', type=Path, default=PROJECT_ROOT / 'results/d3')
    parser.add_argument('--night-root', type=Path, default=PROJECT_ROOT / 'data/night_road')
    parser.add_argument('--figures', type=Path, default=PROJECT_ROOT / 'figures')
    args = parser.parse_args()
    args.figures.mkdir(parents=True, exist_ok=True)
    d2 = {row['method']: row for row in read_csv(args.d2 / 'lol_metrics_summary.csv')}
    niqe = {(row['dataset'], row['method']): row for row in read_csv(args.d3 / 'niqe_summary.csv')}
    set_style()
    plot_full_reference(d2, args.figures)
    plot_niqe(niqe, args.figures)
    plot_speed(d2, args.figures)
    plot_detail(args.night_root, args.d2, args.figures)
    plot_video(args.night_root, args.d2, args.figures)
    write_metrics_table(args.d3 / 'metrics_table.md', d2, niqe)


if __name__ == '__main__':
    main()
