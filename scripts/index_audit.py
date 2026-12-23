#!/usr/bin/env python3
"""Read-only technical SEO and indexability audit for Mosir Koohestan."""
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from html.parser import HTMLParser

BASE = "https://mjydsrlky20-create.github.io/mosir-zagros/"
# Pages intended for Google indexing. The HTML sitemap is navigation-only.
EXPECTED = [
    "", "index-ar.html", "index-en.html", "wholesale.html", "wholesale-en.html",
    "wholesale-ar.html", "export.html", "export-en.html", "export-ar.html",
    "buy-mosir.html", "price-mosir.html", "mosir-plak.html", "sell-mosir.html",
]
AUXILIARY = ["sitemap.html", "gallery.html", "gallery-en.html", "gallery-ar.html"]
TIMEOUT = 25
UA = "MosirKoohestanIndexAuditor/1.0 (+https://github.com/mjydsrlky20-create/mosir-zagros)"

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self.in_title = False
        self.meta = {}
        self.canonical = []
        self.h1_count = 0
        self.in_h1 = False
        self.h1_text = ""
        self.lang = ""
        self.hreflang = []
        self.links = []
        self.og_url = ""
        self.og_image = ""
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang", "")
        if tag == "title":
            self.in_title = True
        if tag == "h1":
            self.h1_count += 1
            self.in_h1 = True
        if tag == "meta" and a.get("name"):
            self.meta[a["name"].lower()] = a.get("content", "")
        if tag == "meta" and a.get("property", "").lower() == "og:url":
            self.og_url = a.get("content", "")
        if tag == "meta" and a.get("property", "").lower() == "og:image":
            self.og_image = a.get("content", "")
        if tag == "link" and "canonical" in a.get("rel", "").lower().split():
            self.canonical.append(a.get("href", ""))
        if tag == "link" and a.get("hreflang"):
            self.hreflang.append({"lang": a["hreflang"], "href": a.get("href", "")})
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
    def handle_endtag(self, tag):
        if tag == "title": self.in_title = False
        if tag == "h1": self.in_h1 = False
    def handle_data(self, data):
        if self.in_title: self.title += data
        if self.in_h1: self.h1_text += data

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xml,text/plain,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as res:
            body = res.read()
            return {"status": res.status, "final_url": res.geturl(),
                    "content_type": res.headers.get("Content-Type", ""),
                    "body": body, "error": None}
    except urllib.error.HTTPError as e:
        return {"status": e.code, "final_url": e.geturl(), "content_type": e.headers.get("Content-Type", ""),
                "body": e.read(), "error": "HTTP error"}
    except Exception as e:
        return {"status": None, "final_url": url, "content_type": "", "body": b"", "error": str(e)}

def normalize(url):
    p = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path or "/", "", ""))

def wait_for_expected_pages():
    """Wait until Pages serves every target and the exact current sitemap."""
    urls = [urllib.parse.urljoin(BASE, page) for page in EXPECTED]
    expected_set = {normalize(url) for url in urls}
    sitemap_url = urllib.parse.urljoin(BASE, "sitemap.xml")
    pending = urls + [sitemap_url]
    for attempt in range(12):
        pending = [url for url in urls if fetch(url)["status"] != 200]
        sitemap = fetch(sitemap_url)
        sitemap_matches = False
        if sitemap["status"] == 200:
            try:
                root = ET.fromstring(sitemap["body"])
                published = {
                    normalize(node.text.strip())
                    for node in root.iter()
                    if (node.tag.endswith("}loc") or node.tag == "loc") and node.text
                }
                sitemap_matches = published == expected_set
            except Exception:
                sitemap_matches = False
        if not sitemap_matches:
            pending.append(sitemap_url + " (waiting for the current 13-URL sitemap)")
        if not pending:
            return []
        print(f"GitHub Pages deployment check {attempt + 1}/12: {len(pending)} item(s) not ready.")
        if attempt < 11:
            time.sleep(15)
    return pending

