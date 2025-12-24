"""
StartupScraperAI - AI-Powered Startup Idea Scraper & Analyzer

A comprehensive tool for scraping startup ideas from various platforms
and analyzing them with AI for market viability, technical feasibility,
and future scope.
"""

__version__ = "1.0.0"
__author__ = "StartupScraperAI"

from .config import config, AppConfig
from .models import StartupIdea, AnalyzedStartup, MarketAnalysis, ScopeAnalysis, FutureScope
from .scraper_engine import ScraperEngine
from .ai_engine import AIAnalysisEngine
from .database import Database
from .excel_generator import ExcelReportGenerator
from .main import StartupScraperAI

__all__ = [
    'config',
    'AppConfig',
    'StartupIdea',
    'AnalyzedStartup',
    'MarketAnalysis',
    'ScopeAnalysis',
    'FutureScope',
    'ScraperEngine',
    'AIAnalysisEngine',
    'Database',
    'ExcelReportGenerator',
    'StartupScraperAI',
]
