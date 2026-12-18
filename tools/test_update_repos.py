import importlib.util, os, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("update_repos", os.path.join(HERE, "update-repos.py"))
ur = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ur)

API_REPO = {"name": "t", "stargazers_count": 3, "forks_count": 0, "language": "Python", "pushed_at": "2025-03-07T10:00:00Z",
            "license": {"spdx_id": "MIT", "name": "MIT License"}}
CONTRIB = [{"login": "alice", "type": "User", "html_url": "https://github.com/alice", "contributions": 9, "avatar_url": "x"},
           {"login": "dependabot[bot]", "type": "Bot", "html_url": "https://github.com/apps/dependabot", "contributions": 5, "avatar_url": "x"}] + \
          [{"login": "u%d" % i, "type": "User", "html_url": "https://github.com/u%d" % i, "contributions": 1, "avatar_url": "x"} for i in range(8)]
TOOL = {"name": "T <1>", "year": 2024, "description": "A <b>tool</b> & more", "note": "Project: X", "developers": ["A One", "B Two"],
        "repos": ["o/t", "o/t-web"], "webpage": {"label": "t.org", "url": "http://t.org/"},
        "documentation": {"text": "Use --help.", "links": [{"label": "README", "url": "https://github.com/o/t#readme"}]},
        "publications": [{"citation": "One A (2024). Title. J.", "doi": "10.1/x"}, {"citation": "Two (2014).", "url": "https://n.example/a"}]}


