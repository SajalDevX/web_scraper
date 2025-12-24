"""
Site-Specific Extractors for StartupScraperAI
Parses startup ideas from various platforms
"""
import hashlib
import json
import logging
import re
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup, Tag

from models import StartupIdea, IdeaCategory
from scraper_engine import ScrapedPage, ScraperEngine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def generate_id(name: str, source: str) -> str:
    """Generate unique ID for a startup idea"""
    key = f"{name}:{source}".lower()
    return hashlib.md5(key.encode()).hexdigest()[:12]


class BaseExtractor(ABC):
    """Base class for site-specific extractors"""

    platform_name: str = "unknown"
    base_url: str = ""

    def __init__(self, scraper: ScraperEngine):
        self.scraper = scraper

    @abstractmethod
    def extract_ideas(self, page: ScrapedPage) -> List[StartupIdea]:
        """Extract startup ideas from a scraped page"""
        pass

    @abstractmethod
    def get_listing_urls(self) -> List[str]:
        """Get URLs to scrape for listings"""
        pass

    def clean_text(self, text: str) -> str:
        """Clean extracted text"""
        if not text:
            return ""
        return re.sub(r'\s+', ' ', text).strip()

    def extract_all(self) -> List[StartupIdea]:
        """Extract all ideas from this platform"""
        ideas = []
        urls = self.get_listing_urls()

        for url in urls:
            logger.info(f"Scraping {url}")
            page = self.scraper.scrape(url, force_selenium=True)
            if page:
                extracted = self.extract_ideas(page)
                ideas.extend(extracted)
                logger.info(f"Extracted {len(extracted)} ideas from {url}")

        return ideas


class ProductHuntExtractor(BaseExtractor):
    """Extract startup ideas from Product Hunt"""

    platform_name = "ProductHunt"
    base_url = "https://www.producthunt.com"

    def get_listing_urls(self) -> List[str]:
        return [
            f"{self.base_url}/topics/artificial-intelligence",
            f"{self.base_url}/topics/saas",
            f"{self.base_url}/topics/developer-tools",
            f"{self.base_url}/topics/productivity",
            f"{self.base_url}/topics/fintech",
            f"{self.base_url}/topics/health-fitness",
            f"{self.base_url}/",  # Homepage for trending
        ]

    def extract_ideas(self, page: ScrapedPage) -> List[StartupIdea]:
        ideas = []
        soup = page.soup

        # Product Hunt uses different selectors based on page type
        # Try multiple selector patterns
        product_selectors = [
            'div[data-test="product-item"]',
            'div[class*="styles_item"]',
            'article',
            'div[class*="ProductItem"]',
        ]

        products = []
        for selector in product_selectors:
            products = soup.select(selector)
            if products:
                break

        for product in products[:20]:  # Limit per page
            try:
                # Extract name
                name_el = product.select_one('h3, h2, [class*="name"], [class*="title"]')
                name = self.clean_text(name_el.get_text()) if name_el else None

                if not name or len(name) < 2:
                    continue

                # Extract tagline/description
                tagline_el = product.select_one('p, [class*="tagline"], [class*="description"]')
                tagline = self.clean_text(tagline_el.get_text()) if tagline_el else ""

                # Extract link
                link_el = product.select_one('a[href*="/posts/"], a[href*="/products/"]')
                link = urljoin(self.base_url, link_el['href']) if link_el else page.url

                # Extract upvotes
                upvote_el = product.select_one('[class*="vote"], [class*="upvote"], button')
                upvotes = None
                if upvote_el:
                    upvote_text = upvote_el.get_text()
                    numbers = re.findall(r'\d+', upvote_text)
                    if numbers:
                        upvotes = int(numbers[0])

                # Extract topics/tags
                tags = []
                tag_els = product.select('[class*="topic"], [class*="tag"]')
                for tag_el in tag_els[:5]:
                    tags.append(self.clean_text(tag_el.get_text()))

                idea = StartupIdea(
                    id=generate_id(name, self.platform_name),
                    name=name,
                    description=tagline or f"A product from Product Hunt",
                    tagline=tagline,
                    source_url=link,
                    source_platform=self.platform_name,
                    website=link,
                    upvotes=upvotes,
                    tags=tags,
                    raw_data={"html": str(product)[:500]}
                )
                ideas.append(idea)

            except Exception as e:
                logger.debug(f"Error extracting product: {e}")
                continue

        return ideas


