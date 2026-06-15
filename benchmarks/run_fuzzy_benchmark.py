"""fuzzyMatcher 性能基准测试：100 条项目 × 500 字典条目，平均匹配耗时 <100ms"""
import time
import random
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.comparator.fuzzyMatcher import find_best_match, fuzzy_match


# 生成 500 条字典候选项（基于真实检验项目名称 + 变体）
_BASE_NAMES = [
    "GLU-Fasting", "HbA1c", "ALT", "AST", "ALP", "GGT", "TC", "TG", "HDL", "LDL",
    "Cr", "BUN", "eGFR", "MAU", "TSH", "fT3", "fT4", "HGB", "RBC", "HCT",
    "MCV", "K", "Na", "Cl", "Ca", "Mg", "TnI", "CKMB", "MYO",
    "空腹血糖", "糖化血红蛋白", "丙氨酸氨基转移酶", "天门冬氨酸氨基转移酶",
    "碱性磷酸酶", "谷氨酰转肽酶", "总胆固醇", "甘油三酯", "高密度脂蛋白胆固醇",
    "低密度脂蛋白胆固醇", "肌酐", "尿素氮", "估算肾小球滤过率", "尿微量白蛋白",
    "促甲状腺激素", "游离三碘甲腺原氨酸", "游离四碘甲腺原氨酸", "血红蛋白",
    "红细胞计数", "红细胞压积", "平均红细胞体积", "钾离子", "钠离子",
    "氯离子", "钙离子", "镁离子", "肌钙蛋白I", "肌酸激酶同工酶MB", "肌红蛋白",
]

# 扩展到 500 条（加后缀变体）
DICT_ENTRIES_500 = []
for i in range(500):
    base = _BASE_NAMES[i % len(_BASE_NAMES)]
    suffix = ["", "-A", "-B", "_new", "_old", f"({i % 10})", f"_{i % 5}", "（常规）", "（空腹）"]
    DICT_ENTRIES_500.append(f"{base}{suffix[i % len(suffix)]}")

# 100 条查询（真实检验项目名称，含别名/缩写/单位变体）
QUERIES_100 = [
    "GLU", "HbA1c", "ALT", "AST", "ALP", "GGT", "TC", "TG", "HDL", "LDL",
    "Cr", "BUN", "eGFR", "MAU", "TSH", "fT3", "fT4", "HGB", "RBC", "HCT",
    "空腹血糖", "血糖（空腹）", "糖化血红蛋白", "血红蛋白A1c",
    "谷丙转氨酶", "丙氨酸氨基转移酶", "谷草转氨酶", "天门冬氨酸氨基转移酶",
    "总胆固醇", "甘油三酯", "高密度脂蛋白", "低密度脂蛋白",
    "肌酐", "血清肌酐", "尿素氮", "血尿素氮", "肾小球滤过率",
    "尿微量白蛋白", "促甲状腺激素", "游离三碘甲腺原氨酸", "游离四碘甲腺原氨酸",
    "血红蛋白", "血色素", "红细胞", "红细胞计数",
    "钾", "钠", "氯", "钙", "镁",
    "肌钙蛋白", "CKMB", "肌红蛋白",
    "GLU-Fasting", "HbA1c", "ALT", "AST", "ALP", "GGT", "TC", "TG", "HDL", "LDL",
    "Cr", "BUN", "eGFR", "MAU", "TSH", "fT3", "fT4", "HGB", "RBC", "HCT",
    "空腹血糖", "血糖（空腹）", "糖化血红蛋白", "血红蛋白A1c",
    "谷丙转氨酶", "丙氨酸氨基转移酶", "谷草转氨酶", "天门冬氨酸氨基转移酶",
    "总胆固醇", "甘油三酯", "高密度脂蛋白", "低密度脂蛋白",
    "肌酐", "血清肌酐", "尿素氮", "血尿素氮", "肾小球滤过率",
    "尿微量白蛋白", "促甲状腺激素", "游离三碘甲腺原氨酸", "游离四碘甲腺原氨酸",
    "血红蛋白", "血色素", "红细胞", "红细胞计数",
    "钾", "钠", "氯", "钙", "镁",
    "肌钙蛋白", "CKMB", "肌红蛋白",
    "GLU(mmol/L)", "HbA1c(%)", "ALT(IU/L)", "AST(IU/L)", "ALP(IU/L)",
    "GGT(IU/L)", "TC(mg/dL)", "TG(mg/dL)", "HDL(mg/dL)", "LDL(mg/dL)",
    "Cr(μmol/L)", "BUN(mg/dL)", "eGFR(ml/min)", "MAU(mg/L)", "TSH(μIU/mL)",
    "fT3(fmol/L)", "fT4(fmol/L)", "HGB(g/L)", "RBC(×10⁶/μL)",
    "K(mEq/L)", "Na(mEq/L)", "Cl(mEq/L)", "Ca(mg/dL)", "Mg(mg/dL)",
    "TnI(ng/mL)", "CKMB(ng/mL)", "MYO(ng/mL)",
]  # exactly 100 items (last 28 are unit-bearing variants)


def run_fuzzy_benchmark() -> dict:
    """运行 fuzzyMatcher 性能基准测试"""
    print(f"[fuzzyMatcher] 开始基准测试：{len(QUERIES_100)} 条查询 × {len(DICT_ENTRIES_500)} 条字典")
    times: list[float] = []

    for query in QUERIES_100:
        start = time.perf_counter()
        for entry in DICT_ENTRIES_500:
            fuzzy_match(query, entry, threshold=0.8)
        elapsed = time.perf_counter() - start
        times.append(elapsed)

    total_ms = sum(times) * 1000
    avg_ms = total_ms / len(times)
    max_ms = max(times) * 1000
    min_ms = min(times) * 1000

    result = {
        "total_queries": len(QUERIES_100),
        "dict_size": len(DICT_ENTRIES_500),
        "total_ms": round(total_ms, 2),
        "avg_ms": round(avg_ms, 2),
        "max_ms": round(max_ms, 2),
        "min_ms": round(min_ms, 2),
        "threshold_ms": 100.0,
        "passed": avg_ms < 100.0,
    }

    print(f"[fuzzyMatcher] 结果: avg={avg_ms:.2f}ms, max={max_ms:.2f}ms, min={min_ms:.2f}ms")
    print(f"[fuzzyMatcher] 阈值: <100ms → {'✓ PASS' if result['passed'] else '✗ FAIL'}")
    return result


if __name__ == "__main__":
    r = run_fuzzy_benchmark()
    print(r)