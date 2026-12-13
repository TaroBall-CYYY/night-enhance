"""Offline Gradio demo for the four existing low-light enhancers."""

import argparse
from contextlib import ExitStack
from functools import wraps
from io import BytesIO
import logging
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory, mkdtemp
from time import perf_counter
from zipfile import ZIP_DEFLATED, ZipFile

os.environ['GRADIO_ANALYTICS_ENABLED'] = 'False'
os.environ['GRADIO_SERVER_PORT'] = '7860'

import cv2
import gradio as gr
import imageio_ffmpeg
from PIL import Image, UnidentifiedImageError
import numpy as np
from skimage.metrics import peak_signal_noise_ratio, structural_similarity
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'code'))
from infer import METHOD_LABELS, make_enhancer, read_rgb

METHODS = ('zero_dcepp', 'sci', 'clahe', 'gamma')
CHOICES = [(METHOD_LABELS[method], method) for method in METHODS]
LOCAL_INPUTS = ROOT / 'data/shenzhen'
ROAD = ROOT / 'data/night_road'
LOL = ROOT / 'data/lolv1/test/low'
IMAGE_EXAMPLES = [(f'道路 {i:02}', ROAD / f'images/road_{i:03}.jpg') for i in range(1, 4)] + [
    ('LOLv1 1', LOL / '1.png'), ('LOLv1 179', LOL / '179.png'),
]
VIDEO_EXAMPLE = ROAD / 'videos/road_001.webm'
LOL_HIGH = ROOT / 'data/lolv1/test/high'
GRID_ORDER = ('clahe', 'gamma', 'zero_dcepp', 'sci')
ICONS = Path(__file__).resolve().parent / 'assets'
COURSE_LABEL = '《图像处理与计算机视觉》期末课程设计 · 第 X 组'
FONT_STACK = ['Microsoft YaHei UI', 'Microsoft YaHei', 'PingFang SC', 'Noto Sans CJK SC', 'Segoe UI', 'system-ui', 'sans-serif']
FORCE_LIGHT = '''() => {
  const url = new URL(window.location.href);
  if (url.searchParams.get('__theme') !== 'light') {
    url.searchParams.set('__theme', 'light');
    window.location.replace(url.href);
  }
}'''
THEME = gr.themes.Default(primary_hue='teal', neutral_hue='gray', radius_size=gr.themes.sizes.radius_sm, font=FONT_STACK).set(
    body_background_fill='#f3f5f7', block_shadow='none', block_border_color='#e1e5e9',
    button_primary_background_fill='#0f8a7e', button_primary_background_fill_hover='#0c7368',
    button_primary_text_color='#ffffff',
)
MAX_SECONDS = 30
LOG = logging.getLogger('night-enhance')
CSS = '''
:root {--accent: #0f8a7e; --line: #e1e5e9; --muted: #66727b;
  --slider-h: clamp(340px, calc(100vh - 250px), 760px);
  --cell-h: clamp(150px, calc((100vh - 340px) / 2), 340px);
  --video-h: clamp(240px, calc(100vh - 390px), 600px);
  --batch-h: clamp(200px, calc(100vh - 400px), 560px);}
body, gradio-app {background: #f3f5f7 !important;}
.gradio-container {max-width: none !important; padding: 0 20px 12px !important;}
.gradio-container, .gradio-container * {letter-spacing: 0 !important;}
#app-header {display: flex; align-items: baseline; flex-wrap: wrap; gap: 4px 14px;
  padding: 12px 2px 10px; border-bottom: 1px solid var(--line);}
#app-header .app-title {font-size: 18px; font-weight: 600; color: #1c2328;}
#app-header .app-sub {font-size: 13px; color: var(--muted);}
#app-header .app-device {margin-left: auto; font-size: 12px; color: var(--muted);}
.side-panel, .result-panel {background: #ffffff !important; border: 1px solid var(--line) !important;
  border-radius: 8px !important; padding: 14px !important; box-shadow: 0 1px 2px rgba(15, 23, 30, 0.05);}
.side-panel .block, .result-panel .block {box-shadow: none !important;}
.method-radio .wrap {display: grid !important; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px !important;}
.method-radio .wrap label {justify-content: center; margin: 0 !important; white-space: nowrap;}
.method-radio .wrap label.selected {border-color: var(--accent) !important; color: var(--accent) !important;
  background: #e8f5f3 !important;}
#single-slider .image-container, .grid-image .image-container {background: #1f2428;}
.grid-row {gap: 12px !important;}
.grid-cell {gap: 4px !important;}
.grid-image img {object-fit: contain !important;}
.grid-caption {min-height: 40px;}
.grid-caption p {margin: 2px 0 0 !important; font-size: 13px; line-height: 18px; color: #2b343a; overflow-wrap: anywhere;}
.status-box textarea {font-size: 13px !important;}
@media (max-height: 820px) {
  #app-header {padding: 8px 2px 6px;}
  .side-panel, .result-panel {padding: 10px !important;}
}
'''

