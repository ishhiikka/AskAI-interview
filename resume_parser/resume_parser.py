import json
import re
import os

COMMON_SKILLS = [
    "Python", "C++", "C", "Java", "JavaScript", "TypeScript", "Go", "Rust", "C#", "PHP", "Ruby", "Swift", "Kotlin",
    "React", "Node.js", "Express", "Next.js", "Vue", "Angular", "HTML", "CSS", "Tailwind", "Django", "Flask", "FastAPI", "Spring Boot",
    "SQL", "MySQL", "PostgreSQL", "MongoDB", "Redis", "SQLite", "DynamoDB", "Cassandra", "Oracle",
    "Docker", "Kubernetes", "AWS", "GCP", "Azure", "CI/CD", "Git", "GitHub", "Linux", "Terraform",
    "DSA", "OOP", "DBMS", "OS", "CN", "System Design", "Machine Learning", "Deep Learning", "NLP", "Computer Vision", "PyTorch", "TensorFlow"
]

def extract_text(pdf_path: str) -> str:
    """Extract clean text from PDF instantly using pypdf with fallback."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(pdf_path)
        text_parts = []
        for page in reader.pages:
            t = page.extract_text()
            if t:
                text_parts.append(t)
        extracted = "\n".join(text_parts).strip()
        if extracted:
            return extracted
    except Exception as e:
        print(f"[PDF EXTRACTION FAST] Fallback due to: {e}")

    # Fallback to docling if pypdf extracts nothing
    try:
        from docling.document_converter import DocumentConverter, PdfFormatOption
        from docling.datamodel.pipeline_options import PdfPipelineOptions
        pipeline_options = PdfPipelineOptions()
        pipeline_options.do_ocr = False
        pipeline_options.do_table_structure = False
        converter = DocumentConverter(format_options={"pdf": PdfFormatOption(pipeline_options=pipeline_options)})
        result = converter.convert(pdf_path)
        return result.document.export_to_markdown()
    except Exception as e:
        print(f"[PDF EXTRACTION DOCLING ERROR] {e}")
        return ""

def llm_extract(markdown_text: str, llm_backend: str = "Local (Ollama)", api_key: str = "") -> dict:
    """Fast extraction of technical skills from resume text without blocking on slow LLM calls."""
    if not markdown_text:
        return {"raw_resume": "", "skills": {"Extracted": []}, "competitive": False}

    # Fast keyword extraction in 1ms
    detected_skills = []
    text_lower = markdown_text.lower()
    
    for skill in COMMON_SKILLS:
        pattern = r'\b' + re.escape(skill.lower()) + r'\b'
        if re.search(pattern, text_lower):
            detected_skills.append(skill)

    is_competitive = bool(re.search(r'\b(leetcode|codeforces|codechef|hackerrank|competitive)\b', text_lower))

    return {
        "raw_resume": markdown_text,
        "skills": {"Extracted": detected_skills[:12]},
        "competitive": is_competitive
    }

def post_process(markdown_text: str, parsed: dict) -> dict:
    return parsed

def parse_resume(pdf_path: str, llm_backend: str = "Local (Ollama)", api_key: str = ""):
    text = extract_text(pdf_path)
    parsed = llm_extract(text, llm_backend=llm_backend, api_key=api_key)
    processed = post_process(text, parsed)
    return processed, text