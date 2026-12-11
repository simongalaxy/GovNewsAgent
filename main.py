import asyncio
from pprint import pformat

from src.Util.logger import Logger
from src.Data.DataClasses import NewsItem, ParsedQuery, PressReleaseSummary
from src.LLM.LLMAgent import LLMAgent
from src.WebScraper.NewsScraper import NewsScraper
from src.Database.PG_DBHandler import PG_DBHandler

# main entry point.
async def main():
    
    # initialize classes.
    logger = Logger(__name__).get_logger()
    scraper = NewsScraper(logger=logger)
    agent = LLMAgent(logger=logger)
    dbhandler = PG_DBHandler(logger=logger)

    search_results = []
    # initialize query loop.
    while True:
        # original_query = input("Enter the query to the Gov News or type 'q' for exit:")
        # logger.info(f"User Query stored in state: {original_query}")
        # if original_query.lower() == "q":
        #     break
        
        # parse the user query.
        # parsed_query = await agent.parse_query(original_query=original_query)
        
        # obtain user input and save the information from the parsed query.
        user_input = ParsedQuery()
        user_input.actions = input("Enter the actions you want to perform (comma-separated, e.g., scrape, search, summarize) or type 'q' to quit: ")
        if user_input.actions.lower() == "q":
            break 

        user_input.start_date = input("Enter the start date (YYYY-MM-DD) or leave blank for no start date: ")
        user_input.end_date = input("Enter the end date (YYYY-MM-DD) or leave blank for no end date: ")
        
        if user_input.actions.lower() == "scrape":
            user_input.departments = None
            user_input.keywords = None
        else:
            raw_depts = input("Enter the departments (separated by ';') or leave blank for no departments: ").strip()
            user_input.departments = [d.strip() for d in raw_depts.split(";") if d.strip()]

            raw_keywords = input("Enter the keywords (separated by ';') or leave blank for no keywords: ").strip()
            user_input.keywords = [k.strip() for k in raw_keywords.split(";") if k.strip()]

        logger.info(f"User Input stored in state: {user_input.model_dump_json(by_alias=True, indent=2)}")
        
        # scenriario: "scrape", "search", "summarize"
        # Scrape all relevant news based on parsed_query.
        if user_input.start_date is not None and "scrape" in user_input.actions:
            async for news_batch in scraper.scrape_by_duration(parsed_query=user_input):
                # 拿到一天的資料，立刻寫入資料庫
                for item in news_batch:
                    dbhandler.upsert_news(item=item)
                logger.info(f"Main Pipeline: Saved {len(news_batch)} items to DB.")

        # # Search and retrieve the scraped news for data extraction.
        if "search" in user_input.actions:
            search_results = dbhandler.query_full_text_search(parsed_query=user_input)
            export_to_excel = input("Do you want to export the search results to Excel? (y/n): ")
            if export_to_excel.lower() == 'y':
                dbhandler.export_to_excel(search_results=search_results, parsed_query=user_input)
                logger.info("Main Pipeline: Exported search results to Excel.")
                
        # # Summarize the retrieved news articles.
        if "summarize" in user_input.actions:
            search_results = dbhandler.query_full_text_search(parsed_query=user_input)
            if search_results:
                logger.info(f"Main Pipeline: Retrieved {len(search_results)} items from DB for data extraction.")

                # Generate summary for each news item in the search results.
                summary_results = []
                for news_item in search_results:
                    summary = await agent.summarize_press_release(search_result=news_item)
                    summary_results.append(summary)
                    logger.info(f"Main Pipeline: Generated summary for news item: \n{summary.model_dump_json(by_alias=True, indent=2)}")
                
                # Generate summary in markdown format.
                # summary = await agent.generate_media_report(search_results=summary_results)
            else:
                logger.info("Main Pipeline: No relevant articles found in DB for the given query.")
        
    return

if __name__ == "__main__":
    asyncio.run(main())
 