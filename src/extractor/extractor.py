"""semanticExtractor - unified entry point."""
from pathlib import Path
from typing import Optional

from src.shared.types import TestItem
from src.shared.audit import AuditOperation, get_logger


def extract(
    file_path: str | Path,
    run_id: str = "",
    ai_product_name: str = "",
    ai_version: str = "",
    dict_version: str = "",
    operator: str = "system",
) -> list[TestItem]:
    """
    Route to appropriate parser by file extension.
    Supports: .json, .txt, .pdf
    """
    logger = get_logger(operator=operator)
    logger.log(
        AuditOperation.EXTRACT_START,
        run_id=run_id,
        ai_product_name=ai_product_name,
        ai_version=ai_version,
        dict_version=dict_version,
        detail=f"开始解析文件: {file_path}",
    )

    path = Path(file_path)
    suffix = path.suffix.lower()

    try:
        if suffix == ".json":
            from src.extractor.parser_json import extract_test_items

            result = extract_test_items(path)
        elif suffix == ".txt":
            from src.extractor.parser_txt import extract_from_txt

            result = extract_from_txt(path)
        elif suffix == ".pdf":
            from src.extractor.parser_pdf import extract_from_pdf
            from src.extractor.degradation import PDFDegradationError

            try:
                result = extract_from_pdf(path)
            except (RuntimeError, ValueError) as exc:
                # 降级处理：PDF 解析失败时给出友好错误提示
                raise PDFDegradationError(
                    f"PDF 解析失败: {exc}\n"
                    "提示：可尝试将 PDF 转换为 .txt 格式后重试，"
                    "或使用 JSON 格式导出AI报告。"
                ) from exc
        else:
            raise ValueError(f"Unsupported file format: {suffix}. Use .json, .txt, or .pdf")

        logger.log(
            AuditOperation.EXTRACT_COMPLETE,
            run_id=run_id,
            ai_product_name=ai_product_name,
            ai_version=ai_version,
            dict_version=dict_version,
            detail=f"解析完成，提取 {len(result)} 个检验项目",
        )
        return result

    except Exception as e:
        logger.log(
            AuditOperation.EXTRACT_FAIL,
            run_id=run_id,
            ai_product_name=ai_product_name,
            ai_version=ai_version,
            dict_version=dict_version,
            detail=f"解析失败: {e}",
            status="FAIL",
        )
        raise


def extract_batch(
    file_paths: list[str | Path],
    run_id: str = "",
    **kwargs,
) -> list[list[TestItem]]:
    """Extract from multiple files."""
    return [extract(fp, run_id=run_id, **kwargs) for fp in file_paths]
