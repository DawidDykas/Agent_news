"""Ad-hoc crawl4ai scraping utility."""

from crawl4ai import *


async def main(URL: str = "https://www.nbcnews.com/business"):
    """Scrape the business section of the NBC News website.

    :param URL: URL of the website to scrape.
    :returns: Crawl result for the scraped page.
    :rtype: Any
    """
    async with AsyncWebCrawler() as crawler:
        return await crawler.arun(
            url=URL,
        )


# if __name__ == "__main__":
#     results =  asyncio.run(main())
#     print(results.markdown)
