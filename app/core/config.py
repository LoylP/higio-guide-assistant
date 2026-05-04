from pathlib import Path

# Base paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"
ASSETS_DIR = PROJECT_ROOT / "assets"

# Excel file
EXCEL_FILE = DATA_DIR / "catalog_v2.xlsx"

# Sheet names
SHEET_SERVICES = "services"
SHEET_ASSETS = "assets"

# Retrieval
TOP_K_CANDIDATES = 10
BM25_TOP_K = 10

# Hybrid search weights
HYBRID_WEIGHTS = {
    "bm25": 0.50,
    "service_name_fuzzy": 0.30,
    "metadata_fuzzy": 0.20,
}

# LLM selection confidence
MIN_RETRIEVAL_SCORE = 0.10

# Supported languages
LANGUAGES = {
    "vietnamese": "vi",
    "english": "en",
}

VIETNAMESE_CHARS = set(
    "àáảãạăằắẳẵặâầấẩẫậ"
    "èéẻẽẹêềếểễệ"
    "ìíỉĩị"
    "òóỏõọôồốổỗộơờớởỡợ"
    "ùúủũụưừứửữự"
    "ỳýỷỹỵđ"
    "ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬ"
    "ÈÉẺẼẸÊỀẾỂỄỆ"
    "ÌÍỈĨỊ"
    "ÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢ"
    "ÙÚỦŨỤƯỪỨỬỮỰ"
    "ỲÝỶỸỴĐ"
)

# OpenAI
ENV_OPENAI_API_KEY = "OPENAI_API_KEY"
OPENAI_MODEL = "gpt-4.1-mini"

# Azure OpenAI
ENV_AZURE_OPENAI_API_KEY = "AZURE_OPENAI_API_KEY"
ENV_AZURE_RESOURCE_NAME = "AZURE_RESOURCE_NAME"
ENV_AZURE_MODEL_DEPLOYMENT = "AZURE_MODEL_DEPLOYMENT"

OPENAI_TIMEOUT_SECONDS = 60