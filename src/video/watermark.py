"""
水印模块
支持文字水印和图片水印。
"""

from pathlib import Path
from loguru import logger
from src.video.processor import video_processor


# 位置映射
POSITIONS = {
    "top_left": "x={m}:y={m}",
    "top_right": "x=W-tw-{m}:y={m}",
    "bottom_left": "x={m}:y=H-th-{m}",
    "bottom_right": "x=W-tw-{m}:y=H-th-{m}",
    "center": "x=(W-tw)/2:y=(H-th)/2",
}


def add_text_watermark(input_path: str, output_path: str,
                       text: str, position: str = "bottom_right",
                       font_size: int = 24, color: str = "white",
                       opacity: float = 0.5, margin: int = 10,
                       font_path: str = None) -> str:
    """
    添加文字水印。

    Args:
        input_path: 输入视频路径
        output_path: 输出视频路径
        text: 水印文字
        position: 位置（top_left/top_right/bottom_left/bottom_right/center）
        font_size: 字体大小
        color: 字体颜色
        opacity: 透明度（0-1）
        margin: 边距
        font_path: 字体文件路径

    Returns:
        输出文件路径
    """
    pos_template = POSITIONS.get(position, POSITIONS["bottom_right"])
    pos = pos_template.format(m=margin)

    # 转义特殊字符
    escaped_text = text.replace("'", "\\'").replace(":", "\\:")

    vf = f"drawtext=text='{escaped_text}':{pos}:fontsize={font_size}:fontcolor={color}@{opacity}"
    if font_path:
        escaped_font = str(font_path).replace("\\", "/").replace(":", "\\:")
        vf += f":fontfile='{escaped_font}'"

    cmd = [
        video_processor.ffmpeg, "-y",
        "-i", input_path,
        "-vf", vf,
        "-c:a", "copy",
        output_path,
    ]
    video_processor._run(cmd)
    logger.info(f"文字水印已添加: {output_path}")
    return output_path


def add_image_watermark(input_path: str, output_path: str,
                        watermark_path: str, position: str = "bottom_right",
                        opacity: float = 0.5, margin: int = 10,
                        scale: float = 0.1) -> str:
    """
    添加图片水印。

    Args:
        input_path: 输入视频路径
        output_path: 输出视频路径
        watermark_path: 水印图片路径
        position: 位置
        opacity: 透明度
        margin: 边距
        scale: 水印缩放比例（相对于视频宽度）

    Returns:
        输出文件路径
    """
    if not Path(watermark_path).exists():
        raise FileNotFoundError(f"水印图片不存在: {watermark_path}")

    pos_template = POSITIONS.get(position, POSITIONS["bottom_right"])
    pos = pos_template.format(m=margin)

    # overlay 滤镜不直接支持透明度，需要先设置水印的透明度
    vf = f"[1:v]scale=iw*{scale}:-1,format=rgba,colorchannelmixer=aa={opacity}[wm];[0:v][wm]overlay={pos}"

    cmd = [
        video_processor.ffmpeg, "-y",
        "-i", input_path,
        "-i", watermark_path,
        "-filter_complex", vf,
        "-c:a", "copy",
        output_path,
    ]
    video_processor._run(cmd)
    logger.info(f"图片水印已添加: {output_path}")
    return output_path
