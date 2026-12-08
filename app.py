
from __future__ import annotations
import io, os, re, json, csv
from pathlib import Path
import streamlit as st
from dotenv import load_dotenv
from groq import Groq
from pypdf import PdfReader
from docx import Document

load_dotenv()
APP_TITLE = "Groq Study Studio"
DEFAULT_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
MAX_MB = 30
CHUNK_SIZE = 8000

st.set_page_config(page_title=APP_TITLE, page_icon="📚", layout="wide")
st.title("📚 Groq Study Studio")
st.caption("Chat with documents and turn your sources into study materials.")

def get_key():
    try:
        return st.secrets.get("GROQ_API_KEY", os.getenv("GROQ_API_KEY", ""))
    except Exception:
        return os.getenv("GROQ_API_KEY", "")

def client():
    key = get_key()
    if not key:
        raise RuntimeError("Missing GROQ_API_KEY. Add it to .env or Streamlit Secrets.")
    return Groq(api_key=key)

def model_id():
    return st.session_state.get("model", DEFAULT_MODEL)

def groq_chat(messages, max_tokens=4000, temperature=0.2):
    result = client().chat.completions.create(
        model=model_id(), messages=messages,
        max_tokens=max_tokens, temperature=temperature
    )
    return (result.choices[0].message.content or "").strip()

def clean(text):
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()

def extract_file(file):
    raw = file.getvalue()
    name = file.name.lower()
    if name.endswith(".pdf"):
        pdf = PdfReader(io.BytesIO(raw))
        return clean("\n\n".join(
            f"[Page {i}]\n{page.extract_text() or ''}"
            for i, page in enumerate(pdf.pages, 1)
        ))
    if name.endswith(".docx"):
        doc = Document(io.BytesIO(raw))
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                parts.append(" | ".join(c.text for c in row.cells))
        return clean("\n".join(parts))
    return clean(raw.decode("utf-8", errors="replace"))

def chunks(text, size=CHUNK_SIZE):
    paras = [p.strip() for p in text.splitlines() if p.strip()]
    out, current = [], ""
    for para in paras:
        while len(para) > size:
            if current:
                out.append(current)
                current = ""
            out.append(para[:size])
            para = para[size:]
        candidate = (current + "\n" + para).strip()
        if current and len(candidate) > size:
            out.append(current)
            current = para
        else:
            current = candidate
    if current:
        out.append(current)
    return out

def add_source(name, text):
    if not text.strip():
        raise ValueError("No selectable text found. Scanned PDFs need OCR; OCR is not included.")
    if any(s["name"] == name for s in st.session_state.sources):
        raise ValueError(f"{name} is already uploaded.")
    st.session_state.sources.append({"name": name, "text": text, "chunks": chunks(text)})

def retrieve(question, limit=36000):
    terms = set(re.findall(r"\w{3,}", question.lower()))
    ranked = []
    for src in st.session_state.sources:
        for n, chunk in enumerate(src["chunks"], 1):
            words = set(re.findall(r"\w{3,}", chunk.lower()))
            ranked.append((len(terms & words), src["name"], n, chunk))
    ranked.sort(key=lambda x: x[0], reverse=True)
    selected, used = [], 0
    for _, name, n, chunk in ranked:
        if used + len(chunk) > limit:
            continue
        selected.append(f"[Source: {name}, chunk {n}]\n{chunk}")
        used += len(chunk)
        if used >= limit * .9:
            break
    if not selected:
        selected = [f"[Source: {s['name']}]\n{s['text'][:5000]}" for s in st.session_state.sources]
    return "\n\n---\n\n".join(selected)[:limit]

def source_messages(task, context):
    return [
        {"role": "system", "content":
         "You are a careful research assistant. Use only the provided source excerpts. "
         "Never invent facts or citations. Cite evidence as [Source: filename, chunk N]. "
         "If the sources do not contain the answer, say so. Distinguish fact from inference."},
        {"role": "user", "content": f"TASK:\n{task}\n\nSOURCE EXCERPTS:\n{context}"}
    ]

def generate(key, task, limit=42000):
    context = retrieve(task, limit)
    with st.spinner("Generating with Groq..."):
        st.session_state.outputs[key] = groq_chat(source_messages(task, context))

def has_sources():
    if not st.session_state.sources:
        st.info("Upload at least one source in the Sources tab first.")
        return False
    return True

def show_output(key, filename, mime="text/markdown"):
    value = st.session_state.outputs.get(key, "")
    if value:
        st.markdown(value)
        st.download_button("Download " + filename, value, filename, mime, key="dl_"+key)

