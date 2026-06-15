"""测试 config/config.py 配置加载"""
import os
import tempfile
import pytest
from pathlib import Path
from src.config.config import AppConfig, load_config


class TestAppConfig:
    def test_default_values(self):
        config = AppConfig()
        assert config.dict_path is None
        assert config.ai_product_name == "unknown"
        assert config.ai_version == "unknown"
        assert config.dict_version == "unknown"
        assert config.similarity_threshold == 0.8
        assert config.llm_api_url is None
        assert config.llm_api_key is None
        assert config.log_level == "INFO"
        assert config.db_path == "data/validation.db"

    def test_custom_values(self):
        config = AppConfig(
            dict_path="/data/dict.csv",
            ai_product_name="TestAI",
            ai_version="2.0.0",
            dict_version="v20240601",
            similarity_threshold=0.9,
            llm_api_url="http://localhost:11434",
            llm_api_key="secret_key",
            log_level="DEBUG",
            db_path="/data/test.db",
        )
        assert config.dict_path == "/data/dict.csv"
        assert config.ai_product_name == "TestAI"
        assert config.ai_version == "2.0.0"
        assert config.dict_version == "v20240601"
        assert config.similarity_threshold == 0.9
        assert config.llm_api_url == "http://localhost:11434"
        assert config.llm_api_key == "secret_key"
        assert config.log_level == "DEBUG"
        assert config.db_path == "/data/test.db"


class TestLoadConfig:
    def test_missing_file_returns_default(self):
        config = load_config("/nonexistent/path/config.yaml")
        assert config == AppConfig()

    def test_empty_config_file(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False
        ) as f:
            f.write("")
            temp_path = f.name
        try:
            config = load_config(temp_path)
            assert config == AppConfig()
        finally:
            os.unlink(temp_path)

    def test_partial_config(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False
        ) as f:
            f.write("ai_product_name: TestProduct\n")
            f.write("similarity_threshold: 0.85\n")
            temp_path = f.name
        try:
            config = load_config(temp_path)
            assert config.ai_product_name == "TestProduct"
            assert config.similarity_threshold == 0.85
            assert config.dict_path is None
            assert config.ai_version == "unknown"
        finally:
            os.unlink(temp_path)

    def test_full_config(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False
        ) as f:
            f.write("""
dict_path: /data/dict.csv
ai_product_name: TestAI
ai_version: 1.0.0
dict_version: v20240601
similarity_threshold: 0.9
llm_api_url: http://localhost:11434
llm_api_key: secret123
log_level: DEBUG
db_path: /data/test.db
""")
            temp_path = f.name
        try:
            config = load_config(temp_path)
            assert config.dict_path == "/data/dict.csv"
            assert config.ai_product_name == "TestAI"
            assert config.ai_version == "1.0.0"
            assert config.dict_version == "v20240601"
            assert config.similarity_threshold == 0.9
            assert config.llm_api_url == "http://localhost:11434"
            assert config.llm_api_key == "secret123"
            assert config.log_level == "DEBUG"
            assert config.db_path == "/data/test.db"
        finally:
            os.unlink(temp_path)

    def test_env_var_config_path(self, monkeypatch):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False
        ) as f:
            f.write("ai_product_name: EnvTestProduct\n")
            temp_path = f.name
        try:
            monkeypatch.setenv("CONFIG_PATH", temp_path)
            config = load_config()
            assert config.ai_product_name == "EnvTestProduct"
        finally:
            os.unlink(temp_path)
            monkeypatch.delenv("CONFIG_PATH", raising=False)

    def test_invalid_yaml_syntax(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False
        ) as f:
            f.write("invalid: yaml: content: [")
            temp_path = f.name
        try:
            config = load_config(temp_path)
            assert config == AppConfig()
        finally:
            os.unlink(temp_path)

    def test_config_path_none(self):
        config = load_config(None)
        assert config is not None
        assert isinstance(config, AppConfig)