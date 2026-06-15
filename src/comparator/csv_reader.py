"""读取院内字典 CSV，支持多列编码（his_code/lis_code/emr_code/insurance_code）。"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class DictEntry:
    """单条字典条目。"""
    name: str                          # 检验项目名称（主键，展示用）
    his_code: Optional[str] = None     # HIS 编码
    lis_code: Optional[str] = None     # LIS 编码
    emr_code: Optional[str] = None    # EMR 编码
    insurance_code: Optional[str] = None  # 医保编码
    unit: Optional[str] = None        # 单位（参考值用）
    ref_range: Optional[str] = None    # 参考值范围


@dataclass
class CsvReadResult:
    """CSV 读取结果。"""
    entries: list[DictEntry] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)  # 格式错误信息（含行号）


REQUIRED_COLUMNS = {"name"}
SYSTEM_CODE_COLUMNS = {"his_code", "lis_code", "emr_code", "insurance_code"}


def read_dict_csv(path: str | Path) -> CsvReadResult:
    """
    读取院内字典 CSV 文件。
    必填列：name
    可选编码列：his_code, lis_code, emr_code, insurance_code

    格式错误会收集到 errors 列表（每条含行号），不影响正常条目继续读取。
    """
    path = Path(path)
    result = CsvReadResult()

    if not path.exists():
        result.errors.append(f"文件不存在: {path}")
        return result

    seen_codes: dict[str, list[int]] = {}  # code -> [行号列表]，检测重复

    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []

        # 检查必填列
        missing = REQUIRED_COLUMNS - {fn.strip().lower() for fn in fieldnames}
        if missing:
            result.errors.append(f"缺少必填列: {', '.join(sorted(missing))}")
            return result

        for row_num, row in enumerate(reader, start=2):  # CSV 第1行是表头，行号从2开始
            # 标准化列名（去空格、转小写）
            normalized = {k.strip().lower(): v.strip() if v else "" for k, v in row.items()}

            name = normalized.get("name", "").strip()
            if not name:
                result.errors.append(f"第{row_num}行：name 字段为空，跳过")
                continue

            entry = DictEntry(name=name)

            for col in SYSTEM_CODE_COLUMNS:
                val = normalized.get(col, "").strip()
                setattr(entry, col, val if val else None)

                # 检测编码重复（同一编码出现在不同行）
                if val:
                    seen_codes.setdefault(val, []).append(row_num)

            # 可选字段
            entry.unit = normalized.get("unit", "").strip() or None
            entry.ref_range = normalized.get("ref_range", "").strip() or None

            result.entries.append(entry)

    # 检测编码重复
    for code, rows in seen_codes.items():
        if len(rows) > 1:
            result.errors.append(f"编码「{code}」在第 {rows} 行重复出现")

    return result