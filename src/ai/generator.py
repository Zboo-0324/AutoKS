"""
AI 内容生成模块
支持多种 AI API 生成视频标题和描述。
"""

import json
import requests
from loguru import logger


# 默认 Prompt 模板
DEFAULT_TITLE_PROMPT = """你是一个电商短视频文案专家。
根据以下商品信息，生成一个吸引人的短视频标题。

要求：
- 标题不超过20个字
- 突出商品卖点
- 有吸引力，能激发点击欲望
- 不要使用引号或其他标点包裹标题

商品名称：{product_name}
商品描述：{product_desc}

直接输出标题，不要输出其他任何内容。"""

DEFAULT_DESC_PROMPT = """你是一个电商短视频文案专家。
根据以下商品信息，生成一段短视频描述文案。

要求：
- 包含2-4个相关话题标签（#标签），最多4个
- 突出商品卖点和使用场景
- 语言自然可信，避免空泛和夸张承诺
- 正文控制在120字以内

商品名称：{product_name}
商品描述：{product_desc}

直接输出描述文案，不要输出其他任何内容。"""

DEFAULT_MULTI_TITLE_PROMPT = """你是一个电商短视频文案专家。
根据以下商品信息，生成{count}个不同风格的短视频标题。

要求：
- 每个标题不超过20个字
- 风格各异（如：情感型、促销型、疑问型、故事型、直述型）
- 每行一个标题，不要编号

商品名称：{product_name}
商品描述：{product_desc}"""

# 禁限词检查列表（示例，可扩展）
BANNED_WORDS = [
    "最好", "第一", "顶级", "国家级", "世界级", "全网最低",
    "100%", "绝对", "永久", "万能", "祖传", "秘制",
]

# 口令商品专用 Prompt 模板
COMMAND_TITLE_PROMPT = """你是一个电商短视频文案专家。
根据以下商品信息（来自快手商品口令），生成一个吸引人的短视频标题。

要求：
- 标题不超过20个字
- 突出商品卖点
- 利用销量和好评数据增强说服力（如有）
- 有吸引力，能激发点击欲望
- 不要使用引号或其他标点包裹标题

商品名称：{product_name}
价格：{price}
销量信息：{sales_info}
好评率：{praise_rate}

直接输出标题，不要输出其他任何内容。"""

COMMAND_DESC_PROMPT = """你是一个电商短视频文案专家。
根据以下商品信息（来自快手商品口令），生成一段短视频描述文案。

要求：
- 包含2-4个相关话题标签（#标签），最多4个
- 突出商品卖点和使用场景
- 利用销量和好评数据增强社会证明（如有）
- 语言自然可信，避免空泛和夸张承诺
- 正文控制在120字以内

商品名称：{product_name}
价格：{price}
销量信息：{sales_info}
好评率：{praise_rate}

直接输出描述文案，不要输出其他任何内容。"""


