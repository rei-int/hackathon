"""Minimal BaseTool shim for local testing without trase-os-sdk installed."""

from __future__ import annotations

from typing import Any, ClassVar

from pydantic import BaseModel


class BaseTool:
    name: ClassVar[str]
    description: ClassVar[str]
    pydantic_inputs: ClassVar[type[BaseModel]]
    output_type: ClassVar[str] = "object"
    output_schema: ClassVar[dict]

    def forward(self, **kwargs: Any) -> Any:  # noqa: ANN401
        raise NotImplementedError
