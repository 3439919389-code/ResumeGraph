# state.py
from typing import TypedDict, List, Optional, Dict, Any


class state(TypedDict):

    # =====================
    # 飞书基础信息
    # =====================
    tenant_access_token: Optional[str]
    app_token: Optional[str]
    table_id: Optional[str]
    app_url: Optional[str]
    view_id: Optional[str]
    record_id: Optional[str]

    field_ids: List[str]
    new_fields: List[str]
    field_names: Optional[List[str]]

    # =====================
    # 工作流输入
    # =====================
    table_name: Optional[str]
    resume_text: Optional[str]
    resume_link: Optional[str]

    # =====================
    # LLM输出（核心新增）
    # =====================
    resume_json: Optional[Dict[str, Any]]
    score_json: Optional[Dict[str, Any]]
    feishu_fields: Optional[Dict[str, Any]]

    # =====================
    # 多岗位系统（扩展）
    # =====================
    matched_job: Optional[str]
    matched_view_id: Optional[str]
    matched_job_reason: Optional[str]
    job_router_success: Optional[bool]
    job_router_error: Optional[str]
    matched_jobs: Optional[List[str]]
    multi_score: Optional[Dict[str, Any]]

    # =====================
    # Agent 决策
    # =====================
    decision: Optional[str]
    decision_reason: Optional[str]
    archived: Optional[bool]
    archive_reason: Optional[str]
    interview_sent: Optional[bool]
    interview_error: Optional[str]
    interview_email_body: Optional[str]
    agent_trace: Optional[List[Dict[str, Any]]]

    # =====================
    # 状态控制（必须）
    # =====================
    collect_success: Optional[bool]
    collect_error: Optional[str]
    resume_file_path: Optional[str]
    resume_file_bytes: Optional[bytes]
    resume_filename: Optional[str]

    resume_llm_parser_success: Optional[bool]
    score_success: Optional[bool]
    feishu_write_success: Optional[bool]

    batch_create_success: Optional[bool]
    batch_create_error: Optional[dict]
    created_record_ids: Optional[List[str]]
    created_records: Optional[List[dict]]
    records_to_create: Optional[List[dict]]
    feishu_data: Optional[Dict[str, Any]]

    list_records_success: Optional[bool]
    list_records_error: Optional[dict]

    batch_delete_success: Optional[bool]

    filter: Optional[dict]
    sort: Optional[List[dict]]

    state = {
    "tenant_access_token": None,
    "app_token": None,
    "table_id": None,
    "app_url": None,
    "view_id": None,
    "record_id": None,

    "field_ids": [],
    "new_fields": [],

    # =====================
    # 新增核心字段
    # =====================
    "resume_text": None,
    "resume_link": None,

    "resume_json": None,
    "score_json": None,
    "feishu_fields": None,

    "matched_job": None,
    "matched_view_id": None,
    "matched_job_reason": None,
    "job_router_success": None,
    "job_router_error": None,
    "matched_jobs": [],
    "multi_score": {},

    # =====================
    # 状态
    # =====================
    "decision": None,
    "decision_reason": None,
    "archived": None,
    "archive_reason": None,
    "interview_sent": None,
    "interview_error": None,
    "interview_email_body": None,
    "agent_trace": [],

    "collect_success": None,
    "collect_error": None,
    "resume_file_path": None,
    "resume_file_bytes": None,
    "resume_filename": None,

    "resume_llm_parser_success": None,
    "score_success": None,
    "feishu_write_success": None,

    "batch_create_success": None,
    "batch_create_error": None,
    "created_record_ids": [],
    "created_records": [],
    "records_to_create": [],
    "feishu_data": {},

    "list_records_success": None,
    "list_records_error": None,
    "batch_delete_success": None,

    "filter": None,
    "sort": None
}