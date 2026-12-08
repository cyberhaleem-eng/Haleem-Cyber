# Groq Study Studio

Streamlit study workspace powered by the Groq API.

## Included features
- Upload PDF, DOCX, TXT, Markdown and import public HTML webpages
- Chat with your uploaded sources
- Audio overview script
- Video overview storyboard
- Mermaid mind maps
- Flashcards and multiple-choice quizzes
- Study guides and reports
- Infographic content briefs
- Slide deck outlines
- Markdown data tables

## Default Groq model
`openai/gpt-oss-120b` (Groq production model listed in the current model catalogue at project creation). Change the model ID in the sidebar or with `GROQ_MODEL`. Model availability can change, so verify it in https://console.groq.com/docs/models.

## Setup
Python 3.10+ recommended.

```bash
python -m venv .venv
```
Windows:
```powershell
.venv\Scripts\activate
```
macOS/Linux:
```bash
source .venv/bin/activate
```
Install:
```bash
pip install -r requirements.txt
```
Create `.env`:
```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b
```
Run:
```bash
streamlit run app.py
```
Get a key at https://console.groq.com/keys.

## GitHub upload
Create a repository, choose **Add file → Upload files**, and upload `app.py`, `requirements.txt`, `README.md`, `.gitignore`, and optionally `.env.example`. Never upload `.env` or your API key.

## Streamlit Cloud deployment
1. Push files to GitHub.
2. Create an app at https://share.streamlit.io/.
3. Select repository, branch and `app.py`.
4. Add these in app Settings → Secrets:
```toml
GROQ_API_KEY = "your_groq_api_key"
GROQ_MODEL = "openai/gpt-oss-120b"
```
5. Deploy.

## Important scope notes
This is a functional MVP, not a feature-for-feature NotebookLM clone:
- Audio overview generates a narration script only; it does not create MP3 speech.
- Video overview generates a storyboard/script only; it does not render video.
- Infographics are text briefs, not rendered graphic files.
- Slide decks are outlines, not PPTX exports.
- Scanned PDFs require OCR, which is not included.
- Retrieval is keyword-based rather than embedding/vector search.
- References identify source and chunk, not verified page-level citations.
- User sources and generated results are kept in Streamlit session state, not permanent storage.
- Selected document excerpts are sent to Groq when generating responses.

## Recommended next steps
Add OCR, vector search, verified page citations, a TTS provider, video rendering, PPTX/PNG export, authentication, durable storage and automated integration tests.
