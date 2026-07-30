from __future__ import annotations

import base64
import html
import os
from email.mime.text import MIMEText
from pathlib import Path
from typing import Any, ClassVar

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from jinja2 import Environment, FileSystemLoader, select_autoescape
from pydantic import BaseModel, Field

from tools import BaseTool
from tools._common import utc_now_iso
from tools.notion_tools import NotionReadPage
from tools.storage_tools import (
    ListAwaitingApproval,
    RemoveApprovedFromAwaiting,
    _read_json_list,
    ingest_index_path,
)


def _gmail_service():
    client_id = os.environ.get("GMAIL_CLIENT_ID")
    client_secret = os.environ.get("GMAIL_CLIENT_SECRET")
    refresh_token = os.environ.get("GMAIL_REFRESH_TOKEN")
    if not all([client_id, client_secret, refresh_token]):
        raise RuntimeError(
            "Gmail is not configured. Set GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, and GMAIL_REFRESH_TOKEN."
        )
    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=["https://www.googleapis.com/auth/gmail.compose"],
    )
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def _render_email_body(pages: list[dict[str, Any]]) -> str:
    template_dir = Path(__file__).resolve().parents[1] / "templates"
    env = Environment(
        loader=FileSystemLoader(str(template_dir)),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = env.get_template("email_draft.html.j2")
    for page in pages:
        page["summary_html"] = html.escape(page.get("summary", "")).replace("\n", "<br/>")
    return template.render(pages=pages, generated_at=utc_now_iso())


def _lookup_ingest_summary(review_id: str) -> tuple[str, str]:
    for row in _read_json_list(ingest_index_path()):
        if row.get("review_id") == review_id:
            return row.get("summary", ""), row.get("source_ref", "")
    return "", ""


class CreateGmailDraftInputs(BaseModel):
    subject: str = Field(description="Email subject line.")
    html_body: str = Field(description="Rendered HTML email body.")


class CreateGmailDraftResult(BaseModel):
    draft_id: str
    message_id: str


class CreateGmailDraft(BaseTool):
    name: ClassVar[str] = "CreateGmailDraft"
    description: ClassVar[str] = (
        "Create a Gmail draft with no recipients. Does not send email."
    )
    pydantic_inputs: ClassVar[type[BaseModel]] = CreateGmailDraftInputs
    output_type: ClassVar[str] = "object"
    output_schema: ClassVar[dict] = CreateGmailDraftResult.model_json_schema()

    def forward(self, subject: str, html_body: str) -> CreateGmailDraftResult:
        service = _gmail_service()
        message = MIMEText(html_body, "html")
        message["Subject"] = subject
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")
        draft = (
            service.users()
            .drafts()
            .create(userId="me", body={"message": {"raw": raw}})
            .execute()
        )
        draft_id = draft.get("id", "")
        message_id = draft.get("message", {}).get("id", "")
        return CreateGmailDraftResult(draft_id=draft_id, message_id=message_id)


class CreateDraftFromApprovedPagesInputs(BaseModel):
    subject: str = Field(
        default="Summary digest draft",
        description="Subject for the combined Gmail draft.",
    )


class ApprovedPageSummary(BaseModel):
    review_id: str
    page_name: str
    source_type: str
    source_ref: str
    summary: str


class CreateDraftFromApprovedPagesResult(BaseModel):
    draft_created: bool
    approved_count: int
    skipped_count: int
    draft_id: str | None = None
    message: str


class CreateDraftFromApprovedPages(BaseTool):
    name: ClassVar[str] = "CreateDraftFromApprovedPages"
    description: ClassVar[str] = (
        "Scan awaiting Notion review pages for APPROVED text, render one Gmail draft, "
        "and remove approved pages from awaiting storage."
    )
    pydantic_inputs: ClassVar[type[BaseModel]] = CreateDraftFromApprovedPagesInputs
    output_type: ClassVar[str] = "object"
    output_schema: ClassVar[dict] = CreateDraftFromApprovedPagesResult.model_json_schema()

    def forward(self, subject: str = "Summary digest draft") -> CreateDraftFromApprovedPagesResult:
        awaiting = ListAwaitingApproval().forward().pages
        if not awaiting:
            return CreateDraftFromApprovedPagesResult(
                draft_created=False,
                approved_count=0,
                skipped_count=0,
                draft_id=None,
                message="No pages in awaiting_approval.json.",
            )

        reader = NotionReadPage()
        approved_pages: list[dict[str, Any]] = []
        skipped = 0

        for page in awaiting:
            read_result = reader.forward(page_id=page.review_notion_page_id)
            if not read_result.is_approved:
                skipped += 1
                continue
            summary, source_ref = _lookup_ingest_summary(page.review_id)
            approved_pages.append(
                {
                    "review_id": page.review_id,
                    "page_name": page.page_name,
                    "source_type": page.source_type,
                    "source_ref": source_ref,
                    "summary": summary or read_result.text,
                }
            )

        if not approved_pages:
            return CreateDraftFromApprovedPagesResult(
                draft_created=False,
                approved_count=0,
                skipped_count=skipped,
                draft_id=None,
                message="No awaiting pages contain APPROVED.",
            )

        html_body = _render_email_body(approved_pages)
        draft = CreateGmailDraft().forward(subject=subject, html_body=html_body)
        review_ids = [page["review_id"] for page in approved_pages]
        RemoveApprovedFromAwaiting().forward(review_ids=review_ids)

        return CreateDraftFromApprovedPagesResult(
            draft_created=True,
            approved_count=len(approved_pages),
            skipped_count=skipped,
            draft_id=draft.draft_id,
            message=f"Created Gmail draft for {len(approved_pages)} approved page(s).",
        )
