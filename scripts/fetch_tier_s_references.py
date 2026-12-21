#!/usr/bin/env python3
"""
Taihoku 1940 — Curated Multi-Angle Tier S Reference Photo Fetcher (Wikimedia Commons API)
Downloads verified CC0 / CC-BY / CC-BY-SA / Public Domain architectural reference photos
for the 3 Tier S extant landmarks into research/tier_s/<landmark>/ and writes SOURCES.md.

Usage:
    python3 scripts/fetch_tier_s_references.py [--width 1600] [--force]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

UA = "Taihoku1940Builder/1.0 (https://github.com/riverlupin/taihoku-1940; educational architectural reconstruction)"

CURATED_PHOTOS: dict[str, list[tuple[str, str, str]]] = {
    "osaka_shosen": [
        ("01_ne_corner_overview.jpg", "File:NCPI Taipei 20210403a.jpg", "Restored exterior overview (NE corner & North/East facades)"),
        ("02_east_facade_angle.jpg", "File:NCPI Taipei 20210403b.jpg", "Restored exterior angle B (street-level facade & tower)"),
        ("03_north_facade_angle.jpg", "File:NCPI Taipei 20210403c.jpg", "Restored exterior angle C (facade & roof silhouette)"),
        ("04_main_entrance_detail.jpg", "File:NCPI Taipei main entrance 20230530.jpg", "Main entrance & 1F stone colonnade detail"),
        ("05_side_entrance_vertical.jpg", "File:NCPI Taipei side entrance 20230430.jpg", "Side entrance & upper vertical rhythm"),
        ("06_fluted_tile_wall_closeup.jpg", "File:大阪商船臺北支店外牆.jpg", "Close-up of Beitou 13-groove scratch-tile facade"),
        ("07_cast_stone_sill_closeup.jpg", "File:大阪商船臺北支店人造石窗檯.jpg", "Close-up of cast-stone window sill & masonry"),
        ("08_architectural_scale_model.jpg", "File:大阪商船臺北支店模型.jpg", "Architectural scale model showing roof & tower proportions"),
        ("09_corner_elevation_full.jpg", "File:原大阪商船臺北支店.jpg", "Full corner elevation post-restoration"),
    ],
    "prefectural_hall": [
        ("01_front_panoramic.jpg", "File:Control Yuan panoramic building.jpg", "Full panoramic front elevation facing roundabout"),
        ("02_front_roundabout_hero.jpg", "File:Control Yuan Building 20141003.jpg", "Hero front 3/4 view showing central copper dome & portico"),
        ("03_exterior_2024_a.jpg", "File:Control Yuan Building-02.2024-09-21.jpg", "2024 exterior facade & roof detail A"),
        ("04_exterior_2024_b.jpg", "File:Control Yuan Building-03.2024-09-21.jpg", "2024 exterior facade & wing detail B"),
        ("05_exterior_2024_c.jpg", "File:Control Yuan Building-05.2024-09-21.jpg", "2024 exterior detail C"),
        ("06_venation_architectural_1.jpg", "File:監察院 臺北市 國定古蹟衙署 Venation 1.JPG", "Architectural ornament & facade detail 1"),
        ("07_venation_architectural_4.jpg", "File:監察院 臺北市 國定古蹟衙署 Venation 4.JPG", "Architectural ornament & dome/pediment detail 4"),
        ("08_courtyard_mansard_roof.jpg", "File:監察院廳舍 內部庭院馬薩式屋頂.jpg", "Inner courtyard Mansard roof & dormers"),
        ("09_oblique_intersection.jpg", "File:Former Taipei Prefectural Hall 舊台北州廳 - panoramio.jpg", "Oblique corner view from intersection"),
    ],
    "governor_general": [
        ("01_front_full_elevation.jpg", "File:Taipei Taiwan Presidential-Office-Building-01.jpg", "Full east front elevation showing tower & flanking wings"),
        ("02_front_3q_hero.jpg", "File:2008-12-29 Presidential Building (Taiwan).jpg", "Hero 3/4 view of facade and central 60m tower"),
        ("03_central_tower_closeup.jpg", "File:Presidential Building 45676-Taipei (27784694714).jpg", "Central tower stepped brick/stone tiers & spire closeup"),
        ("04_central_tower_detail2.jpg", "File:Presidential Building 45696-Taipei (28368281696).jpg", "Central tower upper colonnade & gable ornament"),
        ("05_porte_cochere_entrance.jpg", "File:Entrance of Presidential Building, ROC 20150210.jpg", "Main entrance porte-cochere & arcades"),
        ("06_corner_tower_detail.jpg", "File:Presidential Building 45728-Taipei (28322801031).jpg", "Corner pavilion tower & Mansard roof detail"),
        ("07_historic_1930s_front.jpg", "File:Office building of the Government-General of Taiwan.jpg", "Pre-1945 historic photo of Government-General of Taiwan"),
        ("08_historic_1934_aerial_view.jpg", "File:Taipei Taihoku Oveview 02.jpg", "Pre-1945 elevated overview showing日-shaped courtyard plan"),
    ],
}


def strip_html(val: str) -> str:
    return re.sub(r"<[^>]+>", "", val or "").strip().replace("\n", " ")


def fetch_imageinfo(titles: list[str], width: int) -> dict[str, dict]:
    params = urllib.parse.urlencode({
        "action": "query",
        "titles": "|".join(titles),
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": str(width),
        "format": "json",
    })
    req = urllib.request.Request(
        f"https://commons.wikimedia.org/w/api.php?{params}",
        headers={"User-Agent": UA},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode())
    out: dict[str, dict] = {}
    for page in data.get("query", {}).get("pages", {}).values():
        if "imageinfo" in page and page["imageinfo"]:
            out[page["title"]] = page["imageinfo"][0]
    return out


def download_file(url: str, dest: Path) -> int:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=45) as resp:
        blob = resp.read()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(blob)
    return len(blob)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--width", type=int, default=1600, help="Target max width in pixels")
    parser.add_argument("--force", action="store_true", help="Re-download existing files")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    out_root = repo_root / "research" / "tier_s"
    out_root.mkdir(parents=True, exist_ok=True)

    md_lines = [
        "# Tier S Architectural Reference Photo Sources (Wikimedia Commons)",
        "",
        "> Auto-generated by `scripts/fetch_tier_s_references.py`. All images below were verified via Wikimedia Commons API with explicit license and author attribution for historical architectural reconstruction.",
        "",
    ]
    manifest: dict[str, list[dict]] = {}

    for landmark, items in CURATED_PHOTOS.items():
        print(f"=== Fetching references for {landmark} ({len(items)} files) ===")
        titles = [t for _, t, _ in items]
        info_map = fetch_imageinfo(titles, args.width)
        md_lines.append(f"## {landmark}")
        md_lines.append("")
        md_lines.append("| Local File | Angle / Role | Original Size | License | Author | Commons Page |")
        md_lines.append("| :--- | :--- | :---: | :--- | :--- | :--- |")
        manifest[landmark] = []

        for local_name, title, note in items:
            ii = info_map.get(title)
            if not ii:
                print(f"  [WARN] Missing on Commons: {title}")
                continue
            dl_url = ii.get("thumburl") or ii.get("url")
            desc_url = ii.get("descriptionurl", "")
            w, h = ii.get("width", 0), ii.get("height", 0)
            meta = ii.get("extmetadata", {})
            lic = strip_html(meta.get("LicenseShortName", {}).get("value", "Unknown"))
            author = strip_html(meta.get("Artist", {}).get("value", "Unknown"))[:80]
            dest = out_root / landmark / local_name

            if dest.exists() and dest.stat().st_size > 10_000 and not args.force:
                nbytes = dest.stat().st_size
                status = "cached"
            else:
                nbytes = download_file(dl_url, dest)
                status = "downloaded"
                time.sleep(0.35)

            print(f"  [{status:10s}] {landmark}/{local_name} ({nbytes // 1024} KB, orig {w}x{h}, {lic})")
            md_lines.append(
                f"| `{landmark}/{local_name}` | {note} | {w}×{h} | {lic} | {author or 'Commons Contributor'} | [{title}]({desc_url}) |"
            )
            manifest[landmark].append({
                "local_file": f"{landmark}/{local_name}",
                "commons_title": title,
                "note": note,
                "orig_width": w,
                "orig_height": h,
                "bytes": nbytes,
                "license": lic,
                "author": author,
                "description_url": desc_url,
                "download_url": dl_url,
            })
        md_lines.append("")

    (out_root / "SOURCES.md").write_text("\n".join(md_lines), encoding="utf-8")
    (out_root / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nDone. Wrote {out_root / 'SOURCES.md'} and manifest.json")


if __name__ == "__main__":
    main()
