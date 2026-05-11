# 轻量搜索索引服务

一个基于 Python Flask + SQLite 的轻量级搜索索引服务，支持文档入库、倒排索引、关键词搜索和重建索引。

## 功能特性

- **文档管理**：支持文档的增删改查
- **倒排索引**：基于词项的倒排索引，记录词项、文档ID、出现次数和字段类型
- **关键词搜索**：支持关键词搜索，按相关性排序
- **过滤功能**：支持按文档类型和标签过滤
- **重建索引**：支持完整索引重建
- **模块化设计**：分词器、索引器、检索器独立拆分，易于扩展

## 技术栈

- **Python 3.x**
- **Flask**：Web 框架
- **Flask-SQLAlchemy**：ORM 层
- **SQLite**：数据库存储
- **pytest**：测试框架

## 项目结构

```
flask-schema/
├── app/
│   ├── __init__.py              # 应用工厂
│   ├── models/                  # 数据模型
│   │   ├── __init__.py
│   │   ├── document.py           # SearchDocument 模型
│   │   ├── term.py               # SearchTerm 模型
│   │   ├── inverted_index.py     # InvertedIndex 模型
│   │   ├── index_job.py          # IndexJob 模型
│   │   └── index_stats_snapshot.py # IndexStatsSnapshot 模型（统计快照）
│   ├── services/                # 核心服务
│   │   ├── __init__.py
│   │   ├── tokenizer.py          # 分词器
│   │   ├── indexer.py            # 索引器
│   │   ├── searcher.py           # 检索器
│   │   └── snapshot_service.py   # 快照服务
│   └── routes/                  # API 路由
│       ├── __init__.py
│       └── api.py                # API 接口定义
├── tests/                       # 测试文件
│   ├── conftest.py               # pytest 配置
│   ├── test_tokenizer.py         # 分词器测试
│   ├── test_indexer.py           # 索引器测试
│   ├── test_searcher.py          # 检索器测试
│   ├── test_api.py               # API 测试
│   └── test_stats_snapshot.py    # 统计快照测试
├── data/                        # 数据目录
│   └── sample_data.py            # 示例数据
├── config.py                    # 配置文件
├── requirements.txt             # 依赖列表
├── run.py                       # 启动脚本
└── README.md                    # 本文档
```

## Docker 部署（推荐）

### 构建镜像

```bash
docker build -t flask-search-service .
```

### 运行容器

```bash
docker run -d -p 18089:5000 --name docker-question-089 flask-search-service
```

### 访问服务

服务启动后，可以通过以下地址访问：
- 健康检查：http://127.0.0.1:18089/api/health
- API 文档：参考下方 API 接口说明

### 运行测试

```bash
docker exec docker-question-089 pytest -q
```

### 验证 Git 状态

```bash
docker exec docker-question-089 git status --short
```

### 停止和清理

```bash
docker stop docker-question-089
docker rm docker-question-089
```

## 本地运行（可选）

1. 克隆项目或下载代码
2. 创建虚拟环境（推荐）：
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # Linux/Mac
   # 或
   venv\Scripts\activate     # Windows
   ```

3. 安装依赖：
   ```bash
   pip install -r requirements.txt
   ```

4. 启动服务：
   ```bash
   python run.py
   ```

   服务将在 `http://127.0.0.1:18089` 启动

5. 添加示例数据（需要先安装 requests）：
   ```bash
   pip install requests
   python data/sample_data.py
   ```

## API 接口

### 基础路径

所有 API 接口的基础路径为：`/api`

### 健康检查

**GET** `/api/health`

检查服务健康状态。

**响应示例：**
```json
{
  "status": "healthy",
  "timestamp": "2024-01-01T00:00:00.000000"
}
```

### 文档管理

#### 创建文档

**POST** `/api/documents`

创建新文档并自动索引。

**请求体：**
```json
{
  "title": "文档标题",
  "content": "文档正文内容",
  "doc_type": "文档类型（可选，如 tutorial, guide, article）",
  "tags": ["标签1", "标签2", "标签3"]
}
```

**响应示例：**
```json
{
  "message": "Document created and indexed successfully",
  "document_id": 1,
  "index_result": {
    "status": "success",
    "document_id": 1,
    "title_tokens": 5,
    "content_tokens": 20,
    "terms_added": 15
  }
}
```

#### 批量创建文档

**POST** `/api/documents/batch`

一次提交多篇文档并逐条建立索引，支持部分失败。

**请求体：**
```json
{
  "documents": [
    {
      "title": "文档标题1",
      "content": "文档正文1",
      "doc_type": "文档类型（可选）",
      "tags": ["标签1", "标签2"]
    },
    {
      "title": "文档标题2",
      "content": "文档正文2",
      "doc_type": "文档类型（可选）",
      "tags": ["标签3", "标签4"]
    }
  ]
}
```

