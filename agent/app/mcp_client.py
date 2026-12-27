# SWE 645 Extra Credit - Agentic Student Survey | Author: Akarsh Reddy Sattu
# Async FastMCP Streamable HTTP client used by the LangGraph agent to call backend survey tools.
import json
import os
from typing import Any, Dict

from fastmcp import Client

MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://localhost:8000/mcp")


def _parse_mcp_result(result: Any) -> Dict[str, Any]:
    # FastMCP 2.x exposes parsed Python objects via result.data
    if hasattr(result, "data") and result.data is not None:
        if isinstance(result.data, dict):
            return result.data
        return {"result": result.data}

    # Fallback: inspect MCP content blocks
    content = getattr(result, "content", result)
    if isinstance(content, list) and content:
        first = content[0]
        text = getattr(first, "text", None) or (first.get("text") if isinstance(first, dict) else str(first))
        try:
            parsed = json.loads(text)
            return parsed if isinstance(parsed, dict) else {"result": parsed}
        except Exception:
            return {"raw": text}

    if isinstance(result, dict):
        return result
    return {"raw": str(result)}


async def call_mcp_tool(tool_name: str, arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    args = {k: v for k, v in (arguments or {}).items() if v is not None}
    async with Client(MCP_SERVER_URL) as client:
        result = await client.call_tool(tool_name, args)
        return _parse_mcp_result(result)