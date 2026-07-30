from __future__ import annotations

import os
from typing import Any, ClassVar

from notion_client import Client
from notion_client.errors import APIResponseError
from pydantic import BaseModel, Field

from tools import BaseTool
from tools._common import page_contains_approved, utc_now_iso


def _notion_client() -> Client:
    token = os.environ.get("NOTION_API_KEY")
    if not token:
        raise RuntimeError("NOTION_API_KEY is not set")
    return Client(auth=token)


def _blocks_to_text(blocks: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for block in blocks:
        block_type = block.get("type")
        if not block_type:
            continue
        payload = block.get(block_type, {})
        rich_text = payload.get("rich_text", [])
        line = "".join(part.get("plain_text", "") for part in rich_text)
        if line:
            parts.append(line)
    return "\n".join(parts)


def _fetch_page_text(client: Client, page_id: str) -> str:
    title = ""
    page = client.pages.retrieve(page_id=page_id)
    for prop in page.get("properties", {}).values():
        if prop.get("type") == "title":
            title = "".join(t.get("plain_text", "") for t in prop.get("title", []))
            break

    blocks: list[dict[str, Any]] = []
    cursor = None
    while True:
        response = client.blocks.children.list(block_id=page_id, start_cursor=cursor)
        blocks.extend(response.get("results", []))
        if not response.get("has_more"):
            break
        cursor = response.get("next_cursor")

    body = _blocks_to_text(blocks)
    if title:
        return f"{title}\n\n{body}".strip()
    return body.strip()


class NotionReadPageInputs(BaseModel):
    page_id: str = Field(description="Notion page id to read.")


class NotionReadPageResult(BaseModel):
    page_id: str
    text: str
    is_approved: bool


class NotionReadPage(BaseTool):
    name: ClassVar[str] = "NotionReadPage"
    description: ClassVar[str] = (
        "Read a Notion page as plain text and report whether it contains APPROVED."
    )
    pydantic_inputs: ClassVar[type[BaseModel]] = NotionReadPageInputs
    output_type: ClassVar[str] = "object"
    output_schema: ClassVar[dict] = NotionReadPageResult.model_json_schema()

    def forward(self, page_id: str) -> NotionReadPageResult:
        client = _notion_client()
        text = _fetch_page_text(client, page_id)
        return NotionReadPageResult(
            page_id=page_id,
            text=text,
            is_approved=page_contains_approved(text),
        )


class NotionCreateReviewPageInputs(BaseModel):
    review_id: str = Field(description="Unique review id for this ingest.")
    source_type: str = Field(description="Source type: notion, google_doc, or excel.")
    source_ref: str = Field(description="Original source identifier or URL.")
    source_title: str = Field(description="Human-readable source title.")
    summary: str = Field(description="Summary to place on the review page.")


class NotionCreateReviewPageResult(BaseModel):
    review_notion_page_id: str
    page_name: str
    page_url: str


class NotionCreateReviewPage(BaseTool):
    name: ClassVar[str] = "NotionCreateReviewPage"
    description: ClassVar[str] = (
        "Create a unified Notion review page for any source type using the standard template."
    )
    pydantic_inputs: ClassVar[type[BaseModel]] = NotionCreateReviewPageInputs
    output_type: ClassVar[str] = "object"
    output_schema: ClassVar[dict] = NotionCreateReviewPageResult.model_json_schema()

    def forward(
        self,
        review_id: str,
        source_type: str,
        source_ref: str,
        source_title: str,
        summary: str,
    ) -> NotionCreateReviewPageResult:
        parent_id = os.environ.get("NOTION_REVIEW_PARENT_PAGE_ID")
        if not parent_id:
            raise RuntimeError("NOTION_REVIEW_PARENT_PAGE_ID is not set")

        page_name = f"Review: {source_title}"
        created_at = utc_now_iso()
        client = _notion_client()

        children = [
            _heading("Source"),
            _paragraph(f"Source type: {source_type}"),
            _paragraph(f"Source ref: {source_ref}"),
            _paragraph(f"Ingested: {created_at}"),
            _paragraph(f"Review ID: {review_id}"),
            _heading("Summary"),
            _paragraph(summary),
            _heading("Status"),
            _paragraph(
                "Pending review. When ready, add a new line containing only APPROVED."
            ),
        ]

        try:
            page = client.pages.create(
                parent={"page_id": parent_id},
                properties={
                    "title": {
                        "title": [{"type": "text", "text": {"content": page_name[:2000]}}],
                    }
                },
                children=children,
            )
        except APIResponseError as exc:
            raise RuntimeError(f"Failed to create Notion review page: {exc}") from exc

        page_id = page["id"]
        page_url = page.get("url", "")
        return NotionCreateReviewPageResult(
            review_notion_page_id=page_id,
            page_name=page_name,
            page_url=page_url,
        )


def _rich_text(content: str) -> list[dict[str, str]]:
    return [{"type": "text", "text": {"content": content[:2000]}}]


def _paragraph(text: str) -> dict[str, Any]:
    return {"object": "block", "type": "paragraph", "paragraph": {"rich_text": _rich_text(text)}}


def _heading(text: str) -> dict[str, Any]:
    return {
        "object": "block",
        "type": "heading_2",
        "heading_2": {"rich_text": _rich_text(text)},
    }