**响应示例（全部成功）：**
```json
{
  "status": "success",
  "total": 2,
  "success_count": 2,
  "failed_count": 0,
  "results": [
    {
      "index": 0,
      "status": "success",
      "document_id": 1,
      "index_result": {
        "status": "success",
        "document_id": 1,
        "title_tokens": 5,
        "content_tokens": 10,
        "terms_added": 8
      }
    },
    {
      "index": 1,
      "status": "success",
      "document_id": 2,
      "index_result": {
        "status": "success",
        "document_id": 2,
        "title_tokens": 4,
        "content_tokens": 12,
        "terms_added": 10
      }
    }
  ]
}
```

**响应示例（部分成功）：**
```json
{
  "status": "partial",
  "total": 3,
  "success_count": 2,
  "failed_count": 1,
  "results": [
    {
      "index": 0,
      "status": "success",
      "document_id": 1,
      "index_result": { ... }
    },
    {
      "index": 1,
      "status": "failed",
      "error": "Indexing failed: Some error message"
    },
    {
      "index": 2,
      "status": "success",
      "document_id": 3,
      "index_result": { ... }
    }
  ]
}
```

**响应示例（验证错误）：**
```json
{
  "status": "validation_failed",
  "total": 3,
  "success_count": 0,
  "failed_count": 2,
  "validation_errors": [
    {
      "index": 1,
      "error": "Title is required and cannot be empty"
    },
    {
      "index": 2,
      "error": "Tags must be an array of strings"
    }
  ],
  "error": "Some documents failed validation"
}
```

**HTTP 状态码说明：**
- `201 Created`: 所有文档都成功创建
- `207 Multi-Status`: 部分成功，部分失败
- `400 Bad Request`: 验证错误或请求格式错误
- `500 Internal Server Error`: 全部失败

#### 获取文档

**GET** `/api/documents/<document_id>`

获取单个文档详情。

**响应示例：**
```json
{
  "id": 1,
  "title": "Python 编程入门",
  "content": "Python 是一种简单易学的编程语言...",
  "doc_type": "tutorial",
  "tags": ["python", "programming", "tutorial"],
  "created_at": "2024-01-01T00:00:00",
  "updated_at": "2024-01-01T00:00:00"
}
```

#### 更新文档

**PUT** `/api/documents/<document_id>`

更新文档并同步更新索引。

**请求体：** 同创建文档（部分字段可选）

#### 删除文档

**DELETE** `/api/documents/<document_id>`

删除文档并清理相关索引。

#### 列出文档

**GET** `/api/documents`

列出所有文档（用于管理和调试）。

**查询参数：**
- `limit`: 返回数量限制，默认 100
- `offset`: 分页偏移量，默认 0

#### 导出文档

**GET** `/api/documents/export`

将 SearchDocument 批量导出为 JSON 格式。

**查询参数：**
- `document_ids`: 要导出的文档ID列表，用逗号分隔（可选，不提供则导出所有）
- `include_metadata`: 是否包含元数据（created_at, updated_at），默认 `true`（可选）

**响应示例：**
```json
{
  "total": 2,
  "documents": [
    {
      "id": 1,
      "title": "Python 编程入门",
      "content": "Python 是一种简单易学的编程语言...",
      "doc_type": "tutorial",
      "tags": ["python", "programming"],
      "created_at": "2024-01-01T00:00:00",
      "updated_at": "2024-01-01T00:00:00"
    },
    {
      "id": 2,
      "title": "数据科学实践指南",
      "content": "数据科学是一门跨学科的领域...",
      "doc_type": "guide",
      "tags": ["data-science", "python"],
      "created_at": "2024-01-01T00:00:00",
      "updated_at": "2024-01-01T00:00:00"
    }
  ]
}
```

**使用示例：**
```bash
# 导出所有文档
curl "http://127.0.0.1:18089/api/documents/export"

# 导出指定ID的文档
curl "http://127.0.0.1:18089/api/documents/export?document_ids=1,3,5"

# 导出时不包含元数据
curl "http://127.0.0.1:18089/api/documents/export?include_metadata=false"
```

#### 导入文档

**POST** `/api/documents/import`

从 JSON 批量导入文档并自动建索引。支持部分失败：单个文档创建或索引失败不会影响其他文档。

**请求体格式：**
```json
{
  "documents": [
    {
      "id": 1,
      "title": "文档标题",
      "content": "文档内容",
      "doc_type": "类型（可选）",
      "tags": ["标签1", "标签2"]（可选）,
      "created_at": "2024-01-01T00:00:00"（可选）,
      "updated_at": "2024-01-01T00:00:00"（可选）
    }
  ],
  "allow_overwrite": false,
  "rebuild_index_after": false
}
```

**请求体参数说明：**
- `documents`: 文档数据列表（必填）
- `allow_overwrite`: 是否允许覆盖已有文档（通过ID判断），默认 `false`（可选）
- `rebuild_index_after`: 是否在导入后立即重建索引，默认 `false`（可选）

