import io
import re
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional

from PyPDF2 import PdfReader
from docx import Document


@dataclass
class ResumeData:
    raw_text: str = ""
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    wechat: Optional[str] = None
    degree: Optional[str] = None           # 学历
    graduation_time: Optional[str] = None  # 毕业时间
    certificates: list = field(default_factory=list)  # 拥有证书
    skills: list = field(default_factory=list)        # 技能特长
    education: list = field(default_factory=list)      # 教育背景
    experience: list = field(default_factory=list)     # 工作经历
    resume_link: Optional[str] = None      # 简历链接（外部填入）

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "wechat": self.wechat,
            "degree": self.degree,
            "graduation_time": self.graduation_time,
            "certificates": self.certificates,
            "skills": self.skills,
            "education": self.education,
            "experience": self.experience,
            "resume_link": self.resume_link,
            "raw_text": self.raw_text,
        }


class ResumeParser:

    SUPPORTED_TYPES = {".pdf", ".docx"}

    # ---------- 公共入口 ----------

    @classmethod
    def parse(cls, file_path: str) -> ResumeData:
        path = Path(file_path)
        suffix = path.suffix.lower()
        cls._check_suffix(suffix)

        raw_text = cls._parse_pdf(file_path) if suffix == ".pdf" else cls._parse_docx(file_path)
        return cls._build(raw_text)

    @classmethod
    def parse_bytes(cls, file_bytes: bytes, filename: str) -> ResumeData:
        suffix = Path(filename).suffix.lower()
        cls._check_suffix(suffix)

        raw_text = cls._parse_pdf_bytes(file_bytes) if suffix == ".pdf" else cls._parse_docx_bytes(file_bytes)
        return cls._build(raw_text)

    # ---------- 格式校验 ----------

    @classmethod
    def _check_suffix(cls, suffix: str) -> None:
        if suffix not in cls.SUPPORTED_TYPES:
            raise ValueError(f"不支持的格式「{suffix}」，仅支持 {cls.SUPPORTED_TYPES}")

    # ---------- 文件路径解析 ----------

    @staticmethod
    def _parse_pdf(file_path: str) -> str:
        reader = PdfReader(file_path)
        parts = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                parts.append(text)
        return "\n".join(parts)

    @staticmethod
    def _parse_docx(file_path: str) -> str:
        doc = Document(file_path)
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())

    # ---------- 字节流解析 ----------

    @staticmethod
    def _parse_pdf_bytes(data: bytes) -> str:
        reader = PdfReader(io.BytesIO(data))
        parts = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                parts.append(text)
        return "\n".join(parts)

    @staticmethod
    def _parse_docx_bytes(data: bytes) -> str:
        doc = Document(io.BytesIO(data))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())

    # ---------- 信息提取 ----------

    @staticmethod
    def _build(raw_text: str) -> ResumeData:
        data = ResumeData(raw_text=raw_text)
        lines = [l.strip() for l in raw_text.split("\n") if l.strip()]

        data.name = ResumeParser._extract_name(lines)
        data.email = ResumeParser._extract_email(raw_text)
        data.phone = ResumeParser._extract_phone(raw_text)
        data.wechat = ResumeParser._extract_wechat(raw_text)
        data.degree = ResumeParser._extract_degree(raw_text)
        data.graduation_time = ResumeParser._extract_graduation_time(raw_text)
        data.certificates = ResumeParser._extract_certificates(raw_text)
        data.skills = ResumeParser._extract_skills(raw_text)
        data.education = ResumeParser._extract_education(raw_text)
        data.experience = ResumeParser._extract_experience(raw_text)

        return data

    @staticmethod
    def _extract_name(lines: list) -> Optional[str]:
        if not lines:
            return None
        first = lines[0]
        if len(first) <= 20 and not re.search(r"[【】#@/\\]", first):
            return first
        return None

    @staticmethod
    def _extract_email(text: str) -> Optional[str]:
        m = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)
        return m.group(0) if m else None

    @staticmethod
    def _extract_phone(text: str) -> Optional[str]:
        m = re.search(r"1[3-9]\d{9}", text)
        return m.group(0) if m else None

    @staticmethod
    def _extract_wechat(text: str) -> Optional[str]:
        for pattern in [
            r"微信[：:]\s*([a-zA-Z0-9_-]{6,20})",
            r"[Ww]e[Cc]hat[：:]\s*([a-zA-Z0-9_-]{6,20})",
            r"微信号[：:]\s*([a-zA-Z0-9_-]{6,20})",
        ]:
            m = re.search(pattern, text)
            if m:
                return m.group(1)
        return None

    @staticmethod
    def _extract_degree(text: str) -> Optional[str]:
        for pattern in [
            r"学历[：:]\s*(.{1,10})",
            r"(博士|硕士|本科|大专|中专|高中|MBA|EMBA)",
        ]:
            m = re.search(pattern, text)
            if m:
                return m.group(1).strip()
        return None

    @staticmethod
    def _extract_graduation_time(text: str) -> Optional[str]:
        for pattern in [
            r"毕业时间[：:]\s*(\d{4}[./年]\d{1,2})",
            r"(\d{4}[./年]\d{1,2})\s*毕业",
            r"(\d{4})\s*年\s*毕业",
        ]:
            m = re.search(pattern, text)
            if m:
                return m.group(1).strip()
        return None

    @staticmethod
    def _extract_certificates(text: str) -> list:
        certs = [
            "CET-4", "CET-6", "TEM-4", "TEM-8",
            "托福", "雅思", "TOEFL", "IELTS",
            "计算机二级", "计算机三级", "计算机四级",
            "CPA", "CFA", "ACCA", "FRM",
            "PMP", "PRINCE2",
            "教师资格证", "律师资格证", "医师资格证",
            "软考", "CCIE", "CCNP", "RHCE",
            "注册会计师", "一级建造师", "二级建造师",
            "驾驶证",
        ]
        found = []
        for c in certs:
            if c.lower() in text.lower():
                found.append(c)
        return found

    @staticmethod
    def _extract_skills(text: str) -> list:
        keywords = [
            "Python", "Java", "JavaScript", "TypeScript", "Go", "Rust", "C++", "C#",
            "React", "Vue", "Angular", "Node.js", "Django", "Flask", "Spring",
            "Docker", "Kubernetes", "AWS", "Azure", "GCP",
            "MySQL", "PostgreSQL", "MongoDB", "Redis",
            "Git", "Linux", "CI/CD", "Machine Learning", "AI",
        ]
        found = []
        text_lower = text.lower()
        for kw in keywords:
            if kw.lower() in text_lower:
                found.append(kw)
        return found

    @staticmethod
    def _extract_education(text: str) -> list:
        schools = []
        for m in re.finditer(
            r"((?:北京|上海|南京|武汉|西安|浙江|清华|北大|复旦|浙大|哈工大|华中科技|中山|同济|南开|四川|电子科技|重庆|天津|东南|厦门|吉林|大连|山东|中国科学技术|国防科技|中南|湖南|华南理工|西北工业|东北|兰州|中国海洋|中国农业|中央财经|上海财经|对外经贸|北京交通|西南交通|华东师范|华中师范|南京大学|武汉大学|深圳大学|苏州大学|郑州大学|合肥工业|河海|暨南|西南财经|北京邮电|南京航空航天|南京理工|西安电子)[^\n，,]{0,20}(?:大学|学院))",
            text,
        ):
            schools.append(m.group(0).strip())
        return list(dict.fromkeys(schools))

    @staticmethod
    def _extract_experience(text: str) -> list:
        companies = []
        for m in re.finditer(
            r"((?:腾讯|阿里|百度|字节|华为|美团|京东|网易|小米|拼多多|滴滴|B站|快手|微软|Google|Apple|Amazon|Meta|IBM|Intel|Oracle|SAP|Siemens|Bosch|Sony|Samsung|联想|中兴|海康威视|大疆|科大讯飞|商汤|旷视|蔚来|理想|小鹏|比亚迪|宁德时代|中国移动|中国电信|中国联通|工商银行|建设银行|农业银行|中国银行|招商银行|平安|中国人寿|中石油|中石化|国家电网|南方电网|中国建筑|中铁|中交|华润|万科|碧桂园|恒大|保利|绿地|龙湖|融创|世茂|新城|旭辉|中南|金地|绿城|华发|越秀|远洋|首创|首开|金茂|华侨城|招商蛇口)[^\n，,]{0,30}(?:有限公司|科技|公司|事业部)?)",
            text,
        ):
            companies.append(m.group(0).strip())
        return list(dict.fromkeys(companies))
