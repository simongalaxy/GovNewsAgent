import pandas as pd
import os
from ollama import chat
import ollama
from typing import Dict, List, Any
from datetime import datetime
from pydantic import ValidationError
from pprint import pformat

from src.Data.DataClasses import NewsItem
from src.Util.Settings import settings
from src.Util.logger import Logger


class LLMAgent:
    def __init__(self, logger: Logger):
        self.logger = logger

        # local ollama settings.
        self.local_extraction_model = settings.local_extraction_model
        self.local_summarization_model = settings.local_summarization_model

        # local ollama embedding model settings.
        self.local_embedding_model = settings.local_embedding_model

        # folder path for temperory storage location of processed search results.
        self.temp_storage_path = settings.temp_storage_path
 

    def _format_article_for_extraction(self, search_result: Dict[str, Any]) -> str:
        return (
            f"id: {search_result.get("id")}\n"
            f"title: {search_result.get("title")}\n"
            f"content: {search_result.get("first_two_para")}\n"
            "-----"
        )

    def _export_processed_results_to_excel(self, results: List[Dict[str, Any]]) -> pd.DataFrame:  
            # Convert list of dicts to DataFrame
            df = pd.DataFrame(results)
    
            # Generate filename based on query and timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"processed_search_results_{timestamp}.xlsx"
    
            # Save to Excel
            df.to_excel(os.path.join(self.temp_storage_path, filename), index=False)
            self.logger.info(f"Exported search results to {filename}")
    
            return df.sort_values(by=["subject", "department", "published_date"], ascending=True).reset_index(drop=True)


    def embed_news(self, content: str) -> NewsItem:
            response = ollama.embed(
                model=self.local_embedding_model, 
                input=content
                )
            key_message_embeddings = response["embeddings"][0]
            self.logger.info(f"Embeddings: {key_message_embeddings}")
        
            return key_message_embeddings


    def summarize_content(self, content: str) -> str:
            response = chat(
                model=self.local_summarization_model,
                messages=[
                    {
                        "role": "system",
                        "content": "Summarize the following texts concisely and factually."
                    },
                    {
                        "role": "user",
                        "content": content,
                    },
                ],
                options={"temperature": 0.2}, # Set temperaturee ot 0 for determinstic extraction.
            )
    
            key_message = response.message.content
        
            self.logger.info(f"Key_message: {key_message}")
            self.logger.info("-"*10)            
            
            return key_message
    

    # def extract_data(self, result: Dict[str, Any]) -> Dict[str, Any]:

    #     text = self._format_article_for_extraction(search_result=result)
    #     try:
    #         response = chat(
    #             model=self.local_extraction_model,
    #             messages=[
    #                 {
    #                     "role": "system",
    #                     "content": "Extract structured data from the provided text accurately."
    #                 },
    #                 {
    #                     "role": "user",
    #                     "content": text,
    #                 },
    #             ],
    #             format=ExtractedData.model_json_schema(),
    #             options={"temperature": 0}, # Set temperaturee ot 0 for determinstic extraction.
    #         )

    #         extracted_data = ExtractedData.model_validate_json(response.message.content)

    #         result["department"] = extracted_data.department
    #         result["subject"] = extracted_data.subject

    #         self.logger.info("Search Result (included extracted data): \n%s", pformat(result, indent=2))
            
    #         return result

    #     except ValidationError as e:
    #         self.logger.error(f"Pydantic validation failed for LLM output: {e}")
    #     except Exception as e:
    #         self.logger.error(f"Ollama extraction request failed: {e}")
    #     return None


    

    # def generate_media_summary(self, results: List[Dict[str, Any]]) -> List[str]:

    #     df = self._export_processed_results_to_excel(results=results)

    #     # generate summaries by subjects.
    #     summaries = []

    #     subjects = df["subject"].unique().tolist()
    #     self.logger.info(f"Total {len(subjects)} subjects covered, including: \n%s", subjects)

    #     for i, subject in enumerate(subjects):
    #         content = df[df["subject"] == subject][["published_date", "title", "content"]].to_markdown()
    #         self.logger.info(f"No. {i}/{len(subjects)} Subject: {subject}")
    #         self.logger.info("markdown: \n%s", content)

    #         summary = self._summarize_contents(content=content)
    #         summaries.append(summary)

    #     return summaries
        