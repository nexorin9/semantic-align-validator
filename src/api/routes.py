"""API 路由定义"""
import uuid
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, UploadFile, HTTPException, BackgroundTasks
from starlette.requests import Request

from src.api.models import (
    ValidateRequest, ValidateResponse, ReportResponse,
    RunListItem, RunListResponse, HealthResponse, ReadyResponse
)
from src.shared.db import get_db, init_schema, create_run
from src.shared.audit import AuditOperation, get_logger
from src.extractor.extractor import extract
from src.extractor.dedup import dedupe_and_normalize
from src.comparator.comparator import compare
from src.comparator.diffMatrix import CrossSystemDiscrepancy
from src.grader.grader import grade, get_summary
from src.grader.impactLevel import ImpactAssessment
from src.reporter.json_report import generate_json_report
from src.shared.types import ValidationRun, TestItem, Discrepancy, ImpactLevel, DiscrepancyType, SystemType


router = APIRouter(prefix="/api/v1", tags=["validation"])

_task_results: dict[str, dict] = {}


@router.get("/health", response_model=HealthResponse)
async def health():
    """健康检查（无需鉴权）"""
    return HealthResponse(status="ok")


@router.get("/ready", response_model=ReadyResponse)
async def ready():
    """就绪检查（无需鉴权）——验证数据库连接"""
    try:
        conn = get_db()
        init_schema(conn)
        conn.close()
        return ReadyResponse(ready=True)
    except Exception:
        return ReadyResponse(ready=False)


def _build_discrepancy(cross_disc: CrossSystemDiscrepancy) -> Discrepancy:
    """将 CrossSystemDiscrepancy 转换为 Discrepancy 类型"""
    sys_map = {
        "his": SystemType.HIS,
        "lis": SystemType.LIS,
        "emr": SystemType.EMR,
        "insurance": SystemType.INSURANCE,
    }
    system_key = cross_disc.system.lower()
    sys_enum = sys_map.get(system_key, SystemType.HIS)

    disc_type_map = {
        "missing": DiscrepancyType.MISSING_IN_SYSTEM,
        "mismatch": DiscrepancyType.CODE_MISMATCH,
    }
    disc_type = disc_type_map.get(cross_disc.discrepancy_type, DiscrepancyType.SEMANTIC_DIFF)

    return Discrepancy(
        item_name=cross_disc.item_name,
        affected_systems=[sys_enum],
        discrepancy_type=disc_type,
        clinical_impact=ImpactLevel.MEDIUM,
        attribution=cross_disc.detail,
        remediation="",
        matched_codes={},
    )


