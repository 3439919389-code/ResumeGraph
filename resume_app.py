import streamlit as st

from resume_parser import ResumeParser, ResumeData

# =========================
# 飞书节点
# =========================
from nodes.get_tenant_token import get_token
from nodes.create_bitable import create_bitable
from nodes.set_permission import set_permission
from nodes.get_table_id import get_table_id
from nodes.get_fields import get_fields
from nodes.put_fields import put_fields
from nodes.delete_field import delete_field
from nodes.post_field import post_field
from nodes.batch_create_records import batch_create_records

# =========================
# 固定字段列表（按顺序）
# =========================
FIXED_FIELDS = [
    "姓名",
    "简历链接",
    "手机号",
    "微信",
    "邮箱",
    "技能特长",
    "学历",
    "毕业时间",
    "拥有证书",
    "岗位适配度",
    "教育背景(25分)",
    "工作经历(30分)",
    "技能与证书(20分)",
    "个人综合能力(25分)",
    "个人总分",
]

st.set_page_config(page_title="简历上传 - 飞书多维表格", page_icon="📄", layout="wide")
st.title("📄 简历上传与飞书多维表格集成")
st.markdown("上传 PDF/DOCX 简历 → 解析关键信息 → 自动创建飞书多维表格并导入数据")

# =====================
# Step 1: 上传简历文件
# =====================
st.header("1️⃣ 上传简历文件")

uploaded_file = st.file_uploader(
    "拖拽或点击上传简历（PDF / DOCX）",
    type=["pdf", "docx"],
)

if "resume" not in st.session_state:
    st.session_state.resume = None
if "feishu_created" not in st.session_state:
    st.session_state.feishu_created = False
if "app_url" not in st.session_state:
    st.session_state.app_url = None

if uploaded_file is not None:
    file_bytes = uploaded_file.read()

    if st.session_state.resume is None or st.button("🔄 重新解析"):
        with st.spinner("正在解析简历..."):
            st.session_state.resume = ResumeParser.parse_bytes(file_bytes, uploaded_file.name)
            st.session_state.feishu_created = False

    resume: ResumeData = st.session_state.resume

    if resume:
        st.success(f"解析成功 — {uploaded_file.name}")

        # =====================
        # Step 2: 解析结果预览 & 编辑
        # =====================
        st.header("2️⃣ 解析结果确认")

        col1, col2, col3 = st.columns(3)

        with col1:
            name = st.text_input("姓名", value=resume.name or "")
            phone = st.text_input("手机号", value=resume.phone or "")
            wechat = st.text_input("微信", value=resume.wechat or "")

        with col2:
            email = st.text_input("邮箱", value=resume.email or "")
            degree = st.text_input("学历", value=resume.degree or "")
            grad_time = st.text_input("毕业时间", value=resume.graduation_time or "")

        with col3:
            resume_link = st.text_input("简历链接", value=resume.resume_link or "")
            certs_str = st.text_input(
                "拥有证书",
                value="，".join(resume.certificates) if resume.certificates else "",
            )
            skills_str = st.text_input(
                "技能特长",
                value="，".join(resume.skills) if resume.skills else "",
            )

        # 评分字段
        st.markdown("---")
        st.caption("以下评分字段请手动填写（regex 无法自动评分）")

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            edu_score = st.number_input("教育背景(25分)", 0, 25, 0)
        with c2:
            exp_score = st.number_input("工作经历(30分)", 0, 30, 0)
        with c3:
            cert_score = st.number_input("技能与证书(20分)", 0, 20, 0)
        with c4:
            ability_score = st.number_input("个人综合能力(25分)", 0, 25, 0)

        total_score = edu_score + exp_score + cert_score + ability_score
        st.metric("个人总分", f"{total_score} / 100")

        # 教育背景（纯文本）
        edu_text = st.text_area(
            "教育背景原文",
            value="\n".join(resume.education) if resume.education else "",
            height=80,
        )
        # 工作经历（纯文本）
        exp_text = st.text_area(
            "工作经历原文",
            value="\n".join(resume.experience) if resume.experience else "",
            height=80,
        )

        # =====================
        # Step 3: 创建飞书表格并导入
        # =====================
        st.header("3️⃣ 同步到飞书多维表格")

        table_name = st.text_input(
            "多维表格名称",
            value=f"{(name or '未命名')}_简历",
        )

        if st.button("🚀 创建飞书表格并导入数据", type="primary", use_container_width=True):
            with st.spinner("正在创建飞书多维表格..."):
                try:
                    # 构建 record fields
                    record_fields = {
                        "姓名": name or "",
                        "简历链接": resume_link or "",
                        "手机号": phone or "",
                        "微信": wechat or "",
                        "邮箱": email or "",
                        "技能特长": skills_str or "",
                        "学历": degree or "",
                        "毕业时间": grad_time or "",
                        "拥有证书": certs_str or "",
                        "岗位适配度": "",
                        "教育背景(25分)": edu_score,
                        "工作经历(30分)": exp_score,
                        "技能与证书(20分)": cert_score,
                        "个人综合能力(25分)": ability_score,
                        "个人总分": total_score,
                    }

                    # --- 初始化 state ---
                    state = {
                        "field_ids": [],
                        "table_name": table_name,
                        "records_to_create": [{"fields": record_fields}],
                    }

                    # 1. 获取 token
                    state = get_token(state)

                    # 2. 创建多维表格
                    state = create_bitable(state)

                    # 3. 设置权限
                    if state.get("app_token"):
                        state = set_permission(state)

                    # 4. 获取 table_id
                    state = get_table_id(state)

                    # 5. 获取字段
                    state = get_fields(state)

                    # 6. 第一个字段 → 自动编号
                    if state.get("field0_id") or state.get("field_ids"):
                        state = put_fields(
                            state,
                            field_name="序号（索引字段）",
                            field_index=0,
                        )

                    # 7. 删除其余默认字段
                    while state.get("field_ids"):
                        state = delete_field(state, field_index=0)

                    # 8. 批量新增固定字段
                    for field_name in FIXED_FIELDS:
                        if field_name and field_name.strip():
                            state = post_field(state, field_name=field_name.strip())

                    # 9. 批量新增记录
                    state = batch_create_records(state)

                    if state.get("batch_create_success"):
                        st.session_state.feishu_created = True
                        st.session_state.app_url = state.get("app_url")
                        st.success("表格创建成功，数据已导入!")
                        st.info(f"表格链接：{state.get('app_url')}")
                        st.balloons()
                    else:
                        st.error(f"记录导入失败: {state.get('batch_create_error', '未知错误')}")

                except Exception as e:
                    st.error(f"流程异常: {e}")

        if st.session_state.feishu_created and st.session_state.app_url:
            st.markdown(f"🔗 [打开多维表格]({st.session_state.app_url})")

        # =====================
        # 原始文本
        # =====================
        with st.expander("📝 查看原始解析文本"):
            st.text_area("原始内容", resume.raw_text, height=300)
