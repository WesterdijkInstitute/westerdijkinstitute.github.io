# Westerdijk Fungal Biodiversity Institute: GitHub Pages site

Static landing page for https://westerdijkinstitute.github.io/ listing the institute's open-source projects. Plain HTML and CSS, no build step, no JavaScript, no external requests.

## Edit
- Page copy and header/hero: `index.html`. The project cards between `<!-- repos:start -->` and `<!-- repos:end -->` are generated, do not edit by hand (see Update repository cards).
- Colours and fonts: the `:root` block at the top of `assets/style.css`
- Section titles, intros, banner images and which repo goes in which group: `GROUPS` in `tools/update-repos.py`

## Update repository cards
`python3 tools/update-repos.py` (standard library only) reads the organisation's public repositories from the GitHub API, skips the `*.github.io` repo, and rewrites the cards in `index.html`: contributors (top 5, bots skipped), stars, forks, language, licence, topics, last push. Avatars are saved to `assets/avatars/` so the page makes no external requests. Missing fields are left out.
- Unauthenticated limit is 60 requests/hour (one run needs about 15); set `GITHUB_TOKEN` to raise it.
- On any error `index.html` is left unchanged. Review the diff, then commit the page and `assets/avatars/`.
- Test: `python3 tools/test_update_repos.py`
- A GitHub Actions workflow (`.github/workflows/update-repos.yml`) runs the update every day. You can also start it by hand from the Actions tab.

## Deploy
Push to `main`. GitHub Pages publishes the repository root.

## Logos
`assets/wi-logo-white.png` (header and footer, navy background) and `assets/knaw-badge-dark.webp` (footer, transparent, from the journal theme). `assets/wi-logo-primary.png` and `assets/knaw-badge-stacked-light.png` are the light-background versions, kept for reuse.


## Fonts
Roboto 300/400/500/700 (SIL Open Font License 1.1, `assets/fonts/Roboto-OFL.txt`) is self-hosted in `assets/fonts/`; no external requests.

## Images
`assets/img/`: the hero colony image and four banner photos, exported from the institute's design file as WebP (under 25 KB each).
