"""Run the D1 enhancers on LOLv1 and night-road stills and video."""

import argparse
from collections.abc import Callable
from contextlib import ExitStack
import csv
from pathlib import Path
from time import perf_counter

import cv2
import imageio_ffmpeg
from PIL import Image
import torch

from infer import PROJECT_ROOT, make_enhancer, read_rgb


METHODS = ("zero_dcepp", "sci", "clahe", "gamma")
DEEP_METHODS = METHODS[:2]
WARMUP = 3
CPU_THREADS = 4
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg"}
VIDEO_SUFFIXES = {".mp4", ".webm", ".mov", ".m4v", ".avi", ".mkv"}
TIMING_FIELDS = ("dataset", "image", "method", "device", "width", "height", "elapsed_ms")
Enhancer = Callable[[Image.Image], Image.Image]


def run_stills(
    dataset: str, paths: list[Path], output: Path,
    enhancers: dict[tuple[str, str], Enhancer], gpu: bool,
) -> list[dict]:
    if not paths or len({path.stem for path in paths}) != len(paths):
        raise ValueError(f"Missing images or duplicate output names for {dataset}")
    print(f"{dataset}: {len(paths)} images")
    records = []
    for (method, device), enhance in enhancers.items():
        primary = (device == "cuda") if gpu and method in DEEP_METHODS else device == "cpu"
        folder = output / dataset / method
        if primary:
            folder.mkdir(parents=True, exist_ok=True)
        warmed_sizes = set()
        for path in paths:
            image = read_rgb(path)
            if image.size not in warmed_sizes:
                for _ in range(WARMUP):
                    enhance(image)
                warmed_sizes.add(image.size)
            if device == "cuda":
                torch.cuda.synchronize()
            start = perf_counter()
            enhanced = enhance(image)
            if device == "cuda":
                torch.cuda.synchronize()
            elapsed_ms = (perf_counter() - start) * 1000
            if primary:
                enhanced.save(folder / f"{path.stem}.png")
            records.append(dict(
                dataset=dataset, image=path.name, method=method, device=device,
                width=image.width, height=image.height, elapsed_ms=f"{elapsed_ms:.6f}",
            ))
        print(f"  {method} / {device}: {len(paths)} timed, outputs saved={primary}")
    return records


def run_video(path: Path, output: Path, enhancers: dict[str, Enhancer]) -> None:
    scale = "scale=w='min(1280,iw)':h='min(1280,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2"
    night_output = output / "night"
    night_output.mkdir(parents=True, exist_ok=True)
    targets = {method: night_output / f"{method}_{path.stem}.mp4" for method in enhancers}
    pending = {method: final.with_suffix(".partial.mp4") for method, final in targets.items()}
    try:
        with ExitStack() as stack:
            frames = imageio_ffmpeg.read_frames(str(path), output_params=["-vf", scale])
            stack.callback(frames.close)
            metadata = next(frames)
            size, fps = metadata["size"], metadata["fps"]
            if fps <= 0:
                raise ValueError(f"Could not read frame rate: {path}")
            writers = {}
            for method in enhancers:
                writer = imageio_ffmpeg.write_frames(
                    str(pending[method]), size, fps=fps, codec="libx264", quality=8,
                    macro_block_size=1, output_params=["-movflags", "+faststart"],
                )
                stack.callback(writer.close)
                writer.send(None)
                writers[method] = writer
            count = 0
            for raw in frames:
                image = Image.frombytes("RGB", size, raw)
                for method, enhance in enhancers.items():
                    writers[method].send(enhance(image).tobytes())
                count += 1
        if not count:
            raise ValueError(f"No decodable frames: {path}")
        for method, temp in pending.items():
            actual_frames, _ = imageio_ffmpeg.count_frames_and_secs(str(temp))
            if actual_frames != count:
                raise ValueError(f"{temp}: encoded {actual_frames} of {count} frames")
        for method, temp in pending.items():
            temp.replace(targets[method])
        print(f"Video {path.name}: {count} frames, {size[0]}x{size[1]}, {fps:g} fps, {len(targets)} MP4")
    finally:
        for temp in pending.values():
            temp.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", choices=("cuda", "cpu"), default="cuda")
    parser.add_argument("--lol-dir", type=Path, default=PROJECT_ROOT / "data/lolv1/test/low")
    parser.add_argument("--night-dir", type=Path, default=PROJECT_ROOT / "data/night_road")
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "results/d2")
    args = parser.parse_args()

    gpu = args.device == "cuda"
    if gpu and not torch.cuda.is_available():
        parser.error("CUDA unavailable. Use --device cpu to run without CUDA.")
    torch.set_num_threads(CPU_THREADS)
    cv2.setNumThreads(CPU_THREADS)
    print(f"PyTorch {torch.__version__}; OpenCV {cv2.__version__}; CPU threads {CPU_THREADS}; warm-ups {WARMUP} per size")
    if gpu:
        print(f"GPU: {torch.cuda.get_device_name()}")

    lol = sorted(args.lol_dir.glob("*.png"))
    night = sorted(path for path in (args.night_dir / "images").glob("*") if path.suffix.lower() in IMAGE_SUFFIXES)
    videos = sorted(path for path in (args.night_dir / "videos").rglob("*") if path.suffix.lower() in VIDEO_SUFFIXES)
    if len(lol) != 15:
        parser.error(f"Expected 15 LOLv1 inputs, found {len(lol)}")
    if len({path.stem for path in videos}) != len(videos):
        parser.error("Video stems must be unique")

    weights_dir = PROJECT_ROOT / "data"
    enhancers = {(method, "cpu"): make_enhancer(method, torch.device("cpu"), weights_dir) for method in METHODS}
    if gpu:
        for method in DEEP_METHODS:
            enhancers[method, "cuda"] = make_enhancer(method, torch.device("cuda"), weights_dir)
    records = run_stills("lol", lol, args.output, enhancers, gpu)
    records += run_stills("night", night, args.output, enhancers, gpu)
    with (args.output / "timings_per_image.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=TIMING_FIELDS)
        writer.writeheader()
        writer.writerows(records)
    video_enhancers = {
        method: enhancers[method, "cuda" if gpu and method in DEEP_METHODS else "cpu"]
        for method in METHODS
    }
    for path in videos:
        run_video(path, args.output, video_enhancers)


if __name__ == "__main__":
    main()
