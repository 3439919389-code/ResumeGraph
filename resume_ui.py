import streamlit as st
from resume_parser import ResumeParser, ResumeData

st.set_page_config(page_title="简历上传解析", page_icon="📄", layout="wide")
st.title("📄 简历上传与解析")
st.markdown("支持 **PDF** 和 **DOCX** 格式，上传后自动提取关键信息")

uploaded_file = st.file_uploader(
    "拖拽或点击上传简历文件",
    type=["pdf", "docx"],
    help="仅支持 .pdf 和 .docx 文件",
)

if uploaded_file is not None:
    file_bytes = uploaded_file.read()
    filename = uploaded_file.name

    try:
        with st.spinner("正在解析简历..."):
            resume: ResumeData = ResumeParser.parse_bytes(file_bytes, filename)

        st.success(f"解析成功 — {filename}")

        # ---- 基本信息卡片 ----
        st.subheader("📋 基本信息")

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("姓名", resume.name or "未识别")
        with col2:
            st.metric("邮箱", resume.email or "未识别")
        with col3:
            st.metric("手机号", resume.phone or "未识别")

        # ---- 技能 ----
        if resume.skills:
            st.subheader("🛠 技能标签")
            st.write("  ".join(f"`{s}`" for s in resume.skills))

        # ---- 教育经历 ----
        if resume.education:
            st.subheader("🎓 教育经历")
            for s in resume.education:
                st.markdown(f"- {s}")

        # ---- 工作经历 ----
        if resume.experience:
            st.subheader("💼 相关公司")
            for c in resume.experience:
                st.markdown(f"- {c}")

        # ---- 原始文本 ----
        with st.expander("📝 查看原始文本"):
            st.text_area("原始内容", resume.raw_text, height=400)

        # ---- JSON 导出 ----
        with st.expander("📦 结构化数据 (JSON)"):
            st.json(resume.to_dict())

    except Exception as e:
        st.error(f"解析失败：{e}")