for k, v in {"sources": [], "history": [], "outputs": {}}.items():
    if k not in st.session_state:
        st.session_state[k] = v

with st.sidebar:
    st.header("Groq settings")
    st.session_state.model = st.text_input(
        "Model ID", st.session_state.get("model", DEFAULT_MODEL),
        help="Default is Groq's listed production model openai/gpt-oss-120b. Model availability can change."
    ).strip() or DEFAULT_MODEL
    st.caption("Check Groq Console for model access and API limits.")
    if st.button("Clear notebook"):
        st.session_state.sources, st.session_state.history, st.session_state.outputs = [], [], {}
        st.rerun()

tabs = st.tabs([
    "Sources", "Chat with PDF", "Audio overview", "Video overview", "Mind maps",
    "Flashcards", "Quizzes", "Study guide", "Reports", "Infographics",
    "Slide decks", "Data tables"
])

with tabs[0]:
    st.subheader("Upload knowledge sources")
    st.write("Supported formats: PDF, DOCX, TXT, Markdown. Public HTML pages can also be imported.")
    files = st.file_uploader("Choose files", type=["pdf", "docx", "txt", "md"], accept_multiple_files=True)
    if st.button("Add selected files", type="primary", disabled=not files):
        count, errors = 0, []
        for f in files:
            if f.size > MAX_MB * 1024 * 1024:
                errors.append(f"{f.name}: larger than {MAX_MB} MB")
                continue
            try:
                add_source(f.name, extract_file(f))
                count += 1
            except Exception as e:
                errors.append(f"{f.name}: {e}")
        if count: st.success(f"Added {count} source(s).")
        for e in errors: st.warning(e)
    with st.expander("Import a public webpage"):
        url = st.text_input("URL", placeholder="https://example.com/article")
        if st.button("Import webpage", disabled=not url.strip()):
            try:
                from urllib.parse import urlparse
                import requests
                from bs4 import BeautifulSoup
                parsed = urlparse(url.strip())
                if parsed.scheme not in ("http", "https") or not parsed.netloc:
                    raise ValueError("Enter a valid http(s) URL.")
                response = requests.get(url.strip(), timeout=20, headers={"User-Agent":"GroqStudyStudio/1.0"})
                response.raise_for_status()
                soup = BeautifulSoup(response.text, "html.parser")
                for tag in soup(["script", "style", "nav", "footer", "header"]): tag.decompose()
                title = soup.title.get_text(" ", strip=True) if soup.title else parsed.netloc
                add_source(title[:100], soup.get_text("\n"))
                st.success("Imported " + title)
            except Exception as e:
                st.error(f"Import failed: {e}")
    if st.session_state.sources:
        st.markdown("#### Notebook sources")
        for i, src in enumerate(st.session_state.sources):
            a, b = st.columns([5,1])
            a.write(f"**{src['name']}** · {len(src['text']):,} characters")
            if b.button("Remove", key=f"rm_{i}"):
                st.session_state.sources.pop(i)
                st.rerun()
        names = [s["name"] for s in st.session_state.sources]
        selected = st.selectbox("Preview source", names)
        st.text_area("Extracted text", next(s["text"] for s in st.session_state.sources if s["name"] == selected)[:5000], height=160)

with tabs[1]:
    st.subheader("Chat with your PDF")
    if st.session_state.sources:
        for item in st.session_state.history:
            with st.chat_message(item["role"]): st.markdown(item["content"])
        question = st.chat_input("Ask a question about your sources...")
        if question:
            st.session_state.history.append({"role":"user","content":question})
            with st.chat_message("user"): st.markdown(question)
            with st.chat_message("assistant"):
                try:
                    answer = groq_chat(source_messages(question, retrieve(question)))
                    st.markdown(answer)
                    st.session_state.history.append({"role":"assistant","content":answer})
                except Exception as e: st.error(f"Groq API error: {e}")
    else:
        st.info("Upload a PDF or another source first.")

with tabs[2]:
    st.subheader("Audio overview")
    st.write("Creates a source-grounded audio narration script. MP3 voice generation needs a separate text-to-speech service.")
    if has_sources():
        if st.button("Generate audio overview script"):
            try: generate("audio", "Write an engaging 4–6 minute educational audio overview with a hook, key ideas, examples, transitions, and a recap. Use natural spoken language and only source-supported facts.")
            except Exception as e: st.error(str(e))
        show_output("audio", "audio_overview_script.md")