class AIGenerator:
    """AI 内容生成器。
    兼容 OpenAI 风格 API（包括 Agnes AI、OpenAI、文心一言等）。
    """

    # 常用 AI 服务预设
    PRESETS = {
        "agnes": {
            "name": "Agnes AI",
            "url": "https://apihub.agnes-ai.com/v1/chat/completions",
            "model": "agnes-2.0-flash",
        },
        "openai": {
            "name": "OpenAI",
            "url": "https://api.openai.com/v1/chat/completions",
            "model": "gpt-3.5-turbo",
        },
    }

    def __init__(self, api_key: str, api_url: str, model: str = "default"):
        self.api_key = api_key.strip()
        self.api_url = self.normalize_chat_url(api_url)
        self.model = model
        self.timeout = (10, 60)  # 连接超时, 读取超时

    @staticmethod
    def normalize_chat_url(api_url: str) -> str:
        """兼容填写 Base URL 或完整 chat/completions 地址。"""
        url = (api_url or "").strip().rstrip("/")
        if not url:
            return ""
        if url.endswith("/chat/completions"):
            return url
        return f"{url}/chat/completions"

    @staticmethod
    def models_url(api_url: str) -> str:
        """根据 Base URL 或聊天接口地址构建模型列表地址。"""
        url = (api_url or "").strip().rstrip("/")
        if url.endswith("/chat/completions"):
            url = url[:-len("/chat/completions")]
        return f"{url}/models"

    @staticmethod
    def format_prompt(template: str, **values) -> str:
        """格式化自定义提示词，缺失变量使用空字符串。"""
        class SafeValues(dict):
            def __missing__(self, key):
                return ""

        return template.format_map(SafeValues(values))

    def generate_title(self, product_name: str, product_desc: str = "",
                       prompt_template: str = None) -> dict:
        """
        生成视频标题。

        Returns:
            {"success": bool, "content": str, "message": str}
        """
        template = prompt_template or DEFAULT_TITLE_PROMPT
        prompt = self.format_prompt(
            template, product_name=product_name, product_desc=product_desc
        )
        if prompt_template and "{product_name}" not in prompt_template:
            prompt += f"\n\n商品名称：{product_name}\n商品描述：{product_desc or '无'}"
        return self._generate(prompt, max_len=20)

    def generate_description(self, product_name: str, product_desc: str = "",
                             prompt_template: str = None) -> dict:
        """生成视频描述。"""
        template = prompt_template or DEFAULT_DESC_PROMPT
        prompt = self.format_prompt(
            template, product_name=product_name, product_desc=product_desc
        )
        if prompt_template and "{product_name}" not in prompt_template:
            prompt += f"\n\n商品名称：{product_name}\n商品描述：{product_desc or '无'}"
        result = self._generate(prompt, max_len=200)
        if result["success"]:
            result["content"] = self.sanitize_description(result["content"])
        return result

    def generate_multiple_titles(self, product_name: str, product_desc: str = "",
                                 count: int = 5, prompt_template: str = None) -> dict:
        """生成多个备选标题。"""
        template = prompt_template or DEFAULT_MULTI_TITLE_PROMPT
        prompt = self.format_prompt(
            template,
            product_name=product_name, product_desc=product_desc, count=count
        )
        result = self._call_api(prompt)
        if not result["success"]:
            return result

        titles = [t.strip() for t in result["content"].strip().split("\n") if t.strip()]
        return {"success": True, "content": titles, "message": f"生成了 {len(titles)} 个标题"}

    def generate_title_from_command(self, product_name: str, price: str = "",
                                    sales_info: str = "", praise_rate: str = "",
                                    prompt_template: str = None) -> dict:
        """
        根据口令解析结果生成视频标题。
        利用销量、好评率等社会证明信息增强文案说服力。
        """
        template = prompt_template or COMMAND_TITLE_PROMPT
        prompt = self.format_prompt(
            template,
            product_name=product_name,
            price=price or "未知",
            sales_info=sales_info or "无",
            praise_rate=praise_rate or "无",
        )
        if prompt_template and "{product_name}" not in prompt_template:
            prompt += (
                f"\n\n商品名称：{product_name}\n价格：{price or '未知'}"
                f"\n销量信息：{sales_info or '无'}\n好评率：{praise_rate or '无'}"
            )
        return self._generate(prompt, max_len=20)

    def generate_description_from_command(self, product_name: str, price: str = "",
                                          sales_info: str = "", praise_rate: str = "",
                                          prompt_template: str = None) -> dict:
        """
        根据口令解析结果生成视频描述。
        利用销量、好评率等社会证明信息增强文案说服力。
        """
        template = prompt_template or COMMAND_DESC_PROMPT
        prompt = self.format_prompt(
            template,
            product_name=product_name,
            price=price or "未知",
            sales_info=sales_info or "无",
            praise_rate=praise_rate or "无",
        )
        if prompt_template and "{product_name}" not in prompt_template:
            prompt += (
                f"\n\n商品名称：{product_name}\n价格：{price or '未知'}"
                f"\n销量信息：{sales_info or '无'}\n好评率：{praise_rate or '无'}"
            )
        result = self._generate(prompt, max_len=200)
        if result["success"]:
            result["content"] = self.sanitize_description(result["content"])
        return result

    @staticmethod
    def sanitize_description(content: str, max_topics: int = 4) -> str:
        """去重并限制快手话题标签数量。"""
        import re

        topics = re.findall(r"#[^\s#，。！？、；;,.!?]+", content)
        kept = []
        for topic in topics:
            if topic not in kept:
                kept.append(topic)
            if len(kept) >= max_topics:
                break

        body = re.sub(r"#[^\s#，。！？、；;,.!?]+", "", content)
        body = re.sub(r"[ \t]+", " ", body)
        body = re.sub(r" *\n *", "\n", body).strip()
        return f"{body}\n{' '.join(kept)}".strip()

    def test_connection(self) -> dict:
        """测试 API 连接。"""
        try:
            result = self._call_api("你好，请回复'连接成功'")
            return result
        except Exception as e:
            return {"success": False, "content": "", "message": f"连接失败: {e}"}

    def _generate(self, prompt: str, max_len: int = 100) -> dict:
        """生成内容并校验。"""
        result = self._call_api(prompt)
        if not result["success"]:
            return result

        content = result["content"].strip()

        # 空响应检查
        if not content:
            return {"success": False, "content": "", "message": "AI 返回空内容"}

        # 长度检查
        if len(content) > max_len * 2:
            return {"success": False, "content": content,
                    "message": f"内容过长（{len(content)}字，限制{max_len}字）"}

        # 禁限词检查
        banned_found = [w for w in BANNED_WORDS if w in content]
        if banned_found:
            return {"success": False, "content": content,
                    "message": f"包含禁限词: {', '.join(banned_found)}"}

        return {"success": True, "content": content, "message": "生成成功"}

    def _call_api(self, prompt: str) -> dict:
        """调用 AI API。"""
        if not self.api_key:
            return {"success": False, "content": "", "message": "API Key 未配置"}
        if not self.api_url:
            return {"success": False, "content": "", "message": "API 地址未配置"}
        if not self.model or self.model == "default":
            return {"success": False, "content": "", "message": "AI 模型未配置"}

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        data = {
            "model": self.model,
            "messages": [
                {"role": "user", "content": prompt}
            ],
        }

        try:
            # 显式 UTF-8 编码，避免部分兼容 API 错误解析中文提示词。
            payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
            response = requests.post(
                self.api_url, data=payload, headers=headers,
                timeout=self.timeout,
            )
            response.raise_for_status()
            result = response.json()

            # 兼容 OpenAI 格式
            if "choices" in result:
                content = result["choices"][0]["message"]["content"]
            elif "data" in result and "choices" in result["data"]:
                content = result["data"]["choices"][0]["message"]["content"]
            else:
                return {"success": False, "content": "",
                       "message": f"未知的响应格式: {json.dumps(result, ensure_ascii=False)[:200]}"}

            if isinstance(content, list):
                content = "".join(
                    item.get("text", "") if isinstance(item, dict) else str(item)
                    for item in content
                )
            return {"success": True, "content": str(content), "message": "调用成功"}

        except requests.exceptions.Timeout:
            logger.warning("AI API 调用超时")
            return {"success": False, "content": "", "message": "API 调用超时"}
        except requests.exceptions.ConnectionError as e:
            logger.warning(f"AI API 连接失败: {e}")
            return {"success": False, "content": "", "message": "API 连接失败，请检查网络或代理设置"}
        except requests.exceptions.HTTPError as e:
            detail = ""
            try:
                body = e.response.json()
                error = body.get("error", body)
                detail = error.get("message", "") if isinstance(error, dict) else str(error)
            except Exception:
                detail = e.response.text[:200]
            logger.warning(f"AI API 返回错误 {e.response.status_code}: {detail}")
            suffix = f"：{detail}" if detail else ""
            return {"success": False, "content": "",
                    "message": f"API 返回错误 {e.response.status_code}{suffix}"}
        except Exception as e:
            logger.exception(f"AI API 调用异常: {e}")
            return {"success": False, "content": "", "message": f"API 调用异常: {e}"}


def create_generator_from_config() -> AIGenerator | None:
    """从配置文件创建 AI 生成器。
    默认使用 Agnes AI（https://apihub.agnes-ai.com/v1）。
    """
    from src.config import app_config
    from src.utils.security import decrypt_text

    api_url = app_config.ai_api_url or AIGenerator.PRESETS["agnes"]["url"]
    api_key_ref = app_config.ai_api_key_ref

    if not api_url or not api_key_ref:
        return None

    # 尝试解密 API Key
    api_key = ""
    if api_key_ref:
        try:
            if api_key_ref.startswith("credential://"):
                # 从数据库读取加密凭证
                from src.utils import database as db
                conn = db.get_connection()
                row = conn.execute(
                    "SELECT value FROM db_meta WHERE key=?",
                    (api_key_ref,)
                ).fetchone()
                if row:
                    api_key = decrypt_text(bytes.fromhex(row["value"]))
            else:
                api_key = api_key_ref
        except Exception as e:
            logger.warning(f"解密 API Key 失败: {e}")

    model = app_config.get("ai", "model", fallback="default")
    return AIGenerator(api_key, api_url, model)
