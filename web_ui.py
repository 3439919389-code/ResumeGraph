"""
ResumeGraph Web UI — 用户端 & 管理端

用户端：上传简历 → 自动处理 → 查看结果
管理端：查看所有入库/归档简历，筛选分析

启动: streamlit run web_ui.py
"""

import sys
sys.stdout.reconfigure(encoding='utf-8')

import json
import os
import time
import streamlit as st
import requests
import pandas as pd

from dotenv import load_dotenv
load_dotenv()

from graph_workflow import build_graph, FIXED_APP_TOKEN, FIXED_TABLE_ID, MAIN_VIEW_ID
from nodes.get_tenant_token import get_token
from nodes.decision_agent import JOB_VIEW_MAP
import glob as _glob

# =========================
# Page Config
# =========================
st.set_page_config(
    page_title="ResumeGraph",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
)

# =========================
# Sidebar — 模式选择
# =========================
with st.sidebar:
    st.title("📄 ResumeGraph")
    st.markdown("---")

    mode = st.radio(
        "选择模式",
        ["👤 用户端", "🔧 管理端"],
        label_visibility="collapsed",
    )

    st.markdown("---")
    if mode == "👤 用户端":
        st.caption("上传简历，自动解析评分入库")
    else:
        st.caption("查看和管理所有简历记录")

    st.markdown("---")
    st.caption(f"表: `{FIXED_TABLE_ID[:8]}...`")


# =========================
# 共享函数
# =========================

@st.cache_data(ttl=30)
def fetch_records():
    """从飞书表格拉取全部记录"""
    token_state = get_token({})
    token = token_state.get("tenant_access_token")
    if not token:
        return []

    all_records = []
    page_token = None

    while True:
        url = f"https://open.feishu.cn/open-apis/bitable/v1/apps/{FIXED_APP_TOKEN}/tables/{FIXED_TABLE_ID}/records"
        params = {"page_size": 500}
        if page_token:
            params["page_token"] = page_token

        headers = {"Authorization": f"Bearer {token}"}
        resp = requests.get(url, headers=headers, params=params).json()

        if resp.get("code") != 0:
            break

        for item in resp.get("data", {}).get("items", []):
            fields = item.get("fields", {})
            fields["_record_id"] = item.get("record_id")
            all_records.append(fields)

        if resp.get("data", {}).get("has_more"):
            page_token = resp["data"]["page_token"]
        else:
            break

    return all_records


# =========================
# 用户端
# =========================
if mode == "👤 用户端":
    st.title("📤 上传简历")
    st.markdown("支持 PDF / DOCX 格式，自动解析并匹配岗位")

    uploaded_file = st.file_uploader(
        "拖拽或点击上传简历文件",
        type=["pdf", "docx"],
        help="仅支持 PDF 和 DOCX 格式",
    )

    if uploaded_file:
        col1, col2 = st.columns([2, 1])

        with col1:
            st.info(f"📄 {uploaded_file.name} ({uploaded_file.size / 1024:.0f} KB)")

        with col2:
            process_btn = st.button(
                "🚀 开始处理",
                type="primary",
                use_container_width=True,
            )

        if process_btn:
            with st.status("处理中...", expanded=True) as status_container:
                st.write("🔍 解析简历文件...")
                t0 = time.time()

                app = build_graph()
                state = app.invoke({
                    "app_token": FIXED_APP_TOKEN,
                    "table_id": FIXED_TABLE_ID,
                    "resume_file_bytes": uploaded_file.read(),
                    "resume_filename": uploaded_file.name,
                })

                elapsed = time.time() - t0

                # 判断结果
                score_json = state.get("score_json", {})
                total = score_json.get("总分", 0)
                decision = state.get("decision", "")
                archived = state.get("archived")
                interview_sent = state.get("interview_sent")
                matched_job = state.get("matched_job", "-")
                written = state.get("batch_create_success")

                if archived:
                    status_container.update(label="处理完成 — 已归档", state="error")
                elif interview_sent and written:
                    status_container.update(label="处理完成 — 已发送面试邀请", state="complete")
                elif written:
                    status_container.update(label="处理完成 — 已入库", state="complete")
                elif state.get("collect_error"):
                    status_container.update(label="处理失败 — 文件解析错误", state="error")
                else:
                    status_container.update(label="处理完成", state="complete")

            # 结果卡片
            st.markdown("---")
            st.subheader("📊 处理结果")

            c1, c2, c3, c4 = st.columns(4)
            c1.metric("总分", f"{total} / 100")
            c2.metric("岗位", matched_job or "未匹配")
            c3.metric("适配度", state.get("feishu_data", {}).get("岗位适配度", "-"))
            c4.metric("耗时", f"{elapsed:.1f}s")

            # 决策信息
            if archived:
                st.warning(f"📦 {state.get('archive_reason', '分数不达标，已归档')}")
            elif interview_sent:
                st.success("📨 面试邀请已生成（测试模式）")
                with st.expander("📧 查看面试邮件"):
                    st.text(state.get("interview_email_body", "无"))
            elif written:
                st.success(f"✅ 简历已入库 → {matched_job}")
                st.caption(
                    f"[打开表格](https://vcn08gypx2il.feishu.cn/base/{FIXED_APP_TOKEN}?table={FIXED_TABLE_ID})"
                )

            # 详细信息
            with st.expander("🔍 查看解析详情"):
                resume_json = state.get("resume_json", {})
                if resume_json:
                    st.json(resume_json)


