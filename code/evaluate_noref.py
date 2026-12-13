"""Measure NIQE on D2 road images and LOLv1 inputs, outputs and references."""

import argparse
import csv
from importlib.metadata import version
from math import isfinite
from pathlib import Path
from statistics import mean, stdev

import numpy as np
import pyiqa
import torch

from batch_infer import METHODS
from infer import PROJECT_ROOT, read_rgb


BASELINE = 'input'
REFERENCE = 'high'


def image_groups(lol_root: Path, night_root: Path, enhanced: Path):
    for dataset, input_dir, suffix, count in (
        ('night', night_root / 'images', '.jpg', 24),
        ('lol', lol_root / 'low', '.png', 15),
    ):
        inputs = sorted(input_dir.glob(f'*{suffix}'))
        if len(inputs) != count:
            raise ValueError(f'{dataset}: expected {count} inputs, found {len(inputs)}')
        yield dataset, BASELINE, inputs, inputs
        for method in METHODS:
            paths = [enhanced / dataset / method / f'{path.stem}.png' for path in inputs]
            yield dataset, method, inputs, paths
        if dataset == 'lol':
            yield dataset, REFERENCE, inputs, [lol_root / 'high' / path.name for path in inputs]


def write_csv(path: Path, records: list[dict]) -> None:
    with path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lol-root', type=Path, default=PROJECT_ROOT / 'data/lolv1/test')
    parser.add_argument('--night-root', type=Path, default=PROJECT_ROOT / 'data/night_road')
    parser.add_argument('--enhanced', type=Path, default=PROJECT_ROOT / 'results/d2')
    parser.add_argument('--output', type=Path, default=PROJECT_ROOT / 'results/d3')
    args = parser.parse_args()

    torch.set_num_threads(4)
    metric = pyiqa.create_metric('niqe', device='cpu')
    print(f'NIQE | pyiqa {version("pyiqa")} | torch {torch.__version__} | CPU, 4 threads')
    per_image, summary = [], []
    for dataset, method, inputs, paths in image_groups(args.lol_root, args.night_root, args.enhanced):
        scores = []
        for source, path in zip(inputs, paths, strict=True):
            image = read_rgb(path)
            rgb = torch.from_numpy(np.array(image)).permute(2, 0, 1).unsqueeze(0).float() / 255
            score = float(metric(rgb).item())
            if not isfinite(score):
                raise ValueError(f'Non-finite NIQE for {path}')
            scores.append(score)
            per_image.append(dict(
                dataset=dataset, image=source.name, method=method,
                width=image.width, height=image.height, niqe=f'{score:.9f}',
            ))
        avg, sd = mean(scores), stdev(scores)
        summary.append(dict(dataset=dataset, method=method, n=len(scores),
                            niqe_mean=f'{avg:.9f}', niqe_std=f'{sd:.9f}'))
        print(f'{dataset:5} {method:12} n={len(scores):2}  NIQE {avg:.6f} ± {sd:.6f}')
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / 'niqe_per_image.csv', per_image)
    write_csv(args.output / 'niqe_summary.csv', summary)
    print(f'Wrote {len(per_image)} scores and {len(summary)} summary rows to {args.output}')


if __name__ == '__main__':
    main()