class BetaListExtractor(BaseExtractor):
    """Extract startup ideas from BetaList"""

    platform_name = "BetaList"
    base_url = "https://betalist.com"

    def get_listing_urls(self) -> List[str]:
        return [
            f"{self.base_url}/startups",
            f"{self.base_url}/startups?page=2",
            f"{self.base_url}/startups?page=3",
        ]

    def extract_ideas(self, page: ScrapedPage) -> List[StartupIdea]:
        ideas = []
        soup = page.soup

        # BetaList startup cards
        startups = soup.select('article, div[class*="startup"], div[class*="card"]')

        for startup in startups[:20]:
            try:
                name_el = startup.select_one('h2, h3, [class*="name"], [class*="title"]')
                name = self.clean_text(name_el.get_text()) if name_el else None

                if not name or len(name) < 2:
                    continue

                desc_el = startup.select_one('p, [class*="description"], [class*="pitch"]')
                description = self.clean_text(desc_el.get_text()) if desc_el else ""

                link_el = startup.select_one('a')
                link = urljoin(self.base_url, link_el['href']) if link_el else page.url

                tags = []
                tag_els = startup.select('[class*="tag"], [class*="category"]')
                for tag_el in tag_els[:5]:
                    tags.append(self.clean_text(tag_el.get_text()))

                idea = StartupIdea(
                    id=generate_id(name, self.platform_name),
                    name=name,
                    description=description or f"A startup from BetaList",
                    tagline=description[:100] if description else None,
                    source_url=link,
                    source_platform=self.platform_name,
                    tags=tags,
                )
                ideas.append(idea)

            except Exception as e:
                logger.debug(f"Error extracting startup: {e}")
                continue

        return ideas


class IndieHackersExtractor(BaseExtractor):
    """Extract startup ideas from Indie Hackers"""

    platform_name = "IndieHackers"
    base_url = "https://www.indiehackers.com"

    def get_listing_urls(self) -> List[str]:
        return [
            f"{self.base_url}/products",
            f"{self.base_url}/products?sorting=newest",
            f"{self.base_url}/products?sorting=most-revenue",
        ]

    def extract_ideas(self, page: ScrapedPage) -> List[StartupIdea]:
        ideas = []
        soup = page.soup

        products = soup.select('div[class*="product"], article, div[class*="card"]')

        for product in products[:20]:
            try:
                name_el = product.select_one('h2, h3, [class*="name"], [class*="title"]')
                name = self.clean_text(name_el.get_text()) if name_el else None

                if not name or len(name) < 2:
                    continue

                desc_el = product.select_one('p, [class*="description"], [class*="tagline"]')
                description = self.clean_text(desc_el.get_text()) if desc_el else ""

                # Revenue info
                revenue_el = product.select_one('[class*="revenue"], [class*="mrr"]')
                revenue = self.clean_text(revenue_el.get_text()) if revenue_el else None

                link_el = product.select_one('a[href*="/product/"]')
                link = urljoin(self.base_url, link_el['href']) if link_el else page.url

                idea = StartupIdea(
                    id=generate_id(name, self.platform_name),
                    name=name,
                    description=description or f"A product from Indie Hackers",
                    tagline=description[:100] if description else None,
                    source_url=link,
                    source_platform=self.platform_name,
                    raw_data={"revenue": revenue} if revenue else {},
                )
                ideas.append(idea)

            except Exception as e:
                logger.debug(f"Error extracting product: {e}")
                continue

        return ideas


