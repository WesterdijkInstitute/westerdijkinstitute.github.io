#!/usr/bin/env python3
"""Regenerate the tool cards in index.html from tools/tools.json and live GitHub statistics.

Usage: python3 tools/update-repos.py
tools.json is the hand-maintained catalogue: the category list (display order) and the tools (grouped by category, newest year first inside a group, ties in file order). For every repo listed there the
script reads repository data and contributors from the public GitHub API (about 2 requests per repo;
60 requests/hour unauthenticated, optional env GITHUB_TOKEN raises that), downloads contributor avatars
(64 px) to assets/avatars/ and replaces everything between <!-- tools:start --> and <!-- tools:end -->
in index.html. The page makes no external requests. Standard library only.
"""
import html, json, os, re, sys, urllib.request
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://api.github.com"
MAX_CONTRIBUTORS = 5
# GitHub language colours (dots only; the language name is always printed next to the dot).
LANG_COLORS = {"Python": "#3572a5", "R": "#198ce7", "Shell": "#89e051", "Jupyter Notebook": "#da5b0b", "Perl": "#0298c3",
               "JavaScript": "#f1e05a", "Java": "#b07219", "C": "#555555", "C++": "#f34b7d", "HTML": "#e34c26", "Rust": "#dea584"}
DEFAULT_LANG_COLOR = "#738395"


def esc(s):
    return html.escape(str(s), quote=True)


# Inline SVG icons (24x24, no external requests). github: Simple Icons (CC0), filled; others: Lucide (ISC), stroked.
ICONS = {
    "github": ("icon--fill", '<path d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12"/>'),
    "book": ("icon--line", '<path d="M12 7v14"/><path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z"/>'),
    "globe": ("icon--line", '<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/>'),
    "paper": ("icon--line", '<path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z"/><path d="M14 2v5a1 1 0 0 0 1 1h5"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/>'),
}


def pill(url, label, icon, title=None):
    """Icon link: decorative SVG (aria-hidden) plus the text label; optional tooltip."""
    cls, inner = ICONS[icon]
    return '<a class="pill" href="%s"%s><svg class="icon %s" viewBox="0 0 24 24" aria-hidden="true" focusable="false">%s</svg><span>%s</span></a>' % (
        esc(url), ' title="%s"' % esc(title) if title else "", cls, inner, esc(label))


def esc_code(s):
    """Escape text and wrap command-line options like --help in <code> so they never break across lines."""
    return re.sub(r"(?<![\w-])(--[a-z][\w-]*)", r"<code>\1</code>", esc(s))


def fmt_date(iso):
    return datetime.strptime(iso[:10], "%Y-%m-%d").strftime("%-d %b %Y")


def people_chips(people):
    """Contributor links: real name as text (login when no name is set), login and commits in the tooltip."""
    return "".join(
        '<li><a href="%s" title="%s"><img src="%s" width="24" height="24" alt=""><span>%s</span></a></li>' %
        (esc(c["html_url"]), esc("%s: %d commit%s" % (c["login"], c["contributions"], "" if c["contributions"] == 1 else "s")),
         esc(c["avatar"]), esc(c.get("name") or c["login"]))
        for c in people)


def meta_items(s):
    """<li> items for one repo's statistics; zero or missing values are left out."""
    meta = []
    if s.get("commits"):  # all human contributors, not only the avatars shown
        meta.append('<li class="commits">%d commit%s</li>' % (s["commits"], "" if s["commits"] == 1 else "s"))
    if s.get("language"):
        meta.append('<li><span class="dot" style="background:%s"></span>%s</li>' %
                    (esc(LANG_COLORS.get(s["language"], DEFAULT_LANG_COLOR)), esc(s["language"])))
    for key, word in (("stars", "star"), ("forks", "fork")):
        if s.get(key, 0) > 0:  # zero counts read as failure, so they are left out
            meta.append("<li>%d %s%s</li>" % (s[key], word, "" if s[key] == 1 else "s"))
    if s.get("license"):
        meta.append("<li>%s</li>" % esc(s["license"]))
    if s.get("pushed_at"):
        meta.append('<li>Updated <time datetime="%s">%s</time></li>' % (esc(s["pushed_at"][:10]), fmt_date(s["pushed_at"])))
    return meta


