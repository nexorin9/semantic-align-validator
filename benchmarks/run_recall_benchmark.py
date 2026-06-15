"""模糊匹配召回率基准测试：验证 fuzzyMatcher 在 sample_dict_fuzzy.csv 上的召回率 >85%"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.comparator.fuzzyMatcher import find_best_match


def load_fuzzy_dict(path: str) -> tuple[list[str], list[tuple[str, str]]]:
    """
    加载 sample_dict_fuzzy.csv。
    CSV 列：name, his_code, lis_code, ...
    - query: name 列（第1列，中文/变体名称）
    - expected: his_code 列（第2列，英文标准名称）

    返回 (header, [(query, expected_std_name)])
    """
    with open(path, encoding="utf-8") as f:
        lines = f.readlines()

    header = lines[0].strip().split(",")
    pairs: list[tuple[str, str]] = []
    for line in lines[1:]:
        parts = line.strip().split(",")
        if len(parts) >= 2 and parts[0] and parts[1]:
            # query = name(中文变体), expected = his_code(英文标准名)
            pairs.append((parts[0], parts[1]))
    return header, pairs


def run_recall_benchmark() -> dict:
    """对 sample_dict_fuzzy.csv 中的每一对 (query, expected) 运行模糊匹配，验证召回率"""
    fuzzy_csv = os.path.join(os.path.dirname(__file__), "..", "data", "sample_dict_fuzzy.csv")
    header, pairs = load_fuzzy_dict(fuzzy_csv)
    print(f"[recall] 加载 sample_dict_fuzzy.csv：{len(pairs)} 对测试用例")

    # 建立标准名候选列表（从 sample_dict.csv 的 his_code 列，即第2列）
    std_csv = os.path.join(os.path.dirname(__file__), "..", "data", "sample_dict.csv")
    std_names: list[str] = []
    with open(std_csv, encoding="utf-8") as f:
        lines = f.readlines()
    for line in lines[1:]:
        parts = line.strip().split(",")
        if len(parts) >= 2 and parts[1]:
            std_names.append(parts[1])  # his_code 列

    hits = 0
    misses: list[tuple[str, str, str]] = []
    for query, expected in pairs:
        result = find_best_match(query, std_names, threshold=0.8)
        if result and result.dict_entry_name == expected:
            hits += 1
        else:
            misses.append((query, expected, result.dict_entry_name if result else "NO_MATCH"))

    total = len(pairs)
    recall = hits / total * 100 if total > 0 else 0.0
    result = {
        "total_pairs": total,
        "hits": hits,
        "misses": len(misses),
        "recall_pct": round(recall, 2),
        "threshold_pct": 85.0,
        "passed": recall > 85.0,
        "miss_detail": misses[:10],  # 最多展示前10条
    }

    print(f"[recall] 召回率: {recall:.2f}% ({hits}/{total})")
    print(f"[recall] 阈值: >85% → {'✓ PASS' if result['passed'] else '✗ FAIL'}")
    if misses:
        print(f"[recall] 前 {min(5, len(misses))} 条未命中:")
        for q, exp, got in misses[:5]:
            print(f"       query='{q}' → expected='{exp}' got='{got}'")
    return result


if __name__ == "__main__":
    r = run_recall_benchmark()
    print(r)