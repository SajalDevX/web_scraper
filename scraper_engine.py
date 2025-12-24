"""
Advanced Web Scraping Engine for StartupScraperAI
Supports both static (requests/BeautifulSoup) and dynamic (Selenium) scraping
"""
import asyncio
import aiohttp
import hashlib
import json
import logging
import random
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.common.exceptions import TimeoutException, WebDriverException
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False

from config import config, ScraperConfig, SeleniumConfig

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class ScrapedPage:
    """Represents a scraped web page"""
    url: str
    html: str
    status_code: int
    scraped_at: datetime
    method: str  # 'requests' or 'selenium'
    load_time: float
    soup: Optional[BeautifulSoup] = None

    def __post_init__(self):
        if self.soup is None and self.html:
            self.soup = BeautifulSoup(self.html, 'html.parser')

class BaseScraper(ABC):
    """Abstract base class for scrapers"""

    def __init__(self, config: ScraperConfig):
        self.config = config
        self.session = None

    @abstractmethod
    def scrape(self, url: str) -> Optional[ScrapedPage]:
        pass

    @abstractmethod
    def close(self):
        pass

    def get_headers(self) -> Dict[str, str]:
        """Generate request headers"""
        return {
            'User-Agent': self.config.user_agent,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }

    def respect_rate_limit(self):
        """Add delay between requests"""
        delay = self.config.rate_limit_delay + random.uniform(0, 1)
        time.sleep(delay)

class RequestsScraper(BaseScraper):
    """Fast scraper using requests library for static pages"""

    def __init__(self, config: ScraperConfig):
        super().__init__(config)
        self.session = requests.Session()
        self.session.headers.update(self.get_headers())

    def scrape(self, url: str) -> Optional[ScrapedPage]:
        """Scrape a URL using requests"""
        for attempt in range(self.config.retry_attempts):
            try:
                start_time = time.time()
                response = self.session.get(
                    url,
                    timeout=self.config.request_timeout,
                    allow_redirects=True
                )
                load_time = time.time() - start_time

                if response.status_code == 200:
                    return ScrapedPage(
                        url=url,
                        html=response.text,
                        status_code=response.status_code,
                        scraped_at=datetime.now(),
                        method='requests',
                        load_time=load_time
                    )
                elif response.status_code == 429:  # Rate limited
                    logger.warning(f"Rate limited on {url}, waiting...")
                    time.sleep(self.config.retry_delay * (attempt + 2))
                else:
                    logger.warning(f"Got status {response.status_code} for {url}")

            except requests.RequestException as e:
                logger.error(f"Request error for {url}: {e}")
                if attempt < self.config.retry_attempts - 1:
                    time.sleep(self.config.retry_delay)

        return None

    def close(self):
        if self.session:
            self.session.close()