def main():
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "site": BASE,
        "mode": "read-only; no site files are modified and no Google indexing is guaranteed",
        "pages": [], "sitemap": {}, "robots": {}, "summary": {}, "warnings": [],
    }
    deployment_pending = wait_for_expected_pages()
    report["deployment_wait"] = {
        "unavailable_after_wait": deployment_pending,
        "note": "The audit waits for the expected public pages to become HTTP 200 after a GitHub Pages push."
    }

    sm_url = urllib.parse.urljoin(BASE, "sitemap.xml")
    sm = fetch(sm_url)
    sm_urls = []
    sm_errors = []
    if sm["status"] != 200:
        sm_errors.append(f"sitemap.xml returned HTTP {sm['status']}")
    else:
        try:
            root = ET.fromstring(sm["body"])
            sm_urls = [el.text.strip() for el in root.iter() if el.tag.endswith("}loc") or el.tag == "loc" if el.text]
            if not sm_urls:
                sm_errors.append("No <loc> URLs found in sitemap")
        except Exception as e:
            sm_errors.append("Invalid sitemap XML: " + str(e))
    expected_urls = [urllib.parse.urljoin(BASE, p) for p in EXPECTED]
    expected_normalized = {normalize(x) for x in expected_urls}
    sitemap_normalized = {normalize(x) for x in sm_urls}
    missing = [u for u in expected_urls if normalize(u) not in sitemap_normalized]
    unexpected = [u for u in sm_urls if normalize(u) not in expected_normalized]
    if missing:
        sm_errors.append(f"{len(missing)} expected indexable page(s) missing from sitemap")
    if unexpected:
        sm_errors.append(f"{len(unexpected)} unexpected or non-indexable URL(s) included in sitemap")
    report["sitemap"] = {"url": sm_url, "http_status": sm["status"], "url_count": len(sm_urls),
                         "expected_pages_missing": missing, "issues": sm_errors}

    rb_url = urllib.parse.urljoin(BASE, "robots.txt")
    rb = fetch(rb_url)
    rb_text = rb["body"].decode("utf-8", "replace")
    rb_issues = []
    if rb["status"] != 200: rb_issues.append(f"Project-path robots.txt returned HTTP {rb['status']}")
    if "sitemap:" not in rb_text.lower(): rb_issues.append("Sitemap directive not found in project-path robots.txt")
    origin = urllib.parse.urlsplit(BASE)
    host_root_robots_url = urllib.parse.urlunsplit((origin.scheme, origin.netloc, "/robots.txt", "", ""))
    host_rb = fetch(host_root_robots_url)
    host_rb_text = host_rb["body"].decode("utf-8", "replace")
    report["robots"] = {
        "project_path_url": rb_url,
        "project_path_http_status": rb["status"],
        "project_path_sitemap_directive_found": "sitemap:" in rb_text.lower(),
        "host_root_url": host_root_robots_url,
        "host_root_http_status": host_rb["status"],
        "host_root_sitemap_directive_found": "sitemap:" in host_rb_text.lower(),
        "note": "This is a GitHub Pages project site under /mosir-zagros/. Google reads robots.txt from the host root, not from this project subdirectory. A 404 at host root means no robots restrictions by default; submit the project sitemap directly in Search Console.",
        "issues": rb_issues
    }
    if host_rb["status"] != 200:
        report["warnings"].append({
            "url": host_root_robots_url,
            "warning": "No host-root robots.txt detected. The project-path robots.txt is not the controlling robots file for a GitHub Pages project site; this does not block crawling by itself."
        })
    elif "sitemap:" not in host_rb_text.lower():
        report["warnings"].append({
            "url": host_root_robots_url,
            "warning": "Host-root robots.txt does not advertise the project sitemap; submit sitemap.xml directly in Search Console."
        })

    # Check every expected URL plus any additional URL listed in the sitemap.
    auxiliary_urls = [urllib.parse.urljoin(BASE, page) for page in AUXILIARY]
    targets = list(dict.fromkeys(expected_urls + auxiliary_urls + sm_urls))
    indexable_normalized = {normalize(u) for u in expected_urls}
    known_site_paths = set(EXPECTED + AUXILIARY + [
        "app.html", "index.html", "robots.txt", "sitemap.xml", "sitemap.txt",
        "sw.js", "manifest.webmanifest", "icon.svg"
    ])
    page_records = {}
    for url in targets:
        item = {"url": url, "issues": []}
        result = fetch(url)
        item["http_status"] = result["status"]
        item["final_url"] = result["final_url"]
        if result["status"] != 200:
            item["issues"].append(f"Page returned HTTP {result['status']}")
        try:
            parser = PageParser()
            parser.feed(result["body"].decode("utf-8", "replace"))
            title = re.sub(r"\s+", " ", parser.title).strip()
            description = parser.meta.get("description", "").strip()
            robots = parser.meta.get("robots", "").strip()
            canonical = parser.canonical[0] if parser.canonical else ""
            base_parts = urllib.parse.urlsplit(BASE)
            internal_links = 0
            for href in parser.links:
                target = urllib.parse.urlsplit(urllib.parse.urljoin(url, href))
                if (target.scheme in ("http", "https")
                        and target.netloc == base_parts.netloc
                        and target.path.startswith(base_parts.path)):
                    internal_links += 1
            item.update({"title": title, "description": description, "robots": robots,
                         "canonical": canonical, "language": parser.lang, "h1_count": parser.h1_count,
                         "internal_link_count": internal_links,
                         "hreflang_count": len(parser.hreflang),
                         "og_url": parser.og_url, "og_image_present": bool(parser.og_image)})
            page_records[normalize(url)] = {
                "hreflang": parser.hreflang,
                "links": parser.links,
                "og_url": parser.og_url,
                "title": title,
                "description": description
            }
            if not title: item["issues"].append("Missing title")
            if not description: item["issues"].append("Missing meta description")
            if re.search(r"\b(noindex|none)\b", robots, re.I) and normalize(url) in indexable_normalized:
                item["issues"].append("Robots meta blocks indexing: " + robots)
            if not robots: item["issues"].append("Robots meta not explicitly set (review)")
            if not canonical: item["issues"].append("Missing canonical")
            elif normalize(urllib.parse.urljoin(url, canonical)) != normalize(url):
                item["issues"].append("Canonical does not point to this URL")
            if parser.og_url and canonical and normalize(parser.og_url) != normalize(urllib.parse.urljoin(url, canonical)):
                item["issues"].append("og:url does not match canonical URL")
            if normalize(url) in indexable_normalized and not parser.og_image:
                report["warnings"].append({"url": url, "warning": "Missing og:image; add a genuine product photo when available."})
            if not parser.lang: item["issues"].append("Missing html lang attribute")
            if parser.h1_count == 0: item["issues"].append("Missing H1")
            if item["internal_link_count"] == 0: item["issues"].append("No obvious internal links found")
        except Exception as e:
            item["issues"].append("HTML parsing failed: " + str(e))
        report["pages"].append(item)
        time.sleep(0.15)


    # Validate crawlable internal links and reciprocal language alternates.
    title_owners = {}
    description_owners = {}
    for item in report["pages"]:
        url = item["url"]
        record = page_records.get(normalize(url), {})
        title = record.get("title", "")
        description = record.get("description", "")
        if title:
            title_owners.setdefault(title, []).append(url)
        if description:
            description_owners.setdefault(description, []).append(url)
        for href in record.get("links", []):
            target = urllib.parse.urlsplit(urllib.parse.urljoin(url, href))
            if target.scheme not in ("http", "https") or target.netloc.lower() != urllib.parse.urlsplit(BASE).netloc.lower():
                continue
            base_path = urllib.parse.urlsplit(BASE).path
            if not target.path.startswith(base_path):
                continue
            relative_path = target.path[len(base_path):].strip("/")
            if relative_path == "index.html":
                item["issues"].append("Internal link points to duplicate /index.html instead of canonical homepage")
            elif relative_path not in known_site_paths:
                item["issues"].append("Broken internal link target: " + target.path)
        for alt in record.get("hreflang", []):
            alt_url = normalize(urllib.parse.urljoin(url, alt.get("href", "")))
            if alt.get("lang", "").lower() == "x-default":
                continue
            if alt_url not in page_records:
                item["issues"].append("hreflang target is not in the audited page set: " + alt.get("href", ""))
            elif normalize(url) not in {
                normalize(urllib.parse.urljoin(alt_url, x.get("href", "")))
                for x in page_records[alt_url].get("hreflang", [])
            }:
                item["issues"].append("hreflang is not reciprocal on target: " + alt.get("href", ""))
    for urls in title_owners.values():
        if len(urls) > 1:
            for item in report["pages"]:
                if item["url"] in urls:
                    item["issues"].append("Duplicate title shared by: " + ", ".join(urls))
    for urls in description_owners.values():
        if len(urls) > 1:
            for item in report["pages"]:
                if item["url"] in urls:
                    item["issues"].append("Duplicate meta description shared by: " + ", ".join(urls))

    # Optional Google Search Console URL Inspection (read-only).
    # Requires a service-account JSON in GSC_SERVICE_ACCOUNT_JSON and that
    # service account being added to the exact Search Console property.
    gsc_secret = __import__("os").environ.get("GSC_SERVICE_ACCOUNT_JSON", "").strip()
    if gsc_secret:
        try:
            from google.oauth2 import service_account
            from google.auth.transport.requests import AuthorizedSession
            info = json.loads(gsc_secret)
            creds = service_account.Credentials.from_service_account_info(
                info, scopes=["https://www.googleapis.com/auth/webmasters.readonly"])
            session = AuthorizedSession(creds)
            inspected = []
            for url in expected_urls:
                try:
                    response = session.post(
                        "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect",
                        json={"inspectionUrl": url, "siteUrl": BASE, "languageCode": "fa-IR"},
                        timeout=TIMEOUT)
                    payload = response.json()
                    if response.status_code != 200:
                        inspected.append({"url": url, "error": payload.get("error", {}).get("message", f"HTTP {response.status_code}")})
                    else:
                        status = payload.get("inspectionResult", {}).get("indexStatusResult", {})
                        inspected.append({
                            "url": url, "verdict": status.get("verdict"),
                            "coverage_state": status.get("coverageState"),
                            "indexing_state": status.get("indexingState"),
                            "last_crawl_time": status.get("lastCrawlTime"),
                            "robots_txt_state": status.get("robotsTxtState"),
                            "page_fetch_state": status.get("pageFetchState"),
                            "google_canonical": status.get("googleCanonical"),
                            "user_canonical": status.get("userCanonical"),
                        })
                except Exception as e:
                    inspected.append({"url": url, "error": str(e)})
                time.sleep(0.2)
            report["google_search_console"] = {
                "connected": True,
                "mode": "read-only URL Inspection API; it reports Google's known status but does not request indexing",
                "inspections": inspected,
            }
        except Exception as e:
            report["google_search_console"] = {"connected": False, "error": str(e)}
    else:
        report["google_search_console"] = {
            "connected": False,
            "note": "Add the GSC_SERVICE_ACCOUNT_JSON repository secret after granting the service account access to this Search Console property."
        }

    page_issues = sum(len(p["issues"]) for p in report["pages"])
    site_issues = len(sm_errors) + len(rb_issues)
    report["summary"] = {
        "pages_checked": len(report["pages"]),
        "http_200_pages": sum(1 for p in report["pages"] if p.get("http_status") == 200),
        "page_issue_count": page_issues,
        "site_issue_count": site_issues,
        "total_issue_count": page_issues + site_issues,
        "google_index_status": ("Search Console inspected " + str(len(report["google_search_console"].get("inspections", []))) + " URLs; review per-URL verdicts below. Inspection does not request indexing." if report["google_search_console"].get("connected") else "Not queried. Add GSC_SERVICE_ACCOUNT_JSON and grant property access; this audit cannot force indexing."),
    }
    with open("index-audit-report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
    if report["summary"]["total_issue_count"] > 0:
        print("Technical issues were found; see index-audit-report.json")
    return 0

if __name__ == "__main__":
    sys.exit(main())
