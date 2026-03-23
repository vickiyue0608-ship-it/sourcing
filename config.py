import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
    ALIBABA_USERNAME: str = os.getenv("ALIBABA_USERNAME", "")
    ALIBABA_PASSWORD: str = os.getenv("ALIBABA_PASSWORD", "")
    LONGZHONG_USERNAME: str = os.getenv("LONGZHONG_USERNAME", "")
    LONGZHONG_PASSWORD: str = os.getenv("LONGZHONG_PASSWORD", "")
    COOKIES_PATH: str = "data/cookies.json"
    MOCK_HISTORY_PATH: str = "data/mock_history.json"
    COMPANY_NAME: str = "深圳奥义电子"
    COMPANY_BUSINESS: str = "主营小家电"
    SUPPLIER_TIMEOUT: int = 300
    GLOBAL_TIMEOUT: int = 600
    MAX_SUPPLIERS: int = 5

config = Config()
