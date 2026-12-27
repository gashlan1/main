# Hemline — designer hub

A static website for independent clothing and fashion designers: profiles, a gallery of
pieces, and a small number of **exclusive spots** per season. No build step, no backend.

Open `site/index.html` in a browser, or serve the folder:

```bash
python3 -m http.server 8080 --directory site
```

## Pages (hash routes)

| Route | What it shows |
|---|---|
| `#home` | Hero, live ticker, this season's front row, new pieces, directory preview, how it works |
| `#designers` | Directory with discipline filter and search |
| `#d-<slug>` | Designer profile and their pieces |
| `#pieces` | Gallery with category and season filters |
| `#p-<slug>` | Full-screen piece card (fabric, edition, sizes, price); arrow keys move between pieces |
| `#exclusive` | The six Front Row seats, the Showroom tier, countdown to applications closing |
| `#join` / `#join-spot` | Designer application / exclusive spot application |

## Adding a designer or a piece

Everything is in `site/data/data.js`. Add an object to `designers` (give it a unique
`slug`) and objects to `pieces` with `designer` set to that slug. A piece without an
`image` renders a generated fabric swatch from its `palette` and `angle`; add
`image: "img/your-photo.jpg"` to show a photo instead.

Exclusive spots live in `spots`. Front Row has six `seats`, each `taken` (with a
`designer` slug), `open` or `waitlist`. Showroom lists its `holders` and how many are `open`.
Season, dates and contact details are in `site`.

The designers and pieces shipped here are **fictional samples**. Replace them.

## Media (videos and photos)

All motion assets live in `site/assets/media/` and are referenced from `site/data/data.js`:

| Key in `data.js` | File | What it is |
|---|---|---|
| `site.heroVideo` | `hero-silk.mp4` / `.webm` + `hero-poster.jpg` | Looping 10 s silk/smoke background behind the hero (rendered from a shader, 1280x720) |
| `site.seasonFilm` | `lookbook.mp4` | 26 s season film: six looks with slow zooms and crossfades (built with ffmpeg) |
| `designers[].reel` | `reel-<slug>.mp4` | 8 s portrait reel that plays on a front-row card when it scrolls into view |
| `pieces[].image` | `<piece-slug>.jpg` | Piece photo, 900x1200 |

To swap in your own footage, drop a file with the same name into `assets/media/` or change the
path in `data.js`. Keep hero loops under ~3 MB and reels under ~1 MB so the page stays fast;
`ffmpeg -i in.mp4 -vf scale=1280:-2 -c:v libx264 -crf 24 -an out.mp4` is a good starting point.
Remove a `reel` key to fall back to a still, remove `site.seasonFilm` to hide the film section,
and remove `site.heroVideo` to go back to the canvas-only hero.

The six piece photos shipped here are AI-generated sample images (made in Canva) of fictional
pieces. Replace them with real photography before launch.

## Forms

The join and spot forms validate in the browser, store each application in the visitor's
`localStorage` under `hemline.submissions`, and show a reference number. Nothing is emailed.
To receive applications, point the form at a form service: in `assets/app.js` inside
`bindForm`, after `const data = ...`, send `data` with `fetch` to Formspree, Basin, Getform
or your own endpoint, or replace the form with a Google Form embed link.

## Deploying

`.github/workflows/pages.yml` publishes the `site/` folder to GitHub Pages on every push to
`main` that touches it. Enable it once in the repository: **Settings → Pages → Source:
GitHub Actions**. The site works at any path, so a project page URL is fine.
