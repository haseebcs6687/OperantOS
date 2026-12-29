from typing import Any

from pydantic import BaseModel, Field


class ToolDefinitionResponse(BaseModel):
    name: str
    description: str
    required_scope: str
    risk_level: str
    http_method: str
    endpoint: str
    input_schema: dict[str, Any]
    authorized: bool


class ToolListResponse(BaseModel):
    tools: list[ToolDefinitionResponse]


class ToolExecuteRequest(BaseModel):
    arguments: dict[str, Any] = Field(default_factory=dict)


class ToolExecuteResponse(BaseModel):
    tool_name: str
    status: str
    result: Any
