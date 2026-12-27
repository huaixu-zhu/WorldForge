"""应用配置：路径、版本与跨域来源。

V1.0 只服务本机开发，配置通过环境变量覆盖，不引入额外的配置依赖。
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]

# 本地开发密钥只放在 backend/.env，不提交到版本库
load_dotenv(BASE_DIR / ".env")

DATA_DIR = Path(os.getenv("WORLDFORGE_DATA_DIR", str(BASE_DIR / "data")))
DATABASE_PATH = Path(os.getenv("WORLDFORGE_DB_PATH", str(DATA_DIR / "worldforge.db")))

APP_NAME = "WorldForge API"
APP_VERSION = "0.1.0"
API_PREFIX = "/api/v1"

# DeepSeek（OpenAI 兼容接口），密钥仅在后端使用
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "").strip()
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat").strip()
AI_REQUEST_TIMEOUT = float(os.getenv("DEEPSEEK_TIMEOUT", "60"))

# 前端来源：本地默认值 + 当前作品集线上地址；部署时可用 ALLOWED_ORIGINS 追加
_DEFAULT_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://worldforge-1.onrender.com",
]
_configured_origins = [
    origin.strip().rstrip("/")
    for origin in os.getenv("ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]
ALLOWED_ORIGINS = list(dict.fromkeys([*_configured_origins, *_DEFAULT_ORIGINS]))
