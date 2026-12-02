import argparse
import math
import os
import sys
from contextlib import ExitStack
from pathlib import Path
from urllib.parse import urlparse

import pypdfium2 as pdfium
from PIL import Image, ImageChops, ImageOps
from playwright.sync_api import sync_playwright

DPI = 96


def print_page(url, output, wait_for):
    if urlparse(url).scheme not in {"http", "https", "file"}:
        raise ValueError("URL must use http, https, or file")
    output.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("PRINT_CHECK_CHROMIUM"))
        try:
            page = browser.new_page()
            page.emulate_media(media="print", reduced_motion="reduce")
            response = page.goto(url, wait_until="load")
            if response and not response.ok:
                raise ValueError(f"Page returned HTTP {response.status}")
            if wait_for:
                page.locator(wait_for).wait_for(state="visible")
            page.evaluate("async () => { await document.fonts.ready; await Promise.all(Array.from(document.images, i => i.decode().catch(() => {}))); }")
            page.pdf(path=output, format="A4", print_background=True, prefer_css_page_size=True)
        finally:
            browser.close()


def raster(document, index):
    page = document[index]
    try:
        bitmap = page.render(scale=DPI / 72)
        try:
            return bitmap.to_pil().convert("RGB")
        finally:
            bitmap.close()
    finally:
        page.close()


def compare(baseline, actual, artifacts, allowed, tolerance):
    failed = False
    with ExitStack() as stack:
        before = stack.enter_context(pdfium.PdfDocument(baseline))
        after = stack.enter_context(pdfium.PdfDocument(actual))
        if len(before) != len(after):
            print(f"Page count: expected {len(before)}, got {len(after)}")
            failed = True
        for index in range(max(len(before), len(after))):
            number = index + 1
            if index >= len(before):
                raster(after, index).save(artifacts / f"page-{number}-actual.png")
                continue
            if index >= len(after):
                raster(before, index).save(artifacts / f"page-{number}-expected.png")
                continue
            old, new = raster(before, index), raster(after, index)
            if old.size != new.size:
                print(f"Page {number}: expected {old.size}, got {new.size}")
                old.save(artifacts / f"page-{number}-expected.png")
                new.save(artifacts / f"page-{number}-actual.png")
                failed = True
                continue
            r, g, b = ImageChops.difference(old, new).split()
            mask = ImageChops.lighter(ImageChops.lighter(r, g), b).point(
                lambda value: 255 if value > tolerance else 0
            )
            ratio = 100 * mask.histogram()[255] / (old.width * old.height)
            print(f"Page {number}: {ratio:.4f}% changed (allowed {allowed:g}%)")
            if ratio > allowed:
                failed = True
                old.save(artifacts / f"page-{number}-expected.png")
                new.save(artifacts / f"page-{number}-actual.png")
                backdrop = ImageOps.grayscale(new).convert("RGB")
                Image.composite(Image.new("RGB", new.size, "#ef3054"), backdrop, mask).save(
                    artifacts / f"page-{number}-diff.png"
                )
    return 1 if failed else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check Chromium's printed PDF against an approved baseline.")
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("capture", "check"):
        sub = commands.add_parser(command)
        sub.add_argument("url")
        sub.add_argument("baseline", type=Path)
        sub.add_argument("--wait-for", metavar="SELECTOR")
        if command == "check":
            sub.add_argument("--artifacts", type=Path, default=Path("print-artifacts"))
            sub.add_argument("--max-changed", type=float, default=0.1, metavar="PERCENT")
            sub.add_argument("--pixel-tolerance", type=int, default=16, metavar="0-255")
    args = parser.parse_args(argv)
    try:
        if args.command == "capture":
            if args.baseline.exists():
                raise ValueError("Baseline already exists. Choose a new path or replace it deliberately.")
            print_page(args.url, args.baseline, args.wait_for)
            print(f"Captured {args.baseline}")
            return 0
        if not args.baseline.is_file():
            raise ValueError(f"Baseline not found: {args.baseline}")
        if not math.isfinite(args.max_changed) or not 0 <= args.max_changed <= 100:
            raise ValueError("--max-changed must be between 0 and 100")
        if not 0 <= args.pixel_tolerance <= 255:
            raise ValueError("--pixel-tolerance must be between 0 and 255")
        args.artifacts.mkdir(parents=True, exist_ok=True)
        actual = args.artifacts / "actual.pdf"
        if actual.resolve() == args.baseline.resolve():
            raise ValueError("Baseline cannot also be the generated actual.pdf")
        print_page(args.url, actual, args.wait_for)
        return compare(args.baseline, actual, args.artifacts, args.max_changed, args.pixel_tolerance)
    except Exception as error:
        print(f"print-layout-check: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

