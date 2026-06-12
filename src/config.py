"""
配置管理模块
读取和管理 config.ini 配置文件。
"""

import configparser
from pathlib import Path
from loguru import logger

# 配置文件路径
CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.ini"

# 默认配置
DEFAULT_CONFIG = {
    "browser": {
        "headless": "false",
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    },
    "publish": {
        "interval_min": "20",
        "interval_max": "30",
        "round_count": "2",
        "round_interval_min": "30",
        "round_interval_max": "60",
        "daily_limit_per_account": "20",
    },
    "video": {
        "video_dir": "./data/videos/",
        "watermark_text": "",
        "subtitle_enabled": "false",
    },
    "ai": {
        "api_key_ref": "",
        "api_url": "https://apihub.agnes-ai.com/v1",
        "model": "default",
        "title_prompt": "生成一个简洁、有购买吸引力的短视频标题，不超过20个字，只输出标题。",
        "description_prompt": (
            "生成一段自然可信的快手带货文案，突出核心卖点、价格和适用场景，"
            "避免夸张承诺；正文控制在120字以内，结尾添加2-4个相关话题标签，"
            "话题标签最多4个。只输出最终文案。"
        ),
    },
}


class AppConfig:
    """应用程序配置管理器。"""

    def __init__(self, config_path: str = None):
        self.config_path = Path(config_path) if config_path else CONFIG_PATH
        self.config = configparser.ConfigParser()
        self._load()

    def _load(self):
        """加载配置文件，不存在则创建默认配置。"""
        if self.config_path.exists():
            self.config.read(self.config_path, encoding="utf-8")
            logger.info(f"已加载配置文件: {self.config_path}")
        else:
            self._create_default()
            logger.info(f"已创建默认配置文件: {self.config_path}")

    def _create_default(self):
        """创建默认配置文件。"""
        for section, values in DEFAULT_CONFIG.items():
            self.config[section] = values
        self.save()

    def save(self):
        """保存配置到文件。"""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.config_path, "w", encoding="utf-8") as f:
            self.config.write(f)

    def get(self, section: str, key: str, fallback: str = None) -> str:
        """获取配置值。"""
        return self.config.get(section, key, fallback=fallback)

    def getint(self, section: str, key: str, fallback: int = 0) -> int:
        """获取整数配置值。"""
        return self.config.getint(section, key, fallback=fallback)

    def getboolean(self, section: str, key: str, fallback: bool = False) -> bool:
        """获取布尔配置值。"""
        return self.config.getboolean(section, key, fallback=fallback)

    def set(self, section: str, key: str, value):
        """设置配置值。"""
        if not self.config.has_section(section):
            self.config.add_section(section)
        self.config.set(section, key, str(value))

    # ============ 便捷属性 ============

    @property
    def headless(self) -> bool:
        return self.getboolean("browser", "headless", fallback=False)

    @property
    def user_agent(self) -> str:
        return self.get("browser", "user_agent",
                       fallback=DEFAULT_CONFIG["browser"]["user_agent"])

    @property
    def publish_interval_min(self) -> int:
        return self.getint("publish", "interval_min", fallback=20)

    @property
    def publish_interval_max(self) -> int:
        return self.getint("publish", "interval_max", fallback=30)

    @property
    def round_count(self) -> int:
        return self.getint("publish", "round_count", fallback=2)

    @property
    def daily_limit(self) -> int:
        return self.getint("publish", "daily_limit_per_account", fallback=20)

    @property
    def video_dir(self) -> str:
        return self.get("video", "video_dir", fallback="./data/videos/")

    @property
    def ai_api_key_ref(self) -> str:
        return self.get("ai", "api_key_ref", fallback="")

    @property
    def ai_api_url(self) -> str:
        return self.get("ai", "api_url", fallback="")


# 全局配置实例
app_config = AppConfig()
