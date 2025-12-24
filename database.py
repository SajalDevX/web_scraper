"""
Database layer for StartupScraperAI
SQLite-based storage for scraped ideas and analysis
"""
import json
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any

from config import config
from models import (
    StartupIdea, MarketAnalysis, ScopeAnalysis, FutureScope,
    AnalyzedStartup, IdeaCategory, MarketSize, CompetitionLevel
)


class Database:
    """SQLite database for storing startup ideas and analysis"""

    def __init__(self, db_path: str = None):
        self.db_path = db_path or config.database.db_path
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def get_connection(self):
        """Get database connection"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def _init_db(self):
        """Initialize database schema"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Startup ideas table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS startup_ideas (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT,
                    tagline TEXT,
                    source_url TEXT,
                    source_platform TEXT,
                    website TEXT,
                    founders TEXT,
                    founded_date TEXT,
                    location TEXT,
                    category TEXT,
                    tags TEXT,
                    upvotes INTEGER,
                    comments_count INTEGER,
                    rating REAL,
                    users_count TEXT,
                    raw_data TEXT,
                    scraped_at TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # Market analysis table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS market_analysis (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    idea_id TEXT UNIQUE REFERENCES startup_ideas(id),
                    tam TEXT,
                    sam TEXT,
                    som TEXT,
                    market_size TEXT,
                    market_growth_rate TEXT,
                    market_trends TEXT,
                    competition_level TEXT,
                    main_competitors TEXT,
                    competitive_advantages TEXT,
                    target_audience TEXT,
                    user_pain_points TEXT,
                    analyzed_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # Scope analysis table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS scope_analysis (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    idea_id TEXT UNIQUE REFERENCES startup_ideas(id),
                    technical_feasibility INTEGER,
                    market_viability INTEGER,
                    scalability_score INTEGER,
                    innovation_score INTEGER,
                    execution_complexity INTEGER,
                    overall_score REAL,
                    confidence_level TEXT,
                    tech_stack_suggestions TEXT,
                    estimated_mvp_timeline TEXT,
                    key_technical_challenges TEXT,
                    revenue_models TEXT,
                    monetization_potential TEXT,
                    pricing_suggestions TEXT,
                    analyzed_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # Future scope table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS future_scope (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    idea_id TEXT UNIQUE REFERENCES startup_ideas(id),
                    expansion_opportunities TEXT,
                    pivot_possibilities TEXT,
                    adjacent_markets TEXT,
                    mvp_features TEXT,
                    v2_features TEXT,
                    future_features TEXT,
                    api_integration_ideas TEXT,
                    partnership_opportunities TEXT,
                    potential_risks TEXT,
                    risk_mitigations TEXT,
                    ai_enhancement_opportunities TEXT,
                    automation_potential TEXT,
                    analyzed_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # Full analysis summary table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS analysis_summary (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    idea_id TEXT UNIQUE REFERENCES startup_ideas(id),
                    investment_readiness TEXT,
                    recommendation TEXT,
                    key_insights TEXT,
                    analyzed_at TEXT,
                    analysis_version TEXT
                )
            ''')

            conn.commit()

    def save_idea(self, idea: StartupIdea) -> bool:
        """Save a startup idea to database"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT OR REPLACE INTO startup_ideas
                    (id, name, description, tagline, source_url, source_platform,
                     website, founders, founded_date, location, category, tags,
                     upvotes, comments_count, rating, users_count, raw_data, scraped_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    idea.id, idea.name, idea.description, idea.tagline,
                    idea.source_url, idea.source_platform, idea.website,
                    json.dumps(idea.founders), idea.founded_date, idea.location,
                    idea.category.value if idea.category else None,
                    json.dumps(idea.tags), idea.upvotes, idea.comments_count,
                    idea.rating, idea.users_count, json.dumps(idea.raw_data),
                    idea.scraped_at.isoformat()
                ))
                conn.commit()
                return True
            except Exception as e:
                print(f"Error saving idea: {e}")
                return False

    def save_analyzed_startup(self, analyzed: AnalyzedStartup) -> bool:
        """Save complete analyzed startup"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                # Save idea
                self.save_idea(analyzed.idea)

                # Save market analysis
                m = analyzed.market_analysis
                cursor.execute('''
                    INSERT OR REPLACE INTO market_analysis
                    (idea_id, tam, sam, som, market_size, market_growth_rate,
                     market_trends, competition_level, main_competitors,
                     competitive_advantages, target_audience, user_pain_points)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    m.idea_id, m.tam, m.sam, m.som, m.market_size.value,
                    m.market_growth_rate, json.dumps(m.market_trends),
                    m.competition_level.value, json.dumps(m.main_competitors),
                    json.dumps(m.competitive_advantages), json.dumps(m.target_audience),
                    json.dumps(m.user_pain_points)
                ))

                # Save scope analysis
                s = analyzed.scope_analysis
                cursor.execute('''
                    INSERT OR REPLACE INTO scope_analysis
                    (idea_id, technical_feasibility, market_viability, scalability_score,
                     innovation_score, execution_complexity, overall_score, confidence_level,
                     tech_stack_suggestions, estimated_mvp_timeline, key_technical_challenges,
                     revenue_models, monetization_potential, pricing_suggestions)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    s.idea_id, s.technical_feasibility, s.market_viability,
                    s.scalability_score, s.innovation_score, s.execution_complexity,
                    s.overall_score, s.confidence_level,
                    json.dumps(s.tech_stack_suggestions), s.estimated_mvp_timeline,
                    json.dumps(s.key_technical_challenges), json.dumps(s.revenue_models),
                    s.monetization_potential, json.dumps(s.pricing_suggestions)
                ))

                # Save future scope
                f = analyzed.future_scope
                cursor.execute('''
                    INSERT OR REPLACE INTO future_scope
                    (idea_id, expansion_opportunities, pivot_possibilities, adjacent_markets,
                     mvp_features, v2_features, future_features, api_integration_ideas,
                     partnership_opportunities, potential_risks, risk_mitigations,
                     ai_enhancement_opportunities, automation_potential)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    f.idea_id, json.dumps(f.expansion_opportunities),
                    json.dumps(f.pivot_possibilities), json.dumps(f.adjacent_markets),
                    json.dumps(f.mvp_features), json.dumps(f.v2_features),
                    json.dumps(f.future_features), json.dumps(f.api_integration_ideas),
                    json.dumps(f.partnership_opportunities), json.dumps(f.potential_risks),
                    json.dumps(f.risk_mitigations), json.dumps(f.ai_enhancement_opportunities),
                    f.automation_potential
                ))

                # Save summary
                cursor.execute('''
                    INSERT OR REPLACE INTO analysis_summary
                    (idea_id, investment_readiness, recommendation, key_insights,
                     analyzed_at, analysis_version)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (
                    analyzed.idea.id, analyzed.investment_readiness,
                    analyzed.recommendation, json.dumps(analyzed.key_insights),
                    analyzed.analyzed_at.isoformat(), analyzed.analysis_version
                ))

                conn.commit()
                return True

            except Exception as e:
                print(f"Error saving analyzed startup: {e}")
                conn.rollback()
                return False

    def get_idea(self, idea_id: str) -> Optional[StartupIdea]:
        """Get a startup idea by ID"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM startup_ideas WHERE id = ?', (idea_id,))
            row = cursor.fetchone()
            if row:
                return self._row_to_idea(dict(row))
            return None

    def get_all_ideas(self, limit: int = 100) -> List[StartupIdea]:
        """Get all startup ideas"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                'SELECT * FROM startup_ideas ORDER BY scraped_at DESC LIMIT ?',
                (limit,)
            )
            return [self._row_to_idea(dict(row)) for row in cursor.fetchall()]

    def get_analyzed_startups(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get all analyzed startups with full data"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT
                    si.*,
                    ma.tam, ma.sam, ma.som, ma.market_size, ma.market_growth_rate,
                    ma.market_trends, ma.competition_level, ma.main_competitors,
                    ma.competitive_advantages, ma.target_audience, ma.user_pain_points,
                    sa.technical_feasibility, sa.market_viability, sa.scalability_score,
                    sa.innovation_score, sa.execution_complexity, sa.overall_score,
                    sa.confidence_level, sa.tech_stack_suggestions, sa.estimated_mvp_timeline,
                    sa.key_technical_challenges, sa.revenue_models, sa.monetization_potential,
                    sa.pricing_suggestions,
                    fs.expansion_opportunities, fs.pivot_possibilities, fs.adjacent_markets,
                    fs.mvp_features, fs.v2_features, fs.future_features,
                    fs.api_integration_ideas, fs.partnership_opportunities,
                    fs.potential_risks, fs.risk_mitigations, fs.ai_enhancement_opportunities,
                    fs.automation_potential,
                    asm.investment_readiness, asm.recommendation, asm.key_insights
                FROM startup_ideas si
                LEFT JOIN market_analysis ma ON si.id = ma.idea_id
                LEFT JOIN scope_analysis sa ON si.id = sa.idea_id
                LEFT JOIN future_scope fs ON si.id = fs.idea_id
                LEFT JOIN analysis_summary asm ON si.id = asm.idea_id
                WHERE asm.idea_id IS NOT NULL
                ORDER BY sa.overall_score DESC
                LIMIT ?
            ''', (limit,))
            return [dict(row) for row in cursor.fetchall()]

    def search_ideas(self, query: str, limit: int = 50) -> List[StartupIdea]:
        """Search ideas by name or description"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM startup_ideas
                WHERE name LIKE ? OR description LIKE ?
                ORDER BY scraped_at DESC LIMIT ?
            ''', (f'%{query}%', f'%{query}%', limit))
            return [self._row_to_idea(dict(row)) for row in cursor.fetchall()]

    def get_stats(self) -> Dict[str, Any]:
        """Get database statistics"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            stats = {}

            cursor.execute('SELECT COUNT(*) FROM startup_ideas')
            stats['total_ideas'] = cursor.fetchone()[0]

            cursor.execute('SELECT COUNT(*) FROM analysis_summary')
            stats['analyzed_ideas'] = cursor.fetchone()[0]

            cursor.execute('SELECT source_platform, COUNT(*) FROM startup_ideas GROUP BY source_platform')
            stats['by_platform'] = dict(cursor.fetchall())

            cursor.execute('SELECT category, COUNT(*) FROM startup_ideas WHERE category IS NOT NULL GROUP BY category')
            stats['by_category'] = dict(cursor.fetchall())

            cursor.execute('SELECT AVG(overall_score) FROM scope_analysis')
            avg_score = cursor.fetchone()[0]
            stats['avg_score'] = round(avg_score, 2) if avg_score else 0

            return stats

    def _row_to_idea(self, row: Dict) -> StartupIdea:
        """Convert database row to StartupIdea"""
        category = IdeaCategory.OTHER
        if row.get('category'):
            for cat in IdeaCategory:
                if cat.value == row['category']:
                    category = cat
                    break

        return StartupIdea(
            id=row['id'],
            name=row['name'],
            description=row['description'] or '',
            tagline=row.get('tagline'),
            source_url=row['source_url'] or '',
            source_platform=row['source_platform'] or '',
            website=row.get('website'),
            founders=json.loads(row['founders']) if row.get('founders') else [],
            founded_date=row.get('founded_date'),
            location=row.get('location'),
            category=category,
            tags=json.loads(row['tags']) if row.get('tags') else [],
            upvotes=row.get('upvotes'),
            comments_count=row.get('comments_count'),
            rating=row.get('rating'),
            users_count=row.get('users_count'),
            raw_data=json.loads(row['raw_data']) if row.get('raw_data') else {},
            scraped_at=datetime.fromisoformat(row['scraped_at']) if row.get('scraped_at') else datetime.now()
        )

    def clear_all(self):
        """Clear all data (use with caution!)"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM analysis_summary')
            cursor.execute('DELETE FROM future_scope')
            cursor.execute('DELETE FROM scope_analysis')
            cursor.execute('DELETE FROM market_analysis')
            cursor.execute('DELETE FROM startup_ideas')
            conn.commit()