DISPLAY_LONG_SIDE = 1600


def fit_display(image: Image.Image) -> Image.Image:
    scale = DISPLAY_LONG_SIDE / max(image.size)
    if scale >= 1:
        return image
    size = (round(image.width * scale), round(image.height * scale))
    return image.resize(size, Image.Resampling.LANCZOS)


def report_errors(function):
    @wraps(function)
    def wrapper(*args):
        try:
            return function(*args)
        except (ValueError, UnidentifiedImageError, Image.DecompressionBombError, OSError) as error:
            LOG.warning('%s: %s', function.__name__, error)
            message = str(error) if isinstance(error, ValueError) else '图片无法读取，请换用常见格式的图片。'
            raise gr.Error(message) from error
        except Exception as error:
            LOG.exception(function.__name__)
            raise gr.Error('处理失败。请检查文件格式和大小，或换用内置示例。') from error
    return wrapper


def video_outputs(path: str, enhance, directory: Path) -> tuple[Path, Path, int]:
    scale = "scale=w='min(960,iw)':h='min(960,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2"
    enhanced = directory / 'enhanced.mp4'
    comparison = directory / 'before_after.mp4'
    with ExitStack() as stack:
        source = imageio_ffmpeg.read_frames(path, output_params=['-vf', scale])
        stack.callback(source.close)
        try:
            metadata = next(source)
        except (OSError, StopIteration) as error:
            raise ValueError('视频无法解码，请换用 MP4 或内置示例。') from error
        width, height = metadata['size']
        fps = metadata['fps']
        if fps <= 0:
            raise ValueError('无法读取视频帧率。')
        if metadata['duration'] > MAX_SECONDS + 0.1:
            raise ValueError('请上传不超过 30 秒的短视频。')
        writers = []
        for target, size in ((enhanced, (width, height)), (comparison, (width * 2, height))):
            writer = imageio_ffmpeg.write_frames(
                str(target), size, fps=fps, codec='libx264', quality=7, macro_block_size=1,
                ffmpeg_log_level='error', output_params=['-preset', 'veryfast', '-movflags', '+faststart'],
            )
            stack.callback(writer.close)
            writer.send(None)
            writers.append(writer)
        count = 0
        for raw_frame in source:
            count += 1
            if count > round(MAX_SECONDS * fps) + 1:
                raise ValueError('请上传不超过 30 秒的短视频。')
            original = Image.frombytes('RGB', (width, height), raw_frame)
            output = enhance(original)
            side_by_side = Image.new('RGB', (width * 2, height))
            side_by_side.paste(original)
            side_by_side.paste(output, (width, 0))
            writers[0].send(output.tobytes())
            writers[1].send(side_by_side.tobytes())
    if count == 0 or any(imageio_ffmpeg.count_frames_and_secs(str(path))[0] != count for path in (enhanced, comparison)):
        raise ValueError('视频输出未通过完整性检查，请换用其他短视频。')
    return enhanced, comparison, count


