"""Compute paired LOLv1 metrics and render D2 comparison grids."""

import argparse
from collections import defaultdict
import csv
from pathlib import Path
from statistics import mean, stdev

import numpy as np
from PIL import Image, ImageDraw, ImageOps
from skimage.metrics import peak_signal_noise_ratio, structural_similarity

from batch_infer import METHODS
from infer import METHOD_LABELS, PROJECT_ROOT, read_rgb


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def evaluate_lol(high: Path, output: Path) -> list[dict]:
    paths = sorted(high.glob("*.png"))
    if len(paths) != 15:
        raise ValueError(f"Expected 15 LOLv1 reference images, found {len(paths)}")
    rows = []
    for path in paths:
        reference = np.asarray(read_rgb(path), dtype=np.float64) / 255
        for method in METHODS:
            estimate = np.asarray(read_rgb(output / "lol" / method / path.name), dtype=np.float64) / 255
            if estimate.shape != reference.shape:
                raise ValueError(f"{path.name}: {method} result differs from the reference shape")
            rows.append(dict(
                image=path.name, method=method, width=reference.shape[1], height=reference.shape[0],
                psnr_db=peak_signal_noise_ratio(reference, estimate, data_range=1.0),
                ssim=structural_similarity(reference, estimate, data_range=1.0, channel_axis=-1),
            ))
    return rows


def summarize(metrics: list[dict], timing_path: Path) -> list[dict]:
    groups = defaultdict(list)
    with timing_path.open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            groups[row["dataset"], row["method"], row["device"]].append(row)

    rows = []
    for method in METHODS:
        results = [row for row in metrics if row["method"] == method]
        summary = {"method": method, "n": len(results)}
        for metric, digits in (("psnr_db", 6), ("ssim", 8)):
            values = [row[metric] for row in results]
            summary[f"{metric}_mean"] = f"{mean(values):.{digits}f}"
            summary[f"{metric}_std"] = f"{stdev(values):.{digits}f}"
        for dataset in ("lol", "night"):
            accepted = [row for (kind, name, _), records in groups.items() if (kind, name) == (dataset, method) for row in records]
            summary[f"{dataset}_resolutions"] = " ".join(
                sorted({f"{row['width']}x{row['height']}" for row in accepted})
            )
            for device in ("cuda", "cpu"):
                prefix = f"{dataset}_{device}"
                timings = groups[dataset, method, device]
                durations = [float(row["elapsed_ms"]) for row in timings]
                summary[f"{prefix}_n"] = len(durations)
                summary[f"{prefix}_ms_mean"] = f"{mean(durations):.6f}" if durations else ""
                summary[f"{prefix}_ms_std"] = f"{stdev(durations):.6f}" if len(durations) > 1 else ""
        rows.append(summary)
    return rows


def comparison_grid(
    inputs: list[Path], output: Path, dataset: str, figure: Path, high: Path | None = None,
) -> None:
    labels = ["Input", *(METHOD_LABELS[method] for method in METHODS)]
    if high is not None:
        labels.append("Ground truth")
    width, height, label_height, gap = 320, 208, 34, 10
    pitch_x, pitch_y = width + gap, label_height + height + gap
    grid = Image.new("RGB", (gap + pitch_x * len(labels), gap + pitch_y * len(inputs)), "#f2f3f5")
    draw = ImageDraw.Draw(grid)
    for row, source in enumerate(inputs):
        paths = [source, *(output / dataset / method / f"{source.stem}.png" for method in METHODS)]
        if high is not None:
            paths.append(high / source.name)
        for column, (label, path) in enumerate(zip(labels, paths, strict=True)):
            x, y = gap + column * pitch_x, gap + row * pitch_y
            panel = ImageOps.contain(read_rgb(path), (width, height), Image.Resampling.LANCZOS)
            draw.text((x + 4, y + 4), f"{source.stem} | {label}", fill="#171925", font_size=19)
            draw.rectangle((x, y + label_height, x + width - 1, y + label_height + height - 1), fill="#171925")
            grid.paste(panel, (x + (width - panel.width) // 2, y + label_height + (height - panel.height) // 2))
    figure.parent.mkdir(parents=True, exist_ok=True)
    grid.save(figure)
    print(f"{figure.name}: {len(inputs)} samples x {len(labels)} panels")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lol-root", type=Path, default=PROJECT_ROOT / "data/lolv1/test")
    parser.add_argument("--night-dir", type=Path, default=PROJECT_ROOT / "data/night_road")
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "results/d2")
    parser.add_argument("--figures", type=Path, default=PROJECT_ROOT / "figures")
    parser.add_argument("--lol-samples", nargs=3, default=("1.png", "179.png", "547.png"))
    parser.add_argument("--night-samples", nargs=3, default=("road_001.jpg", "road_002.jpg", "road_003.jpg"))
    args = parser.parse_args()

    high = args.lol_root / "high"
    metrics = evaluate_lol(high, args.output)
    summary = summarize(metrics, args.output / "timings_per_image.csv")
    write_csv(args.output / "lol_metrics_per_image.csv", metrics)
    write_csv(args.output / "lol_metrics_summary.csv", summary)
    print(f"LOLv1: {len(metrics)} metric rows and {len(summary)} method summaries")
    for row in summary:
        print(f"  {row['method']}: PSNR {row['psnr_db_mean']} dB, SSIM {row['ssim_mean']}")

    comparison_grid(
        [args.lol_root / "low" / name for name in args.lol_samples],
        args.output, "lol", args.figures / "d2_lol_grid.png", high,
    )
    comparison_grid(
        [args.night_dir / "images" / name for name in args.night_samples],
        args.output, "night", args.figures / "d2_night_grid.png",
    )


if __name__ == "__main__":
    main()
