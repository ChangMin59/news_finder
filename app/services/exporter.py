import csv
from pathlib import Path

from app.models import NewsItem


def save_to_csv(items: list[NewsItem], output_path: Path) -> None:
    with output_path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(["category", "title", "link", "published", "source", "summary"])
        for item in items:
            writer.writerow(
                [
                    item.category,
                    item.title,
                    item.link,
                    item.published,
                    item.source,
                    item.summary,
                ]
            )
