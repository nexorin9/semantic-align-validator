"""dictComparator 主入口：调用 csv_reader + fuzzyMatcher + diffMatrix。"""
from __future__ import annotations

from pathlib import Path

from .csv_reader import read_dict_csv
from .diffMatrix import AmbiguousMatch, CrossSystemDiscrepancy, DiffMatrix, MatchedItem
from .fuzzyMatcher import fuzzy_match
from src.shared.audit import AuditOperation, get_logger


SYSTEMS = ["his_code", "lis_code", "emr_code", "insurance_code"]


class ComparatorError(ValueError):
    """字典比对异常。"""
    pass


AMBIGUITY_THRESHOLD = 0.05  # 相似度差距在此范围内视为歧义


def compare(
    ai_test_items: list[str],
    dict_csv_path: str | Path,
    fuzzy_threshold: float = 0.8,
    run_id: str = "",
    ai_product_name: str = "",
    ai_version: str = "",
    dict_version: str = "",
    operator: str = "system",
) -> DiffMatrix:
    """
    主入口：将 AI 报告中的检验项目列表与院内字典 CSV 进行比对，
    返回差异矩阵。

    ai_test_items: AI 报告中提取的检验项目名称列表
    dict_csv_path: 院内字典 CSV 路径
    fuzzy_threshold: 模糊匹配阈值（默认 0.8）

    若字典为空或读取出错，抛出 ComparatorError。
    """
    logger = get_logger(operator=operator)
    logger.log(
        AuditOperation.COMPARE_START,
        run_id=run_id,
        ai_product_name=ai_product_name,
        ai_version=ai_version,
        dict_version=dict_version,
        detail=f"开始比对字典: {dict_csv_path}，项目数: {len(ai_test_items)}",
    )

    try:
        result = read_dict_csv(dict_csv_path)

        if result.errors and not result.entries:
            raise ComparatorError(f"字典读取失败: {'; '.join(result.errors)}")

        dict_entries = result.entries
        dict_names = [e.name for e in dict_entries]

        matched: list[MatchedItem] = []
        unmatched: list[str] = []
        ambiguous: list[AmbiguousMatch] = []

        # 边界：字典所有项目均匹配（无差异）
        if not dict_entries:
            # 字典为空时，所有 AI 项目均计入 unmatched
            logger.log(
                AuditOperation.COMPARE_COMPLETE,
                run_id=run_id,
                ai_product_name=ai_product_name,
                ai_version=ai_version,
                dict_version=dict_version,
                detail="字典为空，全部项目计入差异",
            )
            return DiffMatrix(
                matched_items=[],
                unmatched_items=list(ai_test_items),
                cross_system_discrepancies=[],
                ambiguous_items=[],
            )

        for query in ai_test_items:
            # 收集所有候选匹配（不过滤 low similarity，只要 threshold 以上）
            candidates_raw: list[tuple[str, float]] = []
            for cand in dict_names:
                r = fuzzy_match(query, cand, threshold=fuzzy_threshold)
                if r:
                    candidates_raw.append((cand, r.similarity))

            if not candidates_raw:
                unmatched.append(query)
                continue

            # 按相似度降序排列
            candidates_raw.sort(key=lambda x: x[1], reverse=True)
            best_sim = candidates_raw[0][1]

            # 检测一对多歧义：是否有多个候选的相似度与最佳候选差距在阈值内
            close_candidates = [(n, s) for n, s in candidates_raw if best_sim - s <= AMBIGUITY_THRESHOLD]

            if len(close_candidates) > 1:
                # 歧义匹配：记录但不直接归入 matched
                ambiguous.append(AmbiguousMatch(
                    query_name=query,
                    candidates=close_candidates,
                    suggested=candidates_raw[0][0],
                ))
                # 仍取相似度最高的作为 matched（降级为推荐匹配）
                best_name = candidates_raw[0][0]
                entry = next((e for e in dict_entries if e.name == best_name), None)
                if entry:
                    matched.append(MatchedItem(
                        query_name=query,
                        dict_entry=entry,
                        similarity=candidates_raw[0][1],
                        match_type="ambiguous",
                    ))
            else:
                best_name = candidates_raw[0][0]
                entry = next((e for e in dict_entries if e.name == best_name), None)
                if entry:
                    matched.append(MatchedItem(
                        query_name=query,
                        dict_entry=entry,
                        similarity=candidates_raw[0][1],
                        match_type=candidates_raw[0][1] == 1.0 and "exact" or (
                            candidates_raw[0][1] == 0.95 and "alias" or
                            candidates_raw[0][1] == 0.92 and "unit_conv" or "fuzzy"
                        ),
                    ))

        # 跨系统差异检测：若某系统缺失编码则记录为 cross_system_discrepancy
        cross_discs: list[CrossSystemDiscrepancy] = []

        for item in matched:
            entry = item.dict_entry
            for sys in SYSTEMS:
                code = getattr(entry, sys, None)
                if code is None:
                    cross_discs.append(CrossSystemDiscrepancy(
                        item_name=entry.name,
                        system=sys,
                        discrepancy_type="missing",
                        detail=f"项目「{entry.name}」在 {sys} 系统中无对应编码",
                    ))

        logger.log(
            AuditOperation.COMPARE_COMPLETE,
            run_id=run_id,
            ai_product_name=ai_product_name,
            ai_version=ai_version,
            dict_version=dict_version,
            detail=f"比对完成，匹配 {len(matched)} 项，差异 {len(unmatched)} 项",
        )

        return DiffMatrix(
            matched_items=matched,
            unmatched_items=unmatched,
            cross_system_discrepancies=cross_discs,
            ambiguous_items=ambiguous,
        )

    except Exception as e:
        logger.log(
            AuditOperation.COMPARE_FAIL,
            run_id=run_id,
            ai_product_name=ai_product_name,
            ai_version=ai_version,
            dict_version=dict_version,
            detail=f"比对失败: {e}",
            status="FAIL",
        )
        raise