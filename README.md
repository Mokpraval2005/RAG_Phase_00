# North Star Bank policy RAG demo

This project recreates a policy-grounded customer-care chatbot with two distinct
pipelines: **ingestion** prepares and indexes the document collection, while
**generation** retrieves current evidence and drafts a cited response. Flask
serves the chat UI. The vector store is local Chroma; search combines BGE
embeddings, BM25 keyword search, reciprocal rank fusion (RRF), and a BGE
cross-encoder reranker. Groq provides the language model.

> **Important:** The 15 generated starter documents are fictional DEMO examples.
> They are not official North Star Bank policy and must not be used to advise
> customers. Replace them with approved, dated policy documents before any
> operational use. The supplied values are intentionally illustrative.
> The brief names 14 policies; an additional generic "Account Service Fees and
> Charges" demo is included to make the requested total of 15.

## Five RAG stages, in plain language

1. **Indexing (ingestion):** Find policy files, extract their text and page or
   slide numbers, split text into overlapping 500-character chunks (100
   characters of overlap), embed each chunk, and save the text, vectors, and
   source metadata in local Chroma. Metadata carries the source, page, policy
   name, status, and effective date.
2. **Retrieval:** For a question, search the eligible policy corpus in two
   complementary ways: BM25 finds matching words, while BGE vector similarity
   finds related meaning. RRF blends their rankings; the BGE reranker then
   reorders the strongest candidates. Future-dated and non-current documents
   are excluded.
3. **Augmentation:** Attach the selected policy excerpts and their source/page
   metadata to the question. This gives the language model relevant evidence
   instead of asking it to rely on memory.
4. **Generation:** For North Star policy questions, Groq must answer only from
   supplied evidence, cite factual claims, and abstain when evidence is missing.
   Clearly general-knowledge questions can receive a direct answer without
   policy citations or boilerplate labels. The application also returns
   machine-readable retrieval citations. Demo evidence is clearly marked as
   fictional.
5. **Evaluation:** Check answer correctness against approved policies, whether
   every statement is supported and cited, retrieval relevance, abstention
   when evidence is absent, and latency. Run a reviewed set of real (sanitized)
   questions and expected sources before deployment; this demo does not claim
   policy accuracy simply because it can generate an answer.

## Project flow

```text
chat_ui.py (Flask UI/API)
    -> generation_pipeline.answer_customer_question()
       -> retrieve_policy_chunks() [BM25 + vector + RRF + reranking]
       -> generate_grounded_answer() [Groq + source citations]
          -> local Chroma index

python ingestion_pipeline.py index
    -> discover/extract/chunk/embed/index policy files
```

Ingestion runs when documents are added or revised. The chat request does not
re-chunk documents; it queries the already-built index.

## SOLID choices

- **Single Responsibility:** ingestion owns extraction and indexing;
  generation owns retrieval and grounded responses; `chat_ui.py` owns HTTP/UI.
- **Open/Closed:** file-type routing is isolated in `extract_document_pages()`,
  so adding a format can be done without changing the chunk/index flow.
- **Liskov Substitution:** format extractors share the same `(page_number, text)`
  result contract, allowing each to be used in the common pipeline.
- **Interface Segregation:** each pipeline uses focused functions (extract,
  embed, retrieve, answer) rather than one all-purpose service interface.
- **Dependency Inversion:** routes call the public
  `answer_customer_question()` boundary; the web layer does not implement
  vector search or model prompting.

## End-to-end setup and run guide

### 1. Prerequisites

- Windows 10/11 or another environment supported by Python
- Python 3.10 or newer (Python 3.12 is used by `run_chat.bat`)
- Internet access for package installation, Groq API calls, and the first-time
  download of the Hugging Face embedding and reranker models
- A Groq API key
- Optional: approximately 1-2 GB of free disk space for Python packages and
  downloaded models

Open **PowerShell** in the project folder:

```text
cd C:\Users\<your-user>\Desktop\rag
```

Confirm that Python is available:

```powershell
py --version
```

If `py` is not available, install Python and enable the `python`/`py` launcher
from Python's installer, then reopen the terminal.

### 2. Create an isolated Python environment

Create a virtual environment in the project folder:

```powershell
py -3.12 -m venv .venv
```

If Python 3.12 is unavailable, use `py -3 -m venv .venv` instead.

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks script activation, either allow local scripts for the
current user:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

or use Command Prompt activation:

```bat
.venv\Scripts\activate.bat
```

Upgrade the packaging tools and install the project dependencies:

```powershell
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
```

The main package groups are:

