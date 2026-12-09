#!/usr/bin/env python3
"""Repair only deterministic sitemap/robots omissions; never edits page content."""
from pathlib import Path
import xml.etree.ElementTree as ET

BASE = "https://mjydsrlky20-create.github.io/mosir-zagros/"
PAGES = ["", "index-ar.html", "index-en.html", "wholesale.html", "wholesale-en.html",
         "wholesale-ar.html", "export.html", "export-en.html", "export-ar.html",
         "buy-mosir.html", "price-mosir.html", "mosir-plak.html", "sitemap.html"]
SITEMAP = Path("sitemap.xml")
ROBOTS = Path("robots.txt")
NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
ET.register_namespace("", NS)

def repair_sitemap():
    if not SITEMAP.exists():
        root = ET.Element(f"{{{NS}}}urlset")
    else:
        root = ET.parse(SITEMAP).getroot()
    existing = {e.text.strip() for e in root.iter() if e.tag.endswith("}loc") and e.text}
    added = 0
    for page in PAGES:
        url = BASE + page
        if url not in existing:
            node = ET.SubElement(root, f"{{{NS}}}url")
            ET.SubElement(node, f"{{{NS}}}loc").text = url
            added += 1
    if added:
        ET.indent(root, space="  ")
        ET.ElementTree(root).write(SITEMAP, encoding="utf-8", xml_declaration=True)
    return added

def repair_robots():
    text = ROBOTS.read_text(encoding="utf-8") if ROBOTS.exists() else "User-agent: *\nAllow: /\n"
    directive = "Sitemap: " + BASE + "sitemap.xml"
    if directive.lower() not in text.lower():
        text = text.rstrip() + "\n\n" + directive + "\n"
        ROBOTS.write_text(text, encoding="utf-8")
        return True
    return False

if __name__ == "__main__":
    added = repair_sitemap()
    robots_changed = repair_robots()
    print(f"Auto-repair complete: sitemap URLs added={added}; robots.txt changed={robots_changed}")