**响应示例（全部成功 - 201 Created）：**
```json
{
  "status": "success",
  "total": 2,
  "success_count": 2,
  "failed_count": 0,
  "created_count": 2,
  "updated_count": 0,
  "results": [
    {
      "index": 0,
      "status": "success",
      "document_id": 1,
      "index_result": {
        "status": "success",
        "document_id": 1,
        "title_tokens": 5,
        "content_tokens": 10,
        "terms_added": 8
      },
      "operation": "create"
    },
    {
      "index": 1,
      "status": "success",
      "document_id": 2,
      "index_result": {
        "status": "success",
        "document_id": 2,
        "title_tokens": 4,
        "content_tokens": 8,
        "terms_added": 7
      },
      "operation": "create"
    }
  ]
}
```

**响应示例（部分成功 - 207 Multi-Status）：**

混合场景：包含验证错误、成功创建、索引失败

```json
{
  "status": "partial",
  "total": 4,
  "success_count": 2,
  "failed_count": 2,
  "created_count": 2,
  "updated_count": 0,
  "results": [
    {
      "index": 0,
      "status": "success",
      "document_id": 1,
      "index_result": {
        "status": "success",
        "document_id": 1,
        "title_tokens": 3,
        "content_tokens": 5,
        "terms_added": 5
      },
      "operation": "create"
    },
    {
      "index": 1,
      "status": "failed",
      "document_id": null,
      "error": "Title is required and cannot be empty"
    },
    {
      "index": 2,
      "status": "success",
      "document_id": 3,
      "index_result": {
        "status": "success",
        "document_id": 3,
        "title_tokens": 4,
        "content_tokens": 6,
        "terms_added": 6
      },
      "operation": "create"
    },
    {
      "index": 3,
      "status": "failed",
      "document_id": null,
      "error": "Tags must be an array of strings"
    }
  ]
}
```

**响应示例（全部失败 - 500 Internal Server Error）：**

所有文档都验证失败或索引失败

```json
{
  "status": "failed",
  "total": 3,
  "success_count": 0,
  "failed_count": 3,
  "created_count": 0,
  "updated_count": 0,
  "results": [
    {
      "index": 0,
      "status": "failed",
      "document_id": null,
      "error": "Title is required and cannot be empty"
    },
    {
      "index": 1,
      "status": "failed",
      "document_id": null,
      "error": "Content is required and cannot be empty"
    },
    {
      "index": 2,
      "status": "failed",
      "document_id": null,
      "error": "Title is required and cannot be empty"
    }
  ]
}
```

**响应示例（请求格式错误 - 400 Bad Request）：**

缺少字段、格式错误或超过数量限制

```json
{
  "error": "Missing \"documents\" field in request body"
}
```

```json
{
  "error": "\"documents\" must be an array"
}
```

```json
{
  "error": "Documents array cannot be empty"
}
```

```json
{
  "error": "Maximum import count exceeded. Maximum: 1000, provided: 1500"
}
```

**HTTP 状态码说明：**
| 状态码 | 说明 |
|--------|------|
| `201 Created` | 所有文档都成功导入 |
| `207 Multi-Status` | 部分成功，部分失败（包括验证错误和执行错误） |
| `400 Bad Request` | 请求格式错误或超过导入数量限制 |
| `500 Internal Server Error` | 全部失败或服务器错误 |

**结果字段说明：**

每条结果记录包含以下字段：
- `index`: 文档在原始请求中的索引位置
- `status`: `success` 或 `failed`
- `document_id`: 成功时的文档 ID，失败时为 `null`
- `error`: 失败时的错误信息（成功时不包含）
- `index_result`: 成功时的索引结果（失败时不包含）
- `operation`: `create` 或 `update`（失败时不包含）

**使用示例：**
```bash
# 基本导入
curl -X POST http://127.0.0.1:18089/api/documents/import \
  -H "Content-Type: application/json" \
  -d '{
    "documents": [
      {
        "title": "Python 编程入门",
        "content": "Python 是一种简单易学的编程语言。",
        "doc_type": "tutorial",
        "tags": ["python", "programming"]
      },
      {
        "title": "数据科学实践",
        "content": "数据科学是一门跨学科的领域。",
        "doc_type": "guide",
        "tags": ["data-science", "python"]
      }
    ]
  }'

# 导入并允许覆盖已有文档
curl -X POST http://127.0.0.1:18089/api/documents/import \
  -H "Content-Type: application/json" \
  -d '{
    "documents": [
      {
        "id": 1,
        "title": "更新后的标题",
        "content": "更新后的内容。",
        "doc_type": "updated",
        "tags": ["updated"]
      }
    ],
    "allow_overwrite": true
  }'

# 导入后立即重建索引
curl -X POST http://127.0.0.1:18089/api/documents/import \
  -H "Content-Type: application/json" \
  -d '{
    "documents": [
      {
        "title": "文档1",
        "content": "内容1",
        "tags": ["tag1"]
      },
      {
        "title": "文档2",
        "content": "内容2",
        "tags": ["tag2"]
      }
    ],
    "rebuild_index_after": true
  }'
```