class YCombinatorExtractor(BaseExtractor):
    """Extract startup ideas from Y Combinator"""

    platform_name = "YCombinator"
    base_url = "https://www.ycombinator.com"

    def get_listing_urls(self) -> List[str]:
        return [
            f"{self.base_url}/companies",
            f"{self.base_url}/companies?batch=W24",
            f"{self.base_url}/companies?batch=S24",
            f"{self.base_url}/companies?industry=B2B",
            f"{self.base_url}/companies?industry=Consumer",
        ]

    def extract_ideas(self, page: ScrapedPage) -> List[StartupIdea]:
        ideas = []
        soup = page.soup

        # YC company cards
        companies = soup.select('a[class*="Company"], div[class*="company"], div[class*="_company"]')

        for company in companies[:30]:
            try:
                name_el = company.select_one('span[class*="name"], h2, h3, [class*="coName"]')
                name = self.clean_text(name_el.get_text()) if name_el else None

                if not name or len(name) < 2:
                    continue

                desc_el = company.select_one('span[class*="description"], p, [class*="oneLiner"]')
                description = self.clean_text(desc_el.get_text()) if desc_el else ""

                # Batch info
                batch_el = company.select_one('[class*="batch"], [class*="pillWrapper"]')
                batch = self.clean_text(batch_el.get_text()) if batch_el else None

                # Industry tags
                tags = []
                tag_els = company.select('[class*="pill"], [class*="tag"]')
                for tag_el in tag_els[:5]:
                    tag_text = self.clean_text(tag_el.get_text())
                    if tag_text and tag_text not in tags:
                        tags.append(tag_text)

                link = company.get('href', '')
                if link:
                    link = urljoin(self.base_url, link)
                else:
                    link = page.url

                idea = StartupIdea(
                    id=generate_id(name, self.platform_name),
                    name=name,
                    description=description or f"A Y Combinator company",
                    tagline=description[:100] if description else None,
                    source_url=link,
                    source_platform=self.platform_name,
                    tags=tags,
                    raw_data={"batch": batch} if batch else {},
                )
                ideas.append(idea)

            except Exception as e:
                logger.debug(f"Error extracting company: {e}")
                continue

        return ideas


class HackerNewsExtractor(BaseExtractor):
    """Extract startup ideas from Hacker News (Show HN)"""

    platform_name = "HackerNews"
    base_url = "https://news.ycombinator.com"

    def get_listing_urls(self) -> List[str]:
        return [
            f"{self.base_url}/show",
            f"{self.base_url}/shownew",
        ]

    def extract_ideas(self, page: ScrapedPage) -> List[StartupIdea]:
        ideas = []
        soup = page.soup

        # HN uses table-based layout
        items = soup.select('tr.athing')

        for item in items[:30]:
            try:
                # Title and link
                title_el = item.select_one('span.titleline a')
                if not title_el:
                    continue

                title = self.clean_text(title_el.get_text())

                # Filter for Show HN posts
                if not title.lower().startswith('show hn'):
                    continue

                # Clean the title
                name = re.sub(r'^show hn[:\s]*', '', title, flags=re.IGNORECASE).strip()
                if not name or len(name) < 3:
                    continue

                link = title_el.get('href', '')
                if link and not link.startswith('http'):
                    link = urljoin(self.base_url, link)

                # Get score and comments from subtext
                subtext_row = item.find_next_sibling('tr')
                score = None
                comments = None

                if subtext_row:
                    score_el = subtext_row.select_one('span.score')
                    if score_el:
                        score_match = re.search(r'(\d+)', score_el.get_text())
                        if score_match:
                            score = int(score_match.group(1))

                    comment_el = subtext_row.select_one('a[href*="item?id="]')
                    if comment_el:
                        comment_match = re.search(r'(\d+)', comment_el.get_text())
                        if comment_match:
                            comments = int(comment_match.group(1))

                idea = StartupIdea(
                    id=generate_id(name, self.platform_name),
                    name=name[:100],
                    description=name,
                    source_url=link or page.url,
                    source_platform=self.platform_name,
                    website=link if link.startswith('http') else None,
                    upvotes=score,
                    comments_count=comments,
                )
                ideas.append(idea)

            except Exception as e:
                logger.debug(f"Error extracting HN item: {e}")
                continue

        return ideas


