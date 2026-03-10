"""
OpenRouter AI client — OpenAI-compatible SDK pointed at OpenRouter.
Model: arcee-ai/trinity-large-preview:free
"""

from openai import AsyncOpenAI
from core.config import settings
from loguru import logger
from typing import Optional
import asyncio


def get_client() -> AsyncOpenAI:
    return AsyncOpenAI(
        api_key=settings.openrouter_api_key,
        base_url=settings.openrouter_base_url,
        default_headers={
            "HTTP-Referer": "https://logidq.platform",
            "X-Title": "LogiDQ Data Quality Platform",
        },
        timeout=60.0,  # 60 second timeout
    )


async def chat(
    system: str,
    user: str,
    model: Optional[str] = None,
    temperature: float = 0.1,
    max_tokens: int = 2048,
) -> str:
    """Single-turn chat completion via OpenRouter."""
    client = get_client()
    mdl = model or settings.openrouter_model
    logger.info(f"Calling OpenRouter API with model: {mdl}")
    try:
        # Add an additional timeout wrapper to prevent hanging
        resp = await asyncio.wait_for(
            client.chat.completions.create(
                model=mdl,
                temperature=temperature,
                max_tokens=max_tokens,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            ),
            timeout=90.0  # 90 second total timeout
        )
        logger.info("OpenRouter API call completed successfully")
        content = resp.choices[0].message.content or ""
        return content
    except asyncio.TimeoutError:
        logger.error("OpenRouter call timed out after 90 seconds")
        raise TimeoutError("AI generation timed out - please try again")
    except Exception as e:
        logger.error(f"OpenRouter call failed: {e}")
        raise
