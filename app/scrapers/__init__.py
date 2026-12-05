"""Source scrapers and their registry."""

from app.scrapers.base import ScrapedArticle, Scraper, ScraperRegistry
from app.scrapers.html_scraper import HTMLScraper
from app.scrapers.rss_scraper import RSSScraper

__all__ = [
    "Scraper",
    "ScrapedArticle",
    "ScraperRegistry",
    "RSSScraper",
    "HTMLScraper",
]
