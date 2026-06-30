"""Pandas-based analytics report generation for scraped CSV data."""

from pathlib import Path
import pandas as pd

try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False


class AnalyticsError(Exception):
    """Raised when a report cannot be generated (missing/empty file, bad schema)."""
    pass


TOP_N = 5


def _word_frequency(series: pd.Series, top_n: int = 10) -> dict:
    """Compute the most common words across a text column."""
    words = {}
    for text in series.dropna():
        for word in str(text).lower().split():
            cleaned = "".join(c for c in word if c.isalnum())
            if len(cleaned) < 3:
                continue
            words[cleaned] = words.get(cleaned, 0) + 1
    return dict(sorted(words.items(), key=lambda kv: kv[1], reverse=True)[:top_n])


def generate_report(filepath: str) -> dict:
    """Load a scraped CSV and compute summary statistics.

    Returns a dict of computed stats. Raises AnalyticsError if the file is
    missing or contains no usable rows.
    """
    path = Path(filepath)
    if not path.exists():
        raise AnalyticsError(f"Input file not found: {filepath}")

    try:
        df = pd.read_csv(path)
    except pd.errors.EmptyDataError:
        raise AnalyticsError(f"Input file is empty: {filepath}")

    if df.empty:
        raise AnalyticsError(f"No records found in: {filepath}")

    report = {"total_records": len(df)}

    if "scraped_at" in df.columns:
        report["runs"] = df["scraped_at"].nunique()
        report["records_per_run"] = df.groupby("scraped_at").size().to_dict()

    # Quotes-style schema
    if "author" in df.columns:
        report["unique_authors"] = df["author"].nunique()
        report["top_authors"] = df["author"].value_counts().head(TOP_N).to_dict()

    if "tags" in df.columns:
        all_tags = df["tags"].dropna().str.split(", ").explode()
        all_tags = all_tags[all_tags != ""]
        if not all_tags.empty:
            report["top_tags"] = all_tags.value_counts().head(TOP_N).to_dict()

    if "text" in df.columns:
        lengths = df["text"].dropna().str.len()
        if not lengths.empty:
            longest_idx = lengths.idxmax()
            shortest_idx = lengths.idxmin()
            report["longest_text"] = df.loc[longest_idx, "text"]
            report["shortest_text"] = df.loc[shortest_idx, "text"]
        report["word_frequency"] = _word_frequency(df["text"])

    # News-style schema
    if "points" in df.columns:
        points = pd.to_numeric(df["points"], errors="coerce").dropna()
        if not points.empty:
            report["avg_points"] = round(points.mean(), 2)
            report["min_points"] = int(points.min())
            report["max_points"] = int(points.max())

    if "comments" in df.columns:
        comments = pd.to_numeric(df["comments"], errors="coerce").dropna()
        if not comments.empty:
            report["avg_comments"] = round(comments.mean(), 2)
            report["min_comments"] = int(comments.min())
            report["max_comments"] = int(comments.max())

    if "points" in df.columns and "headline" in df.columns:
        top_stories = (
            df[["headline", "points", "comments"]]
            .sort_values("points", ascending=False)
            .head(TOP_N)
        )
        report["top_stories"] = top_stories.to_dict("records")

    if "headline" in df.columns:
        report["word_frequency"] = _word_frequency(df["headline"])

    return report


def print_report(report: dict, source_label: str = "Data"):
    """Print a generated report dict to the console as formatted tables."""
    if RICH_AVAILABLE:
        _print_report_rich(report, source_label)
    else:
        _print_report_plain(report, source_label)


def _print_report_rich(report: dict, source_label: str):
    console = Console()

    summary_lines = [f"Total records: {report['total_records']}"]
    if "runs" in report:
        summary_lines.append(f"Scrape runs: {report['runs']}")
    if "unique_authors" in report:
        summary_lines.append(f"Unique authors: {report['unique_authors']}")
    if "avg_points" in report:
        summary_lines.append(
            f"Points — avg: {report['avg_points']}, min: {report['min_points']}, max: {report['max_points']}"
        )
    if "avg_comments" in report:
        summary_lines.append(
            f"Comments — avg: {report['avg_comments']}, min: {report['min_comments']}, max: {report['max_comments']}"
        )
    console.print(Panel("\n".join(summary_lines), title=f"{source_label} Summary", border_style="cyan"))

    if "top_stories" in report and report["top_stories"]:
        table = Table(title="Top Stories by Points")
        table.add_column("Headline", style="yellow", overflow="fold")
        table.add_column("Points", justify="right", style="green")
        table.add_column("Comments", justify="right", style="magenta")
        for story in report["top_stories"]:
            table.add_row(story["headline"], str(story["points"]), str(story["comments"]))
        console.print(table)

    if "top_authors" in report and report["top_authors"]:
        table = Table(title="Top Authors")
        table.add_column("Author", style="yellow")
        table.add_column("Quotes", justify="right", style="green")
        for author, count in report["top_authors"].items():
            table.add_row(author, str(count))
        console.print(table)

    if "top_tags" in report and report["top_tags"]:
        table = Table(title="Top Tags")
        table.add_column("Tag", style="yellow")
        table.add_column("Count", justify="right", style="green")
        for tag, count in report["top_tags"].items():
            table.add_row(tag, str(count))
        console.print(table)

    if "longest_text" in report:
        console.print(Panel(report["longest_text"], title="Longest Quote", border_style="magenta"))
        console.print(Panel(report["shortest_text"], title="Shortest Quote", border_style="magenta"))

    if "word_frequency" in report and report["word_frequency"]:
        table = Table(title="Top Words")
        table.add_column("Word", style="yellow")
        table.add_column("Frequency", justify="right", style="green")
        for word, count in report["word_frequency"].items():
            table.add_row(word, str(count))
        console.print(table)


def _print_report_plain(report: dict, source_label: str):
    print(f"\n{source_label} Summary")
    print(f"  Total records: {report['total_records']}")
    if "runs" in report:
        print(f"  Scrape runs: {report['runs']}")
    if "unique_authors" in report:
        print(f"  Unique authors: {report['unique_authors']}")
    if "avg_points" in report:
        print(f"  Points — avg: {report['avg_points']}, min: {report['min_points']}, max: {report['max_points']}")
    if "avg_comments" in report:
        print(f"  Comments — avg: {report['avg_comments']}, min: {report['min_comments']}, max: {report['max_comments']}")

    if "top_stories" in report and report["top_stories"]:
        print("\n  Top Stories by Points:")
        for story in report["top_stories"]:
            print(f"    [{story['points']:>4} pts, {story['comments']:>3} comments] {story['headline']}")

    if "top_authors" in report and report["top_authors"]:
        print("\n  Top Authors:")
        for author, count in report["top_authors"].items():
            print(f"    {author:<25} {count}")

    if "top_tags" in report and report["top_tags"]:
        print("\n  Top Tags:")
        for tag, count in report["top_tags"].items():
            print(f"    {tag:<25} {count}")

    if "longest_text" in report:
        print(f"\n  Longest quote: {report['longest_text']}")
        print(f"  Shortest quote: {report['shortest_text']}")

    if "word_frequency" in report and report["word_frequency"]:
        print("\n  Top Words:")
        for word, count in report["word_frequency"].items():
            print(f"    {word:<15} {count}")
