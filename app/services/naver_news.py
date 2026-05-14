import html
import re
import time
from dataclasses import dataclass
import urllib.parse

import requests

from app.config.categories import CATEGORY_PROFILES, CATEGORY_QUERIES
from app.models import NewsItem


CUSTOM_SEARCH = "\uc9c1\uc811\uac80\uc0c9"
NAVER_HOME = "https://www.naver.com/"
NAVER_NEWS_SEARCH = "https://search.naver.com/search.naver"

SESSION = requests.Session()
SESSION.headers.update(
    {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": (
            "text/html,application/xhtml+xml,application/xml;q=0.9,"
            "image/avif,image/webp,image/apng,*/*;q=0.8"
        ),
        "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
        "Referer": NAVER_HOME,
        "Connection": "keep-alive",
    }
)


@dataclass
class FetchResult:
    html: str
    blocked: bool = False


def build_naver_news_url(query: str, start: int = 1) -> str:
    params = {
        "where": "news",
        "query": query,
        "sort": "1",
        "start": str(start),
    }
    return NAVER_NEWS_SEARCH + "?" + urllib.parse.urlencode(params)


def fetch_html(url: str) -> FetchResult:
    for attempt in range(3):
        try:
            if not SESSION.cookies:
                SESSION.get(NAVER_HOME, timeout=10)
            response = SESSION.get(url, timeout=15)
            response.raise_for_status()
            response.encoding = "utf-8"
            return FetchResult(response.text)
        except requests.HTTPError as exc:
            status_code = exc.response.status_code if exc.response is not None else None
            if status_code == 403 and attempt == 2:
                return FetchResult("", blocked=True)
            if status_code != 403:
                raise
            SESSION.cookies.clear()
            time.sleep(1.0 + attempt)

    raise RuntimeError("failed to fetch naver news")


def collect_category(category: str, per_query_limit: int = 4) -> tuple[list[NewsItem], list[str]]:
    return collect_news({category: CATEGORY_QUERIES[category]}, per_query_limit)


def collect_all(per_query_limit: int = 3) -> tuple[list[NewsItem], list[str]]:
    return collect_news(CATEGORY_QUERIES, per_query_limit)


def collect_custom_query(query: str, limit: int = 10) -> tuple[list[NewsItem], list[str]]:
    items: list[NewsItem] = []
    seen_links: set[str] = set()
    keywords = split_query_keywords(query)

    for page in range(5):
        if len(items) >= limit:
            break
        url = build_naver_news_url(query, start=page * 10 + 1)
        try:
            fetch_result = fetch_html(url)
            if fetch_result.blocked:
                break
            page_items = parse_naver_news(
                CUSTOM_SEARCH,
                fetch_result.html,
                limit - len(items),
                required_keywords=keywords,
                profile=None,
            )
        except Exception as exc:
            return items, [f"{CUSTOM_SEARCH} / {query}: {exc}"]

        for item in page_items:
            if item.link in seen_links:
                continue
            seen_links.add(item.link)
            items.append(item)
        time.sleep(0.2)

    return items, []


def collect_news(
    category_queries: dict[str, list[str]],
    per_query_limit: int = 4,
    delay_seconds: float = 0.25,
) -> tuple[list[NewsItem], list[str]]:
    results: list[NewsItem] = []
    errors: list[str] = []
    seen_links: set[str] = set()

    for category, queries in category_queries.items():
        profile = CATEGORY_PROFILES.get(category)
        for query in queries:
            query_items: list[NewsItem] = []
            for page in range(8):
                if len(query_items) >= per_query_limit:
                    break
                url = build_naver_news_url(query, start=page * 10 + 1)
                try:
                    fetch_result = fetch_html(url)
                    if fetch_result.blocked:
                        break
                    query_items.extend(
                        parse_naver_news(
                            category,
                            fetch_result.html,
                            per_query_limit - len(query_items),
                            required_keywords=[query],
                            profile=profile,
                        )
                    )
                except Exception as exc:
                    errors.append(f"{category} / {query}: {exc}")
                    break
                time.sleep(delay_seconds)

            for item in query_items:
                if item.link in seen_links:
                    continue
                seen_links.add(item.link)
                results.append(item)

    return results, errors