class SeleniumScraper(BaseScraper):
    """Dynamic scraper using Selenium for JavaScript-heavy pages"""

    def __init__(self, config: ScraperConfig, selenium_config: SeleniumConfig):
        super().__init__(config)
        self.selenium_config = selenium_config
        self.driver = None
        self._init_driver()

    def _init_driver(self):
        """Initialize Selenium WebDriver"""
        if not SELENIUM_AVAILABLE:
            raise ImportError("Selenium is not installed. Install with: pip install selenium")

        options = Options()
        if self.selenium_config.headless:
            options.add_argument('--headless=new')
        options.add_argument(f'--window-size={self.selenium_config.window_size[0]},{self.selenium_config.window_size[1]}')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-gpu')
        options.add_argument(f'user-agent={self.config.user_agent}')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_experimental_option('excludeSwitches', ['enable-automation'])
        options.add_experimental_option('useAutomationExtension', False)

        try:
            self.driver = webdriver.Chrome(options=options)
            self.driver.set_page_load_timeout(self.selenium_config.page_load_timeout)
            self.driver.implicitly_wait(self.selenium_config.implicit_wait)

            # Remove webdriver property
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        except WebDriverException as e:
            logger.error(f"Failed to initialize Chrome driver: {e}")
            raise

    def scrape(self, url: str, wait_for_selector: str = None) -> Optional[ScrapedPage]:
        """Scrape a URL using Selenium"""
        if not self.driver:
            self._init_driver()

        for attempt in range(self.config.retry_attempts):
            try:
                start_time = time.time()
                self.driver.get(url)

                # Wait for specific element if provided
                if wait_for_selector:
                    WebDriverWait(self.driver, 10).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, wait_for_selector))
                    )

                # Scroll to load lazy content
                self._scroll_page()

                load_time = time.time() - start_time
                html = self.driver.page_source

                return ScrapedPage(
                    url=url,
                    html=html,
                    status_code=200,
                    scraped_at=datetime.now(),
                    method='selenium',
                    load_time=load_time
                )

            except TimeoutException:
                logger.warning(f"Timeout loading {url}")
            except WebDriverException as e:
                logger.error(f"Selenium error for {url}: {e}")
                if attempt < self.config.retry_attempts - 1:
                    time.sleep(self.config.retry_delay)
                    self._init_driver()  # Reinitialize driver

        return None

    def _scroll_page(self, scroll_pause: float = 0.5, max_scrolls: int = 5):
        """Scroll page to load lazy content"""
        for _ in range(max_scrolls):
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(scroll_pause)

    def execute_script(self, script: str) -> Any:
        """Execute JavaScript on the page"""
        if self.driver:
            return self.driver.execute_script(script)

    def close(self):
        if self.driver:
            self.driver.quit()
            self.driver = None

