# ResumeGraph

基于 LangGraph + DeepSeek 的智能简历筛选系统。全流程自动化：简历解析 → 多维评分 → ReAct Agent 决策 → 岗位路由 → 入库/归档/面试邀请。

## 系统架构

```
                          ┌─────────────────────────┐
  PDF / DOCX              │    Streamlit Web UI      │
     │                    │  ┌─────────┬──────────┐  │
     ▼                    │  │ 用户端   │ 管理端    │  │
  collect_resume          │  │ 上传简历 │ 筛选/详情 │  │
     │                    │  └─────────┴──────────┘  │
     ▼                    └─────────────────────────┘
  resume_llm_parser (结构化提取)
     │
     ▼
  resume_scoring (四维评分: 教育/经历/技能/综合)
     │
     ▼
 ┌─────────────────────────┐
 │  decision_agent         │  ← ReAct Agent
 │  ┌───────────────────┐  │     Tool Calling:
 │  │ Thought           │  │     - get_all_jobs
 │  │   → Tool Call     │──┼───  - get_job_requirements
 │  │   → Observation   │  │
 │  │   → Final Decision│  │
 │  └───────────────────┘  │
 └───────┬─────────────────┘
         │
    ┌────┼────┬──────────┐
    ▼    ▼    ▼          ▼
 archive  send_interview  │
  END      ▼              │
        feishu_mapper     │
           │              │
        get_token         │
           │              │
    batch_create_records  │
           │              │
          END ◄───────────┘
```

## 功能

| 功能 | 说明 |
|------|------|
| 简历解析 | 支持 PDF / DOCX，自动提取文本、结构化字段 |
| 多维评分 | 教育背景(25) + 工作经历(30) + 技能证书(20) + 综合能力(25) |
| ReAct Agent 决策 | LLM 自主调用工具查询岗位 → 决策归档/入库/面试 + 岗位匹配 |
| 多岗位路由 | 5 个岗位 JD 作为知识库，技能等价匹配，自动路由到对应视图 |
| Agent 可观测性 | 全链路 trace 记录（Thought → Tool Call → Observation → Decision），Web 端可视化 |
| 异步批处理 | asyncio + Semaphore 并发控制，支持批量处理 |
| Web UI | 用户端（上传/查看结果）+ 管理端（筛选/统计/详情/Agent 日志） |
| 飞书集成 | 结果写入飞书多维表格，按岗位视图自动分类 |

## 技术栈

- **工作流编排**: LangGraph StateGraph（9 节点，5 条条件路由）
- **LLM**: DeepSeek API（OpenAI 兼容）
- **异步并发**: asyncio + Semaphore
- **Web UI**: Streamlit
- **数据存储**: 飞书多维表格 (Bitable) + Open API
- **文档解析**: PyPDF2 + python-docx
- **Agent 模式**: ReAct (Reasoning + Acting) + Tool Calling

## 项目结构

```
E:\Langchain\
├── graph_workflow.py      # LangGraph 状态图定义（主流程编排）
├── state.py               # 状态 TypedDict 定义
├── web_ui.py              # Streamlit Web UI（用户端 + 管理端）
├── batch_process.py       # 异步批量处理 CLI 工具
├── resume_parser.py       # PDF/DOCX 解析器
├── config/
│   └── scoring_rules.json # 评分权重配置
├── nodes/
│   ├── collect_resume.py       # 节点1: 文件采集
│   ├── resume_llm_parser.py    # 节点2: LLM结构化提取
│   ├── resume_scoring.py       # 节点3: 多维评分
│   ├── decision_agent.py       # 节点4: ReAct Agent 决策+路由
│   ├── archive_resume.py       # 节点4a: 归档
│   ├── send_interview.py       # 节点4b: 面试邀请
│   ├── feishu_mapper.py        # 节点5: 字段映射
│   ├── get_tenant_token.py     # 节点6: 飞书Token
│   └── batch_create_records.py # 节点7: 写入飞书
├── jobs/                  # 岗位 JD（Agent 知识库）
│   ├── backend_engineer.json
│   ├── ai_engineer.json
│   ├── frontend_engineer.json
│   ├── data_analyst.json
│   └── product_manager.json
└── traces/               # Agent 决策日志（运行时生成）
```

## 快速开始

### 安装依赖

```bash
pip install langgraph streamlit openai PyPDF2 python-docx requests python-dotenv
```

### 配置

创建 `.env` 文件：

```env
DEEPSEEK_API_KEY=sk-your-key-here
```

### 启动 Web UI

```bash
streamlit run web_ui.py
```

用户模式：上传简历 → 自动处理 → 查看评分与结果
管理模式：筛选/统计/查看所有记录，含 Agent 决策日志

### 命令行单份处理

```bash
python graph_workflow.py
# 拖拽简历文件路径，或回车使用内置测试数据
```

### 批量处理

```bash
# 处理目录下所有 PDF/DOCX
python batch_process.py "D:/resumes/"

# 指定并发数（默认 5）
python batch_process.py "D:/resumes/" -c 10

# 指定文件列表
python batch_process.py a.pdf b.pdf c.docx
```

## Agent 工作流详解

```
1. collect_resume      读取文件 → 提取原始文本
2. resume_llm_parser   DeepSeek 提取姓名/学历/技能/工作经历等结构化字段
3. resume_scoring      四维打分（教育25 + 工作30 + 技能20 + 综合25）
4. decision_agent      ★ ReAct Agent 核心节点
     ├─ Thought:      "需要了解有哪些岗位"
     ├─ Tool Call:    get_all_jobs()
     ├─ Observation:  5个岗位概览返回
     ├─ Thought:      "候选人有Python+SQL, 看下后端工程师的详细要求"
     ├─ Tool Call:    get_job_requirements("后端工程师")
     ├─ Observation:  后端JD详情返回
     └─ Decision:     {"decision":"interview", "matched_job":"后端工程师"}
     ├── archive:     分数<60 → archive_resume → END
     ├── interview:   分数>=85 → send_interview → feishu_mapper → 入库
     └── normal:      60-84 → feishu_mapper → 入库
5. feishu_mapper      字段映射 + 岗位适配度标签
6. get_token          获取飞书 tenant_access_token
7. batch_create_records 写入飞书多维表格
```

## 岗位体系

| 岗位 | 核心技能 | 视图 ID |
|------|---------|---------|
| 后端工程师 | Python, SQL, FastAPI, Redis, Docker | veweAqnoIT |
| AI工程师 | Python, LangChain, PyTorch, RAG, LLM | vewoApvNqS |
| 前端工程师 | JavaScript, HTML, CSS, React, Vue | vewDRDbXaV |
| 数据分析师 | SQL, Python, Excel | vewu37PluQ |
| 产品经理 | Axure, PRD, 需求分析 | vewqCAJSXk |

Agent 匹配时启用技能等价规则：MySQL/PostgreSQL ≡ SQL，SpringBoot ≡ Java后端生态，Vue/React ≡ 前端框架。

## 飞书表结构

主表 `tbld2eeqa4FQcfLl` 包含以下字段：

姓名、手机号、微信、邮箱、学历、毕业时间、技能特长、匹配岗位、个人总分、
教育背景(25分)、工作经历(30分)、技能与证书(20分)、个人综合能力(25分)、
岗位适配度、简历链接、学习经历、工作经历

视图按「匹配岗位」字段过滤，实现一份表多视图展示。