### 搜索接口

**GET** `/api/search`

执行关键词搜索。

**查询参数：**
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| q | string | 是 | 搜索关键词 |
| doc_type | string | 否 | 按文档类型过滤 |
| tags | string | 否 | 按标签过滤，多个标签用逗号分隔 |
| limit | int | 否 | 返回数量限制，默认 100 |
| offset | int | 否 | 分页偏移量，默认 0 |

**响应示例：**
```json
{
  "query": "python",
  "doc_type_filter": "tutorial",
  "tags_filter": ["programming"],
  "total": 5,
  "limit": 100,
  "offset": 0,
  "results": [
    {
      "document_id": 1,
      "title": "Python 编程入门",
      "summary": "...Python 是一种简单易学的编程语言...",
      "doc_type": "tutorial",
      "tags": ["python", "programming", "tutorial"],
      "matching_fields": ["title", "content"],
      "score": 15.32,
      "created_at": "2024-01-01T00:00:00",
      "updated_at": "2024-01-01T00:00:00"
    }
  ]
}
```

### 索引管理

#### 重建索引

**POST** `/api/index/rebuild`

清空现有索引并重新索引所有文档。

**响应示例：**
```json
{
  "status": "success",
  "documents_indexed": 8,
  "total_terms": 150,
  "start_time": "2024-01-01T00:00:00",
  "end_time": "2024-01-01T00:00:05"
}
```

#### 获取统计信息

**GET** `/api/stats`

获取索引和搜索统计信息，同时包含最近的快照和最近一次重建索引的结果。

**新增字段说明：**
- `latest_snapshot`: 最近一次的统计快照（如果没有快照则为 `null`）
- `last_rebuild`: 最近一次重建索引的结果摘要（如果没有重建过则为 `null`）

**响应示例（有数据场景）：**
```json
{
  "total_documents": 8,
  "total_terms": 150,
  "total_index_entries": 300,
  "pending_jobs": 0,
  "running_jobs": 0,
  "field_weights": {
    "title": 3.0,
    "content": 1.0
  },
  "recent_jobs": [
    {
      "id": 1,
      "job_type": "rebuild",
      "status": "completed",
      "document_id": null,
      "message": "Successfully rebuilt index: 8 documents, 150 terms",
      "started_at": "2024-01-01T10:00:00",
      "completed_at": "2024-01-01T10:00:05",
      "created_at": "2024-01-01T10:00:00",
      "updated_at": "2024-01-01T10:00:05"
    }
  ],
  "latest_snapshot": {
    "id": 1,
    "total_documents": 8,
    "total_terms": 150,
    "total_index_entries": 300,
    "last_rebuild": {
      "status": "completed",
      "documents_indexed": 8,
      "total_terms": 150,
      "started_at": "2024-01-01T10:00:00",
      "completed_at": "2024-01-01T10:00:05",
      "error_message": null
    },
    "trigger": {
      "operation": "rebuild",
      "details": {
        "status": "success",
        "documents_indexed": 8,
        "total_terms": 150
      }
    },
    "created_at": "2024-01-01T10:00:05",
    "updated_at": "2024-01-01T10:00:05"
  },
  "last_rebuild": {
    "job_id": 1,
    "status": "completed",
    "started_at": "2024-01-01T10:00:00",
    "completed_at": "2024-01-01T10:00:05",
    "message": "Successfully rebuilt index: 8 documents, 150 terms",
    "document_id": null
  }
}
```

**响应示例（无数据场景 - 空数据库）：**
```json
{
  "total_documents": 0,
  "total_terms": 0,
  "total_index_entries": 0,
  "pending_jobs": 0,
  "running_jobs": 0,
  "field_weights": {
    "title": 3.0,
    "content": 1.0
  },
  "recent_jobs": [],
  "latest_snapshot": null,
  "last_rebuild": null
}
```

**兼容性说明：**
- 原有字段（`total_documents`、`total_terms`、`total_index_entries`、`pending_jobs`、`running_jobs`、`field_weights`、`recent_jobs`）完全保留，与现有代码 100% 兼容
- 新增的 `latest_snapshot` 和 `last_rebuild` 字段在无数据时返回 `null`，确保 API 消费者可以安全访问

## 搜索算法说明

### 1. 分词策略

本系统采用以下分词策略：

- **英文分词**：按空格和标点分割，过滤停用词，支持最小词长过滤
- **中文分词**：按单个字符拆分（预留集成 jieba 等专业分词库的接口）
- **标准化**：所有词项转换为小写
- **停用词过滤**：自动过滤常见停用词（the, a, an, is, are 等）

### 2. 倒排索引结构

系统构建的倒排索引包含以下信息：

- **词项表 (SearchTerm)**：存储唯一词项及其统计信息
  - `term`: 词项文本
  - `document_count`: 包含该词项的文档数
  - `total_occurrences`: 该词项在所有文档中的总出现次数