# =========================
# 管理端
# =========================
else:
    st.title("🔧 简历管理")
    st.markdown("查看、筛选和管理所有入库/归档简历")

    records = fetch_records()

    if not records:
        st.info("暂无记录，请先上传简历")
    else:
        # =========================
        # 筛选栏
        # =========================
        st.markdown("### 🔍 筛选条件")

        f1, f2, f3 = st.columns(3)

        with f1:
            jobs = ["全部"] + sorted(set(
                r.get("匹配岗位", "") for r in records if r.get("匹配岗位")
            ))
            filter_job = st.selectbox("岗位", jobs)

        with f2:
            adaptivities = ["全部"] + sorted(set(
                r.get("岗位适配度", "") for r in records if r.get("岗位适配度")
            ))
            filter_fit = st.selectbox("适配度", adaptivities)

        with f3:
            filter_score = st.slider("总分范围", 0, 100, (0, 100))

        # =========================
        # 统计卡片
        # =========================
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("总数", len(records))
        c2.metric("非常适配", sum(1 for r in records if r.get("岗位适配度") == "非常适配"))
        c3.metric("适配", sum(1 for r in records if r.get("岗位适配度") == "适配"))
        c4.metric("不适配", sum(1 for r in records if r.get("岗位适配度") == "不适配"))
        c5.metric("已归档", sum(1 for r in records if r.get("_record_id", "").startswith("rec")))

        # =========================
        # 数据表格
        # =========================
        filtered = records

        if filter_job != "全部":
            filtered = [r for r in filtered if r.get("匹配岗位") == filter_job]
        if filter_fit != "全部":
            filtered = [r for r in filtered if r.get("岗位适配度") == filter_fit]
        filtered = [
            r for r in filtered
            if filter_score[0] <= int(r.get("个人总分", 0) or 0) <= filter_score[1]
        ]

        st.markdown(f"### 📋 简历列表 ({len(filtered)} 条)")

        # 构建 DataFrame
        df_data = []
        for r in filtered:
            df_data.append({
                "姓名": r.get("姓名", "-"),
                "匹配岗位": r.get("匹配岗位", "-"),
                "个人总分": int(r.get("个人总分", 0) or 0),
                "岗位适配度": r.get("岗位适配度", "-"),
                "学历": r.get("学历", "-"),
                "手机号": r.get("手机号", "-"),
                "邮箱": r.get("邮箱", "-"),
                "毕业时间": r.get("毕业时间", "-"),
                "技能特长": r.get("技能特长", "-")[:50] + "..." if len(r.get("技能特长", "")) > 50 else r.get("技能特长", "-"),
                "_record_id": r.get("_record_id", ""),
                "_all": r,
            })

        df = pd.DataFrame(df_data)

        # 样式：分数高低
        def color_score(val):
            try:
                v = int(val)
                if v >= 85:
                    return "background-color: #d4edda; font-weight: bold"
                elif v >= 60:
                    return "background-color: #fff3cd"
                else:
                    return "background-color: #f8d7da"
            except:
                return ""

        st.dataframe(
            df.drop(columns=["_record_id", "_all"]),
            column_config={
                "姓名": st.column_config.TextColumn("姓名", width="small"),
                "匹配岗位": st.column_config.TextColumn("岗位", width="small"),
                "个人总分": st.column_config.NumberColumn("总分", width="small"),
                "岗位适配度": st.column_config.TextColumn("适配度", width="small"),
                "学历": st.column_config.TextColumn("学历", width="small"),
                "邮箱": st.column_config.TextColumn("邮箱", width="medium"),
                "技能特长": st.column_config.TextColumn("技能", width="large"),
            },
            use_container_width=True,
            hide_index=True,
        )

        # =========================
        # 飞书多维表格链接
        # =========================
        st.markdown("---")
        st.subheader("📎 飞书多维表格")

        base_url = f"https://vcn08gypx2il.feishu.cn/base/{FIXED_APP_TOKEN}"

        link_cols = st.columns(3)
        with link_cols[0]:
            st.markdown(f"[📊 主表]({base_url}?table={FIXED_TABLE_ID})")
        with link_cols[1]:
            st.markdown(f"[📋 主视图]({base_url}?table={FIXED_TABLE_ID}&view={MAIN_VIEW_ID})")

        job_links = []
        for job_name, view_id in JOB_VIEW_MAP.items():
            job_links.append(f"[{job_name}]({base_url}?table={FIXED_TABLE_ID}&view={view_id})")
        with link_cols[2]:
            st.markdown("**岗位视图**")
            for link in job_links:
                st.markdown(link)

        # =========================
        # 详情展开
        # =========================
        st.markdown("---")
        st.subheader("🔍 查看详情")

        names = [d["姓名"] for d in df_data]
        selected_name = st.selectbox("选择简历查看详情", names)

        if selected_name:
            selected = next((d for d in df_data if d["姓名"] == selected_name), None)
            if selected:
                r = selected["_all"]

                col_a, col_b = st.columns(2)

                with col_a:
                    st.markdown("**基本信息**")
                    st.write(f"- 姓名: {r.get('姓名', '-')}")
                    st.write(f"- 手机号: {r.get('手机号', '-')}")
                    st.write(f"- 微信: {r.get('微信', '-')}")
                    st.write(f"- 邮箱: {r.get('邮箱', '-')}")
                    st.write(f"- 学历: {r.get('学历', '-')}")
                    st.write(f"- 毕业时间: {r.get('毕业时间', '-')}")

                with col_b:
                    st.markdown("**评分信息**")
                    st.write(f"- 匹配岗位: {r.get('匹配岗位', '-')}")
                    st.write(f"- 个人总分: {r.get('个人总分', '-')}")
                    st.write(f"- 岗位适配度: {r.get('岗位适配度', '-')}")
                    st.write(f"- 教育背景: {r.get('教育背景(25分)', '-')}")
                    st.write(f"- 工作经历: {r.get('工作经历(30分)', '-')}")
                    st.write(f"- 技能与证书: {r.get('技能与证书(20分)', '-')}")
                    st.write(f"- 综合能力: {r.get('个人综合能力(25分)', '-')}")

                st.markdown("**技能特长**")
                st.write(r.get("技能特长", "-"))

                st.markdown("**简历链接**")
                link = r.get("简历链接", "")
                if link:
                    st.markdown(f"[{link}]({link})")
                else:
                    st.caption("无")

        # =========================
        # Agent 决策日志
        # =========================
        st.markdown("---")
        st.subheader("🤖 Agent 决策日志")

        trace_dir = "traces"
        if not os.path.exists(trace_dir):
            st.info("暂无 Agent 决策日志（处理一份简历后自动生成）")
        else:
            trace_files = sorted(
                _glob.glob(os.path.join(trace_dir, "*.json")),
                reverse=True,
            )[:20]

            if not trace_files:
                st.info("暂无 Agent 决策日志")
            else:
                for tf in trace_files:
                    with open(tf, "r", encoding="utf-8") as f:
                        trace_data = json.load(f)

                    name = trace_data.get("name", "?")
                    ts = trace_data.get("timestamp", "")
                    score = trace_data.get("score", 0)
                    decision = trace_data.get("decision", "")
                    matched = trace_data.get("matched_job", "")
                    trace_steps = trace_data.get("trace", [])

                    decision_label = {
                        "archive": "📦 归档",
                        "interview": "📨 面试",
                        "normal": "✅ 入库",
                    }.get(decision, decision)

                    with st.expander(f"{decision_label} | {name} | {score}分 → {matched} | {ts}"):
                        for step in trace_steps:
                            step_num = step.get("step", "?")
                            step_type = step.get("type", "")

                            if step_type == "tool_call":
                                tool_name = step.get("tool_name", "")
                                tool_args = step.get("tool_args", {})
                                tool_result = step.get("tool_result", "")

                                st.markdown(f"**Step {step_num} — 🔧 工具调用: `{tool_name}`**")
                                st.caption(f"参数: `{json.dumps(tool_args, ensure_ascii=False)}`")
                                st.caption("返回结果:")
                                st.code(tool_result, language="json")

                            elif step_type == "final_decision":
                                st.markdown(f"**Step {step_num} — 🎯 最终决策**")
                                col_d1, col_d2 = st.columns(2)
                                col_d1.metric("决策", decision_label)
                                col_d2.metric("匹配岗位", step.get("matched_job", "-"))
                                st.caption(f"决策理由: {step.get('decision_reason', '')}")
                                st.caption(f"匹配理由: {step.get('matched_job_reason', '')}")

                            elif step_type == "timeout":
                                st.warning(f"⚠️ {step.get('message', '')}")

                            else:
                                st.json(step)
