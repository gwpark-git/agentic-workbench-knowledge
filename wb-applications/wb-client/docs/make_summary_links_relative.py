"""Keep exported summary links portable. Requires pypdf in the render environment."""

import argparse
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from urllib.parse import urljoin, urlsplit

from pypdf import PdfWriter
from pypdf.generic import NameObject, TextStringObject


class SummaryLinks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.destinations = set()

    def handle_starttag(self, tag, attributes):
        href = dict(attributes).get("href")
        if tag != "a" or not href or href.startswith("#"):
            return
        target = urlsplit(href)
        path = PurePosixPath(target.path)
        if target.scheme or target.netloc or path.is_absolute() or (
            ".." in path.parts and path != PurePosixPath("../LICENSE")
        ):
            raise ValueError(f"Expected a local summary link, got {href!r}")
        self.destinations.add(href)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rendered_html", type=Path, help="Exact HTML path used to print the PDF")
    parser.add_argument("browser_pdf", type=Path)
    parser.add_argument("portable_pdf", type=Path)
    args = parser.parse_args()
    html = args.rendered_html.resolve()
    if args.browser_pdf.resolve() == args.portable_pdf.resolve():
        parser.error("Select a separate output PDF.")
    links = SummaryLinks()
    links.feed(html.read_text(encoding="utf-8"))
    if not links.destinations:
        parser.error("The rendered summary contains no local document links.")
    declared = {urljoin(html.as_uri(), href): href for href in links.destinations}

    writer = PdfWriter(clone_from=args.browser_pdf)
    retained = set()
    for page in writer.pages:
        for reference in page.get("/Annots", []):
            annotation = reference.get_object()
            action = annotation.get("/A")
            if annotation.get("/Subtype") != "/Link" or action is None or action.get("/S") != "/URI":
                continue
            actual = str(action["/URI"])
            if actual not in declared:
                parser.error(f"Unexpected PDF URI annotation: {actual!r}")
            href = declared[actual]
            action[NameObject("/URI")] = TextStringObject(href)
            retained.add(href)
    if retained != links.destinations:
        parser.error(f"Missing PDF annotations: {sorted(links.destinations - retained)}")
    with args.portable_pdf.open("wb") as output:
        writer.write(output)


if __name__ == "__main__":
    main()
