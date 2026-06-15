"""API Pydantic 模型"""
from pydantic import BaseModel, Field, ConfigDict


class ValidateRequest(BaseModel):
    """元数据请求体（可选，作为 form field 传递）"""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "ai_product_name": "检验AI辅助诊断系统",
                "ai_version": "2.1.0",
                "dict_version": "v20240601"
            }
        }
    )

    ai_product_name: str = Field(default="unknown", description="AI产品名称")
    ai_version: str = Field(default="unknown", description="AI产品版本")
    dict_version: str = Field(default="unknown", description="字典版本")


class ValidateResponse(BaseModel):
    """POST /validate 响应"""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "run_id": "run_a1b2c3d4e5f6",
                "status": "pending",
                "message": "验证任务已提交，请稍后通过 GET /api/v1/report/{run_id} 查询结果"
            }
        }
    )

    run_id: str
    status: str
    message: str


class ReportResponse(BaseModel):
    """GET /report/{run_id} 响应"""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "run_id": "run_a1b2c3d4e5f6",
                "timestamp": "2024-06-15T10:30:00",
                "ai_product_name": "检验AI辅助诊断系统",
                "ai_version": "2.1.0",
                "dict_version": "v20240601",
                "status": "completed",
                "summary": {"total": 5, "high": 1, "medium": 2, "low": 2},
                "discrepancies": [
                    {
                        "item_name": "GLU",
                        "affected_systems": ["LIS", "EMR"],
                        "discrepancy_type": "missing_in_system",
                        "clinical_impact": "high",
                        "attribution": "LIS 字典版本过旧，缺少 GLU-F 空腹血糖编码",
                        "remediation": "主数据治理"
                    }
                ]
            }
        }
    )

    run_id: str
    timestamp: str
    ai_product_name: str
    ai_version: str
    dict_version: str
    status: str
    summary: dict
    discrepancies: list[dict]


class RunListItem(BaseModel):
    """验证记录列表项"""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "run_id": "run_a1b2c3d4e5f6",
                "timestamp": "2024-06-15T10:30:00",
                "ai_product_name": "检验AI辅助诊断系统",
                "ai_version": "2.1.0",
                "dict_version": "v20240601",
                "status": "completed",
                "discrepancy_count": 5
            }
        }
    )

    run_id: str
    timestamp: str
    ai_product_name: str
    ai_version: str
    dict_version: str
    status: str
    discrepancy_count: int = 0


class RunListResponse(BaseModel):
    """GET /runs 响应"""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "runs": [
                    {
                        "run_id": "run_a1b2c3d4e5f6",
                        "timestamp": "2024-06-15T10:30:00",
                        "ai_product_name": "检验AI辅助诊断系统",
                        "ai_version": "2.1.0",
                        "dict_version": "v20240601",
                        "status": "completed",
                        "discrepancy_count": 5
                    }
                ],
                "total": 1
            }
        }
    )

    runs: list[RunListItem]
    total: int


class HealthResponse(BaseModel):
    """GET /health 响应"""
    model_config = ConfigDict(json_schema_extra={"example": {"status": "ok"}})

    status: str


class ReadyResponse(BaseModel):
    """GET /ready 响应"""
    model_config = ConfigDict(json_schema_extra={"example": {"ready": True}})

    ready: bool