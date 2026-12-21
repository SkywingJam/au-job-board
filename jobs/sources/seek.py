"""SEEK 适配器。

列表数据走 GraphQL jobSearchV7 查询，完整正文走 GraphQL jobDetails 查询。这两个
查询都是 unofficial / best-effort：平台随时可能改动或关闭，其中硬编码的 GraphQL
字段集是最容易失效的一环。旧的 REST 搜索接口 /api/jobsearch/v5/search 在
2026-12 起被 SEEK 的 Cloudflare 规则拦截（HTTP 403），网站本身已改用 jobSearchV7。

搜索响应**不返回正文**，所以列表级抓取与详情级抓取是分开的两步。详情补抓走
db 的「详情队列」，已抓到正文的职位不会重复请求。
"""

from __future__ import annotations

import json
import re
import time
import uuid
from html import unescape
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from . import blank_job

SOURCE = "seek"
# SEEK moved GraphQL to au.seek.com in Nov 2026; the old host answers POST with
# 308, which urllib does not follow for POST, so every detail fetch failed.
GRAPHQL = "https://au.seek.com/graphql"
JOB_URL = "https://www.seek.com.au/job/"

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
      "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4.1 Safari/604.1")

# 硬编码的字段集；SEEK 改 schema 时这里会先断。
DETAIL_QUERY = (
    "query jobDetails($jobId: ID!) { jobDetails(id: $jobId) { job { "
    "id title abstract content(platform: WEB) status isExpired "
    "salary { label } workTypes { label } "
    "advertiser { id name isVerified } location { label } "
    'classifications { label(languageCode: "en") } '
    "} } }"
)

# 列表查询只取 _normalize 用到的字段。
SEARCH_QUERY = (
    "query jobSearchV7($params: JobSearchV7QueryInput!, $locale: Locale!) { "
    "jobSearchV7(params: $params) { results { "
    "jobs { id title abstract advertiser { name } organisation { name } "
    "categories { label(locale: $locale) } location { displayName { text } } "
    "cjs { workTypes { name(locale: $locale) } salary { displayValue } } "
    "listedAt { dateTimeUtc } workArrangements { id label { text } } } "
    "pagination { page pageSize resultCount } } } }"
)
PAGE_SIZE = 20


class SeekQueryError(RuntimeError):
    """GraphQL 以 HTTP 200 返回 errors，或响应缺少结果结构。"""


