#!/usr/bin/env python3
"""Local smoke tests for pipeline tools without trase-os-sdk."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from tools.email_draft_tools import CreateDraftFromApprovedPages
from tools.notion_tools import NotionCreateReviewPage, NotionReadPage
from tools.storage_tools import RegisterAwaitingApproval, SaveIngestRecord


def cmd_ingest(args: argparse.Namespace) -> None:
    raw = NotionReadPage().forward(page_id=args.page_id)
    summary = args.summary or raw.text[:500]
    saved = SaveIngestRecord().forward(
        source_type="notion",
        source_ref=args.page_id,
        source_title=args.title,
        raw_content=raw.text,
        summary=summary,
    )
    page = NotionCreateReviewPage().forward(
        review_id=saved.review_id,
        source_type="notion",
        source_ref=args.page_id,
        source_title=args.title,
        summary=summary,
    )
    registered = RegisterAwaitingApproval().forward(
        review_id=saved.review_id,
        review_notion_page_id=page.review_notion_page_id,
        page_name=page.page_name,
        source_type="notion",
    )
    print(json.dumps({"saved": saved.model_dump(), "page": page.model_dump(), "registered": registered.model_dump()}, indent=2))


def cmd_draft(_: argparse.Namespace) -> None:
    result = CreateDraftFromApprovedPages().forward()
    print(json.dumps(result.model_dump(), indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Local pipeline tool runner")
    sub = parser.add_subparsers(dest="command", required=True)

    ingest = sub.add_parser("ingest", help="Read Notion page, save review page")
    ingest.add_argument("page_id")
    ingest.add_argument("--title", default="Untitled")
    ingest.add_argument("--summary", default="")
    ingest.set_defaults(func=cmd_ingest)

    draft = sub.add_parser("draft", help="Create Gmail draft from APPROVED pages")
    draft.set_defaults(func=cmd_draft)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
