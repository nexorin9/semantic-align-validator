import os
from pathlib import Path
from typing import Optional
from dataclasses import dataclass
import yaml


@dataclass
class AppConfig:
    dict_path: Optional[str] = None
    ai_product_name: str = "unknown"
    ai_version: str = "unknown"
    dict_version: str = "unknown"
    similarity_threshold: float = 0.8
    llm_api_url: Optional[str] = None
    llm_api_key: Optional[str] = None
    log_level: str = "INFO"
    db_path: str = "data/validation.db"


def load_config(config_path: Optional[str] = None) -> AppConfig:
    if config_path is None:
        config_path = os.environ.get("CONFIG_PATH", "config.yaml")

    path = Path(config_path)
    if not path.exists():
        return AppConfig()

    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    return AppConfig(
        dict_path=data.get("dict_path"),
        ai_product_name=data.get("ai_product_name", "unknown"),
        ai_version=data.get("ai_version", "unknown"),
        dict_version=data.get("dict_version", "unknown"),
        similarity_threshold=data.get("similarity_threshold", 0.8),
        llm_api_url=data.get("llm_api_url"),
        llm_api_key=data.get("llm_api_key"),
        log_level=data.get("log_level", "INFO"),
        db_path=data.get("db_path", "data/validation.db"),
    )