def parse_naver_news(
    category: str,
    html_text: str,
    limit: int,
    required_keywords: list[str] | None = None,
    profile: dict[str, list[str]] | None = None,
) -> list[NewsItem]:
    items: list[NewsItem] = []
    matches = list(
        re.finditer(
            r'<a[^>]+href="(?P<link>[^"]+)"[^>]+data-heatmap-target="\.tit"[^>]*>'
            r'\s*<span[^>]*sds-comps-text-type-headline1[^>]*>(?P<title>.*?)</span>',
            html_text,
            re.DOTALL,
        )
    )

    for index, match in enumerate(matches):
        previous_end = matches[index - 1].end() if index > 0 else 0
        next_start = matches[index + 1].start() if index + 1 < len(matches) else len(html_text)
        before_context = html_text[previous_end : match.start()]
        after_context = html_text[match.end() : next_start]

        title = clean_text(match.group("title"))
        summary = extract_summary(after_context)
        full_text = f"{title} {summary}"

        if profile and not is_industry_article(title, full_text, profile):
            continue
        if not profile and required_keywords and not has_all_required_keywords(full_text, required_keywords):
            continue

        items.append(
            NewsItem(
                category=category,
                title=title,
                link=clean_text(match.group("link")),
                published=extract_published(before_context),
                source=extract_source(before_context),
                summary=summary,
            )
        )
        if len(items) >= limit:
            break

    return items


def extract_source(context: str) -> str:
    source_matches = re.findall(
        r'profile-info-title-text.*?<span[^>]*sds-comps-text-type-body2[^>]*>(.*?)</span>',
        context,
        re.DOTALL,
    )
    return clean_text(source_matches[-1]) if source_matches else ""


def extract_published(context: str) -> str:
    time_matches = re.findall(
        r'(\d+\ubd84 \uc804|\d+\uc2dc\uac04 \uc804|\d+\uc77c \uc804|'
        r'\d{4}\.\d{1,2}\.\d{1,2}\.)',
        clean_text(context),
    )
    return time_matches[-1] if time_matches else ""


def extract_summary(context: str) -> str:
    match = re.search(
        r'data-heatmap-target="\.body"[^>]*>\s*'
        r'<span[^>]*sds-comps-text-type-body1[^>]*>(.*?)</span>',
        context,
        re.DOTALL,
    )
    return clean_text(match.group(1)) if match else ""


def is_industry_article(title: str, full_text: str, profile: dict[str, list[str]]) -> bool:
    if has_excluded_keyword(full_text, profile["exclude"]):
        return False
    if not has_required_keyword(full_text, profile["core"]):
        return False
    if not has_required_keyword(full_text, profile["industry"]):
        return False
    return relevance_score(title, full_text, profile) >= profile.get("min_score", 5)


def relevance_score(title: str, full_text: str, profile: dict[str, list[str]]) -> int:
    summary = full_text.replace(title, "", 1)
    score = 0

    if has_required_keyword(title, profile["core"]):
        score += 3
    elif has_required_keyword(summary, profile["core"]):
        score += 1

    if has_required_keyword(title, profile["industry"]):
        score += 2
    elif has_required_keyword(summary, profile["industry"]):
        score += 1

    return score


def split_query_keywords(query: str) -> list[str]:
    keywords = [part.strip() for part in re.split(r"[\s,]+", query) if part.strip()]
    return keywords or [query]


def has_required_keyword(text: str, keywords: list[str]) -> bool:
    normalized_text = normalize_for_match(text)
    for keyword in keywords:
        normalized_keyword = normalize_for_match(keyword)
        if not normalized_keyword:
            continue
        if normalized_keyword == "ai":
            if re.search(r"(?<![a-z0-9])ai(?![a-z0-9])", normalized_text):
                return True
            continue
        if normalized_keyword in normalized_text:
            return True
    return False


def has_all_required_keywords(text: str, keywords: list[str]) -> bool:
    normalized_text = normalize_for_match(text)
    for keyword in keywords:
        normalized_keyword = normalize_for_match(keyword)
        if not normalized_keyword:
            continue
        if normalized_keyword == "ai":
            if not re.search(r"(?<![a-z0-9])ai(?![a-z0-9])", normalized_text):
                return False
            continue
        if normalized_keyword not in normalized_text:
            return False
    return True


def has_excluded_keyword(text: str, keywords: list[str]) -> bool:
    normalized_text = normalize_for_match(text)
    return any(normalize_for_match(keyword) in normalized_text for keyword in keywords)


def normalize_for_match(value: str) -> str:
    text = clean_text(value).lower()
    return re.sub(r"\s+", "", text)


def clean_text(value: str) -> str:
    text = re.sub(r"<[^>]+>", "", value)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()
