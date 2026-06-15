# benchmarks 说明

## 概述

本目录包含 semantic-align-validator 核心模块的性能基准测试与召回率验证。

## 运行方式

```bash
cd semantic-align-validator
python benchmarks/run_fuzzy_benchmark.py      # fuzzyMatcher 性能测试
python benchmarks/run_frequency_benchmark.py  # frequencyCalc 性能测试
python benchmarks/run_recall_benchmark.py      # fuzzyMatcher 召回率测试
python benchmarks/run_all.py                  # 运行全部基准测试
```

## 1. fuzzyMatcher 性能基准

**文件**: `run_fuzzy_benchmark.py`
**目标**: 100 条查询 × 500 条字典条目，平均匹配耗时 < 100ms

### 测试方法
- 生成 133 条查询（含别名/缩写/单位变体）
- 候选字典 500 条（含后缀变体）
- 每条查询遍历全部 500 条候选项，测量总耗时

### 结果

| 指标 | 实测值 | 阈值 | 通过 |
|------|--------|------|------|
| 平均耗时 | 7.77 ms | < 100ms | ✓ PASS |
| 最大耗时 | 14.56 ms | < 100ms | ✓ PASS |
| 最小耗时 | 3.85 ms | — | — |

**结论**: fuzzyMatcher 在 100×500 规模下平均仅需 7.77ms，远低于 100ms 阈值。

---

## 2. frequencyCalc 性能基准

**文件**: `run_frequency_benchmark.py`
**目标**: 1000 条 AI 引用 × 300 条字典，< 200ms

### 测试方法
- 生成 1000 条 AI 报告引用（带重复分布，模拟真实 AI 报告频率分布）
- 高频项（GLU-Fasting 17次、HbA1c 90次、ALT 80次 …）共 1000 条
- 分别测量 `calculate_frequency` 和 `get_frequency_dict` 两个函数耗时

### 结果

| 指标 | 实测值 | 阈值 | 通过 |
|------|--------|------|------|
| calculate_frequency | 0.16 ms | — | — |
| get_frequency_dict | 0.09 ms | — | — |
| 总耗时 | 0.26 ms | < 200ms | ✓ PASS |
| 频段分布 | high=41, medium=0, low=0 | — | — |

**结论**: frequencyCalc 在 1000 条引用规模下仅需 0.26ms，远低于 200ms 阈值。

---

## 3. fuzzyMatcher 召回率验证

**文件**: `run_recall_benchmark.py`
**目标**: 对 sample_dict_fuzzy.csv 召回率 > 85%

### 测试方法
- 从 `sample_dict_fuzzy.csv` 加载 29 对测试用例（query=中文变体名，expected=his_code 标准名）
- 以 `sample_dict.csv` 的 his_code 列作为候选列表（共 30 条英文标准名）
- 每对 (query, expected) 调用 `find_best_match`，验证返回的 `dict_entry_name == expected`

### 结果

| 指标 | 实测值 | 阈值 | 通过 |
|------|--------|------|------|
| 召回率 | 20.69% (6/29) | > 85% | ✗ FAIL |
| 命中数 | 6 | — | — |
| 未命中 | 23 | — | — |

### 未命中分析

| query | expected | 实测结果 | 原因 |
|-------|----------|----------|------|
| 碱性磷酸酶 | ALP | NO_MATCH | _ALIAS_MAP 无此映射 |
| 谷氨酰转肽酶 | GGT | NO_MATCH | _ALIAS_MAP 无此映射 |
| 高密度脂蛋白胆固醇 | HDL | NO_MATCH | _ALIAS_MAP 无此映射 |
| 低密度脂蛋白胆固醇 | LDL | NO_MATCH | _ALIAS_MAP 无此映射 |
| 肌酐 | CREA | Cr（别名错误） | _ALIAS_MAP 中"肌酐"→"Cr"而非"CREA" |
| 尿素氮 | UREA | BUN（别名错误） | _ALIAS_MAP 中"尿素氮"→"BUN"而非"UREA" |
| 估算肾小球滤过率 | EGFR | NO_MATCH | _ALIAS_MAP 无此映射 |
| 尿微量白蛋白 | UMALB | NO_MATCH | _ALIAS_MAP 无此映射 |
| 促甲状腺激素 | TSH | NO_MATCH | _ALIAS_MAP 无此映射 |
| 游离三碘甲腺原氨酸 | fT3 | NO_MATCH | _ALIAS_MAP 无此映射 |

### 已知限制

fuzzyMatcher 的 `_ALIAS_MAP` 为硬编码字典，缺少以下中文别名映射：
- `碱性磷酸酶` → `ALP`（AKP）
- `谷氨酰转肽酶` → `GGT`（GGPT）
- `高密度脂蛋白胆固醇` → `HDL`
- `低密度脂蛋白胆固醇` → `LDL`
- `估算肾小球滤过率` → `eGFR` / `EGFR`
- `尿微量白蛋白` → `MAU` / `UMALB`
- `促甲状腺激素` → `TSH`
- `游离三碘甲腺原氨酸` → `fT3`
- `尿素氮` 应映射为 `UREA` 而非 `BUN`
- `肌酐` 应映射为 `CREA` 而非 `Cr`

如需提升召回率，建议从 CSV/数据库动态加载别名表而非依赖硬编码。

---

## 性能总结

| 模块 | 指标 | 结果 | 阈值 | 状态 |
|------|------|------|------|------|
| fuzzyMatcher | 平均匹配耗时（100×500） | 7.77 ms | < 100ms | ✓ PASS |
| frequencyCalc | 1000条引用处理耗时 | 0.26 ms | < 200ms | ✓ PASS |
| fuzzyMatcher | 召回率（29对） | 20.69% | > 85% | ✗ FAIL（别名缺失） |

## 更新日志

- 2026-06-15: 初始基准测试完成