- **倒排索引表 (InvertedIndex)**：存储词项在文档中的具体信息
  - `term_id`: 词项 ID
  - `document_id`: 文档 ID
  - `field_type`: 字段类型（'title' 或 'content'）
  - `occurrences`: 该词项在该字段中的出现次数
  - `positions`: 词项在字段中的位置列表（JSON 格式）

### 3. 相关性评分算法

系统使用改进的 TF-IDF 算法计算文档相关性分数：

#### 评分公式

```
score = Σ ( (tf * field_weight) * idf ) for each matching term
```

其中：

- **TF (Term Frequency)**: 词项频率，即词项在文档中出现的次数
  ```
  tf = occurrences
  ```

- **Field Weight**: 字段权重
  - 标题权重：3.0（标题中的词项更重要）
  - 正文权重：1.0
  ```
  field_weight = 3.0 (title) or 1.0 (content)
  ```

- **IDF (Inverse Document Frequency)**: 逆文档频率，衡量词项的稀有程度
  ```
  idf = log(total_documents / document_count)
  ```
  - 词项越稀有（document_count 越小），IDF 值越大
  - 词项越常见（document_count 越大），IDF 值越小

#### 评分示例

假设有以下文档：

**文档 1：**
- 标题："Python Python 编程"
- 正文："Python 是一种编程语言。Python 很流行。"

**文档 2：**
- 标题："数据科学入门"
- 正文："数据科学使用 Python 进行分析。"

搜索关键词 "python"：

- **总文档数** = 2

**文档 1 评分：**
- 标题中出现 2 次：`2 * 3.0 = 6.0`
- 正文中出现 2 次：`2 * 1.0 = 2.0`
- 词频总和：`6.0 + 2.0 = 8.0`
- 包含 'python' 的文档数 = 2
- IDF = `log(2/2) = 0`
- 分数 = `8.0 * 0 = 0`（如果只有两个文档都包含该词项）

**实际场景：**
如果有 100 个文档，其中 10 个包含 'python'：
- IDF = `log(100/10) = log(10) ≈ 2.30`
- 文档 1 分数 = `8.0 * 2.30 ≈ 18.4`

### 4. 排序策略

搜索结果按以下规则排序：

1. **主要排序**：按相关性分数降序排列
2. **次要排序**：分数相同时按创建时间降序排列（最新文档优先）

### 5. 过滤策略

系统支持两种过滤方式：

#### 文档类型过滤 (doc_type)
- 精确匹配文档的 `doc_type` 字段
- 用于区分不同类型的文档（教程、指南、文章等）

#### 标签过滤 (tags)
- 文档的 `tags` 字段以逗号分隔存储
- 搜索时检查文档是否包含所有查询标签
- 支持多标签交集过滤

## 测试

### 运行测试

```bash
pytest
```

### 测试覆盖

- **分词器测试**：
  - 基本分词功能
  - 最小词长过滤
  - 中文分词
  - 停用词过滤
  - 同义词扩展
  - 词频计算

- **索引器测试**：
  - 文档索引
  - 索引更新
  - 索引删除
  - 索引重建
  - 索引统计
  - 字段类型索引

- **检索器测试**：
  - 基本搜索
  - 搜索排序
  - 文档类型过滤
  - 标签过滤
  - 搜索分页
  - 结果摘要生成
  - 匹配字段识别

- **API 测试**：
  - 文档 CRUD 接口
  - 搜索接口
  - 索引管理接口
  - 统计信息接口
  - 健康检查接口

## 架构设计

### 核心组件

#### 1. 分词器 (Tokenizer)

**职责**：将文本转换为词项序列

**接口定义**：
```python
class Tokenizer(ABC):
    def tokenize(self, text: str) -> List[Tuple[str, int]]
    def filter_stop_words(self, tokens: List[Tuple[str, int]]) -> List[Tuple[str, int]]
    def expand_synonyms(self, tokens: List[Tuple[str, int]]) -> List[Tuple[str, int]]
    def normalize(self, text: str) -> str
```

**实现类**：
- `SimpleTokenizer`：简单分词器，支持中英文混合
- `ChineseTokenizer`：中文分词器（预留接口，可集成 jieba）

**扩展点**：
- 可替换为专业分词库（jieba, pkuseg 等）
- 可添加自定义停用词
- 可配置同义词词典

#### 2. 索引器 (Indexer)

**职责**：构建和维护倒排索引

**接口定义**：
```python
class Indexer(ABC):
    def index_document(self, document: SearchDocument) -> Dict[str, Any]
    def update_index(self, document: SearchDocument) -> Dict[str, Any]
    def remove_from_index(self, document_id: int) -> Dict[str, Any]
    def rebuild_index(self) -> Dict[str, Any]
```

**实现类**：
- `SimpleIndexer`：简单索引器实现

**核心流程**：
1. 对标题和正文分别分词
2. 计算词项频率和位置
3. 创建或更新词项记录
4. 创建倒排索引条目
5. 更新词项统计信息

