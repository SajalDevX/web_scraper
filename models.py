"""
Data models for StartupScraperAI
"""
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum

class IdeaCategory(Enum):
    """Startup idea categories"""
    SAAS = "SaaS"
    FINTECH = "FinTech"
    HEALTHTECH = "HealthTech"
    EDTECH = "EdTech"
    ECOMMERCE = "E-Commerce"
    AI_ML = "AI/ML"
    MARKETPLACE = "Marketplace"
    DEVTOOLS = "Developer Tools"
    SOCIAL = "Social"
    GAMING = "Gaming"
    SUSTAINABILITY = "Sustainability"
    BLOCKCHAIN = "Blockchain/Web3"
    IOTWEARABLES = "IoT/Wearables"
    PROPTECH = "PropTech"
    FOODTECH = "FoodTech"
    MOBILITY = "Mobility"
    ENTERPRISE = "Enterprise"
    CONSUMER = "Consumer"
    OTHER = "Other"

class FundingStage(Enum):
    """Funding stages"""
    IDEA = "Idea Stage"
    PRE_SEED = "Pre-Seed"
    SEED = "Seed"
    SERIES_A = "Series A"
    SERIES_B = "Series B"
    SERIES_C_PLUS = "Series C+"
    BOOTSTRAPPED = "Bootstrapped"
    UNKNOWN = "Unknown"

class MarketSize(Enum):
    """Market size classification"""
    SMALL = "Small (<$1B)"
    MEDIUM = "Medium ($1B-$10B)"
    LARGE = "Large ($10B-$100B)"
    MASSIVE = "Massive (>$100B)"
    UNKNOWN = "Unknown"

class CompetitionLevel(Enum):
    """Competition intensity"""
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    VERY_HIGH = "Very High"
    UNKNOWN = "Unknown"

@dataclass
class StartupIdea:
    """Core startup idea data model"""
    id: str
    name: str
    description: str
    source_url: str
    source_platform: str
    scraped_at: datetime = field(default_factory=datetime.now)

    # Basic info
    tagline: Optional[str] = None
    website: Optional[str] = None
    founders: List[str] = field(default_factory=list)
    founded_date: Optional[str] = None
    location: Optional[str] = None

    # Categorization
    category: IdeaCategory = IdeaCategory.OTHER
    tags: List[str] = field(default_factory=list)

    # Metrics (scraped)
    upvotes: Optional[int] = None
    comments_count: Optional[int] = None
    rating: Optional[float] = None
    users_count: Optional[str] = None

    # Raw data
    raw_html: Optional[str] = None
    raw_data: Dict[str, Any] = field(default_factory=dict)

@dataclass
class MarketAnalysis:
    """Market analysis for a startup idea"""
    idea_id: str

    # Market sizing
    tam: Optional[str] = None  # Total Addressable Market
    sam: Optional[str] = None  # Serviceable Addressable Market
    som: Optional[str] = None  # Serviceable Obtainable Market
    market_size: MarketSize = MarketSize.UNKNOWN

    # Growth
    market_growth_rate: Optional[str] = None
    market_trends: List[str] = field(default_factory=list)

    # Competition
    competition_level: CompetitionLevel = CompetitionLevel.UNKNOWN
    main_competitors: List[str] = field(default_factory=list)
    competitive_advantages: List[str] = field(default_factory=list)

    # Target audience
    target_audience: List[str] = field(default_factory=list)
    user_pain_points: List[str] = field(default_factory=list)

@dataclass
class ScopeAnalysis:
    """Scope and feasibility analysis"""
    idea_id: str

    # Viability scores (1-10)
    technical_feasibility: int = 0
    market_viability: int = 0
    scalability_score: int = 0
    innovation_score: int = 0
    execution_complexity: int = 0

    # Overall
    overall_score: float = 0.0
    confidence_level: str = "Low"

    # Technical requirements
    tech_stack_suggestions: List[str] = field(default_factory=list)
    estimated_mvp_timeline: Optional[str] = None
    key_technical_challenges: List[str] = field(default_factory=list)

    # Business model
    revenue_models: List[str] = field(default_factory=list)
    monetization_potential: Optional[str] = None
    pricing_suggestions: List[str] = field(default_factory=list)

@dataclass
class FutureScope:
    """Future scope and expansion opportunities"""
    idea_id: str

    # Growth opportunities
    expansion_opportunities: List[str] = field(default_factory=list)
    pivot_possibilities: List[str] = field(default_factory=list)
    adjacent_markets: List[str] = field(default_factory=list)

    # Feature roadmap
    mvp_features: List[str] = field(default_factory=list)
    v2_features: List[str] = field(default_factory=list)
    future_features: List[str] = field(default_factory=list)

    # Integration opportunities
    api_integration_ideas: List[str] = field(default_factory=list)
    partnership_opportunities: List[str] = field(default_factory=list)

    # Risks and mitigations
    potential_risks: List[str] = field(default_factory=list)
    risk_mitigations: List[str] = field(default_factory=list)

    # AI insights
    ai_enhancement_opportunities: List[str] = field(default_factory=list)
    automation_potential: Optional[str] = None

@dataclass
class AnalyzedStartup:
    """Complete analyzed startup with all data"""
    idea: StartupIdea
    market_analysis: MarketAnalysis
    scope_analysis: ScopeAnalysis
    future_scope: FutureScope

    # Summary metrics
    investment_readiness: str = "Not Assessed"
    recommendation: str = ""
    key_insights: List[str] = field(default_factory=list)

    # Metadata
    analyzed_at: datetime = field(default_factory=datetime.now)
    analysis_version: str = "1.0"
