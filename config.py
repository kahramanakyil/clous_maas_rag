import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    MAAS_API_KEY = os.getenv("MAAS_API_KEY", "YOUR_DEFAULT_API_KEY")
    MAAS_BASE_URL = "https://api-ap-southeast-1.modelarts-maas.com/openai/v1"
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key")
    SENSITIVITY_THRESHOLD = 0.6
    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
    
    @classmethod
    def init_app(cls):
        if not os.path.exists(cls.UPLOAD_FOLDER):
            os.makedirs(cls.UPLOAD_FOLDER, exist_ok=True)

# Model pricing per 1k tokens (USD)
MODEL_PRICING = {
    "deepseek-v3.2": {"input": 0.000277, "output": 0.000404},
    "deepseek-v3.1": {"input": 0.000539, "output": 0.001617},
    "deepseek-v3": {"input": 0.00027, "output": 0.001078},
    "deepseek-r1-0528": {"input": 0.000539, "output": 0.002156},
    "glm-5": {"input": 0.000539, "output": 0.002426},
    "glm-5.1": {"input": 0.000809, "output": 0.003235},
    "deepseek-v4-flash": {"input": 0.000135, "output": 0.000270},   # NEW
}

MODELS = {
    "default": "deepseek-v3.2",
    "cheap": "deepseek-v4-flash",      # NEW
    "complex": "deepseek-r1-0528",
    "multilingual": "glm-5",
}

DEFAULT_MODEL = MODELS["default"]