class RenderTest(unittest.TestCase):
    def test_full_card(self):
        stats = {"o/t": ur.normalise(API_REPO, CONTRIB, lambda c: "assets/avatars/%s.png" % c["login"])}
        out = ur.render_tool(TOOL, stats)
        self.assertIn('<h4><a href="https://github.com/o/t">T &lt;1&gt;</a> <span class="year">2024</span></h4>', out)  # name links to the first repo; escaped, year shown
        self.assertIn("A &lt;b&gt;tool&lt;/b&gt; &amp; more", out)
        self.assertIn("<dt>Developers</dt><dd>A One, B Two</dd>", out)
        self.assertIn('<a class="pill" href="http://t.org/">', out); self.assertIn("<span>t.org</span>", out)
        self.assertIn('<a class="pill" href="https://github.com/o/t#readme">', out); self.assertIn("<span>README</span>", out)
        self.assertIn('<a class="pill" href="https://doi.org/10.1/x">', out); self.assertIn("<span>DOI</span>", out)
        self.assertIn('<a class="pill" href="https://n.example/a">', out)
        self.assertIn('<a class="pill" href="https://github.com/o/t">', out)
        self.assertIn('<a class="pill" href="https://github.com/o/t-web">', out)        # second repo, no stats: link only
        self.assertIn('<li class="commits">17 commits</li>', out)                      # humans only: 9 + 8x1
        self.assertIn("3 stars", out); self.assertNotIn("0 forks", out); self.assertIn("MIT", out)
        self.assertIn('<time datetime="2025-03-07">7 Mar 2025</time>', out)
        self.assertNotIn("bot]", out)
        self.assertEqual(out.count("<svg"), 6)                                # web, doc, 2 papers, 2 repos
        self.assertEqual(out.count('aria-hidden="true"'), out.count("<svg"))          # icons are decorative
        self.assertNotIn("<svg", out.split("<h4>")[1].split("</h4>")[0])
        for icon in ur.ICONS:                                                         # each icon kind used by a pill renders
            self.assertIn(ur.ICONS[icon][1], ur.pill("u", "l", icon))
        self.assertEqual(len(stats["o/t"]["contributors"]), 5)                        # top 5 only
        self.assertNotIn("http", out.split("<img")[1].split(">")[0])                  # avatars are local

    def test_year_fallback_and_order(self):
        def st(created):
            return ur.normalise(dict(API_REPO, created_at=created), [], lambda c: "a.png")
        tools = [{"name": "NoRepo"}, {"name": "Old", "year": 2010}, {"name": "Fallback", "repos": ["o/f"]}, {"name": "New", "year": 2024}]
        stats = {"o/f": st("2018-05-06T10:00:00Z")}
        self.assertEqual(ur.tool_year(tools[2], stats), 2018)                         # first repo's created_at
        self.assertEqual(ur.tool_year(tools[1], stats), 2010)                         # explicit year wins
        self.assertIsNone(ur.tool_year(tools[0], stats))
        out = ur.render_cards(ur.group_tools([], tools, stats)[0][1], stats)          # all in "Other tools"
        self.assertIn('Fallback</a> <span class="year">2018</span>', out)
        pos = [out.index(n) for n in ("New", "Fallback", "Old", "NoRepo")]
        self.assertEqual(pos, sorted(pos))                                            # newest first, no year last

    def test_categories_and_nav(self):
        cats = [{"id": "a", "title": "A & B", "intro": "Intro A."}, {"id": "b", "title": "Bee", "intro": "Intro B."}, {"id": "c", "title": "Empty", "intro": "x"}]
        tools = [{"name": "T1", "year": 2020, "category": "b"}, {"name": "T2", "year": 2022, "category": "a"}, {"name": "T3", "year": 2024, "category": "a"},
                 {"name": "T4", "year": 2023, "category": "nope"}, {"name": "T5", "year": 2019}]
        groups = ur.group_tools(cats, tools, {})
        self.assertEqual([(c["id"], [t["name"] for t in ts]) for c, ts in groups],
                         [("a", ["T3", "T2"]), ("b", ["T1"]), ("other", ["T4", "T5"])])    # category order, newest first, unknown + missing -> other, empty dropped
        out = ur.render_catalogue(cats, tools, {})
        for want in ('href="#cat-a"', 'href="#cat-b"', 'href="#cat-other"', 'id="cat-a"', '2 tools', '1 tool<', "A &amp; B", "Other tools"):
            self.assertIn(want, out)
        self.assertNotIn("cat-c", out)                                                 # empty category: no nav link, no section
        self.assertEqual(out.count('<li class="card">'), 5)
        self.assertLess(out.index('class="catnav"'), out.index('id="cat-a"'))          # nav first

    def test_contributor_names(self):
        names = {"alice": "Alice <A> Smith", "u0": None}.get
        stats = {"o/t": ur.normalise(API_REPO, CONTRIB[:1] + CONTRIB[2:3], lambda c: "a.png", names)}
        out = ur.render_tool({"name": "x", "repos": ["o/t"]}, stats)
        self.assertIn("<span>Alice &lt;A&gt; Smith</span>", out)                        # real name as text, escaped
        self.assertIn('title="alice: 9 commits"', out)
        self.assertIn('href="https://github.com/alice"', out)                         # still links to the profile
        self.assertIn("<span>u0</span>", out)                                           # no name set: login
        self.assertNotIn("<span>alice</span>", out)

    def test_two_blocks(self):
        out = ur.render_tool(TOOL, {})
        main, side = out.split('<div class="card-side">')
        self.assertIn('class="card-main"', main)
        for want in ("<h4>", "<p>A &lt;b&gt;", 'class="note"', "Use <code>--help</code>.", "Developers", "Publications"):
            self.assertIn(want, main)
        for want in ("t.org", "README", ">GitHub<", "o/t-web"):
            self.assertIn(want, side)
        self.assertNotIn("Developers", side)
        self.assertNotIn('card-side', ur.render_tool({"name": "x"}, {}))               # no links, no side block

    def test_multi_repo_card(self):
        tool = dict(TOOL, repos=[{"repo": "o/t", "label": "Package"}, {"repo": "o/t-web", "label": "Web app"}])
        a, b = (ur.normalise(API_REPO, CONTRIB[:1], lambda c: "assets/avatars/%s.png" % c["login"]) for _ in range(2))
        b["commits"] = 4
        out = ur.render_tool(tool, {"o/t": a, "o/t-web": b})
        self.assertEqual(out.count('class="people"'), 1)                               # one merged avatar row
        self.assertIn('title="alice: 18 commits"', out)                                # alice: 9 in each repo; login in the tooltip
        self.assertEqual(out.count("<img"), 1)
        self.assertEqual(out.count('class="repo-row"'), 2)
        self.assertEqual(out.count('<ul class="meta">'), 2)                            # one statistics line per repo
        self.assertIn('<a class="pill" href="https://github.com/o/t-web" title="Web app">', out)   # role label as tooltip
        self.assertNotIn("in total", out)
        self.assertIn('<code>--help</code>', ur.render_tool({"name": "x", "documentation": {"text": "Has a --help option.", "links": []}}, {}))
        single = ur.render_tool(dict(TOOL, repos=["o/t"]), {"o/t": a})
        self.assertEqual(single.count('class="repo-row"'), 1)                          # same markup for a single repo
        self.assertEqual(single.count("<img"), 1)

    def test_name_link(self):
        self.assertIn('<h4><a href="http://w.org/">Web</a></h4>', ur.render_tool({"name": "Web", "webpage": {"label": "w", "url": "http://w.org/"}}, {}))
        self.assertIn('<h4><a href="https://github.com/o/a">Both</a></h4>',
                      ur.render_tool({"name": "Both", "repos": ["o/a", "o/b"], "webpage": {"label": "w", "url": "http://w.org/"}}, {}))   # repo wins over web page
        self.assertIn("<h4>Plain</h4>", ur.render_tool({"name": "Plain"}, {}))         # nothing to link to

    def test_missing_fields_omitted(self):
        out = ur.render_tool({"name": "Web only", "webpage": {"label": "w.org", "url": "http://w.org/"}}, {})
        for gone in ("year", "<p>", "Developers", "Documentation", "publications", "GitHub", "repo", "meta"):
            self.assertNotIn(gone, out)
        self.assertIn("w.org", out)

    def test_cards_one_per_tool(self):
        self.assertEqual(ur.render_cards([TOOL, {"name": "Two"}], {}).count('<li class="card">'), 2)

    def test_splice(self):
        page = "a\n<!-- tools:start -->\nold\n        <!-- tools:end -->\nb"
        self.assertEqual(ur.splice(page, "NEW"), "a\n<!-- tools:start -->\nNEW\n        <!-- tools:end -->\nb")
        with self.assertRaises(ValueError):
            ur.splice("no markers", "x")


