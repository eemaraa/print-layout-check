# Print Layout Check

Catch changes to a web page's printed PDF before they reach users.

A page can look fine on screen and still print without its background, crop text, or spill onto a second sheet. Print Layout Check prints the page in Chromium, compares it to a reviewed PDF, and saves images of changed pages. It works with a local file or a running web app.

## Install

Requires Python 3.10 or later.

```sh
python -m pip install -r requirements.txt
python -m playwright install chromium
```

On Linux CI, use `python -m playwright install --with-deps chromium` when browser system dependencies are not installed.

## Try it

Run these commands from the repository root. The sample is fictional.

```sh
python -m http.server 8000 --bind 127.0.0.1
```

In another terminal:

```sh
python print_layout_check.py capture http://127.0.0.1:8000/examples/resume.html reference.pdf
python print_layout_check.py check http://127.0.0.1:8000/examples/resume.html reference.pdf --artifacts output/clean
python print_layout_check.py check "http://127.0.0.1:8000/examples/resume.html?demo=broken" reference.pdf --artifacts output/broken
```

The first check passes. The second fails because the header loses its print background. Try `?demo=clipped` for a cropped header and `?demo=extra` for a new page.

A failed visual check saves the actual PDF plus expected, actual, and diff PNGs for changed pages. Pink marks changed pixels; it does not diagnose their cause. Extra and missing pages are saved separately.

## Use on your own page

Capture and review a known-good PDF, then keep it as the baseline. Use the same Chromium version, fonts, OS, and fixture data in both runs. For pages that load data asynchronously, pass `--wait-for '#ready'` to both commands. Use a fresh artifact directory for each run.

`--pixel-tolerance` ignores small per-channel color differences (default 16 of 255), while `--max-changed` sets the percentage of pixels allowed to change per page (default 0.1). A changed page count or page size always fails. Exit codes: **0** unchanged within tolerance, **1** mismatch, **2** could not run.

The tool checks Chromium's PDF output, not every physical printer or browser. It runs the requested page in Chromium and writes the PDF locally; use trusted pages and synthetic fixtures when sharing artifacts. It does not upload reports.

## Tests

```sh
python -m unittest discover -s tests -v
```

See [the CI workflow](.github/workflows/ci.yml) for a working Chromium setup.

Use `PRINT_CHECK_CHROMIUM` to point to an existing compatible Chromium executable if needed.

## Sample report

![The missing header background is marked in pink](demo/diff.png)
