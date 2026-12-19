#!/usr/bin/env python3
"""Keep sitemap, robots hints, and indexable-page discovery metadata consistent."""
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

BASE = "https://mjydsrlky20-create.github.io/mosir-zagros/"
PAGES = [
    "", "index-ar.html", "index-en.html", "wholesale.html", "wholesale-en.html",
    "wholesale-ar.html", "export.html", "export-en.html", "export-ar.html",
    "buy-mosir.html", "price-mosir.html", "mosir-plak.html", "sell-mosir.html",
]
SITEMAP = Path("sitemap.xml")
SITEMAP_TXT = Path("sitemap.txt")
ROBOTS = Path("robots.txt")
NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
ET.register_namespace("", NS)

def latest_page_change_date(page):
    """Return the actual latest Git commit date for a page, not today's date."""
    path = "index.html" if page == "" else page
    try:
        result = subprocess.run(
            ["git", "log", "-1", "--format=%cs", "--", path],
            capture_output=True, text=True, check=True
        )
        return result.stdout.strip() or None
    except (OSError, subprocess.CalledProcessError):
        return None

def repair_sitemaps():
    urls = [BASE + page for page in PAGES]
    root = ET.Element(f"{{{NS}}}urlset")
    for page in PAGES:
        url = BASE + page
        node = ET.SubElement(root, f"{{{NS}}}url")
        ET.SubElement(node, f"{{{NS}}}loc").text = url
        lastmod = latest_page_change_date(page)
        if lastmod:
            ET.SubElement(node, f"{{{NS}}}lastmod").text = lastmod
    ET.indent(root, space="  ")
    ET.ElementTree(root).write(SITEMAP, encoding="utf-8", xml_declaration=True)
    SITEMAP_TXT.write_text("\n".join(urls) + "\n", encoding="utf-8")
    return len(urls)

def repair_robots():
    text = ROBOTS.read_text(encoding="utf-8") if ROBOTS.exists() else "User-agent: *\nAllow: /\n"
    directive = "Sitemap: " + BASE + "sitemap.xml"
    if directive.lower() not in text.lower():
        text = text.rstrip() + "\n\n" + directive + "\n"
        ROBOTS.write_text(text, encoding="utf-8")
        return True
    return False

def repair_page_discovery_metadata():
    """Add a crawlable brand icon as a share image and favicon on indexable pages."""
    image_url = BASE + "icon.svg"
    changed = []
    for rel in PAGES:
        path = Path("index.html" if rel == "" else rel)
        if not path.exists():
            continue
        html = path.read_text(encoding="utf-8")
        lang_match = re.search(r'<html\b[^>]*\blang=["\']([^"\']+)', html, re.I)
        lang = lang_match.group(1).lower() if lang_match else "fa"
        if lang.startswith("ar"):
            alt = "شعار موسير كوهستان الرسمي"
        elif lang.startswith("en"):
            alt = "Official Mosir Koohestan brand mark"
        else:
            alt = "نشان رسمی برند موسیر کوهستان"

        if not re.search(r'<link\b[^>]*\brel=["\'](?:shortcut )?icon["\']', html, re.I):
            favicon = '<link rel="icon" type="image/svg+xml" href="icon.svg">'
            if re.search(r'<link\b[^>]*\brel=["\']manifest["\'][^>]*>', html, re.I):
                html = re.sub(r'(<link\b[^>]*\brel=["\']manifest["\'][^>]*>)',
                              r'\1\n' + favicon, html, count=1, flags=re.I)
            else:
                html = re.sub(r'</head>', favicon + '\n</head>', html, count=1, flags=re.I)

        share_tags = [
            f'<meta property="og:image" content="{image_url}">',
            f'<meta property="og:image:secure_url" content="{image_url}">',
            '<meta property="og:image:type" content="image/svg+xml">',
            '<meta property="og:image:width" content="512">',
            '<meta property="og:image:height" content="512">',
            f'<meta property="og:image:alt" content="{alt}">',
            f'<meta name="twitter:image" content="{image_url}">',
            f'<meta name="twitter:image:alt" content="{alt}">',
        ]
        for tag in share_tags:
            key_match = re.search(r'<meta\b[^>]*(?:property|name)=["\']([^"\']+)["\'][^>]*>', tag, re.I)
            key = key_match.group(1).lower() if key_match else ""
            if key and not re.search(
                r'<meta\b[^>]*(?:property|name)=["\']' + re.escape(key) + r'["\']',
                html, re.I
            ):
                html = re.sub(r'</head>', tag + '\n</head>', html, count=1, flags=re.I)

        if rel == "":
            marker = '"alternateName": "Mosir Koohestan",'
            logo = '"logo": "' + image_url + '",'
            if marker in html and logo not in html:
                html = html.replace(marker, marker + '\n  ' + logo, 1)

        if html != path.read_text(encoding="utf-8"):
            path.write_text(html, encoding="utf-8")
            changed.append(rel or "index.html")
    return changed

if __name__ == "__main__":
    count = repair_sitemaps()
    robots_changed = repair_robots()
    metadata_changed = repair_page_discovery_metadata()
    print(f"Auto-repair complete: synchronized sitemap URLs={count}; robots.txt changed={robots_changed}; page metadata updated={len(metadata_changed)}")
    if metadata_changed:
        print("Updated pages: " + ", ".join(metadata_changed))
