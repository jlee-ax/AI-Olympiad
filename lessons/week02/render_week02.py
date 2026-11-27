"""Produce an offline HTML handout for a registered Week 2 learner notebook."""
import argparse
import base64
import hashlib
from pathlib import Path
import sys

import nbformat
from bs4 import BeautifulSoup

BOOKS = {
    "week02_prediction_evaluation.ipynb": "2주차 본교안",
    "week02_temporal_preprocessing.ipynb": "2주차 보충편",
}
DATA_PREFIX = "data:application/octet-stream;base64,"


def render(notebook_path):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    from check_week01_render import OfflineExporter, source_digest

    name = notebook_path.name
    if name not in BOOKS:
        raise ValueError("Expected a registered Week 2 notebook")
    payload = notebook_path.read_bytes()
    book = nbformat.reads(payload.decode("utf-8"), as_version=4)
    title = next(line[2:].strip() for cell in book.cells if cell.cell_type == "markdown"
                 for line in cell.source.splitlines() if line.startswith("# "))
    raw, _ = OfflineExporter(language_code="ko").from_notebook_node(
        book, resources={"metadata": {"name": title}})
    page = BeautifulSoup(raw, "html.parser")
    for script in page.select("script"):
        script.decompose()
    page.head.append(page.new_tag("meta", attrs={
        "name": "koai-notebook-source-sha256", "content": source_digest(book),
    }))
    page.title.string = title
    nav = page.new_tag("nav", attrs={"aria-label": "2주차 학습 자료",
                                   "style": "margin:1rem;padding:1rem;border-bottom:1px solid #cbd5e1"})
    other = next(path for path in BOOKS if path != name)
    other_html = Path(other).with_suffix(".html").name
    link = page.new_tag("a", href=other_html)
    link.string = BOOKS[other]
    nav.append(link)
    nav.append(" · ")
    download = page.new_tag("a", href=DATA_PREFIX + base64.b64encode(payload).decode("ascii"),
                            download=name)
    download.string = "실행용 노트북 내려받기 (.ipynb)"
    nav.append(download)
    page.main.insert_before(nav)
    for anchor in page.main.select(f'a[href="{other}"]'):
        anchor["href"] = other_html
    return str(page)


def check_browser(directory, executable=None):
    from playwright.sync_api import sync_playwright

    results = {}
    with sync_playwright() as engine:
        browser = engine.chromium.launch(executable_path=executable)
        for name in BOOKS:
            notebook = directory / name
            handout = notebook.with_suffix(".html")
            other = next(path for path in BOOKS if path != name)
            widths = []
            for width in (390, 1280):
                context = browser.new_context(offline=True, viewport={"width": width, "height": 850})
                page = context.new_page()
                page.goto(handout.resolve().as_uri())
                assert page.locator("main h1").count() == 1
                assert page.locator("main math").count() > 0
                assert page.locator('main img[src^="data:image/png;base64,"]').count() == 1
                assert page.locator("script").count() == 0
                expected = Path(other).with_suffix(".html").name
                assert page.locator(f'nav a[href="{expected}"]').is_visible()
                with page.expect_download() as downloaded:
                    page.locator(f'nav a[download="{name}"]').click()
                assert downloaded.value.suggested_filename == name
                assert downloaded.value.path().read_bytes() == notebook.read_bytes()
                page.locator(f'nav a[href="{expected}"]').click()
                assert page.url.endswith("/" + expected)
                widths.append(width)
                context.close()
            results[name] = {
                "widths": widths, "notebook_sha256": hashlib.sha256(notebook.read_bytes()).hexdigest(),
                "html_sha256": hashlib.sha256(handout.read_bytes()).hexdigest(),
            }
    return results


def main():
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="mode", required=True)
    export = subcommands.add_parser("render")
    export.add_argument("notebook", type=Path)
    export.add_argument("--output", required=True, type=Path)
    browser = subcommands.add_parser("check-browser")
    browser.add_argument("directory", type=Path)
    browser.add_argument("--chromium")
    opts = parser.parse_args()
    if opts.mode == "check-browser":
        print(json.dumps(check_browser(opts.directory, opts.chromium), indent=2))
    else:
        rendered = render(opts.notebook)
        with opts.output.open("x", encoding="utf-8") as handle:
            handle.write(rendered)


if __name__ == "__main__":
    main()
