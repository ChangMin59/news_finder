from app.config.categories import CATEGORY_PROFILES, CATEGORY_QUERIES
from app.models import NewsItem
from app.services.exporter import save_to_csv
from app.services.naver_news import (
    build_naver_news_url,
    collect_all,
    collect_category,
    collect_custom_query,
    collect_news,
    fetch_html,
)


CATEGORY_KEYWORDS = CATEGORY_QUERIES

