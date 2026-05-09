# MinerU PDF-to-Markdown Workflow

Convert PDF documents to Markdown (with images and structured data) using the [MinerU](https://mineru.net) cloud API.

## Features

- **URL mode** – parse any publicly accessible PDF URL (arXiv, DOI links, etc.)
- **File upload mode** – upload and parse local PDF files
- **Batch mode** – process an entire directory of PDFs at once
- **Automatic extraction** – downloads and unzips results into clean per-document folders

## Quick Start

```bash
# Clone the repo
git clone https://github.com/Ilovecodinghhh/mineru-pdf-workflow.git
cd mineru-pdf-workflow

# Install dependencies
pip install -r requirements.txt

# Parse a public PDF URL
python workflow.py --url https://arxiv.org/pdf/2409.18839

# Parse a local PDF file
python workflow.py --file paper.pdf

# Parse all PDFs in a directory
python workflow.py --dir ./pdfs

# Custom output directory
python workflow.py --url https://arxiv.org/pdf/2409.18839 -o ./results
```

## Configuration

The MinerU API key is included in the source for convenience.
To use your own key, set the environment variable:

```bash
export MINERU_API_KEY="your-jwt-token-here"
```

Get an API key at: https://mineru.net/apiManage

## API Flow

### URL Mode
```
POST /api/v4/extract/task          → submit URL, get task_id
GET  /api/v4/extract/task/{id}     → poll until state="done"
GET  {full_zip_url}                → download result ZIP
```

### File Upload Mode
```
POST /api/v4/file-urls/batch       → get pre-signed upload URLs + batch_id
PUT  {upload_url}                  → upload each file to OSS
GET  /api/v4/extract-results/batch/{batch_id}  → poll until done
GET  {full_zip_url}                → download result ZIP
```

## Output Structure

Each parsed PDF produces a folder containing:

```
output/
  └── paper-name/
      ├── paper-name.md     # Markdown with formulas and tables
      └── images/           # Extracted figures
```

## Project Structure

```
├── workflow.py        # CLI entry point – handles args and orchestration
├── mineru_client.py   # MinerU Cloud API client (submit, poll, download)
├── requirements.txt   # Python dependencies
└── README.md
```

## Requirements

- Python 3.8+
- `requests` library
- A MinerU API key (included or via `MINERU_API_KEY`)

## License

MIT
