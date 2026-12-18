#!/usr/bin/env python3
"""Regenerate the repository cards in index.html from the public GitHub API.

Usage: python3 tools/update-repos.py [--org WesterdijkInstitute]
Optional env GITHUB_TOKEN raises the API rate limit (60 requests/hour unauthenticated;
one run needs about 1 + number of repos requests). Standard library only.
Replaces everything between <!-- repos:start --> and <!-- repos:end --> in index.html
and downloads contributor avatars (64 px) to assets/avatars/, so the page makes no external requests.
"""
import argparse, html, json, os, re, sys, urllib.request
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://api.github.com"
SKIP_SUFFIX = ".github.io"
MAX_CONTRIBUTORS = 5

# Page sections in display order: (id, title, intro, banner image or None, repo names).
# Repos not listed here go to a final "Other projects" section. Keep ids in sync with the nav in index.html.
GROUPS = [
    ("genomics", "Genomics & phylogenomics", "Pipelines and tools for phylogenomics, variant calling and genome analysis.",
     "hyphae-blue", ["BUSCO-fungal-phylogenomics", "ArboPhyl", "SNPanalysis", "HighGene", "TeloVision", "dAImos",
                     "MycoCosm_genome_downloader", "MycoCosm-Loci-Extractor"]),
    ("bgc", "Biosynthetic gene clusters", "Mining and handling biosynthetic gene clusters in fungal genomes.",
     "yeast-sage", ["FNP_aux_scripts", "BGClib"]),
    ("barcoding", "DNA barcoding", "Identification of fungi and environmental DNA with DNA barcodes.",
     "conidia-plum", ["dnabarcoder", "fungiclassifiers"]),
    ("tools", "Tools & documentation", "Small helpers and internal documentation.",
     "dna-helix-navy", ["iTOL_Label_Generator", "wi-knaw-docs"]),
]
OTHER = ("other", "Other projects", "More open-source projects from the institute.", None, [])
IMG_SIZE = {"hyphae-blue": (378, 120), "yeast-sage": (378, 120), "conidia-plum": (378, 120), "dna-helix-navy": (320, 176)}
# GitHub language colours (dots only; the language name is always printed next to the dot).
LANG_COLORS = {"Python": "#3572a5", "R": "#198ce7", "Shell": "#89e051", "Jupyter Notebook": "#da5b0b", "Perl": "#0298c3",
               "JavaScript": "#f1e05a", "Java": "#b07219", "C": "#555555", "C++": "#f34b7d", "HTML": "#e34c26", "Rust": "#dea584"}
DEFAULT_LANG_COLOR = "#738395"
# Work of these GitHub logins goes first: groups with their repos first (most commits), and their repos first inside a group.
FEATURED_CONTRIBUTORS = ["vuthuyduong"]
NAV_LABELS = {"genomics": "Genomics", "bgc": "Gene clusters", "barcoding": "DNA barcoding", "tools": "Tools", "other": "Other projects"}


def esc(s):
    return html.escape(str(s), quote=True)


def fmt_date(iso):
    return datetime.strptime(iso[:10], "%Y-%m-%d").strftime("%-d %b %Y")


def render_card(r, group_id):
    out = ['          <li class="card">',
           '            <h3><a href="%s">%s</a></h3>' % (esc(r["html_url"]), esc(r["name"]))]
    if r.get("description"):
        out.append("            <p>%s</p>" % esc(r["description"]))
    if r.get("topics"):
        out.append('            <ul class="topics" aria-label="Topics">%s</ul>' %
                   "".join("<li>%s</li>" % esc(t) for t in r["topics"]))
    if r.get("contributors"):
        chips = "".join(
            '<li><a href="%s" title="%s"><img src="%s" width="24" height="24" alt=""><span>%s</span></a></li>' %
            (esc(c["html_url"]), esc("%s commit%s" % (c["contributions"], "" if c["contributions"] == 1 else "s")), esc(c["avatar"]), esc(c["login"]))
            for c in r["contributors"])
        out.append('            <h4 class="card-label">Contributors</h4>')
        out.append('            <ul class="people">%s</ul>' % chips)
    meta = []
    total = r.get("commits", 0)  # all human contributors, not only the avatars shown
    if total:
        meta.append('<li class="commits">%d commit%s</li>' % (total, "" if total == 1 else "s"))
    if r.get("language"):
        meta.append('<li><span class="dot" style="background:%s"></span>%s</li>' %
                    (esc(LANG_COLORS.get(r["language"], DEFAULT_LANG_COLOR)), esc(r["language"])))
    for key, word in (("stars", "star"), ("forks", "fork")):
        if r.get(key, 0) > 0:  # zero counts read as failure, so they are left out
            meta.append("<li>%d %s%s</li>" % (r[key], word, "" if r[key] == 1 else "s"))
    if r.get("license"):
        meta.append("<li>%s</li>" % esc(r["license"]))
    if r.get("pushed_at"):
        meta.append('<li>Updated <time datetime="%s">%s</time></li>' % (esc(r["pushed_at"][:10]), fmt_date(r["pushed_at"])))
    out.append('            <ul class="meta">%s</ul>' % "".join(meta))
    out.append("          </li>")
    return "\n".join(out)


def featured_commits(repo):
    return sum(c["contributions"] for c in repo.get("contributors", []) if c["login"] in FEATURED_CONTRIBUTORS)


