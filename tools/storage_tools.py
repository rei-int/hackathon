from __future__ import annotations

from typing import Any, ClassVar

from pydantic import BaseModel, Field

from tools._common import (
    _read_json_list,
    _write_json_list,
    awaiting_approval_path,
    ingest_index_path,
    new_review_id,
    utc_now_iso,
)
from tools import BaseTool


class SaveIngestRecordInputs(BaseModel):
    source_type: str = Field(description="Source type: notion, google_doc, or excel.")
    source_ref: str = Field(description="Original source identifier or URL.")
    source_title: str = Field(description="Human-readable source title.")
    raw_content: str = Field(description="Normalized raw content from the source.")
    summary: str = Field(description="LLM-generated summary.")


class SaveIngestRecordResult(BaseModel):
    ingest_id: str
    review_id: str
    status: str


class SaveIngestRecord(BaseTool):
    name: ClassVar[str] = "SaveIngestRecord"
    description: ClassVar[str] = (
        "Persist an ingest record and return ingest_id and a new review_id."
    )
    pydantic_inputs: ClassVar[type[BaseModel]] = SaveIngestRecordInputs
    output_type: ClassVar[str] = "object"
    output_schema: ClassVar[dict] = SaveIngestRecordResult.model_json_schema()

    def forward(
        self,
        source_type: str,
        source_ref: str,
        source_title: str,
        raw_content: str,
        summary: str,
    ) -> SaveIngestRecordResult:
        ingest_id = new_review_id()
        review_id = new_review_id()
        record = {
            "id": ingest_id,
            "review_id": review_id,
            "source_type": source_type,
            "source_ref": source_ref,
            "source_title": source_title,
            "fetched_at": utc_now_iso(),
            "raw_content": raw_content,
            "summary": summary,
            "review_notion_page_id": None,
            "status": "pending_review",
        }
        rows = _read_json_list(ingest_index_path())
        rows.append(record)
        _write_json_list(ingest_index_path(), rows)
        return SaveIngestRecordResult(
            ingest_id=ingest_id,
            review_id=review_id,
            status="pending_review",
        )


class RegisterAwaitingApprovalInputs(BaseModel):
    review_id: str = Field(description="Unique review id from SaveIngestRecord.")
    review_notion_page_id: str = Field(description="Notion page id for the review page.")
    page_name: str = Field(description="Title of the created Notion review page.")
    source_type: str = Field(description="Source type for this review page.")


class RegisterAwaitingApprovalResult(BaseModel):
    review_id: str
    page_name: str
    awaiting_count: int


class RegisterAwaitingApproval(BaseTool):
    name: ClassVar[str] = "RegisterAwaitingApproval"
    description: ClassVar[str] = (
        "Register a Notion review page in awaiting_approval.json and link it to the ingest record."
    )
    pydantic_inputs: ClassVar[type[BaseModel]] = RegisterAwaitingApprovalInputs
    output_type: ClassVar[str] = "object"
    output_schema: ClassVar[dict] = RegisterAwaitingApprovalResult.model_json_schema()

    def forward(
        self,
        review_id: str,
        review_notion_page_id: str,
        page_name: str,
        source_type: str,
    ) -> RegisterAwaitingApprovalResult:
        awaiting = _read_json_list(awaiting_approval_path())
        awaiting.append(
            {
                "review_id": review_id,
                "review_notion_page_id": review_notion_page_id,
                "page_name": page_name,
                "source_type": source_type,
                "created_at": utc_now_iso(),
            }
        )
        _write_json_list(awaiting_approval_path(), awaiting)

        ingest_rows = _read_json_list(ingest_index_path())
        for row in ingest_rows:
            if row.get("review_id") == review_id:
                row["review_notion_page_id"] = review_notion_page_id
        _write_json_list(ingest_index_path(), ingest_rows)

        return RegisterAwaitingApprovalResult(
            review_id=review_id,
            page_name=page_name,
            awaiting_count=len(awaiting),
        )


class ListAwaitingApprovalInputs(BaseModel):
    pass


class AwaitingPage(BaseModel):
    review_id: str
    review_notion_page_id: str
    page_name: str
    source_type: str
    created_at: str


class ListAwaitingApprovalResult(BaseModel):
    pages: list[AwaitingPage]


class ListAwaitingApproval(BaseTool):
    name: ClassVar[str] = "ListAwaitingApproval"
    description: ClassVar[str] = "List all review pages currently awaiting approval."
    pydantic_inputs: ClassVar[type[BaseModel]] = ListAwaitingApprovalInputs
    output_type: ClassVar[str] = "object"
    output_schema: ClassVar[dict] = ListAwaitingApprovalResult.model_json_schema()

    def forward(self) -> ListAwaitingApprovalResult:
        rows = _read_json_list(awaiting_approval_path())
        pages = [AwaitingPage(**row) for row in rows]
        return ListAwaitingApprovalResult(pages=pages)


class RemoveApprovedFromAwaitingInputs(BaseModel):
    review_ids: list[str] = Field(description="Review ids to remove from awaiting storage.")


class RemoveApprovedFromAwaitingResult(BaseModel):
    removed_count: int
    remaining_count: int


class RemoveApprovedFromAwaiting(BaseTool):
    name: ClassVar[str] = "RemoveApprovedFromAwaiting"
    description: ClassVar[str] = (
        "Remove approved review pages from awaiting_approval.json and mark ingest records draft_created."
    )
    pydantic_inputs: ClassVar[type[BaseModel]] = RemoveApprovedFromAwaitingInputs
    output_type: ClassVar[str] = "object"
    output_schema: ClassVar[dict] = RemoveApprovedFromAwaitingResult.model_json_schema()

    def forward(self, review_ids: list[str]) -> RemoveApprovedFromAwaitingResult:
        review_id_set = set(review_ids)
        awaiting = _read_json_list(awaiting_approval_path())
        kept = [row for row in awaiting if row.get("review_id") not in review_id_set]
        removed_count = len(awaiting) - len(kept)
        _write_json_list(awaiting_approval_path(), kept)

        ingest_rows = _read_json_list(ingest_index_path())
        for row in ingest_rows:
            if row.get("review_id") in review_id_set:
                row["status"] = "draft_created"
        _write_json_list(ingest_index_path(), ingest_rows)

        return RemoveApprovedFromAwaitingResult(
            removed_count=removed_count,
            remaining_count=len(kept),
        )
