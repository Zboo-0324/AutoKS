"""
视频编辑模块
提供裁剪、调色、变速、镜像等基础编辑功能。
"""

import random
from pathlib import Path
from loguru import logger
from src.video.processor import video_processor


def add_cover_text(video_path: str, output_path: str,
                   lines: list[dict], font_path: str = "font.ttf") -> str:
    """
    在视频首帧添加封面文字。

    Args:
        video_path: 视频路径
        output_path: 封面图片输出路径
        lines: [{"text": str, "x": int, "y": int, "size": int, "color": str}]
        font_path: 字体文件路径

    Returns:
        封面图片路径
    """
    from PIL import Image, ImageDraw, ImageFont

    # 截取第一帧
    frame_path = video_processor.extract_first_frame(video_path)
    img = Image.open(frame_path)
    draw = ImageDraw.Draw(img)

    for line in lines:
        text = line["text"]
        x = line.get("x", img.width // 2)
        y = line.get("y", img.height // 2)
        size = line.get("size", 48)
        color = line.get("color", "white")

        try:
            font = ImageFont.truetype(font_path, size)
        except OSError:
            font = ImageFont.load_default()

        # 描边
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                draw.text((x + dx, y + dy), text, font=font, fill="black")
        # 文字
        draw.text((x, y), text, font=font, fill=color)

    img.save(output_path, quality=95)
    logger.info(f"封面文字已添加: {output_path}")

    # 清理临时帧
    try:
        Path(frame_path).unlink()
    except Exception:
        pass

    return output_path


def crop_video(input_path: str, output_path: str,
               crop_ratio: float = 0.03) -> str:
    """微调裁剪（去掉边缘 2-5%）。"""
    vf = f"crop=iw*(1-{crop_ratio}):ih*(1-{crop_ratio})"
    cmd = [
        video_processor.ffmpeg, "-y",
        "-i", input_path,
        "-vf", vf,
        "-c:a", "copy",
        output_path,
    ]
    video_processor._run(cmd)
    return output_path


def adjust_color(input_path: str, output_path: str,
                 brightness: float = 0.0, contrast: float = 1.0,
                 saturation: float = 1.0) -> str:
    """调整亮度/对比度/饱和度。"""
    vf = f"eq=brightness={brightness}:contrast={contrast}:saturation={saturation}"
    cmd = [
        video_processor.ffmpeg, "-y",
        "-i", input_path,
        "-vf", vf,
        "-c:a", "copy",
        output_path,
    ]
    video_processor._run(cmd)
    return output_path


def change_speed(input_path: str, output_path: str,
                 speed: float = 1.0) -> str:
    """变速处理（同步调整音频）。"""
    if speed <= 0 or speed > 2.0:
        raise ValueError(f"速度值不合法: {speed}（应为 0-2.0）")

    vf = f"setpts={1/speed}*PTS"
    af = f"atempo={speed}"

    cmd = [
        video_processor.ffmpeg, "-y",
        "-i", input_path,
        "-vf", vf,
        "-filter:a", af,
        "-c:v", "libx264",
        "-c:a", "aac",
        output_path,
    ]
    video_processor._run(cmd)
    return output_path


def mirror_video(input_path: str, output_path: str) -> str:
    """水平镜像翻转。"""
    cmd = [
        video_processor.ffmpeg, "-y",
        "-i", input_path,
        "-vf", "hflip",
        "-c:a", "copy",
        output_path,
    ]
    video_processor._run(cmd)
    return output_path


def apply_random_edit(input_path: str, output_dir: str = None) -> str:
    """
    应用随机微调（裁剪+调色+微变速），输出到独立目录。
    原始文件不会被覆盖。

    Returns:
        处理后的视频路径
    """
    p = Path(input_path)
    if not output_dir:
        output_dir = str(p.parent / "processed")
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    output_path = str(Path(output_dir) / f"{p.stem}_edited{p.suffix}")

    # 构建复合滤镜
    filters = []

    # 随机裁剪 1-3%
    crop = random.uniform(0.01, 0.03)
    filters.append(f"crop=iw*(1-{crop}):ih*(1-{crop})")

    # 随机调色
    b = random.uniform(-0.01, 0.01)
    c = random.uniform(0.99, 1.01)
    s = random.uniform(0.99, 1.01)
    filters.append(f"eq=brightness={b}:contrast={c}:saturation={s}")

    vf = ",".join(filters)

    # 随机微变速
    speed = random.uniform(1.0, 1.03)
    af = f"atempo={speed}"

    cmd = [
        video_processor.ffmpeg, "-y",
        "-i", input_path,
        "-vf", vf,
        "-filter:a", af,
        "-c:v", "libx264",
        "-c:a", "aac",
        output_path,
    ]
    video_processor._run(cmd)
    logger.info(f"随机编辑完成: {output_path}")
    return output_path
