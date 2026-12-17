"""Turn a Markdown report into one web page that opens with a double-click. Charts are stored inside the page."""
import base64
import re
from pathlib import Path

import mistune

STYLE = """:root{color-scheme:light dark}body{font:16px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif;max-width:860px;margin:0 auto;padding:32px 20px 64px;color:#191919;background:#fff}
h1{font-size:34px;line-height:1.15;margin:0 0 12px;text-wrap:balance}h2{font-size:23px;line-height:1.3;margin:40px 0 8px}h3{font-size:18px;margin:26px 0 4px}
img{max-width:100%;background:#fff;border-radius:6px}table{border-collapse:collapse;font-size:14px;margin:16px 0;display:block;overflow-x:auto}
td,th{border-bottom:1px solid #ddd;padding:7px 12px 7px 0;text-align:left;vertical-align:top}th{color:#5f5f5f;font-weight:600}code{font-size:.9em;overflow-wrap:anywhere}pre{overflow-x:auto;background:#f4f4f2;padding:12px;border-radius:6px}a{color:#1b64be}
@media(prefers-color-scheme:dark){body{color:#efefef;background:#191919}td,th{border-color:#3a3a3a}th{color:#a6a6a6}pre{background:#262626}a{color:#6aabf1}}"""


def page(markdown: str, folder: Path) -> str:
    """Links to other project files become plain text, because the page is often opened away from the project."""
    def image(m: re.Match) -> str:
        return f"![{m[1]}](data:image/png;base64,{base64.b64encode((folder / m[2]).read_bytes()).decode()})"

    text = re.sub(r"!\[([^\]]*)\]\(([^)]+\.png)\)", image, markdown)
    text = re.sub(r"(?<!!)\[([^\]]+)\]\((?!https?:|#)[^)]+\)", r"\1", text)
    title = re.search(r"^# (.+)$", markdown, flags=re.M)[1]
    body = mistune.create_markdown(plugins=["table"], renderer=mistune.HTMLRenderer(escape=True, allow_harmful_protocols=["data:"]))(text)
    return (f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{title}</title>'
            f"<style>{STYLE}</style></head><body>\n{body}</body></html>\n")


def write(source: Path) -> None:
    source.with_suffix(".html").write_text(page(source.read_text(encoding="utf-8"), source.parent), encoding="utf-8")