**扩展点**：
- 批量索引优化
- 异步索引队列
- 索引分片
- 索引压缩
- 权限索引

#### 3. 检索器 (Searcher)

**职责**：执行搜索并返回相关结果

**接口定义**：
```python
class Searcher(ABC):
    def search(self, query: str, doc_type: Optional[str] = None, 
               tags: Optional[List[str]] = None, limit: int = 100, 
               offset: int = 0) -> Dict[str, Any]
    def score_document(self, document_id: int, query_tokens: List[str]) -> float
```

**实现类**：
- `SimpleSearcher`：简单检索器实现

**核心流程**：
1. 对查询词进行分词
2. 查找包含这些词项的文档
3. 计算每个文档的相关性分数
4. 应用过滤条件
5. 按分数排序
6. 生成搜索结果（摘要、匹配字段等）
7. 应用分页

**扩展点**：
- 搜索高亮
- 同义词扩展搜索
- 权限过滤
- 短语搜索
- 模糊搜索
- 自定义排序

### 数据模型设计

#### SearchDocument（搜索文档）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | Integer | 主键 |
| title | String(255) | 文档标题 |
| content | Text | 文档正文 |
| doc_type | String(50) | 文档类型 |
| tags | Text | 标签（逗号分隔） |
| created_at | DateTime | 创建时间 |
| updated_at | DateTime | 更新时间 |

#### SearchTerm（搜索词项）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | Integer | 主键 |
| term | String(255) | 词项文本（唯一） |
| document_count | Integer | 包含该词项的文档数 |
| total_occurrences | Integer | 总出现次数 |
| created_at | DateTime | 创建时间 |
| updated_at | DateTime | 更新时间 |

#### InvertedIndex（倒排索引）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | Integer | 主键 |
| term_id | Integer | 词项 ID（外键） |
| document_id | Integer | 文档 ID（外键） |
| field_type | String(20) | 字段类型（title/content） |
| occurrences | Integer | 出现次数 |
| positions | Text | 位置列表（JSON） |
| created_at | DateTime | 创建时间 |
| updated_at | DateTime | 更新时间 |

**唯一约束**：`(term_id, document_id, field_type)`

#### IndexJob（索引任务）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | Integer | 主键 |
| job_type | String(50) | 任务类型（rebuild/update/delete） |
| status | String(20) | 状态（pending/running/completed/failed） |
| document_id | Integer | 关联文档 ID（可选） |
| message | Text | 消息 |
| started_at | DateTime | 开始时间 |
| completed_at | DateTime | 完成时间 |
| created_at | DateTime | 创建时间 |
| updated_at | DateTime | 更新时间 |

## 使用示例

### 1. 启动服务

```bash
python run.py
```

### 2. 添加文档

```bash
curl -X POST http://127.0.0.1:18089/api/documents \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Python 编程入门",
    "content": "Python 是一种简单易学的编程语言，广泛用于数据科学、Web 开发等领域。",
    "doc_type": "tutorial",
    "tags": ["python", "programming", "beginner"]
  }'
```

### 3. 搜索文档

```bash
# 基本搜索
curl "http://127.0.0.1:18089/api/search?q=python"

# 带过滤条件的搜索
curl "http://127.0.0.1:18089/api/search?q=python&doc_type=tutorial&tags=programming"

# 分页搜索
curl "http://127.0.0.1:18089/api/search?q=python&limit=10&offset=0"
```

### 4. 重建索引

```bash
curl -X POST http://127.0.0.1:18089/api/index/rebuild
```

### 5. 获取统计信息

```bash
curl http://127.0.0.1:18089/api/stats
```

## 扩展指南

### 1. 集成专业中文分词器

修改 `app/services/tokenizer.py` 中的 `ChineseTokenizer` 类：

```python
class ChineseTokenizer(Tokenizer):
    def __init__(self, stop_words=None, synonyms=None, use_jieba=True):
        super().__init__(stop_words, synonyms)
        self.use_jieba = use_jieba
        
    def tokenize(self, text):
        if self.use_jieba:
            import jieba
            # 使用 jieba 分词
            words = jieba.lcut(text)
            # 处理位置信息...
        else:
            # 使用简单分词
            pass
```

然后在应用中替换默认分词器：

```python
# 在 app/__init__.py 或配置文件中
from app.services.tokenizer import ChineseTokenizer

# 创建自定义分词器
chinese_tokenizer = ChineseTokenizer(use_jieba=True)

# 替换默认分词器
default_tokenizer = chinese_tokenizer
```

### 2. 添加搜索高亮功能

扩展 `SimpleSearcher` 类，添加高亮方法：

```python
class SimpleSearcher(Searcher):
    # ... 现有代码 ...
    
    def highlight_text(self, text: str, query_tokens: List[str], 
                       tag_start: str = '<mark>', 
                       tag_end: str = '</mark>') -> str:
        """
        高亮搜索词项
        """
        result = text
        for token in query_tokens:
            # 简单实现：替换所有匹配项
            # 实际需要考虑大小写、分词边界等
            result = result.replace(
                token, 
                f'{tag_start}{token}{tag_end}'
            )
        return result
```