with tabs[3]:
    st.subheader("Video overview")
    st.write("Creates a narrated video script and storyboard. It does not generate video footage or MP4 files.")
    if has_sources():
        if st.button("Generate video storyboard"):
            try: generate("video", "Create a 2–4 minute educational video storyboard with title and 6–10 scenes. For each scene provide narration, on-screen text, visual suggestion, and source-supported facts. Finish with a recap.")
            except Exception as e: st.error(str(e))
        show_output("video", "video_overview_storyboard.md")

with tabs[4]:
    st.subheader("Mind maps")
    if has_sources():
        if st.button("Generate mind map"):
            try: generate("mindmap", "Return only a valid Mermaid mindmap. Start with mindmap, one central root, 4–8 main branches, concise child nodes. No code fences.")
            except Exception as e: st.error(str(e))
        if st.session_state.outputs.get("mindmap"):
            value = re.sub(r"^```(?:mermaid)?\s*|\s*```$", "", st.session_state.outputs["mindmap"], flags=re.I)
            st.code(value, language="mermaid")
            st.download_button("Download mind map", value, "mindmap.mmd", "text/plain")

with tabs[5]:
    st.subheader("Flashcards")
    if has_sources():
        n = st.slider("Number of flashcards", 5, 30, 12, key="flash_n")
        if st.button("Generate flashcards"):
            try: generate("flash", f"Create {n} non-duplicate flashcards covering important terms, definitions, processes and examples. Format each with **Q:** and **A:**.")
            except Exception as e: st.error(str(e))
        show_output("flash", "flashcards.md")

with tabs[6]:
    st.subheader("Quizzes")
    if has_sources():
        n = st.slider("Questions", 5, 25, 10, key="quiz_n")
        level = st.selectbox("Difficulty", ["Beginner", "Intermediate", "Advanced"])
        if st.button("Generate quiz"):
            try: generate("quiz", f"Create {n} {level.lower()} multiple-choice questions. Each has four options A-D, exactly one correct answer, and a brief explanation. Add answer key. Use only sources.")
            except Exception as e: st.error(str(e))
        show_output("quiz", "quiz.md")

with tabs[7]:
    st.subheader("Study guide")
    if has_sources():
        if st.button("Generate study guide"):
            try: generate("guide", "Create a detailed study guide with learning objectives, key concepts, definitions, explanations, examples from sources, common misunderstandings, revision checklist and self-test.")
            except Exception as e: st.error(str(e))
        show_output("guide", "study_guide.md")

with tabs[8]:
    st.subheader("Reports")
    if has_sources():
        kind = st.selectbox("Report type", ["Research report", "Executive report", "Chapter report", "Comparison report"])
        if st.button("Generate report"):
            try: generate("report", f"Write a professional {kind.lower()} with title, executive summary, background, findings, evidence, limitations, conclusion and source chunk references.", 52000)
            except Exception as e: st.error(str(e))
        show_output("report", "report.md")

with tabs[9]:
    st.subheader("Infographics")
    st.write("Creates a concise infographic content brief, not a rendered image.")
    if has_sources():
        if st.button("Generate infographic content"):
            try: generate("infographic", "Create infographic-ready content: title, main takeaway, 5–8 concise fact blocks, suggested chart/icon for each, and source notes. Keep it visually scannable.")
            except Exception as e: st.error(str(e))
        show_output("infographic", "infographic_content.md")

with tabs[10]:
    st.subheader("Slide decks")
    if has_sources():
        n = st.slider("Number of slides", 5, 20, 10, key="slide_n")
        audience = st.text_input("Audience", "Students")
        if st.button("Generate slide deck outline"):
            try: generate("slides", f"Create a {n}-slide presentation for {audience}. Each slide: title, 3–5 bullets, speaker notes, and visual suggestion. Include opening and conclusion.", 52000)
            except Exception as e: st.error(str(e))
        show_output("slides", "slide_deck_outline.md")

with tabs[11]:
    st.subheader("Data tables")
    if has_sources():
        request = st.text_input("What should the table contain?", "Key concepts, definitions, and examples")
        if st.button("Generate data table", disabled=not request.strip()):
            try: generate("table", f"Create a Markdown table for {request}. Use clear columns. Preserve exact source figures and units. Write Not stated for missing values; do not invent. Add source notes.")
            except Exception as e: st.error(str(e))
        show_output("table", "data_table.md")

st.divider()
st.caption("Independent MVP. Selected document excerpts are sent to Groq for processing. Verify important answers against original sources.")
