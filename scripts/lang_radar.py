#!/usr/bin/env python3
"""Generate a radar chart SVG of repo counts by primary language."""
import argparse
import json
import math
import os
import sys
import urllib.request

API = "https://api.github.com"


def api_get(url, token=None):
    req = urllib.request.Request(url)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fetch_repos(user, token):
    repos, page = [], 1
    while True:
        url = f"{API}/users/{user}/repos?per_page=100&page={page}&type=owner&sort=updated"
        batch = api_get(url, token)
        if not batch:
            break
        repos.extend(batch)
        page += 1
    return repos


def primary_language(repo, token):
    if repo["fork"] or repo["archived"]:
        return None
    if repo.get("language") is None and repo.get("size", 0) == 0:
        return None
    langs = api_get(repo["languages_url"], token)
    if not langs:
        return None
    return max(langs.items(), key=lambda kv: kv[1])[0]


def counts_by_language(user, token):
    counts = {}
    for repo in fetch_repos(user, token):
        lang = primary_language(repo, token)
        if lang:
            counts[lang] = counts.get(lang, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: -kv[1]))


def render_svg(counts, width=500, height=460):
    # Radii inside the chart area.
    cx, cy = width / 2, height / 2 + 20
    r_max = 150
    n = len(counts)

    if n == 0:
        return "<svg xmlns='http://www.w3.org/2000/svg' width='%d' height='%d'/>" % (width, height)

    top = max(counts.values()) or 1

    def point(i, ratio):
        ang = -math.pi / 2 + 2 * math.pi * i / n
        return (cx + r_max * ratio * math.cos(ang),
                cy + r_max * ratio * math.sin(ang))

    def label_pos(i):
        ang = -math.pi / 2 + 2 * math.pi * i / n
        lx = cx + (r_max + 26) * math.cos(ang)
        ly = cy + (r_max + 26) * math.sin(ang)
        anchor = "middle"
        if math.cos(ang) > 0.35:
            anchor = "start"
        elif math.cos(ang) < -0.35:
            anchor = "end"
        return lx, ly, anchor

    parts = [
        f"<svg xmlns='http://www.w3.org/2000/svg' width='{width}' height='{height}' "
        f"viewBox='0 0 {width} {height}' font-family='system-ui, -apple-system, sans-serif' "
        f"role='img' aria-label='Repository count by primary language'>",
        "<rect width='100%' height='100%' fill='#ffffff'/>",
    ]

    # Grid rings.
    for ring in (0.25, 0.5, 0.75, 1.0):
        pts = " ".join(
            f"{point(i, ring)[0]:.1f},{point(i, ring)[1]:.1f}" for i in range(n)
        )
        parts.append(
            f"<polygon points='{pts}' fill='none' stroke='#dddddd' stroke-width='1'/>"
        )

    # Spokes.
    for i in range(n):
        x, y = point(i, 1.0)
        parts.append(
            f"<line x1='{cx:.1f}' y1='{cy:.1f}' x2='{x:.1f}' y2='{y:.1f}' "
            f"stroke='#cccccc' stroke-width='1'/>"
        )

    # Data polygon.
    pts = " ".join(
        f"{point(i, counts[lang] / top)[0]:.1f},{point(i, counts[lang] / top)[1]:.1f}"
        for i, lang in enumerate(counts)
    )
    parts.append(
        f"<polygon points='{pts}' fill='#6d4aff' fill-opacity='0.25' "
        f"stroke='#6d4aff' stroke-width='2'/>"
    )

    # Axis labels.
    for i, lang in enumerate(counts):
        lx, ly, anchor = label_pos(i)
        text = f"{lang} - {counts[lang]}"
        parts.append(
            f"<text x='{lx:.1f}' y='{ly:.1f}' text-anchor='{anchor}' "
            f"font-size='12' fill='#333333'>{text}</text>"
        )

    # Caption.
    parts.append(
        f"<text x='{width/2:.1f}' y='{height - 18}' text-anchor='middle' "
        f"font-size='11' fill='#666666'>"
        f"Public repos by primary language (most bytes). Forks &amp; archived excluded."
        f"</text>"
    )

    parts.append("</svg>")
    return "\n".join(parts)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("username", nargs="?", default=os.environ.get("GITHUB_REPOSITORY_OWNER"))
    parser.add_argument("--out", default="assets/lang-radar.svg")
    parser.add_argument("--token", default=os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN"))
    args = parser.parse_args()

    if not args.username:
        sys.exit("username required")

    counts = counts_by_language(args.username, args.token)
    print(counts, file=sys.stderr)

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w") as f:
        f.write(render_svg(counts))
    print(f"wrote {args.out} ({len(counts)} languages)", file=sys.stderr)


if __name__ == "__main__":
    main()
