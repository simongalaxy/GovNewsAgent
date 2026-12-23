import asyncio
from pprint import pformat

from src.Util.logger import Logger
from src.Data.DataClasses import ParsedQuery
from src.LLM.OllamaAgent import LLMAgent
from src.WebScraper.NewsScraper import NewsScraper
from src.Database.PG_DBHandler import PG_DBHandler

# main entry point.
async def main():
    
    # initialize classes.
    logger = Logger(__name__).get_logger()
    scraper = NewsScraper(logger=logger)
    dbhandler = PG_DBHandler(logger=logger)
    Agent = LLMAgent(logger=logger)

    search_results = []
    # initialize query loop.
    while True:
        
        # obtain user input and save the information from the parsed query.
        user_input = ParsedQuery()
        user_input.action = input("Enter the actions you want to perform (comma-separated, e.g., scrape, search, summarize) or type 'q' to quit: ")
        if user_input.action.lower() == "q":
            break 

        user_input.start_date = input("Enter the start date (YYYY-MM-DD) or leave blank for no start date: ").strip() or None
        user_input.end_date = input("Enter the end date (YYYY-MM-DD) or leave blank for no end date: ").strip() or None

        if user_input.action.lower() == "scrape":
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
        if "scrape" in user_input.action:
            if user_input.start_date is not None:
                async for news_batch in scraper.scrape_by_duration(parsed_query=user_input):
                    # 拿到一天的資料，立刻寫入資料庫
                    for item in news_batch:
                        # to generate key message embeddings for doc_type = "Press Release", Other assigned None.
                        if item.doc_type == "Press Release":
                            item.key_message_embeddings = Agent.embed_news(content=item.key_message)
                        dbhandler.upsert_news(item=item)
                    logger.info(f"Main Pipeline: Saved {len(news_batch)} items to DB.")
        
        # # # Search and retrieve the scraped news for data extraction.
        else:
            search_results = dbhandler.query_full_text_search(parsed_query=user_input)

            if len(search_results) == 0:
                logger.info("Main Pipeline: No relevant articles found in DB for the given query.")
            else:
                # save the search results in excel file.
                dbhandler.export_to_excel(search_results=search_results, parsed_query=user_input)
                logger.info("Main Pipeline: Exported search results to Excel.")

                # if summarize the search results.
                if "summarize" in user_input.action:
                    logger.info(f"Main Pipeline: Starting data extraction for {len(search_results)} items.")

                    # summarize and embed doc_type other than "Press Release".
                    for result in search_results:
                        if result.get("doc_type") != "Press Release":
                            item.key_message = Agent.summarize_content(content=result["content"])
                            item.key_message_embeddings = Agent.embed_news(content=result["key_message"])
                            dbhandler.upsert_news(item=item)

                    # clustering press release

                    # generate summary for each clusters.

                    # combine summary to report.


                
    return

if __name__ == "__main__":
    asyncio.run(main())
