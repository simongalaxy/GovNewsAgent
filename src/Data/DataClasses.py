from pydantic import BaseModel, Field, ConfigDict
from datetime import date
from typing import List, Literal, Optional


PolicyTopic = Literal[
    "Finance & Economy",
    "Innovation & Technology",
    "Housing & Development",
    "Transport & Logistics",
    "Health & Welfare",
    "Education, Youth & Culture",
    "Security & Law",
    "Environment & Municipal",
    "Mainland & External Affairs",
]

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
class ExtractedData(BaseModel):
    title: str = Field(description="The title of the press release, capturing the main announcement or headline.")
    url: str = Field(description="The direct URL link to the press release for reference and verification.")
    published_date: date = Field(description="Date published the press release.")
    department: str = Field(description="The standard English name of specific government department, bureau, or agency issuing the release.")
    topics: PolicyTopic = Field(description="A Major high-level category for the release from the allowed list")
    summary: str = Field(description="A comprehensive, well-structured summary with maximum 800 words covering all key details. The summary should be written in a clear, professional tone, suitable for a policy analyst or government official. It should avoid personal opinions and focus on factual information, providing context and implications of the press release's content.")
    
    