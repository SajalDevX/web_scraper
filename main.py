#!/usr/bin/env python3
"""
StartupScraperAI - AI-Powered Startup Idea Scraper & Analyzer
Main entry point and CLI orchestrator
"""
import argparse
import asyncio
import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.panel import Panel
from rich.markdown import Markdown
from rich import print as rprint

from config import config, ensure_directories, AIConfig
from models import StartupIdea, AnalyzedStartup
from scraper_engine import ScraperEngine
from extractors import ExtractorFactory, GenericExtractor
from ai_engine import AIAnalysisEngine, QuickInsights
from database import Database
from excel_generator import ExcelReportGenerator

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/scraper.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)
console = Console()


class StartupScraperAI:
    """Main orchestrator for the startup scraper"""

    def __init__(self, ai_provider: str = None, api_key: str = None):
        ensure_directories()

        # Setup AI config
        ai_config = AIConfig()
        if ai_provider:
            ai_config.provider = ai_provider
        if api_key:
            ai_config.api_key = api_key

        self.scraper = ScraperEngine()
        self.ai_engine = AIAnalysisEngine(ai_config)
        self.db = Database()
        self.excel_gen = ExcelReportGenerator()
        self.quick_insights = QuickInsights(self.ai_engine)

    def scrape_from_platforms(self, platforms: List[str] = None,
                              max_per_platform: int = 20) -> List[StartupIdea]:
        """Scrape startup ideas from supported platforms"""
        ideas = []

        if platforms is None:
            platforms = ['producthunt', 'hackernews', 'betalist', 'indiehackers', 'ycombinator']

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console
        ) as progress:
            task = progress.add_task("[cyan]Scraping platforms...", total=len(platforms))

            for platform in platforms:
                progress.update(task, description=f"[cyan]Scraping {platform}...")

                try:
                    # Get appropriate extractor
                    url_map = {
                        'producthunt': 'https://www.producthunt.com',
                        'betalist': 'https://betalist.com',
                        'indiehackers': 'https://www.indiehackers.com',
                        'ycombinator': 'https://www.ycombinator.com/companies',
                        'hackernews': 'https://news.ycombinator.com/show',
                        'reddit': 'https://www.reddit.com/r/startups',
                    }

                    if platform.lower() in url_map:
                        url = url_map[platform.lower()]
                        extractor = ExtractorFactory.get_extractor(url, self.scraper)
                        extracted = extractor.extract_all()
                        ideas.extend(extracted[:max_per_platform])
                        console.print(f"  [green]✓[/green] {platform}: {len(extracted[:max_per_platform])} ideas")

                except Exception as e:
                    console.print(f"  [red]✗[/red] {platform}: {str(e)}")
                    logger.error(f"Error scraping {platform}: {e}")

                progress.advance(task)

        # Save to database
        for idea in ideas:
            self.db.save_idea(idea)

        return ideas

    def scrape_custom_urls(self, urls: List[str]) -> List[StartupIdea]:
        """Scrape startup ideas from custom URLs"""
        ideas = []

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            task = progress.add_task("[cyan]Scraping custom URLs...", total=len(urls))

            for url in urls:
                progress.update(task, description=f"[cyan]Scraping {url[:50]}...")

                try:
                    extractor = ExtractorFactory.get_extractor(url, self.scraper)
                    if isinstance(extractor, GenericExtractor):
                        extractor.custom_urls = [url]
                    extracted = extractor.extract_all()
                    ideas.extend(extracted)
                    console.print(f"  [green]✓[/green] {len(extracted)} ideas from {url[:50]}")

                except Exception as e:
                    console.print(f"  [red]✗[/red] Error: {str(e)}")
                    logger.error(f"Error scraping {url}: {e}")

                progress.advance(task)

        # Save to database
        for idea in ideas:
            self.db.save_idea(idea)

        return ideas

    def analyze_ideas(self, ideas: List[StartupIdea] = None,
                      limit: int = 10) -> List[AnalyzedStartup]:
        """Analyze startup ideas using AI"""
        if ideas is None:
            ideas = self.db.get_all_ideas(limit=limit)

        if not ideas:
            console.print("[yellow]No ideas to analyze.[/yellow]")
            return []

        analyzed = []

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console
        ) as progress:
            task = progress.add_task("[cyan]Analyzing ideas with AI...", total=len(ideas[:limit]))

            for idea in ideas[:limit]:
                progress.update(task, description=f"[cyan]Analyzing: {idea.name[:30]}...")

                try:
                    result = self.ai_engine.full_analysis(idea)
                    analyzed.append(result)

                    # Save to database
                    self.db.save_analyzed_startup(result)

                    # Show quick summary
                    score = result.scope_analysis.overall_score
                    color = "green" if score >= 7 else "yellow" if score >= 5 else "red"
                    console.print(f"  [{color}]{result.idea.name}: {score:.1f}/10[/{color}]")

                except Exception as e:
                    console.print(f"  [red]✗[/red] Failed: {idea.name} - {str(e)}")
                    logger.error(f"Analysis error for {idea.name}: {e}")

                progress.advance(task)

        return analyzed

    def generate_report(self, analyzed: List[AnalyzedStartup] = None) -> str:
        """Generate Excel report"""
        if analyzed is None:
            # Generate from database
            filepath = self.excel_gen.generate_from_database(self.db)
        else:
            filepath = self.excel_gen.generate_report(analyzed)

        console.print(f"\n[green]✓ Report generated:[/green] {filepath}")
        return filepath

    def quick_analyze(self, name: str, description: str) -> dict:
        """Quick analysis without full scraping"""
        return self.quick_insights.quick_score(name, description)

    def show_stats(self):
        """Display database statistics"""
        stats = self.db.get_stats()

        table = Table(title="Database Statistics")
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")

        table.add_row("Total Ideas", str(stats['total_ideas']))
        table.add_row("Analyzed Ideas", str(stats['analyzed_ideas']))
        table.add_row("Average Score", str(stats['avg_score']))

        console.print(table)

        if stats['by_platform']:
            platform_table = Table(title="Ideas by Platform")
            platform_table.add_column("Platform", style="cyan")
            platform_table.add_column("Count", style="green")
            for platform, count in stats['by_platform'].items():
                platform_table.add_row(platform, str(count))
            console.print(platform_table)

    def show_top_ideas(self, limit: int = 10):
        """Display top analyzed ideas"""
        ideas = self.db.get_analyzed_startups(limit=limit)

        if not ideas:
            console.print("[yellow]No analyzed ideas found. Run analysis first.[/yellow]")
            return

        table = Table(title=f"Top {limit} Startup Ideas")
        table.add_column("Rank", style="cyan", width=5)
        table.add_column("Name", style="white", width=25)
        table.add_column("Category", style="blue", width=15)
        table.add_column("Score", style="green", width=8)
        table.add_column("Investment", style="yellow", width=15)
        table.add_column("Recommendation", style="white", width=40)

        for i, idea in enumerate(ideas, 1):
            score = idea.get('overall_score', 0)
            score_color = "green" if score >= 7 else "yellow" if score >= 5 else "red"

            table.add_row(
                str(i),
                idea['name'][:25],
                idea.get('category', 'N/A')[:15],
                f"[{score_color}]{score:.1f}[/{score_color}]",
                idea.get('investment_readiness', 'N/A')[:15],
                (idea.get('recommendation', '')[:40] + '...') if idea.get('recommendation') else 'N/A'
            )

        console.print(table)

    def interactive_mode(self):
        """Run in interactive mode"""
        console.print(Panel.fit(
            "[bold cyan]StartupScraperAI[/bold cyan]\n"
            "[dim]AI-Powered Startup Idea Scraper & Analyzer[/dim]",
            border_style="cyan"
        ))

        while True:
            console.print("\n[cyan]Options:[/cyan]")
            console.print("  1. Scrape from platforms (ProductHunt, HackerNews, etc.)")
            console.print("  2. Scrape from custom URLs")
            console.print("  3. Analyze scraped ideas")
            console.print("  4. Generate Excel report")
            console.print("  5. Quick analyze an idea")
            console.print("  6. Show statistics")
            console.print("  7. Show top ideas")
            console.print("  8. Exit")

            choice = console.input("\n[cyan]Choose option (1-8): [/cyan]")

            if choice == '1':
                platforms = console.input("Platforms (comma-separated, or 'all'): ").strip()
                if platforms.lower() == 'all':
                    platforms = None
                else:
                    platforms = [p.strip() for p in platforms.split(',')]
                ideas = self.scrape_from_platforms(platforms)
                console.print(f"\n[green]Scraped {len(ideas)} ideas![/green]")

            elif choice == '2':
                urls = console.input("URLs (comma-separated): ").strip()
                urls = [u.strip() for u in urls.split(',')]
                ideas = self.scrape_custom_urls(urls)
                console.print(f"\n[green]Scraped {len(ideas)} ideas![/green]")

            elif choice == '3':
                limit = console.input("Number of ideas to analyze (default 10): ").strip()
                limit = int(limit) if limit else 10
                analyzed = self.analyze_ideas(limit=limit)
                console.print(f"\n[green]Analyzed {len(analyzed)} ideas![/green]")

            elif choice == '4':
                filepath = self.generate_report()

            elif choice == '5':
                name = console.input("Startup name: ").strip()
                desc = console.input("Description: ").strip()
                result = self.quick_analyze(name, desc)
                console.print(Panel(
                    f"[bold]Score:[/bold] {result.get('score', 'N/A')}/10\n"
                    f"[bold]Strength:[/bold] {result.get('strength', 'N/A')}\n"
                    f"[bold]Weakness:[/bold] {result.get('weakness', 'N/A')}\n"
                    f"[bold]Verdict:[/bold] {result.get('verdict', 'N/A')}",
                    title=f"Quick Analysis: {name}"
                ))

            elif choice == '6':
                self.show_stats()

            elif choice == '7':
                self.show_top_ideas()

            elif choice == '8':
                console.print("[cyan]Goodbye![/cyan]")
                break

            else:
                console.print("[red]Invalid option. Try again.[/red]")

    def run_full_pipeline(self, platforms: List[str] = None,
                          custom_urls: List[str] = None,
                          analyze_limit: int = 10) -> str:
        """Run the complete scrape -> analyze -> report pipeline"""
        console.print(Panel.fit(
            "[bold cyan]StartupScraperAI - Full Pipeline[/bold cyan]",
            border_style="cyan"
        ))

        # Step 1: Scrape
        ideas = []
        if platforms:
            console.print("\n[bold]Step 1/3: Scraping platforms...[/bold]")
            ideas.extend(self.scrape_from_platforms(platforms))

        if custom_urls:
            console.print("\n[bold]Step 1/3: Scraping custom URLs...[/bold]")
            ideas.extend(self.scrape_custom_urls(custom_urls))

        if not ideas:
            console.print("[yellow]No ideas scraped. Using existing database.[/yellow]")
            ideas = self.db.get_all_ideas(limit=analyze_limit)

        console.print(f"[green]Total ideas collected: {len(ideas)}[/green]")

        # Step 2: Analyze
        console.print("\n[bold]Step 2/3: AI Analysis...[/bold]")
        analyzed = self.analyze_ideas(ideas, limit=analyze_limit)
        console.print(f"[green]Analyzed {len(analyzed)} ideas[/green]")

        # Step 3: Generate Report
        console.print("\n[bold]Step 3/3: Generating Report...[/bold]")
        filepath = self.generate_report(analyzed)

        # Summary
        console.print(Panel(
            f"[bold green]Pipeline Complete![/bold green]\n\n"
            f"Ideas Scraped: {len(ideas)}\n"
            f"Ideas Analyzed: {len(analyzed)}\n"
            f"Report: {filepath}",
            title="Summary",
            border_style="green"
        ))

        return filepath

    def close(self):
        """Clean up resources"""
        self.scraper.close()