class RedditExtractor(BaseExtractor):
    """Extract startup ideas from Reddit startup communities"""

    platform_name = "Reddit"
    base_url = "https://www.reddit.com"

    def get_listing_urls(self) -> List[str]:
        return [
            f"{self.base_url}/r/startups/top/?t=month",
            f"{self.base_url}/r/SideProject/top/?t=month",
            f"{self.base_url}/r/Entrepreneur/top/?t=month",
            f"{self.base_url}/r/indiehackers/top/?t=month",
        ]

    def extract_ideas(self, page: ScrapedPage) -> List[StartupIdea]:
        ideas = []
        soup = page.soup

        # Reddit posts
        posts = soup.select('div[data-testid="post-container"], shreddit-post, div[class*="Post"]')

        for post in posts[:20]:
            try:
                # Title
                title_el = post.select_one('h1, h3, [slot="title"], a[data-click-id="body"]')
                title = self.clean_text(title_el.get_text()) if title_el else None

                if not title or len(title) < 10:
                    continue

                # Skip non-project posts
                skip_keywords = ['question', 'hiring', 'looking for', 'advice', 'help me']
                if any(kw in title.lower() for kw in skip_keywords):
                    continue

                # Upvotes
                upvote_el = post.select_one('[id*="vote-arrows"], [class*="score"]')
                upvotes = None
                if upvote_el:
                    vote_text = upvote_el.get_text()
                    vote_match = re.search(r'(\d+(?:\.\d+)?)[kK]?', vote_text)
                    if vote_match:
                        score = vote_match.group(1)
                        upvotes = int(float(score) * 1000) if 'k' in vote_text.lower() else int(float(score))

                # Subreddit
                subreddit_el = post.select_one('a[href*="/r/"]')
                subreddit = ""
                if subreddit_el:
                    subreddit_match = re.search(r'/r/(\w+)', subreddit_el.get('href', ''))
                    if subreddit_match:
                        subreddit = subreddit_match.group(1)

                # Link
                link_el = post.select_one('a[href*="/comments/"]')
                link = link_el.get('href', '') if link_el else page.url
                if link and not link.startswith('http'):
                    link = urljoin(self.base_url, link)

                idea = StartupIdea(
                    id=generate_id(title, self.platform_name),
                    name=title[:100],
                    description=title,
                    source_url=link,
                    source_platform=f"{self.platform_name}/r/{subreddit}",
                    upvotes=upvotes,
                    tags=[subreddit] if subreddit else [],
                )
                ideas.append(idea)

            except Exception as e:
                logger.debug(f"Error extracting Reddit post: {e}")
                continue

        return ideas


class GenericExtractor(BaseExtractor):
    """Generic extractor for any website - uses AI to identify startup content"""

    platform_name = "Generic"

    def __init__(self, scraper: ScraperEngine, urls: List[str] = None):
        super().__init__(scraper)
        self.custom_urls = urls or []

    def get_listing_urls(self) -> List[str]:
        return self.custom_urls

    def extract_ideas(self, page: ScrapedPage) -> List[StartupIdea]:
        """Extract using heuristics for unknown sites"""
        ideas = []
        soup = page.soup

        # Remove non-content elements
        for element in soup(['script', 'style', 'nav', 'footer', 'header', 'aside']):
            element.decompose()

        # Look for article-like or card-like elements
        potential_items = soup.select('article, div[class*="card"], div[class*="item"], div[class*="post"], li[class*="item"]')

        for item in potential_items[:30]:
            try:
                # Find heading
                heading = item.select_one('h1, h2, h3, h4, [class*="title"], [class*="name"]')
                if not heading:
                    continue

                name = self.clean_text(heading.get_text())
                if len(name) < 5 or len(name) > 200:
                    continue

                # Find description
                desc = item.select_one('p, [class*="description"], [class*="summary"], [class*="excerpt"]')
                description = self.clean_text(desc.get_text()) if desc else name

                # Find link
                link = item.select_one('a')
                url = urljoin(page.url, link.get('href', '')) if link else page.url

                domain = urlparse(page.url).netloc

                idea = StartupIdea(
                    id=generate_id(name, domain),
                    name=name,
                    description=description[:500],
                    source_url=url,
                    source_platform=domain,
                )
                ideas.append(idea)

            except Exception as e:
                logger.debug(f"Error in generic extraction: {e}")
                continue

        return ideas


class ExtractorFactory:
    """Factory for creating appropriate extractors"""

    EXTRACTORS = {
        'producthunt.com': ProductHuntExtractor,
        'betalist.com': BetaListExtractor,
        'indiehackers.com': IndieHackersExtractor,
        'ycombinator.com': YCombinatorExtractor,
        'news.ycombinator.com': HackerNewsExtractor,
        'reddit.com': RedditExtractor,
    }

    @classmethod
    def get_extractor(cls, url: str, scraper: ScraperEngine) -> BaseExtractor:
        """Get appropriate extractor for URL"""
        domain = urlparse(url).netloc.lower()
        domain = domain.replace('www.', '')

        for pattern, extractor_class in cls.EXTRACTORS.items():
            if pattern in domain:
                return extractor_class(scraper)

        # Return generic extractor for unknown sites
        return GenericExtractor(scraper, urls=[url])

    @classmethod
    def get_all_extractors(cls, scraper: ScraperEngine) -> List[BaseExtractor]:
        """Get all available extractors"""
        return [extractor_class(scraper) for extractor_class in cls.EXTRACTORS.values()]