def _run_validation_sync(run_id: str, ai_report_path: str, dict_csv_path: str,
                         ai_product_name: str, ai_version: str, dict_version: str) -> dict:
    """后台任务：同步执行验证流程"""
    logger = get_logger(operator="api")
    logger.log(
        AuditOperation.VALIDATION_START,
        run_id=run_id,
        ai_product_name=ai_product_name,
        ai_version=ai_version,
        dict_version=dict_version,
        detail=f"API验证开始: AI报告={ai_report_path}, 字典={dict_csv_path}",
    )

    conn = get_db()
    init_schema(conn)

    try:
        # 1. 提取检验项目
        raw_items: list[TestItem] = extract(
            ai_report_path,
            run_id=run_id,
            ai_product_name=ai_product_name,
            ai_version=ai_version,
            dict_version=dict_version,
            operator="api",
        )
        test_items = dedupe_and_normalize(raw_items)

        # 2. 字典比对（compare 接受 list[str]）
        ai_names = [item.normalized_name for item in test_items]
        diff_matrix = compare(
            ai_names,
            dict_csv_path,
            run_id=run_id,
            ai_product_name=ai_product_name,
            ai_version=ai_version,
            dict_version=dict_version,
            operator="api",
        )

        # 3. 转换 cross_system_discrepancies → Discrepancy
        discrepancies: list[Discrepancy] = [
            _build_discrepancy(c) for c in diff_matrix.cross_system_discrepancies
        ]
        # unmatched 也算差异
        for name in diff_matrix.unmatched_items:
            discrepancies.append(Discrepancy(
                item_name=name,
                affected_systems=[],
                discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
                clinical_impact=ImpactLevel.UNKNOWN,
                attribution="该项目在院内字典各系统中均无匹配记录",
                remediation="主数据治理",
                matched_codes={},
            ))

        # 4. 影响分级
        assessments: list[ImpactAssessment] = grade(
            test_items,
            discrepancies,
            run_id=run_id,
            ai_product_name=ai_product_name,
            ai_version=ai_version,
            dict_version=dict_version,
            operator="api",
        )

        # 5. 构建 ValidationRun
        validation_run = ValidationRun(
            run_id=run_id,
            ai_product_name=ai_product_name,
            ai_version=ai_version,
            dict_version=dict_version,
            status="completed",
            timestamp=datetime.now(),
            test_items=test_items,
            discrepancies=[a["discrepancy"] for a in assessments]
        )

        # 6. 写入数据库
        conn.execute("UPDATE validation_runs SET status=? WHERE run_id=?", ("completed", run_id))
        for item in test_items:
            conn.execute(
                "INSERT INTO test_items (run_id, name, ner_confidence) VALUES (?, ?, ?)",
                (run_id, item.name, item.ner_confidence)
            )
        for disc in validation_run.discrepancies:
            for sys in disc.affected_systems:
                conn.execute(
                    "INSERT INTO discrepancies (run_id, item_id, system, discrepancy_type, clinical_impact) "
                    "SELECT ?, item_id, ?, ?, ? FROM test_items WHERE run_id=? AND name=?",
                    (run_id, sys.value, disc.discrepancy_type.value, disc.clinical_impact.value,
                     run_id, disc.item_name)
                )
        conn.commit()

        # 7. 生成报告
        freq_dict: dict[str, int] = {}
        for item in test_items:
            freq_dict[item.name] = freq_dict.get(item.name, 0) + 1

        report_json = generate_json_report(validation_run, freq_dict)

        logger.log(
            AuditOperation.VALIDATION_COMPLETE,
            run_id=run_id,
            ai_product_name=ai_product_name,
            ai_version=ai_version,
            dict_version=dict_version,
            detail=f"API验证完成，差异项 {len(diff_matrix.unmatched_items)}",
        )

        result = {
            "run_id": run_id,
            "status": "completed",
            "report": report_json,
            "summary": get_summary(assessments)
        }
        _task_results[run_id] = result
        return result

    except Exception as e:
        logger.log(
            AuditOperation.VALIDATION_FAIL,
            run_id=run_id,
            ai_product_name=ai_product_name,
            ai_version=ai_version,
            dict_version=dict_version,
            detail=f"API验证失败: {e}",
            status="FAIL",
        )
        conn.execute("UPDATE validation_runs SET status=? WHERE run_id=?", ("failed", run_id))
        conn.commit()
        _task_results[run_id] = {"run_id": run_id, "status": "failed", "error": str(e)}
        raise
    finally:
        conn.close()