def build_app(enhancers: dict, device: torch.device, output_dir: Path):
    @report_errors
    def single(path, method):
        if not path:
            raise ValueError('请上传图片或点击内置示例。')
        original = read_rgb(Path(path))
        start = perf_counter()
        enhanced = enhancers[method](original)
        elapsed = (perf_counter() - start) * 1000
        LOG.info('image %s %s %.3f ms', Path(path).name, method, elapsed)
        original, enhanced = fit_display(original), fit_display(enhanced)
        if enhanced.size != original.size:
            enhanced = enhanced.resize(original.size, Image.Resampling.LANCZOS)
        return (original, enhanced), f'增强耗时 {elapsed:.2f} ms'

    @report_errors
    def compare(path):
        if not path:
            raise ValueError('请上传图片或点击内置示例。')
        original = read_rgb(Path(path))
        start = perf_counter()
        gallery = [(original, '原图')]
        gallery.extend((enhancers[method](original), METHOD_LABELS[method]) for method in METHODS)
        elapsed = (perf_counter() - start) * 1000
        LOG.info('comparison %s five panels %.3f ms', Path(path).name, elapsed)
        return gallery, f'四种方法合计 {elapsed:.2f} ms'

    @report_errors
    def video(path, method):
        if not path:
            raise ValueError('请上传视频或点击内置示例。')
        target = Path(mkdtemp(prefix='video-', dir=output_dir))
        try:
            start = perf_counter()
            enhanced, comparison, count = video_outputs(path, enhancers[method], target)
            elapsed = perf_counter() - start
        except Exception:
            for generated in target.glob('*.mp4'):
                generated.unlink(missing_ok=True)
            target.rmdir()
            raise
        LOG.info('video %s %s %d frames %.3f s %.2f fps', Path(path).name, method, count, elapsed, count / elapsed)
        return str(enhanced), str(comparison), f'{count} 帧 · {elapsed:.2f} 秒 · {count / elapsed:.1f} 帧/秒'

    @report_errors
    def batch(paths, method):
        if not paths:
            raise ValueError('请上传多张图片或点击内置示例。')
        target = Path(mkdtemp(prefix='batch-', dir=output_dir)) / 'enhanced_images.zip'
        start = perf_counter()
        try:
            with ZipFile(target, 'w', compression=ZIP_DEFLATED) as archive:
                for index, path in enumerate(paths, start=1):
                    source = Path(path)
                    enhanced = enhancers[method](read_rgb(source))
                    encoded = BytesIO()
                    enhanced.save(encoded, format='PNG')
                    archive.writestr(f'{index:03}_{source.stem}_{method}.png', encoded.getvalue())
        except Exception:
            target.unlink(missing_ok=True)
            target.parent.rmdir()
            raise
        elapsed = (perf_counter() - start) * 1000
        LOG.info('batch %s %d images %.3f ms', method, len(paths), elapsed)
        return str(target), f'已处理 {len(paths)} 张 · {elapsed:.1f} ms'

    has_shenzhen = LOCAL_INPUTS.is_dir() and any(
        path.is_file() and path.suffix.lower() in {'.jpg', '.png', '.jpeg', '.webp', '.bmp', '.tif', '.tiff', '.mp4', '.mov', '.webm', '.avi', '.m4v', '.mkv'}
        for path in LOCAL_INPUTS.rglob('*')
    )
    title = ('深圳' if has_shenzhen else '') + '夜间道路低照度图像增强系统'
    hardware = torch.cuda.get_device_name(device) if device.type == 'cuda' else 'CPU'
    queue_args = dict(concurrency_id='enhancement', concurrency_limit=1)

    def reference_for(path, size):
        candidate = LOL_HIGH / Path(path).name
        if not candidate.is_file():
            return None
        reference = read_rgb(candidate)
        return reference if reference.size == size else None

    @report_errors
    def compare_grid(path):
        if not path:
            raise ValueError('请上传图片或点击示例图片。')
        original = read_rgb(Path(path))
        reference = reference_for(path, original.size)
        target = None if reference is None else np.asarray(reference, dtype=np.float32) / 255
        images, captions, total = [], [], 0.0
        for name in GRID_ORDER:
            start = perf_counter()
            output = enhancers[name](original)
            elapsed = (perf_counter() - start) * 1000
            total += elapsed
            caption = f'**{METHOD_LABELS[name]}**　{elapsed:.1f} ms'
            if target is not None:
                scored = output.convert('RGB')
                if scored.size != reference.size:
                    scored = scored.resize(reference.size, Image.Resampling.LANCZOS)
                estimate = np.asarray(scored, dtype=np.float32) / 255
                psnr = peak_signal_noise_ratio(target, estimate, data_range=1.0)
                ssim = structural_similarity(target, estimate, data_range=1.0, channel_axis=-1)
                caption += f'　PSNR {psnr:.2f} dB　SSIM {ssim:.3f}'
            images.append(fit_display(output))
            captions.append(caption)
        LOG.info('comparison grid %s %.3f ms', Path(path).name, total)
        note = '已匹配 LOLv1 参考图' if target is not None else '无参考图，未计算 PSNR / SSIM'
        return (*images, *captions, f'四种方法合计 {total:.1f} ms · {note}')

    def method_radio():
        return gr.Radio(CHOICES, value='zero_dcepp', label='增强方法', elem_classes='method-radio')

    def status_box(label, placeholder):
        return gr.Textbox(label=label, interactive=False, lines=1, max_lines=2, placeholder=placeholder,
                          elem_classes='status-box')

    def side_panel():
        return gr.Column(scale=3, min_width=300, elem_classes='side-panel')

    def result_panel():
        return gr.Column(scale=9, min_width=520, elem_classes='result-panel')

    header_html = (f'<div id="app-header"><span class="app-title">{title}</span>'
                   f'<span class="app-sub">{COURSE_LABEL}</span>'
                   f'<span class="app-device">运行设备 · {hardware}</span></div>')
    with gr.Blocks(title=title, analytics_enabled=False, delete_cache=(3600, 86400)) as app:
        gr.HTML(header_html, elem_id='app-header-wrap')
        with gr.Tabs(elem_id='main-tabs'):
            with gr.Tab('图片增强'):
                with gr.Row(equal_height=False):
                    with side_panel():
                        image_input = gr.Image(label='输入图片', type='filepath', height=230)
                        method = method_radio()
                        submit = gr.Button('开始增强', variant='primary', icon=str(ICONS / 'play.svg'))
                        single_examples = gr.Examples([[str(path)] for _, path in IMAGE_EXAMPLES[:4]], inputs=image_input,
                                                      label='示例图片', examples_per_page=4, api_visibility='private')
                    with result_panel():
                        slider = gr.ImageSlider(label='左：原图　右：增强结果', interactive=False, type='pil',
                                                max_height=760, elem_id='single-slider')
                        status = status_box('运行状态', '上传图片或点击示例后开始增强')
                submit.click(single, [image_input, method], [slider, status], api_name='single', **queue_args)
                single_examples.load_input_event.then(single, [image_input, method], [slider, status],
                                                      api_visibility='private', **queue_args)
            with gr.Tab('多方法对比'):
                with gr.Row(equal_height=False):
                    with side_panel():
                        compare_input = gr.Image(label='输入图片', type='filepath', height=230)
                        compare_button = gr.Button('运行四种方法', variant='primary', icon=str(ICONS / 'grid.svg'))
                        compare_examples = gr.Examples([[str(IMAGE_EXAMPLES[i][1])] for i in (0, 1, 3, 4)], inputs=compare_input,
                                                       label='示例图片（LOLv1 带参考图）', examples_per_page=4,
                                                       api_visibility='private')
                    with result_panel():
                        grid_images, grid_captions = [], []
                        for row in (GRID_ORDER[:2], GRID_ORDER[2:]):
                            with gr.Row(equal_height=True, elem_classes='grid-row'):
                                for name in row:
                                    with gr.Column(min_width=220, elem_classes='grid-cell'):
                                        grid_images.append(gr.Image(type='pil', interactive=False, show_label=False,
                                                                    height='var(--cell-h)', elem_classes='grid-image'))
                                        grid_captions.append(gr.Markdown(f'**{METHOD_LABELS[name]}**', elem_classes='grid-caption'))
                        compare_status = status_box('运行状态', '上传图片或点击示例后运行四种方法')
                        gallery = gr.Gallery(visible=False)
                        gallery_status = gr.Textbox(visible=False)
                        compare_api = gr.Button(visible=False)
                grid_outputs = [*grid_images, *grid_captions, compare_status]
                compare_button.click(compare_grid, compare_input, grid_outputs, api_name='compare_grid', **queue_args)
                compare_examples.load_input_event.then(compare_grid, compare_input, grid_outputs,
                                                       api_visibility='private', **queue_args)
                compare_api.click(compare, compare_input, [gallery, gallery_status], api_name='compare', **queue_args)
            with gr.Tab('视频增强'):
                with gr.Row(equal_height=False):
                    with side_panel():
                        video_input = gr.Video(label='输入视频（≤ 30 秒）', height=200)
                        video_method = method_radio()
                        video_button = gr.Button('增强视频', variant='primary', icon=str(ICONS / 'film.svg'))
                        video_examples = gr.Examples([[str(VIDEO_EXAMPLE)]], inputs=video_input, label='示例视频',
                                                     api_visibility='private')
                    with result_panel():
                        side_by_side = gr.Video(label='左：原图　右：增强结果（同步播放）', height='var(--video-h)',
                                                interactive=False)
                        with gr.Row(equal_height=False):
                            enhanced_video = gr.Video(label='增强结果 MP4（可下载）', height=170, interactive=False, scale=2)
                            video_status = status_box('处理状态', '上传视频或点击示例后开始处理')
                video_button.click(video, [video_input, video_method], [enhanced_video, side_by_side, video_status],
                                   api_name='video', **queue_args)
                video_examples.load_input_event.then(video, [video_input, video_method], [enhanced_video, side_by_side, video_status],
                                                     api_visibility='private', **queue_args)
            with gr.Tab('批量处理'):
                with gr.Row(equal_height=False):
                    with side_panel():
                        batch_input = gr.File(label='输入图片（可多选）', file_count='multiple', file_types=['image'])
                        batch_method = method_radio()
                        batch_button = gr.Button('批量增强', variant='primary', icon=str(ICONS / 'layers.svg'))
                        batch_example = gr.Button('载入 5 张示例并处理', icon=str(ICONS / 'image.svg'))
                    with result_panel():
                        with gr.Row(equal_height=False):
                            archive = gr.File(label='下载结果 ZIP', interactive=False, scale=2)
                            batch_status = status_box('处理状态', '上传图片或载入示例后开始批量增强')
                        batch_preview = gr.Gallery(label='待处理图片', columns=6, height='var(--batch-h)', object_fit='contain',
                                                   interactive=False, allow_preview=False)
                batch_input.change(lambda paths: paths or [], batch_input, batch_preview, queue=False, api_visibility='private')
                batch_button.click(batch, [batch_input, batch_method], [archive, batch_status], api_name='batch', **queue_args)
                batch_example.click(lambda: [str(path) for _, path in IMAGE_EXAMPLES], outputs=batch_input, queue=False,
                                    api_visibility='private').success(
                    batch, [batch_input, batch_method], [archive, batch_status], api_visibility='private', **queue_args)
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-browser', action='store_true', help='Start the server without opening a browser.')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(message)s')
    logging.getLogger('httpx').setLevel(logging.WARNING)
    missing = [path for path in [VIDEO_EXAMPLE, *(path for _, path in IMAGE_EXAMPLES)] if not path.is_file()]
    if missing:
        parser.error('缺少内置示例：' + ', '.join(str(path.relative_to(ROOT)) for path in missing))
    torch.set_num_threads(4)
    cv2.setNumThreads(4)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    start = perf_counter()
    enhancers = {method: make_enhancer(method, device, ROOT / 'data') for method in METHODS}
    LOG.info('Loaded four methods on %s in %.3f s', device, perf_counter() - start)
    with TemporaryDirectory(prefix='night-enhance-') as working:
        app = build_app(enhancers, device, Path(working))
        app.queue().launch(
            server_name='127.0.0.1', inbrowser=not args.no_browser, share=False, ssr_mode=False,
            theme=THEME, js=FORCE_LIGHT,
            css=CSS, footer_links=[], max_file_size='150mb',
        )


if __name__ == '__main__':
    main()
