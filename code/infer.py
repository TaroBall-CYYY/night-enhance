"""Enhance one RGB image and save full-size outputs plus a comparison grid."""

import argparse
from functools import partial
from pathlib import Path

import cv2
import numpy as np
import torch
from PIL import Image, ImageDraw, ImageOps

from models import SciIllumination, ZeroDcePlusPlus


PROJECT_ROOT = Path(__file__).resolve().parents[1]
METHOD_LABELS = {
    "zero_dcepp": "Zero-DCE++",
    "clahe": "CLAHE",
    "gamma": "Gamma (0.45)",
    "sci": "SCI (medium)",
}


def read_rgb(path: Path) -> Image.Image:
    with Image.open(path) as image:
        return ImageOps.exif_transpose(image).convert("RGB")


def enhance_clahe(image: Image.Image) -> Image.Image:
    lab = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2LAB)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    lab[:, :, 0] = clahe.apply(lab[:, :, 0])
    return Image.fromarray(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB))


def enhance_gamma(image: Image.Image) -> Image.Image:
    values = np.arange(256, dtype=np.float32) / 255
    lookup = np.rint(255 * np.power(values, 0.45)).astype(np.uint8)
    return Image.fromarray(lookup[np.asarray(image)])


@torch.inference_mode()
def enhance_model(model: torch.nn.Module, image: Image.Image) -> Image.Image:
    device = next(model.parameters()).device
    pixels = torch.from_numpy(np.array(image)).permute(2, 0, 1).unsqueeze(0)
    pixels = pixels.to(device, dtype=torch.float32) / 255
    enhanced = model(pixels).squeeze(0).permute(1, 2, 0)
    if not torch.isfinite(enhanced).all().item():
        raise ValueError("Model returned non-finite pixel values.")
    output = enhanced.clamp(0, 1).mul(255).round().to(torch.uint8)
    return Image.fromarray(output.cpu().numpy())


def make_enhancer(method: str, device: torch.device, weights_dir: Path):
    if method == "clahe":
        return enhance_clahe
    if method == "gamma":
        return enhance_gamma
    if method == "zero_dcepp":
        model = ZeroDcePlusPlus()
        state = torch.load(weights_dir / "zero_dcepp_epoch99.pth", map_location="cpu", weights_only=True)
    elif method == "sci":
        model = SciIllumination()
        checkpoint = torch.load(weights_dir / "sci_medium.pt", map_location="cpu", weights_only=True)
        state = {
            name.removeprefix("enhance."): value
            for name, value in checkpoint.items()
            if name.startswith("enhance.")
        }
    else:
        raise ValueError(f"Unknown method: {method}")
    model.load_state_dict(state, strict=True)
    return partial(enhance_model, model.to(device).eval())


def make_comparison(panels: list[tuple[str, Image.Image]]) -> Image.Image:
    width, height = panels[0][1].size
    if width > 480:
        height = max(1, round(height * 480 / width))
        width = 480
    columns = min(3, len(panels))
    rows = (len(panels) + columns - 1) // columns
    gap, label_height = 8, 28
    cell_width, cell_height = width + gap, height + label_height + gap
    grid = Image.new(
        "RGB", (gap + columns * cell_width, gap + rows * cell_height), "#f2f3f5"
    )
    draw = ImageDraw.Draw(grid)
    for index, (label, panel) in enumerate(panels):
        row, column = divmod(index, columns)
        x, y = gap + column * cell_width, gap + row * cell_height
        draw.text((x + 5, y + 4), label, fill="#171925", font_size=15)
        grid.paste(panel.resize((width, height), Image.Resampling.LANCZOS), (x, y + label_height))
    return grid


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--methods", nargs="+", choices=METHOD_LABELS, default=("zero_dcepp", "clahe", "gamma"))
    parser.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto")
    parser.add_argument("--weights-dir", type=Path, default=PROJECT_ROOT / "data")
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "results" / "d1")
    parser.add_argument("--figure", type=Path, default=PROJECT_ROOT / "figures" / "d1_comparison.png")
    args = parser.parse_args()

    image = read_rgb(args.input)
    reference = read_rgb(args.reference) if args.reference else None
    if reference is not None and reference.size != image.size:
        parser.error(f"Reference size {reference.size} differs from input size {image.size}.")

    if args.device == "cuda" and not torch.cuda.is_available():
        parser.error("CUDA was requested but PyTorch cannot access the GPU.")
    selected_device = args.device
    if selected_device == "auto":
        selected_device = "cuda" if torch.cuda.is_available() else "cpu"
    device = torch.device(selected_device)
    print(f"Input: {args.input} | RGB {image.width} x {image.height} | device: {device}")
    panels = [("Low-light input", image)]
    enhanced_images = []
    for method in dict.fromkeys(args.methods):
        enhanced = make_enhancer(method, device, args.weights_dir)(image)
        panels.append((METHOD_LABELS[method], enhanced))
        enhanced_images.append((method, enhanced))
    if reference is not None:
        panels.append(("Ground truth", reference))

    args.output_dir.mkdir(parents=True, exist_ok=True)
    args.figure.parent.mkdir(parents=True, exist_ok=True)
    for method, enhanced in enhanced_images:
        output = args.output_dir / f"{args.input.stem}_{method}.png"
        enhanced.save(output)
        print(f"{METHOD_LABELS[method]}: {output}")
    make_comparison(panels).save(args.figure)
    print(f"Comparison: {args.figure}")


if __name__ == "__main__":
    main()
