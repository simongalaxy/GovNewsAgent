import os
from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()


class Settings(BaseSettings):
    
    # logger settings.
    log_path: str
    log_level: str

    # summary report settings.
    summary_report_path: str

    # searching results settings.
    searching_results_path: str

    # processed search results storage settings.
    temp_storage_path: str
        
    # neon connection string.
    neon_connection_str: str
    pgdatabase: str
    
    # ollama localhost settings.
    local_extraction_model: str
    local_summarization_model: str
    # local_ollama_url: str

    # local embedding model settings.
    local_embedding_model: str

    # pydantic settings config.
    model_config = SettingsConfigDict(
        env_file=".env", 
        env_file_encoding="utf-8",
        extra="ignore"
    )
    
    # batch size for processing job ads in batches.
    batch_size: int

# Singleton instance of the settings.
settings = Settings() # type: ignore