def _post_graphql(payload: dict, timeout: int = 30) -> dict:
    req = Request(GRAPHQL, data=json.dumps(payload).encode("utf-8"), headers={
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": UA,
    })
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def html_to_text(html: str) -> str:
    """SEEK 正文是 HTML，转成可读纯文本（只用标准库）。"""
    if not html:
        return ""
    text = re.sub(r"(?i)<\s*(br|/p|/li|/div|/h[1-6])\s*>", "\n", html)
    text = re.sub(r"(?i)<\s*li[^>]*>", "\n- ", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = unescape(text)
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n\s*\n\s*\n+", "\n\n", text).strip()


def _category_labels(raw) -> str:
    """jobSearchV7 的 categories 按（子类, 主类）成对排列；只取子类，与旧接口一致。"""
    labels = [item.get("label") for item in (raw or []) if isinstance(item, dict)]
    return "; ".join(dict.fromkeys(label for label in labels[::2] if label))


def _listing_date(raw) -> str | None:
    value = (raw or {}).get("dateTimeUtc") if isinstance(raw, dict) else None
    # 旧接口是 2026-12-15T19:39:03Z；新接口带毫秒，去掉以保持存储格式。
    return re.sub(r"\.\d+Z$", "Z", value) if value else None


def _normalize(rec: dict, query: str) -> dict:
    job = blank_job(SOURCE, rec.get("id", ""))
    cjs = rec.get("cjs") or {}
    work_types = [item.get("name") for item in cjs.get("workTypes") or []
                  if isinstance(item, dict) and item.get("name")]
    job.update({
        "title": rec.get("title"),
        "company": (rec.get("organisation") or {}).get("name")
                   or (rec.get("advertiser") or {}).get("name"),
        "location": ((rec.get("location") or {}).get("displayName") or {}).get("text"),
        "url": JOB_URL + str(rec.get("id", "")),
        "salary": (cjs.get("salary") or {}).get("displayValue") or None,
        "work_type": work_types[0] if work_types else "",
        "classification": _category_labels(rec.get("categories")),
        "job_level": None,   # SEEK 无此字段
        "listing_date": _listing_date(rec.get("listedAt")),
        "teaser": (rec.get("abstract") or "").strip() or None,
        # 与旧接口存下的形状一致：{"data": [{"id", "label": {"text"}}]}
        "raw": {"query": query, "workArrangements": {"data": rec.get("workArrangements") or []}},
    })
    return job


def search_page(keywords: str, where: str, page: int, daterange: int | None = None,
                visitor_id: str | None = None) -> dict:
    """返回 jobSearchV7 的 results：{"jobs": [...], "pagination": {...}}。"""
    visitor_id = visitor_id or str(uuid.uuid4())
    search_filter = {"listedAt": f"{int(daterange)}d"} if daterange else {}
    payload = {
        "operationName": "jobSearchV7",
        "query": SEARCH_QUERY,
        "variables": {
            "locale": "en-AU",
            "params": {
                "searchIntent": {"country": "AU", "locale": "en-AU", "text": keywords,
                                 "where": where, "filter": search_filter},
                # searchContext 是必填项；访客 ID 每次运行随机生成，不关联任何人。
                "searchContext": {"brand": "seek", "channel": "web", "solVisitorId": visitor_id,
                                  "intent": "SEARCH", "source": "FE_HOME"},
                "responseConfig": {"results": ["jobs"], "representations": ["uiV1"],
                                   "page": page, "pageSize": PAGE_SIZE},
                "sessionId": visitor_id,
            },
        },
    }
    body = _post_graphql(payload)
    if body.get("errors"):
        message = (body["errors"][0] or {}).get("message", "") if isinstance(body["errors"], list) else ""
        raise SeekQueryError(f"GraphQL errors: {str(message)[:200]}")
    results = ((body.get("data") or {}).get("jobSearchV7") or {}).get("results")
    if not isinstance(results, dict):
        raise SeekQueryError("jobSearchV7 response has no results")
    return results


def fetch(config: dict, queries: list[str]) -> list[dict]:
    """列表级抓取。返回不含正文的职位记录。"""
    cfg = config.get("seek") or {}
    pages = int(cfg.get("pages_per_query", 2))
    daterange = cfg.get("daterange")
    locations = cfg.get("locations") or ["All Australia"]
    visitor_id = str(uuid.uuid4())

    out: dict[str, dict] = {}
    for query in queries:
        for where in locations:
            for page in range(1, pages + 1):
                try:
                    data = search_page(query, where, page, daterange, visitor_id)
                except HTTPError as exc:
                    if "_run_source_failures" in config:
                        config["_run_source_failures"]["seek"] = True
                    print(f"  [seek] {query!r} p{page} HTTP {exc.code}")
                    break
                except (URLError, TimeoutError) as exc:
                    if "_run_source_failures" in config:
                        config["_run_source_failures"]["seek"] = True
                    print(f"  [seek] {query!r} p{page} 网络错误: {exc}")
                    break
                except (SeekQueryError, ValueError) as exc:
                    if "_run_source_failures" in config:
                        config["_run_source_failures"]["seek"] = True
                    print(f"  [seek] {query!r} p{page} 响应错误: {exc}")
                    break
                records = data.get("jobs") or []
                if not records:
                    break
                for rec in records:
                    if not isinstance(rec, dict) or not rec.get("id"):
                        continue
                    job = _normalize(rec, query)
                    out.setdefault(job["source_id"], job)
                total = (data.get("pagination") or {}).get("resultCount") or 0
                if page * PAGE_SIZE >= total:
                    break
                time.sleep(0.35)
    return list(out.values())


def fetch_detail(source_id: str) -> str | None:
    """详情级抓取：取回完整正文。失败返回 None（留在队列里下次再试）。"""
    try:
        body = _post_graphql({
            "operationName": "jobDetails",
            "variables": {"jobId": str(source_id)},
            "query": DETAIL_QUERY,
        })
    except (HTTPError, URLError, TimeoutError):
        return None
    # 限流可能以 HTTP 200 + body errors 的形式返回
    if body.get("errors"):
        return None
    job = ((body.get("data") or {}).get("jobDetails") or {}).get("job")
    if not job:
        return None
    content = html_to_text(job.get("content", ""))
    if not content:
        return None  # An abstract is not a successfully fetched full body.
    abstract = job.get("abstract") or ""
    return f"{content}\n\n{abstract}".strip() or None
