from __future__ import annotations

import os

from dotenv import load_dotenv
from openai import OpenAI

from core.config import (
    ENV_OPENAI_API_KEY,
    OPENAI_MODEL,
    OPENAI_TIMEOUT_SECONDS,
)

load_dotenv()


class OpenAIClient:
    def __init__(self, model: str = OPENAI_MODEL):
        api_key = os.getenv(ENV_OPENAI_API_KEY)
        if not api_key:
            raise ValueError(
                f"Missing environment variable: {ENV_OPENAI_API_KEY}. "
                "Please set it in your .env file."
            )

        self.model = model
        self.client = OpenAI(api_key=api_key, timeout=OPENAI_TIMEOUT_SECONDS)

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        response = self.client.responses.create(
            model=self.model,
            instructions=system_prompt,
            input=user_prompt,
        )
        return (response.output_text or "").strip()