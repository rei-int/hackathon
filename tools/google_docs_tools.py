from __future__ import annotations

from typing import ClassVar

from pydantic import BaseModel, Field

from tools import BaseTool


class GoogleDocReadInputs(BaseModel):
    document_id: str = Field(description="Google Docs document id or URL.")


class GoogleDocReadResult(BaseModel):
    configured: bool
    text: str
    message: str


class GoogleDocRead(BaseTool):
    name: ClassVar[str] = "GoogleDocRead"
    description: ClassVar[str] = (
        "Read a Google Doc. Not configured in MVP; returns a clear setup message."
    )
    pydantic_inputs: ClassVar[type[BaseModel]] = GoogleDocReadInputs
    output_type: ClassVar[str] = "object"
    output_schema: ClassVar[dict] = GoogleDocReadResult.model_json_schema()

    def forward(self, document_id: str) -> GoogleDocReadResult:
        return GoogleDocReadResult(
            configured=False,
            text="",
            message=(
                "Google Docs ingestion is not configured yet. "
                f"Requested document_id={document_id}. "
                "Set GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, and GOOGLE_REFRESH_TOKEN to enable."
            ),
        )
