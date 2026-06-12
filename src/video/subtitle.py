"""
字幕模块
支持 SRT 字幕烧录和简单全程字幕。
"""

from pathlib import Path
from loguru import logger
from src.video.processor import video_processor


def add_srt_subtitle(input_path: str, output_path: str,
                     subtitle_path: str, font_size: int = 20,
                     color: str = "&HFFFFFF&", outline: int = 2) -> str:
    """
    烧录 SRT 字幕到视频。

    Args:
        input_path: 输入视频路径
        output_path: 输出视频路径
        subtitle_path: SRT 字幕文件路径
        font_size: 字体大小
        color: 字幕颜色（ASS 格式）
        outline: 描边粗细

    Returns:
        输出文件路径
    """
    if not Path(subtitle_path).exists():
        raise FileNotFoundError(f"字幕文件不存在: {subtitle_path}")

    # 转义路径中的特殊字符
    safe_path = str(subtitle_path).replace("\\", "/").replace(":", "\\:")
    safe_path = safe_path.replace("'", "\\'")

    vf = f"subtitles='{safe_path}':force_style='FontSize={font_size},PrimaryColour={color},Outline={outline}'"

    cmd = [
        video_processor.ffmpeg, "-y",
        "-i", input_path,
        "-vf", vf,
        "-c:a", "copy",
        output_path,
    ]
    video_processor._run(cmd)
    logger.info(f"字幕已烧录: {output_path}")
    return output_path


def add_simple_subtitle(input_path: str, output_path: str,
                        text: str, font_size: int = 24,
                        color: str = "white", position: str = "bottom",
                        margin_v: int = 30) -> str:
    """
    添加简单全程字幕（视频底部显示同一段文字）。

    Args:
        input_path: 输入视频路径
        output_path: 输出视频路径
        text: 字幕文字
        font_size: 字体大小
        color: 颜色
        position: 位置（top/bottom）
        margin_v: 垂直边距

    Returns:
        输出文件路径
    """
    escaped_text = text.replace("'", "\\'").replace(":", "\\:")

    if position == "top":
        y = f"{margin_v}"
    else:
        y = f"H-th-{margin_v}"

    vf = f"drawtext=text='{escaped_text}':x=(w-tw)/2:y={y}:fontsize={font_size}:fontcolor={color}:borderw=2:bordercolor=black"

    cmd = [
        video_processor.ffmpeg, "-y",
        "-i", input_path,
        "-vf", vf,
        "-c:a", "copy",
        output_path,
    ]
    video_processor._run(cmd)
    logger.info(f"简单字幕已添加: {output_path}")
    return output_path
