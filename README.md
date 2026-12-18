# Westerdijk Fungal Biodiversity Institute: GitHub Pages site

Static landing page for https://westerdijkinstitute.github.io/ with a curated catalogue of the institute's open-source tools. Plain HTML and CSS, no build step, no JavaScript, no external requests.

## Edit
- Page copy, header/hero: `index.html`. The tool cards between `<!-- tools:start -->` and `<!-- tools:end -->` are generated, do not edit by hand.
- Colours and fonts: the `:root` block at the top of `assets/style.css`

## Add or change a tool
1. Edit `tools/tools.json`. It has two parts. `categories` (display order of the groups; each has `id`, `title` and a one-line `intro`) is the only place the groups are defined; the category links at the top of the Tools section are generated from it. `tools` is the list of tools. Each tool has `category` (a category `id`; a missing or unknown one lands in a final "Other tools" group), `name`, `year`, `description`, `note`, `developers` (list), `repos` (list of `owner/name`, or `{"repo", "label"}`), `webpage` (`label`, `url`), `documentation` (`text`, `links`) and `publications` (list of `citation` plus `doi` or `url`). Only `name`, `developers` and one of `repos` or `webpage` are required; empty fields are left out of the card. Inside a group the tools are sorted newest first (ties keep file order). A tool without `year` shows the year its first GitHub repo was created (the repo's `created_at`); with neither, it goes last in its group.
2. Run `python3 tools/update-repos.py` (standard library only). It reads each repo from the GitHub API (about 2 requests per repo) and rewrites the cards: total commits, top 5 contributors (bots skipped), last update, licence, language, stars and forks when above zero. Avatars are saved to `assets/avatars/`, so the page makes no external requests.
3. Review the diff and commit `tools/tools.json`, `index.html` and `assets/avatars/`.

- Unauthenticated limit is 60 requests/hour; set `GITHUB_TOKEN` to raise it.
- On any error (network, rate limit, missing repo) `index.html` is left unchanged.
- Test: `python3 tools/test_update_repos.py` (no network; it also checks that the page has one card per tool in `tools.json`).
- A GitHub Actions workflow (`.github/workflows/update-repos.yml`) refreshes the statistics every day and can be started by hand from the Actions tab. After you edit `tools.json`, run the script and commit, or start the workflow.

## Deploy
Push to `main`. GitHub Pages publishes the repository root.

## Logos
`assets/wi-logo-primary.png` and `assets/knaw-badge-stacked-light.png` (header, white background); `assets/wi-logo-white.png` and `assets/knaw-badge-dark.webp` (footer, black background).

## Fonts
Roboto 300/400/500/700 (SIL Open Font License 1.1, `assets/fonts/Roboto-OFL.txt`) is self-hosted in `assets/fonts/`; no external requests.

## Images
`assets/img/`: the hero colony image (WebP, shown from 832px viewport width up).

## Credits
Icons are inline SVG in `tools/update-repos.py`: the GitHub mark is from [Simple Icons](https://simpleicons.org/) (CC0 1.0); the book, globe and file icons are from [Lucide](https://lucide.dev/) (ISC licence, Copyright (c) Lucide Contributors, with parts derived from Feather, MIT, Copyright (c) 2013-2022 Cole Bemis). GitHub is a trademark of GitHub, Inc.