### 3. 添加同义词扩展

在创建分词器时传入同义词映射：

```python
from app.services.tokenizer import SimpleTokenizer

synonyms = {
    'python': '蛇',  # 示例：python 的同义词
    '编程': 'coding',
    '人工智能': 'ai'
}

tokenizer = SimpleTokenizer(synonyms=synonyms)
```

### 4. 添加权限过滤

扩展搜索器，在应用过滤条件时加入权限检查：

```python
class PermissionedSearcher(SimpleSearcher):
    def __init__(self, tokenizer=None, session=None, user_permissions=None):
        super().__init__(tokenizer, session)
        self.user_permissions = user_permissions or []
    
    def _apply_permission_filter(self, doc_scores: List[Tuple[int, float]]) -> List[Tuple[int, float]]:
        """
        应用权限过滤
        """
        filtered = []
        for doc_id, score in doc_scores:
            doc = SearchDocument.query.get(doc_id)
            # 检查用户是否有访问权限
            if self._has_permission(doc):
                filtered.append((doc_id, score))
        return filtered
    
    def _has_permission(self, doc: SearchDocument) -> bool:
        """
        检查权限
        """
        # 实现权限检查逻辑
        # 例如：检查文档标签是否在用户权限中
        if not self.user_permissions:
            return True
        
        doc_tags = set(doc.tags.split(',')) if doc.tags else set()
        return bool(doc_tags & set(self.user_permissions))
    
    # 重写 search 方法，加入权限过滤
    def search(self, query: str, doc_type: Optional[str] = None, 
               tags: Optional[List[str]] = None, limit: int = 100, 
               offset: int = 0) -> Dict[str, Any]:
        # ... 原有代码 ...
        
        # 应用权限过滤
        filtered_docs = self._apply_permission_filter(filtered_docs)
        
        # ... 剩余代码 ...
```

## 性能优化建议

### 1. 数据库层面

- **添加索引**：已在关键字段添加索引
- **查询优化**：使用批量查询减少数据库往返
- **连接池**：配置数据库连接池

### 2. 分词层面

- **缓存词项**：对于频繁查询的词项进行缓存
- **预分词**：对于静态内容可以预分词存储

### 3. 索引层面

- **批量索引**：对于大量文档，使用批量插入
- **异步索引**：使用消息队列处理索引任务
- **定期优化**：定期重建索引，清理碎片化

### 4. 搜索层面

- **结果缓存**：缓存热门查询的结果
- **分页优化**：合理设置 limit，避免返回过多结果
- **字段权重**：根据业务需求调整字段权重

## 常见问题

### Q1: 如何处理中文分词？

A1: 当前实现使用简单的按字符拆分。如需更专业的中文分词，可以集成 jieba 或其他分词库。参考"扩展指南"中的示例。

### Q2: 搜索结果排序逻辑是什么？

A2: 搜索结果按相关性分数降序排列。分数基于 TF-IDF 算法，并考虑字段权重（标题权重 3.0，正文权重 1.0）。

### Q3: 如何添加自定义停用词？

A3: 在创建分词器时传入自定义停用词列表：

```python
from app.services.tokenizer import SimpleTokenizer

custom_stop_words = ['自定义词1', '自定义词2']
tokenizer = SimpleTokenizer(stop_words=custom_stop_words)
```

### Q4: 支持哪些过滤条件？

A4: 目前支持两种过滤条件：
- `doc_type`: 按文档类型精确过滤
- `tags`: 按标签交集过滤（文档必须包含所有查询标签）

### Q5: 如何扩展到更大规模？

A5: 对于更大规模的应用，可以考虑：
1. 使用更专业的搜索引擎（Elasticsearch, Solr）
2. 实现分布式索引
3. 添加缓存层
4. 使用异步队列处理索引任务

## 许可证

本项目仅供学习和参考使用。

## 贡献

欢迎提交 Issue 和 Pull Request。

---

## 配置项说明

### 基础配置

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `IMPORT_MAX_COUNT` | 1000 | 单次导入的最大文档数量 |
| `IMPORT_ALLOW_OVERWRITE` | False | 是否允许导入时覆盖已有文档 |
| `EXPORT_INCLUDE_METADATA` | True | 导出时是否包含元数据 |

### 快照配置

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `SNAPSHOT_KEEP_COUNT` | 100 | 保留的快照数量上限 |
| `SNAPSHOT_DEFAULT_LIMIT` | 10 | 默认查询数量 |
| `SNAPSHOT_MAX_LIMIT` | 100 | 最大查询数量限制 |

## 快照采集时机说明

### 自动触发快照的操作

系统会在以下操作完成后自动触发统计快照采集：

