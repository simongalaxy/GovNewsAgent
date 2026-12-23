from pydantic import BaseModel, Field, ConfigDict
from datetime import date
from typing import List, Literal, Optional


class ParsedQuery(BaseModel):
    # Optional: validates types if you reassign fields later (e.g., user_input.start_date = ...)
    model_config = ConfigDict(validate_assignment=True)
    
    start_date: str | None = Field(default=None, description="The beginning date, ISO date format YYYY-MM-DD")
    end_date: str | None = Field(default=None, description="The ending date, ISO date format YYYY-MM-DD")
    departments: List[str] | None = Field(default=None, description="The exact name of the government department, agency, or organization mentioned")
    keywords: List[str] | None = Field(default=None, description="Specific subject-matter nouns or policy topics (e.g., 'housing', 'vaccines', 'tax reform'). Exclude the words like 'news', 'scrape', 'summarize', 'search', 'find'. Empty list if no specific topic is mentioned.")
    action: str | None = Field(default=None, description="A specific operation or task requested by the user (e.g., 'scrape', 'summarize', 'search')")

class NewsItem(BaseModel): # to store the news items that are relevant to the user query.
    id: str = Field(description="ID of the press release")
    title: str = Field(description="title of the press release")
    content: str = Field(description="Raw Content of the press release")
    url: str = Field(description="url of the press release")
    published_date: date = Field(description="Date published the press release")
    key_message: str| None = Field(description="Key message of the press release")
    doc_type: str = Field(description="Type of press release")
    key_message_embeddings: List[float] | None = Field(default=None, description="Embeddings of Key Message")
   
class ClusterSummary(BaseModel):
    topic_label: str = Field(description="A concise, formal subject title covering all releases in this group.")
    comprehensive_summary: str = Field(description="A thorough synthesis combining key facts, figures, dates, and policy details across all releases without repetition.")
    departments_involved: list[str] = Field(description="List of departments or agencies mentioned.")
