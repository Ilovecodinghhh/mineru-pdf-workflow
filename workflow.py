#!/usr/bin/env python3
"""
MinerU PDF-to-Markdown Workflow

Usage:
  # Parse a public PDF URL
  python workflow.py --url https://arxiv.org/pdf/2409.18839

  # Parse a local PDF file
  python workflow.py --file paper.pdf

  # Parse all PDFs in a directory
  python workflow.py --dir ./pdfs

  # Specify output directory
  python workflow.py --url https://arxiv.org/pdf/2409.18839 -o ./results
"""

import argparse
import os
import sys
import zipfile

from mineru_client import (
    download_result,
    get_upload_urls,
    poll_batch,
    poll_url_task,
    submit_url_task,
    upload_file,
)

DEFAULT_OUTPUT_DIR = "output"


def process_url(pdf_url: str, output_dir: str) -> str:
    """Full pipeline: submit URL → poll → download → extract."""
    print(f"\n📄 Processing URL: {pdf_url}")

    task_id = submit_url_task(pdf_url)
    result = poll_url_task(task_id)

    zip_url = result["full_zip_url"]
    safe_name = pdf_url.rstrip("/").split("/")[-1]
    if not safe_name.endswith(".pdf"):
        safe_name += ".pdf"
    zip_path = os.path.join(output_dir, safe_name.replace(".pdf", ".zip"))
    download_result(zip_url, zip_path)

    extract_dir = os.path.join(output_dir, safe_name.replace(".pdf", ""))
    _extract_zip(zip_path, extract_dir)
    return extract_dir


def process_files(file_paths: list[str], output_dir: str) -> str:
    """Full pipeline: get upload URLs → upload → poll → download → extract."""
    filenames = [os.path.basename(p) for p in file_paths]
    print(f"\n📄 Processing {len(file_paths)} local file(s): {filenames}")

    batch_id, upload_urls = get_upload_urls(filenames)
    print(f"  Batch ID: {batch_id}")

    for local_path, upload_url in zip(file_paths, upload_urls):
        upload_file(local_path, upload_url)

    results = poll_batch(batch_id)

    output_dirs = []
    for res in results:
        zip_url = res.get("full_zip_url")
        if not zip_url:
            print(f"  ⚠ No result URL for {res['file_name']}")
            continue
        name = res["file_name"]
        zip_path = os.path.join(output_dir, name.replace(".pdf", "") + ".zip")
        download_result(zip_url, zip_path)
        extract_dir = os.path.join(output_dir, name.replace(".pdf", ""))
        _extract_zip(zip_path, extract_dir)
        output_dirs.append(extract_dir)

    return output_dir


def _extract_zip(zip_path: str, extract_dir: str) -> None:
    """Extract a ZIP and remove it."""
    os.makedirs(extract_dir, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(extract_dir)
    os.remove(zip_path)
    print(f"  ✓ Extracted → {extract_dir}")


def _collect_pdfs(directory: str) -> list[str]:
    """Find all PDF files in a directory."""
    pdfs = sorted(
        os.path.join(directory, f)
        for f in os.listdir(directory)
        if f.lower().endswith(".pdf")
    )
    if not pdfs:
        print(f"No PDF files found in {directory}", file=sys.stderr)
        sys.exit(1)
    return pdfs


def main():
    parser = argparse.ArgumentParser(
        description="Parse PDFs into Markdown using MinerU Cloud API",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--url", help="Public URL of a PDF to parse")
    group.add_argument("--file", help="Local PDF file to upload and parse")
    group.add_argument("--dir", help="Directory of local PDFs to upload and parse")
    parser.add_argument(
        "-o", "--output", default=DEFAULT_OUTPUT_DIR, help="Output directory (default: output/)"
    )

    args = parser.parse_args()
    os.makedirs(args.output, exist_ok=True)

    if args.url:
        result_dir = process_url(args.url, args.output)
    elif args.file:
        if not os.path.isfile(args.file):
            print(f"File not found: {args.file}", file=sys.stderr)
            sys.exit(1)
        result_dir = process_files([args.file], args.output)
    else:
        pdfs = _collect_pdfs(args.dir)
        result_dir = process_files(pdfs, args.output)

    print(f"\n✅ Done! Results in: {result_dir}")
    _show_tree(result_dir)


def _show_tree(directory: str, prefix: str = "  ") -> None:
    """Print a simple tree of the output."""
    for root, dirs, files in os.walk(directory):
        level = root.replace(directory, "").count(os.sep)
        indent = prefix + "│  " * level
        print(f"{indent}📁 {os.path.basename(root)}/")
        sub_indent = prefix + "│  " * (level + 1)
        for f in sorted(files)[:20]:  # cap to avoid flooding terminal
            size = os.path.getsize(os.path.join(root, f))
            print(f"{sub_indent}📄 {f}  ({_human_size(size)})")
        if len(files) > 20:
            print(f"{sub_indent}… and {len(files) - 20} more files")


def _human_size(nbytes: int) -> str:
    for unit in ("B", "KB", "MB"):
        if nbytes < 1024:
            return f"{nbytes:.0f} {unit}" if unit == "B" else f"{nbytes:.1f} {unit}"
        nbytes /= 1024
    return f"{nbytes:.1f} GB"


if __name__ == "__main__":
    main()