| Package | Purpose |
|---|---|
| Flask | Web UI and `/chat` API |
| chromadb | Local persistent vector store |
| sentence-transformers | BGE embedding model and reranker |
| rank-bm25 | Keyword retrieval |
| groq | Groq-hosted language model client |
| python-dotenv | Loads `.env` configuration |
| pypdf, python-docx, python-pptx | PDF, DOCX, and PPTX ingestion |
| reportlab | Generates the demo PDF documents |
| pytest | Runs the test suite |

### 3. Configure environment variables

Create the local configuration file:

```powershell
Copy-Item .env.example .env
```

Open `.env` and set:

```dotenv
GROQ_API_KEY=your_real_groq_api_key
```

Do not commit `.env` or add API keys to source files. `.env` is ignored by Git.

Optional settings and their defaults are:

| Variable | Default | Purpose |
|---|---|---|
| `GROQ_API_KEY` | none | Required Groq credential |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | Groq chat model |
| `EMBEDDING_MODEL` | `BAAI/bge-base-en-v1.5` | Document/query embedding model |
| `RERANKER_MODEL` | `BAAI/bge-reranker-base` | Cross-encoder reranker |
| `CHROMA_PATH` | `storage/chroma` | Persistent Chroma directory |
| `CHROMA_COLLECTION` | `north_star_policies` | Chroma collection name |
| `POLICY_DIR` | `data/policies` | Policy input directory |
| `TOP_K` | `5` | Number of evidence passages sent to generation |

Relative `CHROMA_PATH` and `POLICY_DIR` values are resolved from the project
root. Restart the app after changing environment settings.

### 4. Create or replace policy documents

For the included demo, generate all 15 fictional documents:

```powershell
python scripts\create_demo_policies.py
```

This creates 5 PDF, 5 DOCX, and 5 PPTX files in `data\policies`. Each document
contains three pages or slides, and ingestion preserves those page/slide numbers
for citations.

For real data, copy approved PDF, DOCX, or PPTX documents into
`data\policies` or set `POLICY_DIR` to another directory. Do not copy legacy
`.doc` or `.ppt` files directly; convert them to `.docx` or `.pptx` first.

In production documents, retain metadata in the text:

```text
Policy: Your policy name
Effective date: 2026-01-01
Status: CURRENT
Classification: APPROVED
```

Supported statuses for retrieval are `CURRENT` and `DEMO`; the document is
excluded when its effective date is after the request's `as_of` date.

### 5. Build the local vector index

Run ingestion from the project root:

```powershell
python ingestion_pipeline.py index
```

The command discovers supported documents, extracts text, creates 500-character
chunks with 100-character overlap, downloads or loads the embedding model,
generates vectors, and replaces the existing `policy_chunk` records in Chroma.

Expected output is similar to:

```text
Indexed 210 policy chunks into C:\...\rag\storage\chroma.
```

The exact chunk count depends on the documents. The first run may take several
minutes because it downloads the embedding model.

### 6. Start the chat application

Start Flask:

```powershell
python chat_ui.py
```

Open `http://127.0.0.1:5000` in a browser.

You can stop the server with `Ctrl+C`.

As an alternative on Windows, `run_chat.bat` starts `chat_ui.py`, but it uses
the fixed Python 3.12 path:

```text
%LOCALAPPDATA%\Programs\Python\Python312\python.exe
```

It does not create a virtual environment, install packages, configure `.env`,
generate demo documents, or rebuild the index. Complete steps 1-5 first, and
use `python chat_ui.py` if Python 3.12 is installed somewhere else.

### 7. Updating the policy library

Stop the Flask server, replace or add documents, and rebuild the index:

```powershell
python ingestion_pipeline.py index
python chat_ui.py
```

Restart Flask after reindexing so the process and Chroma client are using the
latest collection state.

### 8. Validate the installation

Run all focused tests:

```powershell
python -m pytest
```

Run only the ingestion tests or generation tests:

```powershell
python -m pytest tests\test_ingestion_pipeline.py
python -m pytest tests\test_generation_pipeline.py
```

The tests cover chunking, document provenance, prompting, and grounded
abstention. They do not verify the accuracy of the fictional policy content.

## API smoke test

With Flask running, test the API from another PowerShell window:

```powershell
$body = @{ message = "What is the demo fee for a replacement debit card?" } | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:5000/chat" -Method Post -ContentType "application/json" -Body $body
```

## Operational notes

- The chunk size and overlap are measured in **characters**.
- Supported ingestion formats are PDF, DOCX, and PPTX. Legacy binary `.doc`
  and `.ppt` files should be converted to `.docx` and `.pptx`.
- Chroma persists under `storage\chroma`; it is not a hosted service.
- The default BGE models and Groq model can be overridden in `.env`.
- `as_of` accepts an ISO date and retrieval excludes policies effective after it.
- The included examples have `Status: DEMO`. The code allows those examples
  to be searched so the prototype can be tried, but generated responses warn
  that demo content is not customer guidance.