class ScraperEngine:
    """
    Main scraping engine that manages multiple scrapers
    and provides intelligent scraping strategies
    """

    def __init__(self):
        self.config = config.scraper
        self.selenium_config = config.selenium
        self.requests_scraper = RequestsScraper(self.config)
        self.selenium_scraper = None  # Lazy initialization
        self.cache_dir = Path("cache")
        self.cache_dir.mkdir(exist_ok=True)

        # Sites that require JavaScript
        self.js_required_sites = {
            'producthunt.com',
            'betalist.com',
            'indiehackers.com',
            'ycombinator.com',
        }

    def _needs_selenium(self, url: str) -> bool:
        """Check if URL needs Selenium for scraping"""
        domain = urlparse(url).netloc.lower()
        return any(site in domain for site in self.js_required_sites)

    def _get_cache_key(self, url: str) -> str:
        """Generate cache key for URL"""
        return hashlib.md5(url.encode()).hexdigest()

    def _get_cached(self, url: str, max_age_hours: int = 24) -> Optional[ScrapedPage]:
        """Get cached page if available and fresh"""
        cache_file = self.cache_dir / f"{self._get_cache_key(url)}.json"
        if cache_file.exists():
            try:
                data = json.loads(cache_file.read_text())
                scraped_at = datetime.fromisoformat(data['scraped_at'])
                age_hours = (datetime.now() - scraped_at).total_seconds() / 3600

                if age_hours < max_age_hours:
                    return ScrapedPage(
                        url=data['url'],
                        html=data['html'],
                        status_code=data['status_code'],
                        scraped_at=scraped_at,
                        method=data['method'],
                        load_time=data['load_time']
                    )
            except (json.JSONDecodeError, KeyError):
                pass
        return None

    def _save_cache(self, page: ScrapedPage):
        """Save page to cache"""
        cache_file = self.cache_dir / f"{self._get_cache_key(page.url)}.json"
        data = {
            'url': page.url,
            'html': page.html,
            'status_code': page.status_code,
            'scraped_at': page.scraped_at.isoformat(),
            'method': page.method,
            'load_time': page.load_time
        }
        cache_file.write_text(json.dumps(data))

    def scrape(self, url: str, force_selenium: bool = False, use_cache: bool = True) -> Optional[ScrapedPage]:
        """
        Intelligent scraping - automatically selects best method

        Args:
            url: URL to scrape
            force_selenium: Force using Selenium even for static pages
            use_cache: Whether to use cached results

        Returns:
            ScrapedPage or None if failed
        """
        # Check cache first
        if use_cache:
            cached = self._get_cached(url)
            if cached:
                logger.info(f"Using cached page for {url}")
                return cached

        # Determine scraping method
        use_selenium = force_selenium or self._needs_selenium(url)

        if use_selenium:
            if self.selenium_scraper is None:
                self.selenium_scraper = SeleniumScraper(self.config, self.selenium_config)
            page = self.selenium_scraper.scrape(url)
        else:
            page = self.requests_scraper.scrape(url)
            # Fallback to Selenium if requests fails to get content
            if page and len(page.html) < 1000:
                logger.info(f"Sparse content from requests, trying Selenium for {url}")
                if self.selenium_scraper is None:
                    self.selenium_scraper = SeleniumScraper(self.config, self.selenium_config)
                page = self.selenium_scraper.scrape(url)

        # Cache successful scrapes
        if page and use_cache:
            self._save_cache(page)

        # Respect rate limit
        self.requests_scraper.respect_rate_limit()

        return page

    def scrape_multiple(self, urls: List[str], use_cache: bool = True) -> List[ScrapedPage]:
        """Scrape multiple URLs"""
        results = []
        for url in urls:
            page = self.scrape(url, use_cache=use_cache)
            if page:
                results.append(page)
            else:
                logger.warning(f"Failed to scrape {url}")
        return results

    def extract_links(self, page: ScrapedPage, pattern: str = None) -> List[str]:
        """Extract links from a page, optionally filtering by pattern"""
        links = []
        if page.soup:
            for a in page.soup.find_all('a', href=True):
                href = a['href']
                full_url = urljoin(page.url, href)
                if pattern is None or re.search(pattern, full_url):
                    links.append(full_url)
        return list(set(links))

    def extract_text(self, page: ScrapedPage, selector: str = None) -> str:
        """Extract text content from page"""
        if not page.soup:
            return ""

        if selector:
            element = page.soup.select_one(selector)
            return element.get_text(strip=True) if element else ""

        # Remove script and style elements
        for element in page.soup(['script', 'style', 'nav', 'footer', 'header']):
            element.decompose()

        return page.soup.get_text(separator=' ', strip=True)

    def close(self):
        """Clean up resources"""
        self.requests_scraper.close()
        if self.selenium_scraper:
            self.selenium_scraper.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


# Async scraper for high-performance concurrent scraping
class AsyncScraperEngine:
    """
    Async scraping engine for high-performance concurrent operations
    """

    def __init__(self, max_concurrent: int = 10):
        self.config = config.scraper
        self.max_concurrent = max_concurrent
        self.semaphore = None
        self.session = None

    async def __aenter__(self):
        self.semaphore = asyncio.Semaphore(self.max_concurrent)
        connector = aiohttp.TCPConnector(limit=self.max_concurrent)
        timeout = aiohttp.ClientTimeout(total=self.config.request_timeout)
        self.session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
            headers={
                'User-Agent': self.config.user_agent,
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            }
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()

    async def scrape(self, url: str) -> Optional[ScrapedPage]:
        """Scrape a single URL asynchronously"""
        async with self.semaphore:
            try:
                start_time = time.time()
                async with self.session.get(url) as response:
                    if response.status == 200:
                        html = await response.text()
                        return ScrapedPage(
                            url=url,
                            html=html,
                            status_code=response.status,
                            scraped_at=datetime.now(),
                            method='async',
                            load_time=time.time() - start_time
                        )
            except Exception as e:
                logger.error(f"Async scrape error for {url}: {e}")
            return None

    async def scrape_multiple(self, urls: List[str]) -> List[ScrapedPage]:
        """Scrape multiple URLs concurrently"""
        tasks = [self.scrape(url) for url in urls]
        results = await asyncio.gather(*tasks)
        return [r for r in results if r is not None]
