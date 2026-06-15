"""API 路由测试"""
import pytest
import json
import tempfile
import os
from pathlib import Path
from fastapi.testclient import TestClient

# 关闭 API Key 鉴权以便测试
os.environ["AUTH_ENABLED"] = "false"

from src.api.main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def sample_ai_report(tmp_path):
    content = json.dumps({
        "conclusions": [
            {"text": "空腹血糖(GLU-Fasting)偏高，建议复查", "test_items_referenced": ["GLU-Fasting"]},
            {"text": "糖化血红蛋白(HbA1c)正常", "test_items_referenced": ["HbA1c"]}
        ]
    })
    p = tmp_path / "ai_report.json"
    p.write_text(content, encoding="utf-8")
    return str(p)


@pytest.fixture
def sample_dict_csv(tmp_path):
    content = "his_code,lis_code,emr_code,insurance_code,name,unit,reference_range\n" \
              "GLU001,GLU001,GLU001,YBGLU001,GLU-Fasting,mmol/L,3.9-6.1\n" \
              "HbA1c001,HbA1c001,HbA1c001,YBHbA1c001,HbA1c,%,4.0-6.0\n"
    p = tmp_path / "dict.csv"
    p.write_text(content, encoding="utf-8")
    return str(p)


def test_health(client):
    """GET /api/v1/health 返回 ok 状态"""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_ready(client):
    """GET /api/v1/ready 返回就绪状态"""
    response = client.get("/api/v1/ready")
    assert response.status_code == 200
    assert "ready" in response.json()


def test_root(client):
    """GET / 返回 API 根信息"""
    response = client.get("/")
    assert response.status_code == 200
    assert "version" in response.json()


def test_validate_missing_files(client):
    response = client.post("/api/v1/validate")
    assert response.status_code == 422


def test_validate_success(client, sample_ai_report, sample_dict_csv):
    with open(sample_ai_report, "rb") as ai, open(sample_dict_csv, "rb") as dic:
        response = client.post(
            "/api/v1/validate",
            files={
                "ai_report": ("ai_report.json", ai, "application/json"),
                "dict_file": ("dict.csv", dic, "text/csv"),
            },
            data={"ai_product_name": "TestAI", "ai_version": "1.0", "dict_version": "v1"}
        )

    assert response.status_code == 200
    data = response.json()
    assert "run_id" in data
    assert data["status"] == "pending"


def test_list_runs(client):
    response = client.get("/api/v1/runs")
    assert response.status_code == 200
    data = response.json()
    assert "runs" in data
    assert "total" in data


def test_get_report_not_found(client):
    response = client.get("/api/v1/report/nonexistent_run_xxx")
    assert response.status_code == 404


def test_openapi_json(client):
    """验证 /openapi.json 返回有效 OpenAPI 3.0 文档且包含所有端点"""
    response = client.get("/openapi.json")
    assert response.status_code == 200
    data = response.json()
    assert data["openapi"].startswith("3.")
    # 验证所有路由均在 OpenAPI 文档中
    paths = data["paths"]
    assert "/api/v1/validate" in paths
    assert "/api/v1/report/{run_id}" in paths
    assert "/api/v1/runs" in paths
    assert "/api/v1/health" in paths
    assert "/api/v1/ready" in paths


def test_docs_accessible(client):
    """验证 /docs（Swagger UI）可访问"""
    response = client.get("/docs")
    assert response.status_code == 200


def test_validate_request_model_schema(client):
    """验证 POST /validate 的请求模型 multipart 包含 ai_report 和 dict_file"""
    response = client.get("/openapi.json")
    data = response.json()
    validate_schema = data["paths"]["/api/v1/validate"]["post"]
    assert "requestBody" in validate_schema
    content = validate_schema["requestBody"]["content"]
    assert "multipart/form-data" in content
    # 解析引用的 component schema（文件上传在 schema.$ref 中）
    schema_ref = content["multipart/form-data"]["schema"].get("$ref", "")
    schema_name = schema_ref.split("/")[-1]
    body_schema = data["components"]["schemas"].get(schema_name, {})
    props = body_schema.get("properties", {})
    assert "ai_report" in props, f"ai_report not in {props}"
    assert "dict_file" in props, f"dict_file not in {props}"


def test_health_v1_prefix(client):
    """验证 /api/v1/health 端点"""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_ready_v1_prefix(client):
    """验证 /api/v1/ready 端点"""
    response = client.get("/api/v1/ready")
    assert response.status_code == 200
    assert "ready" in response.json()