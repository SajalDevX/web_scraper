"""
Excel Report Generator for StartupScraperAI
Creates beautiful, comprehensive Excel reports
"""
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from openpyxl import Workbook
from openpyxl.styles import (
    Alignment, Border, Font, PatternFill, Side,
    NamedStyle, numbers
)
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.chart.label import DataLabelList

from config import config
from models import AnalyzedStartup
from database import Database


class ExcelReportGenerator:
    """Generates comprehensive Excel reports for analyzed startups"""

    # Style definitions
    COLORS = {
        'header': '1F4E79',
        'header_text': 'FFFFFF',
        'subheader': '2E75B6',
        'high_score': 'C6EFCE',
        'medium_score': 'FFEB9C',
        'low_score': 'FFC7CE',
        'border': 'B4B4B4',
        'alt_row': 'F2F2F2',
    }

    def __init__(self, output_dir: str = None):
        self.output_dir = Path(output_dir or config.output.output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.wb = None
        self._setup_styles()

    def _setup_styles(self):
        """Setup Excel styles"""
        self.header_font = Font(bold=True, color=self.COLORS['header_text'], size=11)
        self.header_fill = PatternFill(start_color=self.COLORS['header'],
                                        end_color=self.COLORS['header'],
                                        fill_type='solid')
        self.subheader_fill = PatternFill(start_color=self.COLORS['subheader'],
                                          end_color=self.COLORS['subheader'],
                                          fill_type='solid')
        self.border = Border(
            left=Side(style='thin', color=self.COLORS['border']),
            right=Side(style='thin', color=self.COLORS['border']),
            top=Side(style='thin', color=self.COLORS['border']),
            bottom=Side(style='thin', color=self.COLORS['border'])
        )
        self.center_align = Alignment(horizontal='center', vertical='center', wrap_text=True)
        self.left_align = Alignment(horizontal='left', vertical='center', wrap_text=True)

    def _get_score_fill(self, score: float) -> PatternFill:
        """Get fill color based on score"""
        if score >= 7:
            return PatternFill(start_color=self.COLORS['high_score'],
                              end_color=self.COLORS['high_score'], fill_type='solid')
        elif score >= 5:
            return PatternFill(start_color=self.COLORS['medium_score'],
                              end_color=self.COLORS['medium_score'], fill_type='solid')
        else:
            return PatternFill(start_color=self.COLORS['low_score'],
                              end_color=self.COLORS['low_score'], fill_type='solid')

    def _apply_header_style(self, ws, row: int, start_col: int, end_col: int):
        """Apply header style to a range"""
        for col in range(start_col, end_col + 1):
            cell = ws.cell(row=row, column=col)
            cell.font = self.header_font
            cell.fill = self.header_fill
            cell.border = self.border
            cell.alignment = self.center_align

    def _auto_fit_columns(self, ws):
        """Auto-fit column widths"""
        for column in ws.columns:
            max_length = 0
            column_letter = get_column_letter(column[0].column)
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column_letter].width = adjusted_width

    def generate_report(self, analyzed_startups: List[AnalyzedStartup],
                       filename: str = None) -> str:
        """Generate complete Excel report"""
        self.wb = Workbook()

        # Remove default sheet
        self.wb.remove(self.wb.active)

        # Create sheets
        self._create_summary_sheet(analyzed_startups)
        self._create_detailed_analysis_sheet(analyzed_startups)
        self._create_market_analysis_sheet(analyzed_startups)
        self._create_scope_analysis_sheet(analyzed_startups)
        self._create_future_scope_sheet(analyzed_startups)
        self._create_recommendations_sheet(analyzed_startups)
        self._create_charts_sheet(analyzed_startups)

        # Save
        if not filename:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"startup_analysis_{timestamp}.xlsx"

        filepath = self.output_dir / filename
        self.wb.save(filepath)
        return str(filepath)

    def _create_summary_sheet(self, startups: List[AnalyzedStartup]):
        """Create executive summary sheet"""
        ws = self.wb.create_sheet("Executive Summary")

        # Title
        ws.merge_cells('A1:J1')
        ws['A1'] = "STARTUP IDEAS ANALYSIS REPORT"
        ws['A1'].font = Font(bold=True, size=16, color=self.COLORS['header'])
        ws['A1'].alignment = self.center_align

        ws['A2'] = f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        ws['A3'] = f"Total Ideas Analyzed: {len(startups)}"

        # Summary stats
        row = 5
        headers = ['Rank', 'Startup Name', 'Category', 'Overall Score', 'Market Size',
                   'Competition', 'Investment Ready', 'Recommendation']

        for col, header in enumerate(headers, 1):
            ws.cell(row=row, column=col, value=header)
        self._apply_header_style(ws, row, 1, len(headers))

        # Sort by overall score
        sorted_startups = sorted(startups,
                                key=lambda x: x.scope_analysis.overall_score,
                                reverse=True)

        for rank, startup in enumerate(sorted_startups, 1):
            row += 1
            data = [
                rank,
                startup.idea.name,
                startup.idea.category.value if startup.idea.category else 'N/A',
                round(startup.scope_analysis.overall_score, 1),
                startup.market_analysis.market_size.value,
                startup.market_analysis.competition_level.value,
                startup.investment_readiness,
                startup.recommendation[:100] + '...' if len(startup.recommendation) > 100 else startup.recommendation
            ]

            for col, value in enumerate(data, 1):
                cell = ws.cell(row=row, column=col, value=value)
                cell.border = self.border
                cell.alignment = self.left_align

                # Color code scores
                if col == 4:  # Overall Score
                    cell.fill = self._get_score_fill(value)

        self._auto_fit_columns(ws)

    def _create_detailed_analysis_sheet(self, startups: List[AnalyzedStartup]):
        """Create detailed analysis sheet"""
        ws = self.wb.create_sheet("Detailed Analysis")

        headers = [
            'ID', 'Name', 'Description', 'Category', 'Source', 'Website',
            'Upvotes', 'Tags', 'TAM', 'SAM', 'SOM', 'Market Growth',
            'Tech Feasibility', 'Market Viability', 'Scalability',
            'Innovation', 'Complexity', 'Overall Score'
        ]

        # Header row
        for col, header in enumerate(headers, 1):
            ws.cell(row=1, column=col, value=header)
        self._apply_header_style(ws, 1, 1, len(headers))

        # Data rows
        for row_num, startup in enumerate(startups, 2):
            idea = startup.idea
            market = startup.market_analysis
            scope = startup.scope_analysis

            data = [
                idea.id,
                idea.name,
                idea.description[:200] if idea.description else '',
                idea.category.value if idea.category else '',
                idea.source_platform,
                idea.website or '',
                idea.upvotes or 0,
                ', '.join(idea.tags[:5]) if idea.tags else '',
                market.tam or '',
                market.sam or '',
                market.som or '',
                market.market_growth_rate or '',
                scope.technical_feasibility,
                scope.market_viability,
                scope.scalability_score,
                scope.innovation_score,
                scope.execution_complexity,
                round(scope.overall_score, 1)
            ]

            for col, value in enumerate(data, 1):
                cell = ws.cell(row=row_num, column=col, value=value)
                cell.border = self.border
                cell.alignment = self.left_align

        self._auto_fit_columns(ws)

    def _create_market_analysis_sheet(self, startups: List[AnalyzedStartup]):
        """Create market analysis sheet"""
        ws = self.wb.create_sheet("Market Analysis")

        headers = [
            'Startup', 'TAM', 'SAM', 'SOM', 'Market Size', 'Growth Rate',
            'Competition Level', 'Main Competitors', 'Target Audience',
            'Pain Points', 'Competitive Advantages', 'Market Trends'
        ]

        for col, header in enumerate(headers, 1):
            ws.cell(row=1, column=col, value=header)
        self._apply_header_style(ws, 1, 1, len(headers))

        for row_num, startup in enumerate(startups, 2):
            market = startup.market_analysis

            data = [
                startup.idea.name,
                market.tam or '',
                market.sam or '',
                market.som or '',
                market.market_size.value,
                market.market_growth_rate or '',
                market.competition_level.value,
                ', '.join(market.main_competitors[:5]) if market.main_competitors else '',
                ', '.join(market.target_audience[:3]) if market.target_audience else '',
                ', '.join(market.user_pain_points[:3]) if market.user_pain_points else '',
                ', '.join(market.competitive_advantages[:3]) if market.competitive_advantages else '',
                ', '.join(market.market_trends[:3]) if market.market_trends else ''
            ]

            for col, value in enumerate(data, 1):
                cell = ws.cell(row=row_num, column=col, value=value)
                cell.border = self.border
                cell.alignment = self.left_align

        self._auto_fit_columns(ws)

    def _create_scope_analysis_sheet(self, startups: List[AnalyzedStartup]):
        """Create scope analysis sheet"""
        ws = self.wb.create_sheet("Scope Analysis")

        headers = [
            'Startup', 'Tech Feasibility', 'Market Viability', 'Scalability',
            'Innovation', 'Complexity', 'Overall Score', 'Confidence',
            'Tech Stack', 'MVP Timeline', 'Technical Challenges',
            'Revenue Models', 'Monetization', 'Pricing Suggestions'
        ]

        for col, header in enumerate(headers, 1):
            ws.cell(row=1, column=col, value=header)
        self._apply_header_style(ws, 1, 1, len(headers))

        for row_num, startup in enumerate(startups, 2):
            scope = startup.scope_analysis

            data = [
                startup.idea.name,
                scope.technical_feasibility,
                scope.market_viability,
                scope.scalability_score,
                scope.innovation_score,
                scope.execution_complexity,
                round(scope.overall_score, 1),
                scope.confidence_level,
                ', '.join(scope.tech_stack_suggestions[:5]) if scope.tech_stack_suggestions else '',
                scope.estimated_mvp_timeline or '',
                ', '.join(scope.key_technical_challenges[:3]) if scope.key_technical_challenges else '',
                ', '.join(scope.revenue_models[:3]) if scope.revenue_models else '',
                scope.monetization_potential or '',
                ', '.join(scope.pricing_suggestions[:2]) if scope.pricing_suggestions else ''
            ]

            for col, value in enumerate(data, 1):
                cell = ws.cell(row=row_num, column=col, value=value)
                cell.border = self.border
                cell.alignment = self.left_align

                # Color code scores (columns 2-7)
                if 2 <= col <= 7 and isinstance(value, (int, float)):
                    cell.fill = self._get_score_fill(value)

        self._auto_fit_columns(ws)

    def _create_future_scope_sheet(self, startups: List[AnalyzedStartup]):
        """Create future scope sheet"""
        ws = self.wb.create_sheet("Future Scope")

        headers = [
            'Startup', 'MVP Features', 'V2 Features', 'Future Features',
            'Expansion Opportunities', 'Pivot Possibilities', 'Adjacent Markets',
            'API Integrations', 'Partnership Opportunities',
            'Potential Risks', 'Risk Mitigations', 'AI Opportunities', 'Automation'
        ]

        for col, header in enumerate(headers, 1):
            ws.cell(row=1, column=col, value=header)
        self._apply_header_style(ws, 1, 1, len(headers))

        for row_num, startup in enumerate(startups, 2):
            future = startup.future_scope

            data = [
                startup.idea.name,
                '\n'.join(f"• {f}" for f in future.mvp_features[:5]) if future.mvp_features else '',
                '\n'.join(f"• {f}" for f in future.v2_features[:3]) if future.v2_features else '',
                '\n'.join(f"• {f}" for f in future.future_features[:3]) if future.future_features else '',
                '\n'.join(f"• {f}" for f in future.expansion_opportunities[:3]) if future.expansion_opportunities else '',
                '\n'.join(f"• {f}" for f in future.pivot_possibilities[:2]) if future.pivot_possibilities else '',
                ', '.join(future.adjacent_markets[:3]) if future.adjacent_markets else '',
                ', '.join(future.api_integration_ideas[:3]) if future.api_integration_ideas else '',
                ', '.join(future.partnership_opportunities[:3]) if future.partnership_opportunities else '',
                '\n'.join(f"• {r}" for r in future.potential_risks[:3]) if future.potential_risks else '',
                '\n'.join(f"• {m}" for m in future.risk_mitigations[:3]) if future.risk_mitigations else '',
                '\n'.join(f"• {a}" for a in future.ai_enhancement_opportunities[:3]) if future.ai_enhancement_opportunities else '',
                future.automation_potential or ''
            ]

            for col, value in enumerate(data, 1):
                cell = ws.cell(row=row_num, column=col, value=value)
                cell.border = self.border
                cell.alignment = Alignment(horizontal='left', vertical='top', wrap_text=True)

            # Set row height for wrapped text
            ws.row_dimensions[row_num].height = 80

        self._auto_fit_columns(ws)

    def _create_recommendations_sheet(self, startups: List[AnalyzedStartup]):
        """Create recommendations sheet"""
        ws = self.wb.create_sheet("Recommendations")

        headers = ['Rank', 'Startup', 'Overall Score', 'Investment Readiness',
                   'Recommendation', 'Key Insights']

        for col, header in enumerate(headers, 1):
            ws.cell(row=1, column=col, value=header)
        self._apply_header_style(ws, 1, 1, len(headers))

        sorted_startups = sorted(startups,
                                key=lambda x: x.scope_analysis.overall_score,
                                reverse=True)

        for rank, startup in enumerate(sorted_startups, 1):
            row_num = rank + 1

            insights = '\n'.join(f"• {i}" for i in startup.key_insights[:5]) if startup.key_insights else ''

            data = [
                rank,
                startup.idea.name,
                round(startup.scope_analysis.overall_score, 1),
                startup.investment_readiness,
                startup.recommendation,
                insights
            ]

            for col, value in enumerate(data, 1):
                cell = ws.cell(row=row_num, column=col, value=value)
                cell.border = self.border
                cell.alignment = Alignment(horizontal='left', vertical='top', wrap_text=True)

                if col == 3:  # Score
                    cell.fill = self._get_score_fill(value)

            ws.row_dimensions[row_num].height = 100

        self._auto_fit_columns(ws)

    def _create_charts_sheet(self, startups: List[AnalyzedStartup]):
        """Create charts sheet"""
        ws = self.wb.create_sheet("Charts")

        # Score distribution data
        ws['A1'] = "Startup"
        ws['B1'] = "Overall Score"
        ws['C1'] = "Tech Feasibility"
        ws['D1'] = "Market Viability"
        ws['E1'] = "Innovation"

        sorted_startups = sorted(startups,
                                key=lambda x: x.scope_analysis.overall_score,
                                reverse=True)[:10]

        for row, startup in enumerate(sorted_startups, 2):
            ws.cell(row=row, column=1, value=startup.idea.name[:20])
            ws.cell(row=row, column=2, value=startup.scope_analysis.overall_score)
            ws.cell(row=row, column=3, value=startup.scope_analysis.technical_feasibility)
            ws.cell(row=row, column=4, value=startup.scope_analysis.market_viability)
            ws.cell(row=row, column=5, value=startup.scope_analysis.innovation_score)

        # Bar chart for scores
        chart = BarChart()
        chart.type = "col"
        chart.title = "Top 10 Startups - Score Comparison"
        chart.x_axis.title = "Startup"
        chart.y_axis.title = "Score"

        data = Reference(ws, min_col=2, min_row=1, max_col=5, max_row=len(sorted_startups) + 1)
        cats = Reference(ws, min_col=1, min_row=2, max_row=len(sorted_startups) + 1)

        chart.add_data(data, titles_from_data=True)
        chart.set_categories(cats)
        chart.width = 20
        chart.height = 12

        ws.add_chart(chart, "G1")

        # Category distribution
        ws['A20'] = "Category Distribution"
        ws['A21'] = "Category"
        ws['B21'] = "Count"

        category_counts = {}
        for startup in startups:
            cat = startup.idea.category.value if startup.idea.category else 'Other'
            category_counts[cat] = category_counts.get(cat, 0) + 1

        row = 22
        for cat, count in sorted(category_counts.items(), key=lambda x: -x[1]):
            ws.cell(row=row, column=1, value=cat)
            ws.cell(row=row, column=2, value=count)
            row += 1

        # Pie chart for categories
        pie = PieChart()
        pie.title = "Ideas by Category"
        pie_data = Reference(ws, min_col=2, min_row=21, max_row=21 + len(category_counts))
        pie_labels = Reference(ws, min_col=1, min_row=22, max_row=21 + len(category_counts))
        pie.add_data(pie_data, titles_from_data=True)
        pie.set_categories(pie_labels)
        pie.width = 12
        pie.height = 10

        ws.add_chart(pie, "G20")

    def generate_from_database(self, db: Database, limit: int = 100) -> str:
        """Generate report from database"""
        from models import MarketAnalysis, ScopeAnalysis, FutureScope, MarketSize, CompetitionLevel

        rows = db.get_analyzed_startups(limit)
        startups = []

        for row in rows:
            idea = db._row_to_idea(row)

            # Parse market size
            market_size = MarketSize.UNKNOWN
            for ms in MarketSize:
                if ms.value == row.get('market_size'):
                    market_size = ms
                    break

            # Parse competition level
            competition = CompetitionLevel.UNKNOWN
            for cl in CompetitionLevel:
                if cl.value == row.get('competition_level'):
                    competition = cl
                    break

            market = MarketAnalysis(
                idea_id=idea.id,
                tam=row.get('tam'),
                sam=row.get('sam'),
                som=row.get('som'),
                market_size=market_size,
                market_growth_rate=row.get('market_growth_rate'),
                market_trends=json.loads(row.get('market_trends', '[]')),
                competition_level=competition,
                main_competitors=json.loads(row.get('main_competitors', '[]')),
                competitive_advantages=json.loads(row.get('competitive_advantages', '[]')),
                target_audience=json.loads(row.get('target_audience', '[]')),
                user_pain_points=json.loads(row.get('user_pain_points', '[]'))
            )

            scope = ScopeAnalysis(
                idea_id=idea.id,
                technical_feasibility=row.get('technical_feasibility', 5),
                market_viability=row.get('market_viability', 5),
                scalability_score=row.get('scalability_score', 5),
                innovation_score=row.get('innovation_score', 5),
                execution_complexity=row.get('execution_complexity', 5),
                overall_score=row.get('overall_score', 5.0),
                confidence_level=row.get('confidence_level', 'Medium'),
                tech_stack_suggestions=json.loads(row.get('tech_stack_suggestions', '[]')),
                estimated_mvp_timeline=row.get('estimated_mvp_timeline'),
                key_technical_challenges=json.loads(row.get('key_technical_challenges', '[]')),
                revenue_models=json.loads(row.get('revenue_models', '[]')),
                monetization_potential=row.get('monetization_potential'),
                pricing_suggestions=json.loads(row.get('pricing_suggestions', '[]'))
            )

            future = FutureScope(
                idea_id=idea.id,
                expansion_opportunities=json.loads(row.get('expansion_opportunities', '[]')),
                pivot_possibilities=json.loads(row.get('pivot_possibilities', '[]')),
                adjacent_markets=json.loads(row.get('adjacent_markets', '[]')),
                mvp_features=json.loads(row.get('mvp_features', '[]')),
                v2_features=json.loads(row.get('v2_features', '[]')),
                future_features=json.loads(row.get('future_features', '[]')),
                api_integration_ideas=json.loads(row.get('api_integration_ideas', '[]')),
                partnership_opportunities=json.loads(row.get('partnership_opportunities', '[]')),
                potential_risks=json.loads(row.get('potential_risks', '[]')),
                risk_mitigations=json.loads(row.get('risk_mitigations', '[]')),
                ai_enhancement_opportunities=json.loads(row.get('ai_enhancement_opportunities', '[]')),
                automation_potential=row.get('automation_potential')
            )

            analyzed = AnalyzedStartup(
                idea=idea,
                market_analysis=market,
                scope_analysis=scope,
                future_scope=future,
                investment_readiness=row.get('investment_readiness', 'Not Assessed'),
                recommendation=row.get('recommendation', ''),
                key_insights=json.loads(row.get('key_insights', '[]'))
            )
            startups.append(analyzed)

        return self.generate_report(startups)
