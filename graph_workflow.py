"""
ResumeGraph 简历处理工作流 —— ReAct Agent 决策版

Graph 结构:
    START
      │
      ▼
    collect_resume ──[fail]──→ END
      │ [ok]
      ▼
    resume_llm_parser ──[fail]──→ END
      │ [ok]
      ▼
    resume_scoring ──[fail]──→ END
      │ [ok]
      ▼
    decision_agent (ReAct Agent: 评分决策 + 岗位路由)
      ├── archive   → archive_resume → END
      ├── interview → send_interview → feishu_mapper → ...
      └── normal    →                  feishu_mapper → ...
                                            │
                                            ▼
                                        get_token
                                            │
                                            ▼
                                    batch_create_records
                                            │
                                            ▼
                                           END
"""

import sys
sys.stdout.reconfigure(encoding='utf-8')

from dotenv import load_dotenv
load_dotenv()

from langgraph.graph import StateGraph, START, END

from nodes.collect_resume import collect_resume
from nodes.resume_llm_parser import resume_llm_parser
from nodes.resume_scoring import resume_scoring
from nodes.decision_agent import decision_agent
from nodes.archive_resume import archive_resume
from nodes.send_interview import send_interview
from nodes.feishu_mapper import feishu_mapper
from nodes.batch_create_records import batch_create_records
from nodes.get_tenant_token import get_token

from state import state as State

# =========================
# 固定表格 & 视图
# =========================
FIXED_APP_TOKEN = "DzzEbJiQAazxHGsDdzzcgnO9nog"
FIXED_TABLE_ID = "tbld2eeqa4FQcfLl"
MAIN_VIEW_ID = "vew9FTa7Pu"

# =========================
# Node Wrappers
# =========================

def collect_resume_node(state: State) -> dict:
    """1. 简历收集：文件 → 原始文本"""
    print("1️⃣ 简历收集并解析...")
    result = collect_resume(dict(state))
    if not result.get("collect_success"):
        print("❌ 简历收集失败:", result.get("collect_error"))
    return {
        "resume_text": result.get("resume_text"),
        "collect_success": result.get("collect_success"),
        "collect_error": result.get("collect_error"),
    }


def resume_llm_parser_node(state: State) -> dict:
    """2. LLM 结构化抽取"""
    print("2️⃣ LLM 结构化抽取...")
    result = resume_llm_parser(dict(state))
    if not result.get("resume_llm_parser_success"):
        print("❌ LLM 解析失败")
    return {
        "resume_json": result.get("resume_json"),
        "resume_llm_parser_success": result.get("resume_llm_parser_success"),
    }


def resume_scoring_node(state: State) -> dict:
    """3. 评分"""
    print("3️⃣ 评分中...")
    result = resume_scoring(dict(state))
    if not result.get("score_success"):
        print("❌ 评分失败")
    return {
        "score_json": result.get("score_json"),
        "score_success": result.get("score_success"),
    }


def decision_agent_node(state: State) -> dict:
    """4. ReAct Agent：评分决策 + 岗位路由（合并为一个智能体）"""
    print("4️⃣ ReAct Agent 决策 + 路由中...")
    result = decision_agent(dict(state))
    print(f"   决策: {result.get('decision')} | 岗位: {result.get('matched_job')}")
    return {
        "decision": result.get("decision"),
        "decision_reason": result.get("decision_reason"),
        "matched_job": result.get("matched_job"),
        "matched_view_id": result.get("matched_view_id"),
        "matched_job_reason": result.get("matched_job_reason"),
        "job_router_success": result.get("job_router_success"),
        "agent_trace": result.get("agent_trace", []),
    }

def archive_resume_node(state: State) -> dict:
    """4a. 归档：分数不达标，不入库"""
    print("   📦 归档处理...")
    result = archive_resume(dict(state))
    return {
        "archived": result.get("archived"),
        "archive_reason": result.get("archive_reason"),
    }


def send_interview_node(state: State) -> dict:
    """4b. 发送面试邀请（测试模式）"""
    print("   📨 发送面试邀请...")
    result = send_interview(dict(state))
    return {
        "interview_sent": result.get("interview_sent"),
        "interview_error": result.get("interview_error"),
        "interview_email_body": result.get("interview_email_body"),
    }


def feishu_mapper_node(state: State) -> dict:
    """5. 字段映射 + 生成 records_to_create"""
    print("5️⃣ 字段映射优化...")
    result = feishu_mapper(dict(state))
    feishu_data = result.get("feishu_data", {})
    print(f"   总分: {feishu_data.get('个人总分')}, 岗位: {feishu_data.get('匹配岗位')}, 适配度: {feishu_data.get('岗位适配度')}")
    return {
        "feishu_data": feishu_data,
        "records_to_create": [{"fields": feishu_data}],
    }


def get_token_node(state: State) -> dict:
    """6. 获取飞书 token"""
    print("6️⃣ 获取飞书 token...")
    result = get_token(dict(state))
    return {"tenant_access_token": result.get("tenant_access_token")}


