from ollama import chat
from pprint import pformat
from typing import List, Any, Dict, Optional
from datetime import datetime
import os


from src.Util.logger import Logger
from src.Util.Settings import settings
from src.Data.DataClasses import PressReleaseExtraction, ParsedQuery

class OllamaAgent:
    # Default class-level switch (can also be overridden when instantiating: LLMAgent(logger, use_cloud=True))
    USE_CLOUD: bool = False

    def __init__(self, logger: Logger, use_cloud: Optional[bool] = None):
        self.logger = logger
        self.use_cloud = self.USE_CLOUD if use_cloud is None else use_cloud

        # Configure model, URL, API key, and instructor mode based on provider
        if self.use_cloud:
            self.model_name = settings.ollama_cloud_model
            self.base_url = settings.ollama_base_url
            self.api_key = settings.ollama_api_key
            instructor_mode = instructor.Mode.JSON_SCHEMA
            self.logger.info(f"LLMAgent initialized in CLOUD mode [Model: {self.model_name}]")
        else:
            # self.parsing_model_name = settings.local_parsing_model
            self.summarizing_model_name = settings.local_summarizing_model
            self.base_url = settings.local_ollama_url  # e.g. http://localhost:11434/v1
            self.api_key = "ollama"


    def extract_press_release(text: str, model: str = "llama3.2") -> PressReleaseExtraction:
        """Extracts structured metadata and a detailed summary from press release text."""
        prompt = (
            "Analyze the following government press release and extract the required fields. "
            "Ensure the summary is thorough and includes concrete facts, dates, and figures "
            "from the text rather than a single vague sentence.\n\n"
            f"Press Release:\n{text}"
        )

        # 2. Pass the Pydantic JSON schema to Ollama's format parameter
        response = chat(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "You are a precise government data extraction assistant. Output only valid JSON matching the requested schema.",
                },
                {"role": "user", "content": prompt},
            ],
            format=PressReleaseExtraction.model_json_schema(),
            options={
                "temperature": 0.1,  # Low temperature keeps extractions factual and deterministic
            },
        )

        # 3. Validate and parse the JSON response back into the Pydantic object
        return PressReleaseExtraction.model_validate_json(response.message.content)

