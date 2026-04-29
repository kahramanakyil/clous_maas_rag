import re
from config import MODELS

def route_model(question, context_length=0):
    # Very simple question & short context → cheapest model
    word_count = len(question.split())
    if word_count < 10 and context_length < 500:
        return MODELS["cheap"]   # deepseek-v4-flash

    # Complex reasoning, long question or large context
    if word_count > 50 or context_length > 2000:
        return MODELS["complex"]  # deepseek-r1-0528

    # Multilingual hints
    if re.search(r"translate|türkçe|çevir|almanca", question, re.I):
        return MODELS["multilingual"]  # glm-5

    # Default: great balance
    return MODELS["default"]   # deepseek-v3.2