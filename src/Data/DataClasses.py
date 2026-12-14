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
    actions: str | None = Field(default=None, description="A specific operations or tasks requested by the user (e.g., 'scrape', 'summarize', 'search')")


class NewsItem(BaseModel): # to store the news items that are relevant to the user query.
    id: str = Field(description="ID of the press release")
    title: str = Field(description="title of the press release")
    content: str = Field(description="Raw Content of the press release")
    url: str = Field(description="url of the press release")
    published_date: date = Field(description="Date published the press release")

   
# 1. Define the Pydantic schema with clear field descriptions
class PressReleaseData(BaseModel):
    title: str = Field(description="The official title of the press release")
    published_date: date = Field(description="The official publication date of the press release")
    url: str = Field(description="The official URL where the press release is published")
    subject: str = Field(description="The core subject or headline of the press release")
    department: str = Field(description="The specific government department, bureau, or agency issuing the release")
    topics: List[Literal["Business and Finance", "Education", "Work", "Health", "Housing", "Community", "Environment", "Laws and Order", "Infrastructure and Logistics", "Administration and Civic Affairs", "Technology", "Other"]] = Field(
        description="1 to 2 high-level categories for the release from the predefined list"
    )
    summary: str = Field(description="A comprehensive, well-structured summary of 3 to 5 sentences covering all key details.")
