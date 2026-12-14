from ollama import AsyncClient
from pprint import pformat
from typing import List, Any, Dict, Optional
from datetime import datetime
import os
import asyncio

from src.Util.logger import Logger
from src.Util.Settings import settings
from src.Data.DataClasses import PressReleaseData, ParsedQuery

class ExtractionAgent:
    def __init__(self, logger: Logger, use_cloud: Optional[bool] = None):
        self.logger = logger

        # local ollama settings.
        self.parsing_model_name = settings.local_parsing_model
        self.base_url = settings.local_ollama_url  # e.g. http://localhost:11434/v1
        self.api_key = "ollama"
        self.client = AsyncClient()

        # Prevents overwhelming local CPU/RAM during batch runs
        self.max_concurrent = 2  # Adjust this number based on your system's capabilities
        self.semaphore = asyncio.Semaphore(self.max_concurrent)


    def _format_article(self, search_result: Dict) -> str:
            return (
                f"Date: {search_result.get('published_date')}\n"
                f"Title: {search_result.get('title')}\n"
                f"Content:\n{search_result.get('content')}\n"
                "-----"
                    )
                
    def _format_batch_of_articles(self, search_results: List[Dict]) -> str:
            """Turn DB rows into a readable block for the LLM."""
            parts = []
            for r in search_results:
                temp = self._format_article(search_result=r)
                parts.append(temp)
            return "\n\n".join(parts)


    async def extract_one(self, text: str) -> PressReleaseData:
        async with self.semaphore:
            response = await self.client.chat(
                model=self.parsing_model_name,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a precise policy analyst. Extract structured metadata and a thorough summary from the press release.",
                    },
                    {"role": "user", "content": text},
                ],
                format=PressReleaseData.model_json_schema(),
                options={"temperature": 0.1},  # Low temp for factual extraction
            )
            temp = PressReleaseData.model_validate_json(response["message"]["content"])
            self.logger.info(f"Extracted PressReleaseData: {temp.model_dump_json(by_alias=True, indent=2)}")
            return temp


    async def extract_batch(self, search_results: List[Dict]) -> List[PressReleaseData]:
        texts = [self._format_batch_of_articles(search_results=[r]) for r in search_results]
        tasks = [self.extract_one(text) for text in texts]
        return await asyncio.gather(*tasks)