def batch_create_records_node(state: State) -> dict:
    """7. 写入主表"""
    print("7️⃣ 写入主表...")
    result = batch_create_records(dict(state))
    if result.get("batch_create_success"):
        print("🎉 全流程完成")
        print(f"   主表视图: https://vcn08gypx2il.feishu.cn/base/{FIXED_APP_TOKEN}?table={FIXED_TABLE_ID}&view={MAIN_VIEW_ID}")
        view_id = state.get("matched_view_id", "")
        if view_id:
            print(f"   岗位视图: https://vcn08gypx2il.feishu.cn/base/{FIXED_APP_TOKEN}?table={FIXED_TABLE_ID}&view={view_id}")
    else:
        print("❌ 写入失败:", result.get("batch_create_error", "未知错误"))
    return {
        "batch_create_success": result.get("batch_create_success"),
        "batch_create_error": result.get("batch_create_error"),
        "created_records": result.get("created_records"),
    }


# =========================
# Conditional Routing
# =========================

def route_after_collect(state: State) -> str:
    if state.get("collect_success"):
        return "resume_llm_parser"
    return END


def route_after_llm(state: State) -> str:
    if state.get("resume_llm_parser_success"):
        return "resume_scoring"
    return END


def route_after_scoring(state: State) -> str:
    """评分成功 → 进入 ReAct Agent 决策节点"""
    if state.get("score_success"):
        return "decision_agent"
    return END


def route_after_decision(state: State) -> str:
    """Agent 决策路由（决策+岗位匹配已由 ReAct Agent 一并完成）:
    - archive   → 归档，直接结束
    - interview → 先发邀请 → 入库
    - normal    → 直接入库
    """
    decision = state.get("decision", "normal")
    if decision == "archive":
        return "archive_resume"
    elif decision == "interview":
        return "send_interview"
    else:
        return "feishu_mapper"


# =========================
# Build Graph
# =========================

def build_graph():
    graph = StateGraph(State)

    # 注册节点
    graph.add_node("collect_resume", collect_resume_node)
    graph.add_node("resume_llm_parser", resume_llm_parser_node)
    graph.add_node("resume_scoring", resume_scoring_node)
    graph.add_node("decision_agent", decision_agent_node)
    graph.add_node("archive_resume", archive_resume_node)
    graph.add_node("send_interview", send_interview_node)
    graph.add_node("feishu_mapper", feishu_mapper_node)
    graph.add_node("get_token", get_token_node)
    graph.add_node("batch_create_records", batch_create_records_node)

    # 连线
    graph.add_edge(START, "collect_resume")

    graph.add_conditional_edges("collect_resume", route_after_collect, {
        "resume_llm_parser": "resume_llm_parser",
        END: END,
    })

    graph.add_conditional_edges("resume_llm_parser", route_after_llm, {
        "resume_scoring": "resume_scoring",
        END: END,
    })

    graph.add_conditional_edges("resume_scoring", route_after_scoring, {
        "decision_agent": "decision_agent",
        END: END,
    })

    # ReAct Agent 决策 → 三分支
    graph.add_conditional_edges("decision_agent", route_after_decision, {
        "archive_resume": "archive_resume",
        "send_interview": "send_interview",
        "feishu_mapper": "feishu_mapper",
    })

    graph.add_edge("archive_resume", END)

    # interview → 直接入库（岗位匹配已由 Agent 完成）
    graph.add_edge("send_interview", "feishu_mapper")

    graph.add_edge("feishu_mapper", "get_token")
    graph.add_edge("get_token", "batch_create_records")
    graph.add_edge("batch_create_records", END)

    return graph.compile()


# =========================
# Entry Point
# =========================

def run_workflow():
    app = build_graph()

    file_path = input("📄 拖拽简历文件（PDF/DOCX）到此处，或直接回车使用测试文本：").strip().strip('"').strip("'")

    initial_state = {
        "app_token": FIXED_APP_TOKEN,
        "table_id": FIXED_TABLE_ID,
        "view_id": MAIN_VIEW_ID,
    }

    if file_path:
        initial_state["resume_file_path"] = file_path
    else:
        initial_state["resume_text"] = """
        张三
        手机号：13800138000
        微信：zhangsan_dev
        邮箱：zhangsan@example.com
        1999年毕业于清华大学计算机系
        Python工程师
        3年腾讯后端开发经验
        熟悉Python、LangChain、MySQL、Docker、Redis、FastAPI
        拥有CET-6、软考证书
        """

    print("🚀 开始简历处理流程（LangGraph 多岗位版 + Agent 决策）")
    print("=" * 50)

    final_state = app.invoke(initial_state)

    print("=" * 50)
    print("流程结束")
    if final_state.get("archived"):
        print(f"结果: 简历已归档 — {final_state.get('archive_reason')}")
    elif final_state.get("interview_sent"):
        print(f"结果: 已发送面试邀请")
    elif final_state.get("batch_create_success"):
        print(f"结果: 已入库 — {final_state.get('matched_job', '')}")
    return final_state


if __name__ == "__main__":
    run_workflow()