def render_repos(items, stats):
    """GitHub part of a card, same markup for one or many repos: one row per repo (link + its statistics),
    then one row of top contributors merged across the repos."""
    out = ['            <ul class="repo-rows">']
    for slug, label in items:
        meta = meta_items(stats.get(slug) or {})
        out.append('              <li class="repo-row">%s%s</li>' % (
            pill("https://github.com/" + slug, slug, "github", title=label),
            '<ul class="meta">%s</ul>' % "".join(meta) if meta else ""))
    out.append("            </ul>")
    merged = {}
    for slug, _ in items:
        for c in (stats.get(slug) or {}).get("contributors", []):
            m = merged.setdefault(c["login"], dict(c, contributions=0))
            m["contributions"] += c["contributions"]  # shortcut: sums only the top contributors listed per repo
    people = sorted(merged.values(), key=lambda c: -c["contributions"])[:MAX_CONTRIBUTORS]
    if people:
        out.append('            <ul class="people" aria-label="Top contributors">%s</ul>' % people_chips(people))
    return ["\n".join(out)]


def repo_items(t):
    """[(owner/name, role label or None)]; a repo is a string or {"repo": ..., "label": ...}. The label becomes the link tooltip."""
    return [(r, None) if isinstance(r, str) else (r["repo"], r.get("label")) for r in t.get("repos", [])]


def render_publication(p):
    href, label = ("https://doi.org/" + p["doi"], "DOI") if p.get("doi") else (p.get("url"), "Article")
    return "<li><span>%s</span> %s</li>" % (esc(p["citation"]), pill(href, label, "paper"))


def tool_year(t, stats):
    """Year shown on a card: "year" from tools.json, else the year the tool's first repo was created on GitHub, else None."""
    if t.get("year"):
        return t["year"]
    created = (stats.get(repo_items(t)[0][0]) or {}).get("created_at") if t.get("repos") else None
    return int(created[:4]) if created else None


def href_of(t):
    """Where the tool name links: the first GitHub repo, else the web page, else nowhere."""
    return "https://github.com/" + repo_items(t)[0][0] if t.get("repos") else (t.get("webpage") or {}).get("url")


def render_tool(t, stats):
    """One card, two blocks: description/people/publications (main) and links/statistics (side panel).
    Missing fields are omitted. stats: {"owner/name": normalised stats}."""
    year = tool_year(t, stats)
    name = esc(t["name"])
    title = (name if not href_of(t) else '<a href="%s">%s</a>' % (esc(href_of(t)), name)) + (' <span class="year">%s</span>' % esc(year) if year else "")
    doc = t.get("documentation") or {}
    main = ["            <h4>%s</h4>" % title]
    if t.get("description"):
        main.append("            <p>%s</p>" % esc(t["description"]))
    for note in (t.get("note"), doc.get("text")):
        if note:
            main.append('            <p class="note">%s</p>' % esc_code(note))
    facts = []
    if t.get("developers"):
        facts.append(("Developers", esc(", ".join(t["developers"]))))
    if t.get("publications"):
        facts.append(("Publications", '<ul class="pubs">%s</ul>' % "".join(render_publication(p) for p in t["publications"])))
    if facts:
        main.append(render_facts(facts))
    side = []
    pills = ([pill(t["webpage"]["url"], t["webpage"]["label"], "globe")] if t.get("webpage") else []) + \
            [pill(l["url"], l["label"], "book") for l in doc.get("links", [])]
    if pills:
        side.append('            <div class="pills">%s</div>' % "".join(pills))
    if t.get("repos"):
        side.append('            <div class="card-label">GitHub</div>')
        side.extend(render_repos(repo_items(t), stats))
    out = ['          <li class="card">', '          <div class="card-main">'] + main + ["          </div>"]
    if side:
        out += ['          <div class="card-side">'] + side + ["          </div>"]
    out.append("          </li>")
    return "\n".join(out)


def render_facts(facts):
    return '            <dl class="facts">%s</dl>' % "".join("<div><dt>%s</dt><dd>%s</dd></div>" % f for f in facts)


def render_cards(tools, stats):
    return '          <ul class="cards">\n%s\n          </ul>' % "\n".join(render_tool(t, stats) for t in tools)


OTHER = {"id": "other", "title": "Other tools", "intro": "More tools from the institute."}


