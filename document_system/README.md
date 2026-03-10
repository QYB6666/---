# 文档理解与多源数据融合系统
# Document Understanding & Multi-Source Data Fusion System

A Python FastAPI web application for intelligent document processing, information extraction, and template filling powered by LLMs.

## Features

- **Module 1 – Document Intelligent Interaction**: Natural language commands to query and operate on documents
- **Module 2 – Unstructured Document Information Extraction**: Upload `.docx`, `.xlsx`, `.md`, `.txt` files; LLM extracts key entities and data, stored in SQLite
- **Module 3 – Table Custom Data Fill**: Upload a Word/Excel template with `{{field_name}}` placeholders; auto-fills from extracted database data

## Setup

### 1. Install dependencies

```bash
cd document_system
pip install -r requirements.txt
```

### 2. Set environment variables

```bash
export OPENAI_API_KEY="your-api-key-here"
export OPENAI_BASE_URL="https://api.openai.com/v1"   # optional, default shown
export MODEL_NAME="gpt-4o-mini"                       # optional, default shown
```

Or create a `.env` file in the `document_system/` directory:

```
OPENAI_API_KEY=your-api-key-here
OPENAI_BASE_URL=https://api.openai.com/v1
MODEL_NAME=gpt-4o-mini
```

### 3. Run the server

```bash
uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

### 4. Open browser

Navigate to [http://localhost:8000](http://localhost:8000)

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Serve frontend UI |
| POST | `/api/documents/upload` | Upload & extract documents |
| GET | `/api/documents` | List all documents |
| GET | `/api/documents/{id}` | Get document details |
| DELETE | `/api/documents/{id}` | Delete a document |
| POST | `/api/extract` | On-the-fly field extraction |
| POST | `/api/fill-template` | Fill template with stored data |
| POST | `/api/interact` | Natural language command |
| GET | `/api/stats` | System statistics |

## Template Format

Use `{{field_name}}` placeholders in Word or Excel templates. For example:

| Field | Placeholder |
|-------|-------------|
| Name | `{{姓名}}` or `{{name}}` |
| Date | `{{日期}}` or `{{date}}` |
| Amount | `{{金额}}` or `{{amount}}` |

The system uses fuzzy matching to map extracted data fields to template placeholders automatically.

## Supported File Types

- `.docx` — Microsoft Word documents
- `.xlsx` — Microsoft Excel spreadsheets
- `.md` — Markdown files
- `.txt` — Plain text files

## Architecture

```
document_system/
├── app.py                    # FastAPI application & routes
├── config.py                 # Configuration (API keys, paths)
├── database.py               # SQLAlchemy models & DB setup
├── modules/
│   ├── document_processor.py # Read docx/xlsx/md/txt → text
│   ├── llm_extractor.py      # LLM-based extraction & Q&A
│   ├── table_filler.py       # Fill Word/Excel templates
│   └── document_interaction.py # Natural language commands
├── static/
│   └── index.html            # Frontend SPA (Tailwind CSS)
├── uploads/                  # Uploaded files storage
└── requirements.txt
```