def build_sections(repos, groups=GROUPS):
    """[(gid, title, intro, img, members)] in display order, featured contributors first (stable sort, others keep order)."""
    by_name = {r["name"]: r for r in repos}
    listed = {n for g in groups for n in g[4]}
    rest = sorted((n for n in by_name if n not in listed), key=str.lower)
    sections = []
    for gid, title, intro, img, names in list(groups) + ([OTHER[:4] + (rest,)] if rest else []):
        members = sorted((by_name[n] for n in names if n in by_name), key=lambda m: -featured_commits(m))
        if members:
            sections.append((gid, title, intro, img, members))
    return sorted(sections, key=lambda s: -sum(featured_commits(m) for m in s[4]))


def render_nav(sections):
    items = "\n".join('          <li><a href="#%s">%s</a></li>' % (s[0], NAV_LABELS.get(s[0], esc(s[1]))) for s in sections)
    return '<nav class="mainnav" aria-label="Main">\n        <ul>\n%s\n        </ul>\n      </nav>' % items


def splice_nav(page, sections):
    pat = re.compile(r'<nav class="mainnav".*?</nav>', re.S)
    if not pat.search(page):
        raise ValueError("main nav not found")
    return pat.sub(lambda m: render_nav(sections), page, count=1)


def render_cards(repos, groups=GROUPS):
    """HTML for all group sections. repos: normalised dicts (see normalise)."""
    out = []
    for gid, title, intro, img, members in build_sections(repos, groups):
        head = ['        <div class="group-text">',
                '          <h2 id="%s-title">%s</h2>' % (gid, esc(title)),
                "          <p>%s</p>" % esc(intro), "        </div>"]
        if img:
            w, h = IMG_SIZE[img]
            head.append('        <img class="group-img" src="assets/img/banner-%s.webp" width="%d" height="%d" alt="">' % (img, w, h))
        out.append('    <section class="group group--%s" id="%s" aria-labelledby="%s-title">\n      <div class="container">\n'
                   '      <div class="group-head">\n%s\n      </div>\n        <ul class="cards">\n%s\n        </ul>\n      </div>\n    </section>'
                   % (gid, gid, gid, "\n".join(head), "\n".join(render_card(r, gid) for r in members)))
    return "\n".join(out)


def splice(page, block):
    pat = re.compile(r"<!-- repos:start -->.*?<!-- repos:end -->", re.S)
    if not pat.search(page):
        raise ValueError("repos:start / repos:end markers not found")
    return pat.sub(lambda m: "<!-- repos:start -->\n%s\n    <!-- repos:end -->" % block, page)


def get(url, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": "wi-pages-updater", "Accept": "application/vnd.github+json"})
    if os.environ.get("GITHUB_TOKEN") and url.startswith(API):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
        return (data, resp.headers.get("Content-Type", "")) if binary else (json.loads(data) if data else [])


def fetch_avatar(login, url):
    data, ctype = get(url + ("&" if "?" in url else "?") + "s=64", binary=True)
    rel = "assets/avatars/%s.%s" % (login, "jpg" if "jpeg" in ctype else "png")
    os.makedirs(os.path.join(ROOT, "assets/avatars"), exist_ok=True)
    with open(os.path.join(ROOT, rel), "wb") as f:
        f.write(data)
    return rel


def normalise(api_repo, contributors, avatar):
    """API repo + contributor list -> dict used by render_cards. Missing fields are omitted."""
    humans = [c for c in contributors if c.get("type") == "User" and not c["login"].endswith("[bot]")]
    people = [{"login": c["login"], "html_url": c["html_url"], "contributions": c["contributions"], "avatar": avatar(c)}
              for c in humans[:MAX_CONTRIBUTORS]]
    lic = api_repo.get("license") or {}
    return {"name": api_repo["name"], "html_url": api_repo["html_url"], "description": api_repo.get("description"),
            "language": api_repo.get("language"), "stars": api_repo["stargazers_count"], "forks": api_repo["forks_count"],
            "pushed_at": api_repo.get("pushed_at"), "license": lic.get("spdx_id") if lic.get("spdx_id") not in (None, "NOASSERTION") else lic.get("name"),
            "topics": api_repo.get("topics") or [], "contributors": people,
            # shortcut: totals cover the first 100 contributors (one API page); add paging if a repo ever has more
            "commits": sum(c["contributions"] for c in humans)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--org", default="WesterdijkInstitute")
    org = ap.parse_args().org
    repos = [r for r in get("%s/orgs/%s/repos?type=public&per_page=100" % (API, org)) if not r["name"].lower().endswith(SKIP_SUFFIX)]
    seen = {}

    def avatar(c):
        if c["login"] not in seen:
            seen[c["login"]] = fetch_avatar(c["login"], c["avatar_url"])
        return seen[c["login"]]

    cards = []
    for r in repos:
        contrib = get("%s/repos/%s/%s/contributors?per_page=100" % (API, org, r["name"]))
        cards.append(normalise(r, contrib if isinstance(contrib, list) else [], avatar))
    path = os.path.join(ROOT, "index.html")
    with open(path, encoding="utf-8") as f:
        page = f.read()
    page = splice_nav(splice(page, render_cards(cards)), build_sections(cards))  # build first: a failure must not truncate index.html
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    print("%d repos, %d avatars written" % (len(cards), len(seen)))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # network/rate limit: leave index.html untouched
        sys.exit("update failed: %s" % e)