| 操作 | 触发时机 | 操作类型 | 说明 |
|------|----------|----------|------|
| **重建索引** | 调用 `POST /api/index/rebuild` 后 | `rebuild` | 每次重建索引完成后触发 |
| **批量创建文档** | 调用 `POST /api/documents/batch` 且至少有一个成功时 | `batch_create` | 仅当成功数量 > 0 时触发 |
| **批量导入文档** | 调用 `POST /api/documents/import` 且至少有一个成功时 | `batch_import` | 当 `rebuild_index_after=false` 时触发；如果设置了 `rebuild_index_after=true`，则只触发 `rebuild` 类型快照，避免重复采集 |
| **删除文档** | 调用 `DELETE /api/documents/<id>` 成功后 | `delete` | 每次成功删除后触发 |

### 特殊说明

1. **导入后重建索引的场景**：
   - 当导入文档时设置 `rebuild_index_after: true`，导入成功后会自动触发重建索引
   - 此时系统只会触发一次 `rebuild` 类型的快照，不会同时触发 `batch_import` 快照
   - 这样可以避免在短时间内连续采集两次相似的快照

2. **失败操作不触发快照**：
   - 只有当操作成功（或部分成功）时才会触发快照
   - 完全失败的操作不会触发快照

3. **快照采集的容错性**：
   - 快照采集使用 `try-except` 包装，即使快照采集失败也不会影响主要业务流程
   - 这确保了即使快照服务出现问题，文档的创建、索引、删除等核心功能仍然正常工作

## 性能风险说明

### 潜在性能影响

虽然快照采集设计为轻量级操作，但在特定场景下仍可能对性能产生影响：

#### 1. 数据库查询开销

每次快照采集需要执行以下数据库查询：
```python
# count 查询
SearchDocument.query.count()
SearchTerm.query.count()
InvertedIndex.query.count()

# 查询最近的重建任务
IndexJob.query.filter_by(job_type='rebuild').order_by(...).first()
```

**影响**：
- 三个 `COUNT` 查询在数据量大时可能较慢
- 对于 SQLite，`COUNT` 查询需要全表扫描

**风险等级**：中等

#### 2. 频繁操作场景

在以下场景可能会频繁触发快照：
- 大量文档的批量创建（每次成功的批量调用触发一次）
- 大量文档的逐个删除（每次删除触发一次）
- 频繁的重建索引操作

**影响**：
- 短时间内产生大量快照记录
- 增加数据库写入压力
- 快照表快速增长

**风险等级**：中高

#### 3. 数据一致性考量

快照采集的是操作完成后的统计信息：
- 快照中的统计数据可能与实际数据存在微小时间差
- 在高并发场景下，快照可能无法完全反映瞬间的并发操作

**风险等级**：低（统计类数据对实时性要求不高）

### 性能优化建议

#### 1. 限制快照保留数量

配置 `SNAPSHOT_KEEP_COUNT` 限制保留的快照数量：
```python
# config.py
SNAPSHOT_KEEP_COUNT = 100  # 只保留最近的 100 条快照
```

定期清理旧快照（可选手动调用）：
```python
from app.services.snapshot_service import default_snapshot_service

# 清理旧快照，只保留最近的 100 条
deleted_count = default_snapshot_service.cleanup_old_snapshots(keep_count=100)
```

#### 2. 避免高频删除操作

如果需要删除大量文档，建议：
1. 使用批量删除（如需要，可扩展批量删除接口）
2. 删除后手动触发一次重建索引，这样只会产生一条 `rebuild` 类型的快照

#### 3. 数据库优化

对于生产环境：
- 考虑在 `created_at` 和 `trigger_operation` 字段上添加索引（已添加）
- 定期执行 `VACUUM`（SQLite）或优化表操作
- 考虑使用更强大的数据库（PostgreSQL、MySQL 等）

#### 4. 监控和告警

建议监控：
- 快照表的增长速度
- 快照采集的执行时间
- 关键操作（重建索引、批量导入）的频率

### 性能测试参考

在典型场景下的性能表现（基于 SQLite）：

| 场景 | 文档数量 | 快照采集耗时 | 说明 |
|------|----------|--------------|------|
| 空数据库 | 0 | < 1ms | 三个 COUNT 查询 |
| 小数据集 | 100 | 2-5ms | 正常响应 |
| 中等数据集 | 10,000 | 10-30ms | 可接受 |
| 大数据集 | 100,000 | 50-200ms | 建议优化 |

### 最佳实践建议

1. **生产环境建议**：
   - 对于文档数量 > 10,000 的场景，考虑使用更专业的搜索引擎
   - 定期清理旧快照，避免数据表无限增长

2. **开发测试环境**：
   - 快照功能便于追踪测试过程中的数据变化
   - 可以通过查询快照来验证操作是否成功

3. **扩展建议**：
   - 未来可考虑实现异步快照采集（使用消息队列）
   - 可添加快照采集的开关配置
   - 可实现定时自动快照（如每小时、每天）

**注意**：本项目是一个轻量级的搜索索引服务，适合小型应用和学习用途。对于大规模生产环境，建议使用专业的搜索引擎如 Elasticsearch。
