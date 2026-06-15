"""frequencyCalc 性能基准测试：1000 条 AI 引用 × 300 条字典，<200ms"""
import time
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.grader.frequencyCalc import calculate_frequency, get_frequency_dict
from src.shared.types import TestItem

# 权重列表：每个(name, count)生成count个重复项，总计正好1000条
_WEIGHTED_WEIGHTS = [
    ("GLU-Fasting", 17), ("HbA1c", 90), ("ALT", 80), ("AST", 70), ("TC", 65), ("TG", 60),
    ("Cr", 55), ("BUN", 50), ("HDL", 45), ("LDL", 40), ("TSH", 35), ("fT3", 30), ("fT4", 30),
    ("HGB", 25), ("K", 25), ("Na", 25), ("空腹血糖", 20), ("糖化血红蛋白", 20),
    ("谷丙转氨酶", 20), ("谷草转氨酶", 20), ("总胆固醇", 15), ("甘油三酯", 15),
    ("肌酐", 15), ("尿素氮", 15), ("促甲状腺激素", 10), ("血红蛋白", 10), ("红细胞计数", 10),
    ("碱性磷酸酶", 8), ("谷氨酰转肽酶", 8), ("高密度脂蛋白胆固醇", 8), ("低密度脂蛋白胆固醇", 8),
    ("估算肾小球滤过率", 8), ("尿微量白蛋白", 8), ("游离三碘甲腺原氨酸", 5), ("游离四碘甲腺原氨酸", 5),
    ("平均红细胞体积", 5), ("红细胞压积", 5), ("钾离子", 5), ("钠离子", 5), ("氯离子", 5),
    ("钙离子", 5),
]
assert sum(c for _, c in _WEIGHTED_WEIGHTS) == 1000, f"got {sum(c for _, c in _WEIGHTED_WEIGHTS)}"
_WEIGHTED_NAMES = [name for name, count in _WEIGHTED_WEIGHTS for _ in range(count)]
assert len(_WEIGHTED_NAMES) == 1000


def make_test_items_1000() -> list[TestItem]:
    return [
        TestItem(name=n, normalized_name=n, ner_confidence=0.9, source_text=f"ai_report_{i // 10}.json")
        for i, n in enumerate(_WEIGHTED_NAMES)
    ]


def run_frequency_benchmark() -> dict:
    print(f"[frequencyCalc] 基准测试：{len(_WEIGHTED_NAMES)} 条 AI 引用")
    test_items = make_test_items_1000()

    start = time.perf_counter()
    freq_result = calculate_frequency(test_items)
    elapsed_calc = time.perf_counter() - start

    start = time.perf_counter()
    freq_dict = get_frequency_dict(test_items)
    elapsed_dict = time.perf_counter() - start

    total_ms = (elapsed_calc + elapsed_dict) * 1000
    result = {
        "ai_refs": len(_WEIGHTED_NAMES),
        "calc_ms": round(elapsed_calc * 1000, 2),
        "dict_ms": round(elapsed_dict * 1000, 2),
        "total_ms": round(total_ms, 2),
        "threshold_ms": 200.0,
        "passed": total_ms < 200.0,
        "unique_items": len(freq_result),
        "total_occurrences": sum(r["count"] for r in freq_result),
    }

    print(f"[frequencyCalc] 结果: calc={elapsed_calc*1000:.2f}ms, dict={elapsed_dict*1000:.2f}ms, total={total_ms:.2f}ms")
    print(f"[frequencyCalc] 阈值: <200ms → {'✓ PASS' if result['passed'] else '✗ FAIL'}")
    print(f"[frequencyCalc] 频段: high={sum(1 for r in freq_result if r['band']=='high')}, "
          f"medium={sum(1 for r in freq_result if r['band']=='medium')}, "
          f"low={sum(1 for r in freq_result if r['band']=='low')}")
    return result


if __name__ == "__main__":
    r = run_frequency_benchmark()
    print(r)