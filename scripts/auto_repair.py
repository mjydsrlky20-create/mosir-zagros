#!/usr/bin/env python3
"""Repair deterministic sitemap/robots omissions without editing page content."""
from pathlib import Path
from datetime import datetime, timezone
import xml.etree.ElementTree as ET

BASE = "https://mjydsrlky20-create.github.io/mosir-zagros/"
PAGES = [
    "", "index-ar.html", "index-en.html", "wholesale.html", "wholesale-en.html",
    "wholesale-ar.html", "export.html", "export-en.html", "export-ar.html",
    "buy-mosir.html", "price-mosir.html", "mosir-plak.html", "sitemap.html",
    "sell-mosir.html",
]
SITEMAP = Path("sitemap.xml")
SITEMAP_TXT = Path("sitemap.txt")
ROBOTS = Path("robots.txt")
NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
ET.register_namespace("", NS)

def repair_sitemaps():
    urls = [BASE + page for page in PAGES]
    root = ET.Element(f"{{{NS}}}urlset")
    lastmod = datetime.now(timezone.utc).date().isoformat()
    for url in urls:
        node = ET.SubElement(root, f"{{{NS}}}url")
        ET.SubElement(node, f"{{{NS}}}loc").text = url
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

if __name__ == "__main__":
    count = repair_sitemaps()
    robots_changed = repair_robots()
    print(f"Auto-repair complete: synchronized sitemap URLs={count}; robots.txt changed={robots_changed}")
