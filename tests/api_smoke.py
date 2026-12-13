"""Call every Demo endpoint through gradio_client and record PASS/FAIL."""
import json
import sys
import time
from pathlib import Path
from zipfile import ZipFile

from gradio_client import Client, handle_file

ROOT = Path(__file__).resolve().parents[1]
URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:7860/'
METHODS = ['zero_dcepp', 'sci', 'clahe', 'gamma']
IMG_EXT = {'.png', '.jpg', '.jpeg', '.webp', '.bmp'}
road = sorted(p for p in (ROOT / 'data/night_road').rglob('*') if p.suffix.lower() in IMG_EXT)
lol = sorted((ROOT / 'data/lolv1/test/low').glob('*.png'))
video = ROOT / 'data/night_road/videos/road_001.webm'
print(f'road images {len(road)}, lol images {len(lol)}, video exists {video.is_file()}')

client = None
for _ in range(90):
    try:
        client = Client(URL, verbose=False)
        break
    except Exception:
        time.sleep(2)
if client is None:
    raise SystemExit(f'Server not reachable at {URL}')
print('endpoints:', list(client.view_api(print_info=False, return_format='dict')['named_endpoints']))

results = []


def run(name, call, check=None, expect_error=False):
    start = time.perf_counter()
    try:
        out = call()
        note = check(out) if check else repr(out)[:160]
        status = 'FAIL(no error raised)' if expect_error else 'PASS'
    except Exception as error:
        note = f'{type(error).__name__}: {error}'[:300]
        status = 'PASS(expected error)' if expect_error else 'FAIL'
    results.append({'case': name, 'status': status, 'sec': round(time.perf_counter() - start, 2), 'note': note})
    print(f"[{status}] {name} ({results[-1]['sec']}s) {note}")


def file_ok(path):
    p = Path(path if isinstance(path, str) else path.get('video') or path.get('path'))
    if not p.is_file() or p.stat().st_size == 0:
        raise AssertionError(f'missing or empty output {p}')
    return p


def check_single(out):
    slider, status = out
    for item in slider:
        file_ok(item)
    return status


def check_compare(out):
    gallery, status = out
    if len(gallery) != 5:
        raise AssertionError(f'gallery has {len(gallery)} panels, expected 5')
    for item in gallery:
        file_ok(item['image'] if isinstance(item, dict) and 'image' in item else item)
    return status


def check_video(out):
    enhanced, comparison, status = out
    sizes = [file_ok(enhanced).stat().st_size, file_ok(comparison).stat().st_size]
    return f'{status} | bytes {sizes}'


def check_batch(out, expected):
    archive, status = out
    with ZipFile(file_ok(archive)) as z:
        names = z.namelist()
    if len(names) != expected:
        raise AssertionError(f'zip has {len(names)} files, expected {expected}')
    return f'{status} | {names[:2]}'


samples = road[:1] + lol[:1]
for img in samples:
    for m in METHODS:
        run(f'single {img.name} {m}', lambda img=img, m=m: client.predict(handle_file(str(img)), m, api_name='/single'), check_single)
for img in samples:
    run(f'compare {img.name}', lambda img=img: client.predict(handle_file(str(img)), api_name='/compare'), check_compare)
for m in METHODS:
    run(f'video road_001 {m}', lambda m=m: client.predict(handle_file(str(video)), m, api_name='/video'), check_video)
batch_files = road[:3] + lol[:2]
for m in METHODS:
    run(f'batch {len(batch_files)} imgs {m}', lambda m=m: client.predict([handle_file(str(p)) for p in batch_files], m, api_name='/batch'),
        lambda out: check_batch(out, len(batch_files)))

bad = ROOT / 'tests/_bad.png'
bad.write_bytes(b'not an image')
run('single empty input', lambda: client.predict(None, 'gamma', api_name='/single'), expect_error=True)
run('single corrupt png', lambda: client.predict(handle_file(str(bad)), 'gamma', api_name='/single'), expect_error=True)
run('batch empty input', lambda: client.predict([], 'gamma', api_name='/batch'), expect_error=True)
bad.unlink(missing_ok=True)

out_path = ROOT / 'logs/api-smoke.json'
out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
fails = [r for r in results if r['status'].startswith('FAIL')]
print(f'\nTOTAL {len(results)} | FAIL {len(fails)} | saved {out_path.relative_to(ROOT)}')