class CatalogueTest(unittest.TestCase):
    def test_tools_json_is_valid(self):
        cat = ur.load_catalogue()
        tools = cat["tools"]
        self.assertEqual(len({t["name"] for t in tools}), len(tools))
        ids = [c["id"] for c in cat["categories"]]
        self.assertEqual(len(set(ids)), len(ids))
        for t in tools:
            self.assertIn(t.get("category"), ids, t["name"])                           # every shipped tool has a known category
        for t in tools:
            self.assertTrue(t["name"] and t.get("developers"), t["name"])
            self.assertTrue(t.get("repos") or t.get("webpage"), t["name"])             # a tool needs a repo or a web page
            for slug, _ in ur.repo_items(t):
                self.assertRegex(slug, r"^[\w.-]+/[\w.-]+$")
            for p in t.get("publications", []):
                self.assertTrue(p["citation"] and (p.get("doi") or p.get("url")))

    def test_index_matches_catalogue(self):
        with open(os.path.join(HERE, "..", "index.html"), encoding="utf-8") as f:
            block = f.read().split("<!-- tools:start -->")[1].split("<!-- tools:end -->")[0]
        self.assertEqual(block.count('<li class="card">'), len(ur.load_tools()))      # run update-repos.py after editing tools.json


if __name__ == "__main__":
    unittest.main()