def group_tools(categories, tools, stats):
    """[(category, [tools])] in the order of tools.json "categories"; newest first inside a group (stable: ties keep file order).
    Empty categories are dropped; tools with a missing or unknown category go to a final "Other tools" group."""
    known = {c["id"] for c in categories}
    groups = [(c, [t for t in tools if t.get("category") == c["id"]]) for c in categories]
    groups.append((OTHER, [t for t in tools if t.get("category") not in known]))
    return [(c, sorted(ts, key=lambda t: -(tool_year(t, stats) or 0))) for c, ts in groups if ts]


def render_catalogue(categories, tools, stats):
    """Category nav (jump links) plus one section per category with its cards."""
    groups = group_tools(categories, tools, stats)
    out = ['          <nav class="catnav" aria-label="Tool categories">', "            <ul>"]
    for c, ts in groups:
        out.append('              <li><a class="pill" href="#cat-%s"><span>%s</span><span class="count">%d</span></a></li>' % (esc(c["id"]), esc(c["title"]), len(ts)))
    out += ["            </ul>", "          </nav>"]
    for c, ts in groups:
        i = esc(c["id"])
        out += ['        <section class="category" id="cat-%s" aria-labelledby="cat-%s-title">' % (i, i),
                '          <div class="cat-head">',
                '            <h3 id="cat-%s-title">%s <span class="count">%d tool%s</span></h3>' % (i, esc(c["title"]), len(ts), "" if len(ts) == 1 else "s"),
                "            <p>%s</p>" % esc(c["intro"]), "          </div>", render_cards(ts, stats), "        </section>"]
    return "\n".join(out)


def splice(page, block):
    pat = re.compile(r"<!-- tools:start -->.*?<!-- tools:end -->", re.S)
    if not pat.search(page):
        raise ValueError("tools:start / tools:end markers not found")
    return pat.sub(lambda m: "<!-- tools:start -->\n%s\n        <!-- tools:end -->" % block, page)


def load_catalogue(path=os.path.join(ROOT, "tools", "tools.json")):
    """{"categories": [{id, title, intro}], "tools": [...]}"""
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_tools():
    return load_catalogue()["tools"]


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


def normalise(api_repo, contributors, avatar, name=lambda login: None):
    """API repo + contributor list -> stats dict used by render_repos. Missing fields are omitted.
    avatar(c) -> local avatar path; name(login) -> real name or None."""
    humans = [c for c in contributors if c.get("type") == "User" and not c["login"].endswith("[bot]")]
    people = [{"login": c["login"], "html_url": c["html_url"], "contributions": c["contributions"], "avatar": avatar(c),
               "name": name(c["login"])}
              for c in humans[:MAX_CONTRIBUTORS]]
    lic = api_repo.get("license") or {}
    return {"created_at": api_repo.get("created_at"), "language": api_repo.get("language"), "stars": api_repo["stargazers_count"], "forks": api_repo["forks_count"],
            "pushed_at": api_repo.get("pushed_at"), "license": lic.get("spdx_id") if lic.get("spdx_id") not in (None, "NOASSERTION") else lic.get("name"),
            "contributors": people,
            # shortcut: totals cover the first 100 contributors (one API page); add paging if a repo ever has more
            "commits": sum(c["contributions"] for c in humans)}


def main():
    catalogue = load_catalogue()
    tools = catalogue["tools"]
    seen = {}

    def avatar(c):
        if c["login"] not in seen:
            seen[c["login"]] = fetch_avatar(c["login"], c["avatar_url"])
        return seen[c["login"]]

    names = {}

    def name(login):  # one /users request per login and run; "name" is optional on GitHub
        if login not in names:
            names[login] = (get("%s/users/%s" % (API, login)).get("name") or "").strip() or None
        return names[login]

    stats = {}
    for slug in dict.fromkeys(slug for t in tools for slug, _ in repo_items(t)):
        contrib = get("%s/repos/%s/contributors?per_page=100" % (API, slug))
        stats[slug] = normalise(get("%s/repos/%s" % (API, slug)), contrib if isinstance(contrib, list) else [], avatar, name)
    path = os.path.join(ROOT, "index.html")
    with open(path, encoding="utf-8") as f:
        page = f.read()
    page = splice(page, render_catalogue(catalogue["categories"], tools, stats))  # build first: a failure must not truncate index.html
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    print("%d tools, %d repos, %d avatars, %d names written" % (len(tools), len(stats), len(seen), len(names)))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # network/rate limit: leave index.html untouched
        sys.exit("update failed: %s" % e)
