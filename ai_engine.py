"""
AI Analysis Engine for StartupScraperAI
Powered by OpenAI/Grok for intelligent startup analysis
"""
import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import asdict

from openai import OpenAI

from config import config, AIConfig
from models import (
    StartupIdea, MarketAnalysis, ScopeAnalysis, FutureScope,
    AnalyzedStartup, IdeaCategory, MarketSize, CompetitionLevel
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AIAnalysisEngine:
    """
    AI-powered analysis engine for startup ideas
    Supports OpenAI GPT-4, Grok, and local Ollama models
    """

    def __init__(self, ai_config: AIConfig = None):
        self.config = ai_config or config.ai

        # Initialize client based on provider
        if self.config.provider == "grok":
            self.client = OpenAI(
                api_key=self.config.api_key,
                base_url="https://api.x.ai/v1"
            )
            self.model = "grok-beta"
        elif self.config.provider == "groq":
            import os
            api_key = self.config.api_key or os.getenv("GROQ_API_KEY")
            self.client = OpenAI(
                api_key=api_key,
                base_url="https://api.groq.com/openai/v1"
            )
            self.model = self.config.model or "llama-3.3-70b-versatile"
        elif self.config.provider == "ollama":
            self.client = OpenAI(
                api_key="ollama",
                base_url="http://localhost:11434/v1"
            )
            self.model = self.config.model or "llama3.2"
        else:  # OpenAI default
            self.client = OpenAI(api_key=self.config.api_key)
            self.model = self.config.model or "gpt-4o-mini"

    def _call_llm(self, system_prompt: str, user_prompt: str, json_mode: bool = True) -> str:
        """Make LLM API call"""
        try:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ]

            kwargs = {
                "model": self.model,
                "messages": messages,
                "temperature": self.config.temperature,
                "max_tokens": self.config.max_tokens,
            }

            if json_mode and "gpt" in self.model:
                kwargs["response_format"] = {"type": "json_object"}

            response = self.client.chat.completions.create(**kwargs)
            return response.choices[0].message.content

        except Exception as e:
            logger.error(f"LLM API error: {e}")
            raise

    def _parse_json_response(self, response: str) -> Dict[str, Any]:
        """Parse JSON from LLM response"""
        try:
            # Try direct JSON parse
            return json.loads(response)
        except json.JSONDecodeError:
            # Try to extract JSON from markdown code blocks
            json_match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', response)
            if json_match:
                return json.loads(json_match.group(1))
            # Try to find JSON object in response
            json_match = re.search(r'\{[\s\S]*\}', response)
            if json_match:
                return json.loads(json_match.group(0))
            raise ValueError(f"Could not parse JSON from response: {response[:200]}")

    def categorize_idea(self, idea: StartupIdea) -> IdeaCategory:
        """Categorize a startup idea using AI"""
        system_prompt = """You are a startup analyst. Categorize the given startup into one of these categories:
        SaaS, FinTech, HealthTech, EdTech, E-Commerce, AI/ML, Marketplace, Developer Tools,
        Social, Gaming, Sustainability, Blockchain/Web3, IoT/Wearables, PropTech, FoodTech,
        Mobility, Enterprise, Consumer, Other.

        Return JSON: {"category": "CategoryName", "confidence": 0.0-1.0, "reasoning": "brief explanation"}"""

        user_prompt = f"""Startup: {idea.name}
Description: {idea.description}
Tagline: {idea.tagline or 'N/A'}
Tags: {', '.join(idea.tags) if idea.tags else 'N/A'}"""

        response = self._call_llm(system_prompt, user_prompt)
        data = self._parse_json_response(response)

        category_name = data.get("category", "Other")
        for cat in IdeaCategory:
            if cat.value.lower() == category_name.lower():
                return cat
        return IdeaCategory.OTHER

    def analyze_market(self, idea: StartupIdea) -> MarketAnalysis:
        """Perform comprehensive market analysis"""
        system_prompt = """You are a senior market analyst at a top VC firm. Analyze the market opportunity for the given startup.

Return a detailed JSON analysis with this structure:
{
    "tam": "Total Addressable Market estimate with source/reasoning",
    "sam": "Serviceable Addressable Market estimate",
    "som": "Serviceable Obtainable Market estimate",
    "market_size": "Small|Medium|Large|Massive",
    "market_growth_rate": "Annual growth rate estimate",
    "market_trends": ["trend1", "trend2", "trend3"],
    "competition_level": "Low|Medium|High|Very High",
    "main_competitors": ["competitor1", "competitor2", "competitor3"],
    "competitive_advantages": ["advantage1", "advantage2"],
    "target_audience": ["segment1", "segment2"],
    "user_pain_points": ["pain1", "pain2", "pain3"]
}

Be specific and data-driven. Use real market data where possible."""

        user_prompt = f"""Analyze the market for this startup:

Name: {idea.name}
Description: {idea.description}
Tagline: {idea.tagline or 'N/A'}
Category: {idea.category.value if idea.category else 'Unknown'}
Source: {idea.source_platform}
Website: {idea.website or 'N/A'}
Current Metrics: {idea.upvotes or 0} upvotes, {idea.comments_count or 0} comments"""

        response = self._call_llm(system_prompt, user_prompt)
        data = self._parse_json_response(response)

        # Map market size
        market_size_map = {
            "small": MarketSize.SMALL,
            "medium": MarketSize.MEDIUM,
            "large": MarketSize.LARGE,
            "massive": MarketSize.MASSIVE
        }
        market_size = market_size_map.get(
            data.get("market_size", "").lower(),
            MarketSize.UNKNOWN
        )

        # Map competition level
        competition_map = {
            "low": CompetitionLevel.LOW,
            "medium": CompetitionLevel.MEDIUM,
            "high": CompetitionLevel.HIGH,
            "very high": CompetitionLevel.VERY_HIGH
        }
        competition = competition_map.get(
            data.get("competition_level", "").lower(),
            CompetitionLevel.UNKNOWN
        )

        return MarketAnalysis(
            idea_id=idea.id,
            tam=data.get("tam"),
            sam=data.get("sam"),
            som=data.get("som"),
            market_size=market_size,
            market_growth_rate=data.get("market_growth_rate"),
            market_trends=data.get("market_trends", []),
            competition_level=competition,
            main_competitors=data.get("main_competitors", []),
            competitive_advantages=data.get("competitive_advantages", []),
            target_audience=data.get("target_audience", []),
            user_pain_points=data.get("user_pain_points", [])
        )

    def analyze_scope(self, idea: StartupIdea, market: MarketAnalysis) -> ScopeAnalysis:
        """Analyze technical and business scope"""
        system_prompt = """You are a technical architect and business strategist. Analyze the feasibility and scope of the given startup.

Return JSON with this structure:
{
    "technical_feasibility": 1-10,
    "market_viability": 1-10,
    "scalability_score": 1-10,
    "innovation_score": 1-10,
    "execution_complexity": 1-10,
    "overall_score": 0.0-10.0,
    "confidence_level": "Low|Medium|High",
    "tech_stack_suggestions": ["tech1", "tech2", "tech3"],
    "estimated_mvp_timeline": "X weeks/months",
    "key_technical_challenges": ["challenge1", "challenge2"],
    "revenue_models": ["model1", "model2"],
    "monetization_potential": "Low|Medium|High|Very High",
    "pricing_suggestions": ["Free tier + $X/mo premium", "Enterprise pricing"]
}

Be realistic and consider current tech landscape."""

        user_prompt = f"""Analyze scope and feasibility:

Startup: {idea.name}
Description: {idea.description}
Category: {idea.category.value if idea.category else 'Unknown'}

Market Context:
- Market Size: {market.market_size.value}
- Competition: {market.competition_level.value}
- Main Competitors: {', '.join(market.main_competitors[:3]) if market.main_competitors else 'Unknown'}
- Target Audience: {', '.join(market.target_audience[:2]) if market.target_audience else 'Unknown'}"""

        response = self._call_llm(system_prompt, user_prompt)
        data = self._parse_json_response(response)

        # Calculate overall score if not provided
        overall = data.get("overall_score")
        if not overall:
            scores = [
                data.get("technical_feasibility", 5),
                data.get("market_viability", 5),
                data.get("scalability_score", 5),
                data.get("innovation_score", 5),
                10 - data.get("execution_complexity", 5)  # Invert complexity
            ]
            overall = sum(scores) / len(scores)

        return ScopeAnalysis(
            idea_id=idea.id,
            technical_feasibility=data.get("technical_feasibility", 5),
            market_viability=data.get("market_viability", 5),
            scalability_score=data.get("scalability_score", 5),
            innovation_score=data.get("innovation_score", 5),
            execution_complexity=data.get("execution_complexity", 5),
            overall_score=overall,
            confidence_level=data.get("confidence_level", "Medium"),
            tech_stack_suggestions=data.get("tech_stack_suggestions", []),
            estimated_mvp_timeline=data.get("estimated_mvp_timeline"),
            key_technical_challenges=data.get("key_technical_challenges", []),
            revenue_models=data.get("revenue_models", []),
            monetization_potential=data.get("monetization_potential"),
            pricing_suggestions=data.get("pricing_suggestions", [])
        )

    def analyze_future_scope(self, idea: StartupIdea, market: MarketAnalysis, scope: ScopeAnalysis) -> FutureScope:
        """Analyze future growth opportunities and feature roadmap"""
        system_prompt = """You are a visionary product strategist. Analyze future growth opportunities and create a feature roadmap.

Return JSON with this structure:
{
    "expansion_opportunities": ["opportunity1", "opportunity2", "opportunity3"],
    "pivot_possibilities": ["pivot1", "pivot2"],
    "adjacent_markets": ["market1", "market2"],
    "mvp_features": ["feature1", "feature2", "feature3", "feature4", "feature5"],
    "v2_features": ["feature1", "feature2", "feature3"],
    "future_features": ["feature1", "feature2"],
    "api_integration_ideas": ["API1", "API2", "API3"],
    "partnership_opportunities": ["partner1", "partner2"],
    "potential_risks": ["risk1", "risk2", "risk3"],
    "risk_mitigations": ["mitigation1", "mitigation2", "mitigation3"],
    "ai_enhancement_opportunities": ["AI feature 1", "AI feature 2"],
    "automation_potential": "Low|Medium|High"
}

Think long-term and be creative but realistic."""

        user_prompt = f"""Analyze future scope for:

Startup: {idea.name}
Description: {idea.description}
Category: {idea.category.value if idea.category else 'Unknown'}

Current Analysis:
- Market Size: {market.market_size.value}
- Competition: {market.competition_level.value}
- Innovation Score: {scope.innovation_score}/10
- Scalability: {scope.scalability_score}/10
- Tech Stack Suggestions: {', '.join(scope.tech_stack_suggestions[:3]) if scope.tech_stack_suggestions else 'TBD'}
- Revenue Models: {', '.join(scope.revenue_models[:2]) if scope.revenue_models else 'TBD'}"""

        response = self._call_llm(system_prompt, user_prompt)
        data = self._parse_json_response(response)

        return FutureScope(
            idea_id=idea.id,
            expansion_opportunities=data.get("expansion_opportunities", []),
            pivot_possibilities=data.get("pivot_possibilities", []),
            adjacent_markets=data.get("adjacent_markets", []),
            mvp_features=data.get("mvp_features", []),
            v2_features=data.get("v2_features", []),
            future_features=data.get("future_features", []),
            api_integration_ideas=data.get("api_integration_ideas", []),
            partnership_opportunities=data.get("partnership_opportunities", []),
            potential_risks=data.get("potential_risks", []),
            risk_mitigations=data.get("risk_mitigations", []),
            ai_enhancement_opportunities=data.get("ai_enhancement_opportunities", []),
            automation_potential=data.get("automation_potential", "Medium")
        )

    def generate_summary(self, analyzed: AnalyzedStartup) -> Tuple[str, str, List[str]]:
        """Generate investment readiness, recommendation, and key insights"""
        system_prompt = """You are a senior VC partner making investment decisions. Based on the complete analysis, provide:

Return JSON:
{
    "investment_readiness": "Not Ready|Early Stage|Seed Ready|Series A Ready|Growth Stage",
    "recommendation": "Clear, actionable recommendation in 2-3 sentences",
    "key_insights": ["insight1", "insight2", "insight3", "insight4", "insight5"]
}

Be direct and honest. Consider all factors."""

        idea = analyzed.idea
        market = analyzed.market_analysis
        scope = analyzed.scope_analysis
        future = analyzed.future_scope

        user_prompt = f"""Provide final assessment:

Startup: {idea.name}
Description: {idea.description}

Market Analysis:
- TAM: {market.tam}
- Market Size: {market.market_size.value}
- Competition: {market.competition_level.value}
- Growth Rate: {market.market_growth_rate}

Scope Analysis:
- Overall Score: {scope.overall_score}/10
- Technical Feasibility: {scope.technical_feasibility}/10
- Market Viability: {scope.market_viability}/10
- Innovation: {scope.innovation_score}/10
- Monetization Potential: {scope.monetization_potential}

Future Scope:
- Expansion Opportunities: {len(future.expansion_opportunities)}
- Key Risks: {len(future.potential_risks)}
- AI Enhancement Potential: {len(future.ai_enhancement_opportunities)} opportunities"""

        response = self._call_llm(system_prompt, user_prompt)
        data = self._parse_json_response(response)

        return (
            data.get("investment_readiness", "Not Assessed"),
            data.get("recommendation", "Analysis incomplete"),
            data.get("key_insights", [])
        )

    def full_analysis(self, idea: StartupIdea) -> AnalyzedStartup:
        """Perform complete analysis pipeline"""
        logger.info(f"Starting full analysis for: {idea.name}")

        # Step 1: Categorize
        idea.category = self.categorize_idea(idea)
        logger.info(f"Category: {idea.category.value}")

        # Step 2: Market Analysis
        market = self.analyze_market(idea)
        logger.info(f"Market Size: {market.market_size.value}")

        # Step 3: Scope Analysis
        scope = self.analyze_scope(idea, market)
        logger.info(f"Overall Score: {scope.overall_score}/10")

        # Step 4: Future Scope
        future = self.analyze_future_scope(idea, market, scope)
        logger.info(f"MVP Features: {len(future.mvp_features)}")

        # Step 5: Create analyzed startup
        analyzed = AnalyzedStartup(
            idea=idea,
            market_analysis=market,
            scope_analysis=scope,
            future_scope=future
        )

        # Step 6: Generate summary
        readiness, recommendation, insights = self.generate_summary(analyzed)
        analyzed.investment_readiness = readiness
        analyzed.recommendation = recommendation
        analyzed.key_insights = insights

        logger.info(f"Analysis complete. Investment Readiness: {readiness}")
        return analyzed

    def batch_analyze(self, ideas: List[StartupIdea], max_workers: int = 3) -> List[AnalyzedStartup]:
        """Analyze multiple ideas (sequential to respect rate limits)"""
        results = []
        for i, idea in enumerate(ideas, 1):
            logger.info(f"Analyzing {i}/{len(ideas)}: {idea.name}")
            try:
                analyzed = self.full_analysis(idea)
                results.append(analyzed)
            except Exception as e:
                logger.error(f"Failed to analyze {idea.name}: {e}")
        return results


class QuickInsights:
    """Quick AI-powered insights without full analysis"""

    def __init__(self, ai_engine: AIAnalysisEngine = None):
        self.ai = ai_engine or AIAnalysisEngine()

    def one_liner_verdict(self, name: str, description: str) -> str:
        """Get a quick one-liner verdict on an idea"""
        system_prompt = "You are a brutally honest startup advisor. Give a one-sentence verdict (max 20 words)."
        user_prompt = f"Startup: {name}\nDescription: {description}"

        return self.ai._call_llm(system_prompt, user_prompt, json_mode=False)

    def quick_score(self, name: str, description: str) -> Dict[str, Any]:
        """Get quick viability scores"""
        system_prompt = """Rate this startup idea quickly.
Return JSON: {"score": 1-10, "strength": "one strength", "weakness": "one weakness", "verdict": "Go|Maybe|Pass"}"""
        user_prompt = f"Startup: {name}\nDescription: {description}"

        response = self.ai._call_llm(system_prompt, user_prompt)
        return self.ai._parse_json_response(response)
