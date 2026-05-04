from __future__ import annotations

import os

from dotenv import load_dotenv
from openai import OpenAI

from core.config import (
    ENV_AZURE_OPENAI_API_KEY,
    ENV_AZURE_RESOURCE_NAME,
    ENV_AZURE_MODEL_DEPLOYMENT,
    OPENAI_TIMEOUT_SECONDS,
)

load_dotenv()


class OpenAIClient:
    def __init__(self):
        api_key = os.getenv(ENV_AZURE_OPENAI_API_KEY)
        resource_name = os.getenv(ENV_AZURE_RESOURCE_NAME)
        model_deployment    = os.getenv(ENV_AZURE_MODEL_DEPLOYMENT)

        if not api_key or not resource_name:
            raise ValueError(
                f"Missing environment variables: {ENV_AZURE_OPENAI_API_KEY} or {ENV_AZURE_RESOURCE_NAME}. "
                "Please set them in your .env file."
            )

        self.model = model_deployment
        self.client = OpenAI(
            api_key  = api_key,
            base_url = f"https://{resource_name}.openai.azure.com/openai/v1/",
            timeout  = OPENAI_TIMEOUT_SECONDS,
        )

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ]
        )
        return (response.choices[0].message.content or "").strip()