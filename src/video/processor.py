"""
视频处理主模块
集成 ffmpeg，提供视频信息获取、处理和编辑功能。
"""

import os
import json
import subprocess
import shutil
from pathlib import Path
from loguru import logger


class VideoProcessor:
    """视频处理器。"""

    def __init__(self, ffmpeg_path: str = None):
        self.ffmpeg = ffmpeg_path or self._find_ffmpeg()
        self.ffprobe = self.ffmpeg.replace("ffmpeg", "ffprobe") if self.ffmpeg else "ffprobe"

    def _find_ffmpeg(self) -> str:
        """查找 ffmpeg 路径。"""
        # 项目目录
        local = Path(__file__).resolve().parent.parent.parent / "ffmpeg.exe"
        if local.exists():
            return str(local)

        # 系统 PATH
        found = shutil.which("ffmpeg")
        if found:
            return found

        return "ffmpeg"  # 默认，可能找不到

    def is_available(self) -> bool:
        """检测 ffmpeg 是否可用。"""
        try:
            result = subprocess.run(
                [self.ffmpeg, "-version"],
                capture_output=True, text=True, timeout=5,
            )
            return result.returncode == 0
        except Exception:
            return False

    def get_video_info(self, video_path: str) -> dict:
        """获取视频元数据。"""
        cmd = [
            self.ffprobe, "-v", "quiet",
            "-print_format", "json",
            "-show_format", "-show_streams",
            video_path,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode != 0:
            raise RuntimeError(f"ffprobe 失败: {result.stderr}")
        return json.loads(result.stdout)

    def get_duration(self, video_path: str) -> float:
        """获取视频时长（秒）。"""
        info = self.get_video_info(video_path)
        return float(info.get("format", {}).get("duration", 0))

    def get_resolution(self, video_path: str) -> tuple[int, int]:
        """获取视频分辨率。"""
        info = self.get_video_info(video_path)
        for stream in info.get("streams", []):
            if stream.get("codec_type") == "video":
                return stream["width"], stream["height"]
        return (0, 0)

    def extract_first_frame(self, video_path: str, output_path: str = None) -> str:
        """截取视频第一帧。"""
        if not output_path:
            p = Path(video_path)
            output_path = str(p.parent / f"{p.stem}_frame0.jpg")

        cmd = [
            self.ffmpeg, "-y",
            "-i", video_path,
            "-vframes", "1",
            "-q:v", "2",
            output_path,
        ]
        self._run(cmd)
        return output_path

    def _run(self, cmd: list[str]):
        """执行 ffmpeg 命令。"""
        logger.debug(f"执行: {' '.join(cmd[:6])}...")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if result.returncode != 0:
            raise RuntimeError(f"ffmpeg 失败: {result.stderr[-500:]}")
        return result


# 全局实例
video_processor = VideoProcessor()
