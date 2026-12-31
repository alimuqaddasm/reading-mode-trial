# Reading Mode Trial

The offline page inside the Windows program "Reading Mode". Code only: no lessons, audio, comments or keys are stored here.

**It keeps itself up to date.** `.github/workflows/take-in.yml` looks every 10 minutes at what is live on `reading-mode` (branch `gh-pages`), joins it into this page, tests it with made-up lessons and publishes it. A change that cannot be joined, or fails a test, is not published: an issue says why.

By hand: change the page, run `python tools/stamp.py`, then `python tools/test.py <folder with the live page>`, then push to `main`.
To join a clash: join `app.js` / `index.html` by hand, copy the live files into `tools/live/`, stamp, test, push.

This repo is the source of the page. The program itself (`windows/`) is on branch `job/offline-trial-la57` of `reading-mode`; the `trial/` folder there is the old copy.
