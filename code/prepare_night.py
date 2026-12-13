"""Prepare the public night-road subset, or normalize local Shenzhen media."""

import argparse
import csv
from hashlib import sha256
from html import unescape
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
import subprocess
from time import sleep
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import imageio_ffmpeg
from PIL import Image, ImageOps


IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
VIDEO_SUFFIXES = {".mp4", ".webm", ".mov", ".m4v", ".avi", ".mkv"}
COMMONS_PHOTOS = (
    "Autoscheinwerfer beleuchtet Straße bei Nacht.jpg",
    "Traffic at Night through Bus Front Window 2017.jpg",
    "Traffic jam in Nairobi at night when it's raining.jpg",
    "Berlin Dresselsteg utsikt 2026-03-25 natt img09.jpg",
    "A100Kaiserdamm.JPG",
    "Rostock riksvei 103 natt 2026-03-28.jpg",
    "Wasserturm Genthin, B 107 Nacht 01.jpg",
    "BelvarosiFotoThalerTamas1.jpg",
    "Bouchon nocturne, Sahloul, Sousse, 10 octobre 2016.jpg",
    "Drivers are stuck in a traffic jam in Kigali on January 1, 2019. Emmanuel Kwizera.jpg",
    "Eastern Dispersal Link Highway (JOHOR).jpg",
    "Kleinmachnow Bundesautobahn 115 lub 2025-04-17.jpg",
    "Lars Checkpoint.jpg",
    "Traffic Jam (2576038416).jpg",
    "Traffic Jam in Wuhan.jpg",
    "Tunnel Pragsattel.jpg",
    "Midnight drive (4043433808).jpg",
    "Odd one out, LED streetlight - geograph.org.uk - 2707148.jpg",
    "Frankfurt Am Hauptbahnhof nachts.jpg",
    "Gyoko Street at night.jpg",
    "Avenida principal de noche.jpg",
    "Bhubaneswar at night.JPG",
    "Car In The Night - panoramio.jpg",
    "ON401 West near Exit 404 in Ajax Night (52852202110).jpg",
)
COMMONS_VIDEO = "Berlin Bundesautobahn 100 2026-03-25 mov03.webm"
COMMONS_VIDEO_DOWNLOAD = (
    "https://upload.wikimedia.org/wikipedia/commons/transcoded/b/b7/"
    "Berlin_Bundesautobahn_100_2026-03-25_mov03.webm/"
    "Berlin_Bundesautobahn_100_2026-03-25_mov03.webm.480p.vp9.webm"
)
MANIFEST_FIELDS = (
    "local_path", "kind", "title", "creator", "license", "license_url",
    "source_page", "download_url", "source_sha256", "duration_s",
)


def get_bytes(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": "NightRoadCourseProject/1.0 (educational sample selection)"})
    for delay in (1, 3, 0):
        try:
            with urlopen(request, timeout=30) as response:
                return response.read()
        except (URLError, TimeoutError) as error:
            if delay == 0:
                raise
            print(f"Retry after {error}: {url}", flush=True)
            sleep(delay)


def info_text(info: dict, field: str) -> str:
    html = info["extmetadata"].get(field, {}).get("value", "")
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def save_photo(source, destination: Path) -> None:
    with Image.open(source) as image:
        rgb = ImageOps.exif_transpose(image).convert("RGB")
        rgb.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
        rgb.save(destination, quality=94, subsampling=0)


def prepare_commons(output: Path) -> list[dict]:
    names = COMMONS_PHOTOS + (COMMONS_VIDEO,)
    query = urlencode({
        "action": "query", "format": "json", "prop": "imageinfo",
        "titles": "|".join(f"File:{name}" for name in names),
        "iiprop": "url|size|extmetadata",
        "iiurlwidth": 960,
        "iiextmetadatafilter": "Artist|LicenseShortName|LicenseUrl",
    })
    response = json.loads(get_bytes(f"https://commons.wikimedia.org/w/api.php?{query}"))
    pages = {page["title"]: page for page in response["query"]["pages"].values()}
    missing = [name for name in names if not pages.get(f"File:{name}", {}).get("imageinfo")]
    if missing:
        raise ValueError(f"Commons has no file metadata for: {', '.join(missing)}")

    rows = []
    for index, name in enumerate(names, 1):
        info = pages[f"File:{name}"]["imageinfo"][0]
        is_video = name == COMMONS_VIDEO
        license_name = info_text(info, "LicenseShortName")
        license_url = info_text(info, "LicenseUrl")
        if license_name == "Public domain" and not license_url:
            license_url = "https://commons.wikimedia.org/wiki/Commons:Licensing#Material_in_the_public_domain"
        if not (license_url and license_name.startswith(("CC BY", "CC0", "Public domain"))):
            raise ValueError(f"Unverified reuse terms for {name}: {license_name}")
        duration = info.get("duration", "")
        if is_video and not (0 < float(duration) <= 30):
            raise ValueError(f"Video duration outside requested range: {duration}")
        source_url = info["url"].partition("?")[0]
        url = COMMONS_VIDEO_DOWNLOAD if is_video else info.get("thumburl", source_url)
        payload = get_bytes(url)
        if url == source_url and len(payload) != info["size"]:
            raise ValueError(f"Incomplete download: {name}")
        local_path = "videos/road_001.webm" if is_video else f"images/road_{index:03}.jpg"
        destination = output / local_path
        if is_video:
            destination.write_bytes(payload)
        else:
            save_photo(BytesIO(payload), destination)
        rows.append(dict(
            local_path=local_path, kind="video" if is_video else "image", title=name,
            creator=info_text(info, "Artist"), license=license_name, license_url=license_url,
            source_page=info["descriptionurl"], download_url=url,
            source_sha256=sha256(payload).hexdigest(), duration_s=duration,
        ))
        print(f"{local_path} | {license_name} | {name}", flush=True)
        sleep(1)
    return rows


def prepare_local(source: Path, output: Path) -> list[dict]:
    files = sorted(path for path in source.rglob("*") if path.is_file())
    photos = [path for path in files if path.suffix.lower() in IMAGE_SUFFIXES]
    videos = [path for path in files if path.suffix.lower() in VIDEO_SUFFIXES]
    if not (photos or videos):
        raise ValueError(f"No supported Shenzhen media under {source}")
    rows = []
    for index, path in enumerate(photos, 1):
        local_path = f"images/sz_{index:03}.jpg"
        save_photo(path, output / local_path)
        rows.append(dict(local_path=local_path, kind="image", title=str(path.relative_to(source))))
    for index, path in enumerate(videos, 1):
        local_path = f"videos/sz_{index:03}/{path.name}"
        destination = output / local_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
        frames = output / "images"
        subprocess.run([
            imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(path.resolve()), "-vf", "fps=1", "-q:v", "2",
            str((frames / f"sz_video_{index:03}_%05d.jpg").resolve()),
        ], check=True)
        rows.append(dict(local_path=local_path, kind="video", title=str(path.relative_to(source))))
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/night_road"))
    parser.add_argument("--local", type=Path)
    args = parser.parse_args()
    for name in ("images", "videos"):
        (args.output / name).mkdir(parents=True, exist_ok=True)
    rows = prepare_local(args.local, args.output) if args.local else prepare_commons(args.output)
    with (args.output / "sources.csv").open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=MANIFEST_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} source records to {args.output / 'sources.csv'}")


if __name__ == "__main__":
    main()
