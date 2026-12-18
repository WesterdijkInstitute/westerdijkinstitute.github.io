import importlib.util, os, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("update_repos", os.path.join(HERE, "update-repos.py"))
ur = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ur)

API_REPO = {"name": "ArboPhyl", "html_url": "https://github.com/o/ArboPhyl", "description": "A <b>pipeline</b> & more",
            "language": "Python", "stargazers_count": 3, "forks_count": 1, "pushed_at": "2025-03-07T10:00:00Z",
            "license": {"spdx_id": "MIT", "name": "MIT License"}, "topics": ["phylogenetics"]}
CONTRIB = [{"login": "alice", "type": "User", "html_url": "https://github.com/alice", "contributions": 9, "avatar_url": "x"},
           {"login": "dependabot[bot]", "type": "Bot", "html_url": "https://github.com/apps/dependabot", "contributions": 5, "avatar_url": "x"}] + \
          [{"login": "u%d" % i, "type": "User", "html_url": "https://github.com/u%d" % i, "contributions": 1, "avatar_url": "x"} for i in range(8)]


class RenderTest(unittest.TestCase):
    def render(self, api_repo, contrib=CONTRIB, **kw):
        repo = ur.normalise(api_repo, contrib, lambda c: "assets/avatars/%s.png" % c["login"])
        return ur.render_cards([repo], **kw), repo

    def test_full_card(self):
        out, repo = self.render(API_REPO)
        self.assertIn('<h3><a href="https://github.com/o/ArboPhyl">ArboPhyl</a></h3>', out)
        self.assertIn("A &lt;b&gt;pipeline&lt;/b&gt; &amp; more", out)  # escaped
        self.assertIn("3 stars", out); self.assertIn("1 forks", out); self.assertIn("MIT", out)
        self.assertIn('<time datetime="2025-03-07">7 Mar 2025</time>', out)
        self.assertIn("phylogenetics", out); self.assertIn('src="assets/avatars/alice.png"', out)
        self.assertNotIn("bot]", out)                      # bots skipped
        self.assertEqual(len(repo["contributors"]), 5)     # top 5 only
        self.assertNotIn("http", out.split("<img")[1].split(">")[0])  # avatars are local
        self.assertIn('id="genomics"', out)                # listed repo lands in its group

    def test_missing_fields_omitted(self):
        out, _ = self.render({"name": "x", "html_url": "https://github.com/o/x", "stargazers_count": 0, "forks_count": 0,
                              "description": None, "language": None, "license": None, "topics": []}, contrib=[])
        card = out.split('<li class="card">')[1]
        for gone in ("topics", "people", "dot", "<time", "<p>", "Contributors"):
            self.assertNotIn(gone, card)
        self.assertIn("0 stars", out)
        self.assertIn('id="other"', out)                   # unlisted repo goes to the fallback group

    def test_splice(self):
        page = "a\n<!-- repos:start -->\nold\n  <!-- repos:end -->\nb"
        self.assertEqual(ur.splice(page, "NEW"), "a\n<!-- repos:start -->\nNEW\n    <!-- repos:end -->\nb")
        with self.assertRaises(ValueError):
            ur.splice("no markers", "x")

    def test_index_links_each_group(self):
        with open(os.path.join(HERE, "..", "index.html"), encoding="utf-8") as f:
            page = f.read()
        for gid, *_ in ur.GROUPS:
            self.assertIn('href="#%s"' % gid, page)


if __name__ == "__main__":
    unittest.main()