def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(
        description='StartupScraperAI - AI-Powered Startup Idea Scraper & Analyzer',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Interactive mode
  python main.py

  # Scrape from platforms and analyze
  python main.py --platforms producthunt,hackernews --analyze 10

  # Scrape custom URLs
  python main.py --urls "https://example.com/startups" --analyze 5

  # Full pipeline
  python main.py --full --platforms all --analyze 20

  # Quick analyze single idea
  python main.py --quick "MyStartup" "An AI-powered widget maker"

  # Generate report from database
  python main.py --report

  # Use specific AI provider
  python main.py --provider grok --api-key YOUR_KEY --full
        """
    )

    parser.add_argument('--interactive', '-i', action='store_true',
                       help='Run in interactive mode')
    parser.add_argument('--platforms', '-p', type=str,
                       help='Platforms to scrape (comma-separated or "all")')
    parser.add_argument('--urls', '-u', type=str,
                       help='Custom URLs to scrape (comma-separated)')
    parser.add_argument('--analyze', '-a', type=int, default=0,
                       help='Number of ideas to analyze')
    parser.add_argument('--report', '-r', action='store_true',
                       help='Generate Excel report from database')
    parser.add_argument('--full', '-f', action='store_true',
                       help='Run full pipeline (scrape, analyze, report)')
    parser.add_argument('--quick', '-q', nargs=2, metavar=('NAME', 'DESC'),
                       help='Quick analyze a single idea')
    parser.add_argument('--stats', '-s', action='store_true',
                       help='Show database statistics')
    parser.add_argument('--top', '-t', type=int, default=0,
                       help='Show top N analyzed ideas')
    parser.add_argument('--provider', type=str, default='openai',
                       choices=['openai', 'grok', 'ollama'],
                       help='AI provider to use')
    parser.add_argument('--api-key', type=str,
                       help='API key for the AI provider')

    args = parser.parse_args()

    # Initialize scraper
    scraper = StartupScraperAI(ai_provider=args.provider, api_key=args.api_key)

    try:
        if args.interactive or len(sys.argv) == 1:
            scraper.interactive_mode()

        elif args.quick:
            result = scraper.quick_analyze(args.quick[0], args.quick[1])
            console.print(Panel(
                f"[bold]Score:[/bold] {result.get('score', 'N/A')}/10\n"
                f"[bold]Strength:[/bold] {result.get('strength', 'N/A')}\n"
                f"[bold]Weakness:[/bold] {result.get('weakness', 'N/A')}\n"
                f"[bold]Verdict:[/bold] {result.get('verdict', 'N/A')}",
                title=f"Quick Analysis: {args.quick[0]}"
            ))

        elif args.stats:
            scraper.show_stats()

        elif args.top:
            scraper.show_top_ideas(args.top)

        elif args.full:
            platforms = None
            if args.platforms:
                if args.platforms.lower() == 'all':
                    platforms = ['producthunt', 'hackernews', 'betalist', 'indiehackers', 'ycombinator']
                else:
                    platforms = [p.strip() for p in args.platforms.split(',')]

            urls = None
            if args.urls:
                urls = [u.strip() for u in args.urls.split(',')]

            scraper.run_full_pipeline(
                platforms=platforms,
                custom_urls=urls,
                analyze_limit=args.analyze or 10
            )

        else:
            # Individual operations
            ideas = []

            if args.platforms:
                if args.platforms.lower() == 'all':
                    platforms = None
                else:
                    platforms = [p.strip() for p in args.platforms.split(',')]
                ideas = scraper.scrape_from_platforms(platforms)

            if args.urls:
                urls = [u.strip() for u in args.urls.split(',')]
                ideas.extend(scraper.scrape_custom_urls(urls))

            if args.analyze > 0:
                scraper.analyze_ideas(ideas if ideas else None, limit=args.analyze)

            if args.report:
                scraper.generate_report()

    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted by user.[/yellow]")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        logger.exception("Fatal error")
        raise
    finally:
        scraper.close()


if __name__ == '__main__':
    main()
