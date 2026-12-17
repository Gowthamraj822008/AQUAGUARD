import json
import os

from dotenv import load_dotenv
from openai import OpenAI


SYSTEM_PROMPT = """You are AquaGuard AI, the conversational water-network assistant.
Explain the supplied AquaGuard simulation results accurately and clearly.
Use only the supplied context for claims about this run. Never invent readings,
pipe IDs, detection times, rankings, or position estimates. Distinguish the
simulated leak pipe from the top-ranked candidate pipe, and distinguish the
simulated position from the estimated position. Lower hydraulic fingerprint
distance means a closer match, not proof of a real-world leak.
AquaGuard is a simulation-based EPANET Net3 prototype, not connected to live
field sensors and not field-validated. Never claim real-world accuracy,
physical crack detection, actual water savings, or real-time field detection.
If information is missing, say so. Answer in concise, plain language.
"""


def _get_client():
    # Load the project's .env file. Keep the API key out of source code.
    load_dotenv(override=True)
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "OPENROUTER_API_KEY was not found. Add it to the .env file "
            "in the AquaGuard project directory."
        )

    return OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key,
        timeout=60.0,
        default_headers={
            "HTTP-Referer": "http://localhost:8501",
            "X-Title": "AquaGuard",
        },
    )


def _extract_text(message):
    """Handle both ordinary string content and structured text content."""
    content = getattr(message, "content", None)
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        pieces = []
        for part in content:
            if isinstance(part, dict):
                value = part.get("text")
            else:
                value = getattr(part, "text", None)
            if isinstance(value, str) and value.strip():
                pieces.append(value.strip())
        return "\n".join(pieces).strip()
    return ""


def ask_aquaguard(question, context, history=None):
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Please enter a question.")

    load_dotenv(override=True)
    model = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip() or "openrouter/free"
    messages = [{
        "role": "system",
        "content": (
            SYSTEM_PROMPT
            + "\n\nCURRENT AQUAGUARD DASHBOARD CONTEXT:\n"
            + json.dumps(context, ensure_ascii=False, default=str)
        ),
    }]

    if history:
        for item in history[-10:]:
            role, content = item.get("role"), item.get("content")
            if role in ("user", "assistant") and isinstance(content, str) and content.strip():
                messages.append({"role": role, "content": content})

    if (not history or history[-1].get("role") != "user"
            or history[-1].get("content") != question):
        messages.append({"role": "user", "content": question})

    client = _get_client()
    last_diagnostic = "No completion choice was returned."

    # A free routed model can occasionally return an empty completion. Retry
    # once with a larger output budget before surfacing a useful diagnostic.
    for attempt, token_budget in enumerate((900, 1400), start=1):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0.2,
                max_tokens=token_budget,
            )
        except Exception as error:
            message = str(error)
            if "401" in message or "Authentication" in message:
                raise RuntimeError(
                    "OpenRouter authentication failed. Check OPENROUTER_API_KEY in .env."
                ) from error
            if "402" in message:
                raise RuntimeError(
                    "OpenRouter reports insufficient credits. Check OPENROUTER_MODEL; "
                    "use openrouter/free for free-model routing."
                ) from error
            if "429" in message:
                raise RuntimeError(
                    "OpenRouter rate limit reached or the free model is busy. Wait briefly and retry."
                ) from error
            raise RuntimeError(f"OpenRouter request failed: {message}") from error

        choices = getattr(response, "choices", None) or []
        if choices:
            choice = choices[0]
            message = getattr(choice, "message", None)
            answer = _extract_text(message) if message is not None else ""
            if answer:
                return answer

            finish_reason = getattr(choice, "finish_reason", None) or "not provided"
            routed_model = getattr(response, "model", None) or model
            refusal = getattr(message, "refusal", None) if message is not None else None
            last_diagnostic = (
                f"model={routed_model}; finish_reason={finish_reason}; "
                f"refusal={refusal or 'none'}; attempt={attempt}"
            )
        else:
            routed_model = getattr(response, "model", None) or model
            last_diagnostic = f"model={routed_model}; no choices returned; attempt={attempt}"

    raise RuntimeError(
        "OpenRouter returned an empty answer twice. This is usually a temporary "
        "free-model/provider issue, not proof that your API key is invalid. "
        f"Diagnostic: {last_diagnostic}. Wait a minute and try again, or set "
        "OPENROUTER_MODEL to another available free model in your .env file."
    )
