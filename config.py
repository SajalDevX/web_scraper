"""
Configuration settings for StartupScraperAI
"""
import os
from dataclasses import dataclass, field
from typing import List, Optional
from pathlib import Path

@dataclass
class ScraperConfig:
    """Web scraper configuration"""
    request_timeout: int = 30
    retry_attempts: int = 3
    retry_delay: float = 2.0
    rate_limit_delay: float = 1.5  # Be polite to servers
    max_concurrent_requests: int = 5
    user_agent: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

@dataclass
class SeleniumConfig:
    """Selenium browser configuration"""
    headless: bool = True
    window_size: tuple = (1920, 1080)
    page_load_timeout: int = 30
    implicit_wait: int = 10

@dataclass
class AIConfig:
    """AI/LLM configuration"""
    provider: str = "openai"  # openai, grok, ollama
    model: str = "gpt-4o-mini"  # or grok-beta, llama3.2
    api_key: Optional[str] = field(default_factory=lambda: os.getenv("OPENAI_API_KEY") or os.getenv("XAI_API_KEY"))
    base_url: Optional[str] = field(default_factory=lambda: os.getenv("AI_BASE_URL"))
    temperature: float = 0.7
    max_tokens: int = 4000

@dataclass
class DatabaseConfig:
    """Database configuration"""
    db_path: str = "data/startup_ideas.db"

@dataclass
class OutputConfig:
    """Output configuration"""
    output_dir: str = "output"
    excel_template: str = "startup_analysis_{timestamp}.xlsx"
    json_backup: bool = True

@dataclass
class AppConfig:
    """Main application configuration"""
    scraper: ScraperConfig = field(default_factory=ScraperConfig)
    selenium: SeleniumConfig = field(default_factory=SeleniumConfig)
    ai: AIConfig = field(default_factory=AIConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    output: OutputConfig = field(default_factory=OutputConfig)

    # Supported startup idea sources
    supported_sources: List[str] = field(default_factory=lambda: [
        "producthunt.com",
        "ycombinator.com",
        "indiehackers.com",
        "betalist.com",
        "startupstash.com",
        "crunchbase.com",
        "angellist.com",
        "techcrunch.com",
        "venturebeat.com",
        "reddit.com/r/startups",
        "reddit.com/r/SideProject",
        "hackernews",
    ])

# Global config instance
config = AppConfig()

# Ensure directories exist
def ensure_directories():
    """Create necessary directories"""
    dirs = [
        Path(config.output.output_dir),
        Path(config.database.db_path).parent,
        Path("logs"),
        Path("cache"),
    ]
    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)