@router.post("/validate", response_model=ValidateResponse)
async def validate(
    background_tasks: BackgroundTasks,
    ai_report: UploadFile = File(..., description="AI报告文件 JSON/TXT/PDF"),
    dict_file: UploadFile = File(..., description="院内字典 CSV 文件"),
    meta: Optional[ValidateRequest] = None,
):
    """上传AI报告和字典文件，启动异步验证任务"""
    logger = get_logger(operator="api")
    logger.log(
        AuditOperation.API_REQUEST,
        run_id="",
        detail=f"收到验证请求: ai_report={ai_report.filename}, dict_file={dict_file.filename}",
    )
    run_id = f"run_{uuid.uuid4().hex[:12]}"
    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)

    ai_report_path = data_dir / f"{run_id}_ai_report{Path(ai_report.filename or '').suffix}"
    dict_csv_path = data_dir / f"{run_id}_dict.csv"

    try:
        with open(ai_report_path, "wb") as f:
            f.write(await ai_report.read())
        with open(dict_csv_path, "wb") as f:
            f.write(await dict_file.read())
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件保存失败: {e}")

    ai_product_name = meta.ai_product_name if meta else "unknown"
    ai_version = meta.ai_version if meta else "unknown"
    dict_version = meta.dict_version if meta else "unknown"

    conn = get_db()
    init_schema(conn)
    create_run(conn, run_id, ai_product_name, ai_version, dict_version, status="pending")
    conn.close()

    background_tasks.add_task(
        _run_validation_sync,
        run_id, str(ai_report_path), str(dict_csv_path),
        ai_product_name, ai_version, dict_version
    )

    return ValidateResponse(
        run_id=run_id,
        status="pending",
        message="验证任务已提交，请稍后通过 GET /api/v1/report/{run_id} 查询结果"
    )


@router.get("/report/{run_id}", response_model=ReportResponse)
async def get_report(run_id: str):
    """获取指定 run_id 的验证报告"""
    if run_id in _task_results:
        result = _task_results[run_id]
        if result["status"] == "failed":
            raise HTTPException(status_code=500, detail=result.get("error", "任务失败"))

        report_data = json.loads(result["report"])
        return ReportResponse(
            run_id=run_id,
            timestamp=report_data.get("timestamp", ""),
            ai_product_name=report_data.get("audit", {}).get("ai_product_name", ""),
            ai_version=report_data.get("audit", {}).get("ai_version", ""),
            dict_version=report_data.get("audit", {}).get("dict_version", ""),
            status=result["status"],
            summary=report_data.get("summary", {}),
            discrepancies=report_data.get("discrepancies", [])
        )

    conn = get_db()
    init_schema(conn)
    row = conn.execute("SELECT * FROM validation_runs WHERE run_id=?", (run_id,)).fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail=f"Run {run_id} 不存在")

    if row["status"] == "pending":
        return ReportResponse(
            run_id=run_id,
            timestamp=row["timestamp"],
            ai_product_name=row["ai_product_name"],
            ai_version=row["ai_version"],
            dict_version=row["dict_version"],
            status="pending",
            summary={},
            discrepancies=[]
        )

    if row["status"] == "failed":
        raise HTTPException(status_code=500, detail="任务执行失败")

    raise HTTPException(status_code=404, detail="报告尚未生成，请稍后重试")


@router.get("/runs", response_model=RunListResponse)
async def list_runs():
    """获取验证记录列表"""
    conn = get_db()
    init_schema(conn)
    rows = conn.execute(
        "SELECT * FROM validation_runs ORDER BY timestamp DESC LIMIT 100"
    ).fetchall()
    conn.close()

    runs = [
        RunListItem(
            run_id=row["run_id"],
            timestamp=row["timestamp"],
            ai_product_name=row["ai_product_name"],
            ai_version=row["ai_version"],
            dict_version=row["dict_version"],
            status=row["status"],
            discrepancy_count=0
        )
        for row in rows
    ]
    return RunListResponse(runs=runs, total=len(runs))


@router.get("/runs", response_model=RunListResponse)
async def list_runs():
    """获取验证记录列表"""
    conn = get_db()
    init_schema(conn)
    rows = conn.execute(
        "SELECT * FROM validation_runs ORDER BY timestamp DESC LIMIT 100"
    ).fetchall()
    conn.close()

    runs = [
        RunListItem(
            run_id=row["run_id"],
            timestamp=row["timestamp"],
            ai_product_name=row["ai_product_name"],
            ai_version=row["ai_version"],
            dict_version=row["dict_version"],
            status=row["status"],
            discrepancy_count=0
        )
        for row in rows
    ]
    return RunListResponse(runs=runs, total=len(runs))