import asyncio
from crawl4ai import *

async def main(URL: str = "https://www.nbcnews.com/business"):
    """
    Main function to scrape the business section of NBC News website

    Parameters:
        URL (str): URL of the website to scrape

    Returns:
        str: HTML content of the scraped website
    """ 
    async with AsyncWebCrawler() as crawler:
        result = await crawler.arun(
            url = URL,
        )
        return result

# if __name__ == "__main__":
#     results =  asyncio.run(main())
#     print(results.markdown)