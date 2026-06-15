# 医技AI临床语义对齐验证框架

## 产品定位

面向**信息科 / 医务科**，上传 AI 产品的输出结论与院内检验项目字典，自动识别 AI 依赖的检验项目 / 影像特征定义与院内 HIS/LIS/EMR/医保系统字典之间的语义不一致项，按临床影响分级输出差异报告与修复建议。

## 核心模块

| 模块 | 职责 |
|------|------|
| **semanticExtractor** | 语义前提提取器：解析 AI 产品输出（JSON/TXT/PDF），提取检验项目引用，NER 消歧标准化 |
| **dictComparator** | 多系统字典比对引擎：读取院内字典 CSV，精确匹配 + 模糊匹配 + 差异矩阵 |
| **impactGrader** | 临床影响分级器：频率计算 + 影响范围分级 + 综合风险评级 |
| **reportGenerator** | 差异报告生成器：JSON / Markdown / PDF 三种格式输出 |

## 技术栈

- **后端**：Python 3.11 + FastAPI + Typer CLI + SQLite
- **前端**：React 18 + Vite + TypeScript
- **PDF 生成**：ReportLab / WeasyPrint
- **容器化**：Docker + docker-compose

## 安装依赖

```bash
pip install -r requirements.txt
```

## 快速使用

### CLI 验证

```bash
python -m src.cli.cli validate --ai-report ./data/sample_ai_report.json --dict ./data/sample_dict.csv --output ./output
```

### API 服务

```bash
docker-compose up api
```

访问 http://localhost:8000/docs 查看 OpenAPI 文档。

### API 鉴权

API 路由（`/api/v1/*`）默认需要 `X-API-Key` header。

**环境变量配置：**

```bash
# 逗号分隔的允许 key 列表
API_KEYS=key1,key2,key3

# 设为 false 可临时关闭鉴权（仅用于开发/测试）
AUTH_ENABLED=false
```

**扩展为 JWT / 真实 API Key：**

当前 `src/api/middleware.py` 中的 `APIKeyAuthMiddleware` 为 stub 实现，生产环境可替换为：

- **JWT 验签**：使用 `python-jose` 验证 RS256/HS256 token，解析 `sub`/ `exp` 等声明
- **OAuth2**：对接医院 SSO 或 Keycloak，验证 Bearer token
- **数据库 key 校验**：将 `API_KEYS` 替换为数据库/Redis 中的 key 查表，或使用 `bcrypt` 校验密钥哈希

替换方式：修改 `src/api/middleware.py` 中 `dispatch` 方法的鉴权逻辑即可，无需改动 `main.py`。

### 前端

```bash
cd frontend && npm install && npm run dev
```

## 目录结构

```
semantic-align-validator/
├── src/
│   ├── extractor/      # 语义前提提取器
│   ├── comparator/     # 字典比对引擎
│   ├── grader/        # 临床影响分级器
│   ├── reporter/      # 报告生成器
│   ├── api/           # FastAPI 接口
│   ├── cli/           # Typer CLI
│   ├── config/        # 配置加载
│   └── shared/        # 共享类型与工具
├── tests/             # 测试套件
├── data/              # 合成样例数据
├── frontend/          # React 前端
├── logs/              # 审计日志
└── output/            # 报告输出
```

## 完整安装与使用闭环

### 前置要求

- Python 3.11+
- Node.js 18+（前端）
- Docker & docker-compose（容器化部署）

### 步骤 1：安装依赖

```bash
# 后端依赖
pip install -r requirements.txt

# 前端依赖
cd frontend && npm install && cd ..
```

### 步骤 2：准备数据

将 AI 产品输出保存为以下任一格式，放置于 `data/` 目录：

**JSON 格式（推荐）：**
```json
{
  "conclusions": [
    {
      "item": "GLU",
      "finding": "空腹血糖偏高，建议复查",
      "confidence": 0.92
    }
  ],
  "test_items_referenced": ["GLU", "HbA1c", "Cr"]
}
```

**TXT 格式：**
```
检验项目：GLU（空腹血糖）：偏高
检验项目：HbA1c：正常
```

院内字典需准备为 CSV 格式（建议从信息科导出），格式示例：

```csv
name,his_code,lis_code,emr_code,insurance_code,reference_range,unit
空腹血糖,GLU-F,GLU001,EMR-GLU01,310201,3.9-6.1,mmol/L
糖化血红蛋白,HbA1c,HBA001,EMR-HBA01,310301,4.0-6.0,%
```

### 步骤 3：本地运行

**CLI 验证（无 API 服务）：**
```bash
python -m src.cli.cli validate \
  --ai-report ./data/sample_ai_report.json \
  --dict ./data/sample_dict.csv \
  --output ./output
```

**API 服务（本地开发）：**
```bash
# 启动后端 API（默认 8000 端口）
python -m uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000

# 新终端：启动前端
cd frontend && npm run dev
```

**Docker 部署（推荐生产环境）：**
```bash
# 构建并启动所有服务（API + 前端）
docker-compose up -d

# 仅启动 API 服务
docker-compose up -d api

# 仅启动前端
docker-compose up -d frontend
```

### 步骤 4：API 调用示例

**验证接口：**
```bash
curl -X POST http://localhost:8000/api/v1/validate \
  -H "X-API-Key: your-api-key" \
  -F "ai_report=@./data/sample_ai_report.json" \
  -F "dict_file=@./data/sample_dict.csv"
```

**获取报告：**
```bash
curl http://localhost:8000/api/v1/report/<run_id> \
  -H "X-API-Key: your-api-key"
```

**验证历史列表：**
```bash
curl http://localhost:8000/api/v1/runs \
  -H "X-API-Key: your-api-key"
```

**健康检查：**
```bash
curl http://localhost:8000/api/v1/health
curl http://localhost:8000/api/v1/ready
```

### 步骤 5：前端访问

- 本地开发前端：http://localhost:5173
- Docker 部署后前端：
  - 独立前端服务：http://localhost:5173（`docker-compose up -d frontend`）
  - FastAPI 托管（API 同端口）：http://localhost:8000（直接服务前端构建产物）
- Docker Compose 一体化部署：`docker-compose up -d` 同时启动 API + 前端
- 访问 `/docs` 查看 OpenAPI 接口文档

### 步骤 6：验收确认

1. CLI 或 API 返回退出码 0 且 `output/` 目录生成报告文件
2. 报告包含差异项列表，每项含 `item_name`、`affected_systems`、`clinical_impact`、`remediation`
3. 前端页面显示验证记录列表，点击可下钻查看差异详情

## 已知 Limitations 与降级处理

| 场景 | 限制说明 | 降级处理 |
|------|----------|----------|
| PDF 解析失败 | 扫描件或图片型 PDF 无法提取文本 | 提示用户手动复制文本为 TXT，或导出为 JSON 格式 |
| LLM 消歧不可用 | 无本地兼容 API 时 | 自动降级为精确匹配（ner_confidence=1.0），多候选时返回最高置信度结果 |
| 字典编码缺失 | 某项目在某系统无编码 | 归因到该系统字典版本，标记为「主数据治理」修复建议 |
| 字典格式错误 | CSV 必填字段缺失或编码重复 | 友好错误提示，含错误行号，不中断其他项目比对 |
| API Key 未配置 | 生产环境未配置有效 Key | 启动时警告，生产部署请配置 `API_KEYS` 环境变量 |
| 大文件上传 | AI 报告或字典文件过大 | API 异步处理，大文件返回 `202 Accepted`，轮询 `/report/{run_id}` 获取结果 |

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
