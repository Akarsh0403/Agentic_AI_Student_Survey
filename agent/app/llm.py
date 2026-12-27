# SWE 645 Extra Credit - Agentic Student Survey | Author: Akarsh Reddy Sattu
# LLM provider factory supporting Google Gemini and OpenAI, plus structured JSON extraction helpers.
import json
import os
import re
from typing import Any, Dict

from langchain_core.messages import HumanMessage, SystemMessage


def get_llm():
    provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()

    if provider == "openai":
        from langchain_openai import ChatOpenAI

        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is not set.")
        model = os.getenv("LLM_MODEL", "gpt-4o-mini")
        return ChatOpenAI(model=model, api_key=api_key, temperature=0)

    # Default: Google Gemini
    from langchain_google_genai import ChatGoogleGenerativeAI

    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY (or GOOGLE_API_KEY) is not set.")
    model = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")
    return ChatGoogleGenerativeAI(model=model, google_api_key=api_key, temperature=0)


def _extract_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
        return "\n".join(parts)
    return str(content)


async def invoke_llm_text(system_prompt: str, user_prompt: str) -> str:
    llm = get_llm()
    response = await llm.ainvoke(
        [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ]
    )
    return _extract_text(response.content).strip()


async def invoke_llm_json(system_prompt: str, user_prompt: str) -> Dict[str, Any]:
    raw = await invoke_llm_text(
        system_prompt + "\n\nRespond ONLY with a single valid JSON object. No markdown fences or extra commentary.",
        user_prompt,
    )
    cleaned = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned).strip()

    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else {"value": parsed}
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if match:
            try:
                parsed = json.loads(match.group(0))
                return parsed if isinstance(parsed, dict) else {"value": parsed}
            except json.JSONDecodeError:
                pass
        return {}