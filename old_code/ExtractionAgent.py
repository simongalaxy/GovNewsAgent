import asyncio
from typing import Any, Dict, List, Optional
from ollama import AsyncClient
from pydantic import ValidationError
from pprint import pformat

from src.Data.DataClasses import ExtractedData
from src.Util.Settings import settings
from src.Util.logger import Logger


class ExtractionAgent:
    def __init__(self, logger: Logger):
        self.logger = logger
        self.parsing_model_name = settings.local_extraction_model
        
        # Configure host if cloud mode is toggled
        self.client = AsyncClient()
        self.max_concurrent = 2
        self.semaphore = asyncio.Semaphore(self.max_concurrent)

    def _format_article_for_summarization(self, search_result: Dict[str, Any]) -> str:
        # Use single quotes inside double-quoted f-strings for compatibility
        return (
            f"Date: {search_result.get('published_date')}\n"
            f"Title: {search_result.get('title')}\n"
            f"URL: {search_result.get('url')}\n"
            f"Content:\n{search_result.get('content')}\n"
            "-----"
        )

    def _format_article_for_extraction(self, search_result: Dict[str, Any]) -> str:
        return (
            f"id: {search_result.get("id")}\n"
            f"title: {search_result.get("title")}\n"
            f"content: {search_result.get("first_two_para")}\n"
            "-----"
        )

    async def _extract_one(self, text: str) -> Optional[ExtractedData]:
        self.logger.info("start extracting data from text.")
        try:
            response = await self.client.chat(
                model=self.parsing_model_name,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a precise policy analyst. Extract structured metadata from the press release."
                        ),
                    },
                    {"role": "user", "content": text},
                ],
                format=ExtractedData.model_json_schema(),
                options={"temperature": 0.1},
            )
            
            raw_content = response["message"]["content"]
            extracted = ExtractedData.model_validate_json(raw_content)
            self.logger.debug(f"ExtractedData: {extracted.model_dump_json(by_alias=True, indent=2)}")
            
            return extracted

        except ValidationError as e:
            self.logger.error(f"Pydantic validation failed for LLM output: {e}")
        except Exception as e:
            self.logger.error(f"Ollama extraction request failed: {e}")
        return None


    async def extract_batch(self, search_results: List[Dict[str, Any]]) -> List[ExtractedData]:
        self.logger.info(f"Start extracting data from {len(search_results)} press releases.")

        async def bounded_extract(result: Dict[str, Any]) -> Optional[ExtractedData]:
            async with self.semaphore:
                text = self._format_article_for_extraction(search_result=result)
                return await self._extract_one(text)

        tasks = [bounded_extract(result=result) for result in search_results]
        results = await asyncio.gather(*tasks)

        # Filter out failed extractions (None) so return type strictly matches List[ExtractedData]
        # valid_extractions = [item for item in results if item is not None]

        valid_extractions = []
        for item in results:
            if item is not None:
                for result in search_results:
                    if item.id == result.id:
                        result["department"] = item.department
                        result["subject"] = item.subject

        self.logger.info(f"Extraction completed: {len(valid_extractions)}/{len(search_results)} succeeded.")

        # print out updated search_results:
        for i, item in enumerate(search_results):
            self.logger.info(f"search result - No.{i}: \n%s", pformat(item, indent=2))
        
        return search_results
