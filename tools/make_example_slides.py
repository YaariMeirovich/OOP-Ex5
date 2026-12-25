"""Draws examples/demo.pdf and examples/demo-he.pdf, the slides of the demo: a short lesson about a stack.
The app never runs this: the PDF files are in the repository.

    pip install playwright && playwright install chromium && python tools/make_example_slides.py"""
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "frontend/fonts"
# Title, three short lines, and the drawing: the boxes from the bottom up. "-" is C on its way out.
SLIDES = {
    "en": ("Stacks", [("What is a stack?", ["Works like a pile of plates", "push puts an item on top", "pop takes the top item away"], "ABC"),
                      ("Which item leaves first?", ["push A, push B, push C", "pop returns C, the last one in", "Now B is on top"], "AB-"),
                      ("What if the stack is empty?", ["There is nothing to return", "pop must report an error", "So check before you call pop"], "")]),
    "he": ("מחסנית", [("מהי מחסנית?", ["עובדת כמו ערימת צלחות", "הפעולה push מניחה פריט למעלה", "הפעולה pop מוציאה את הפריט העליון"], "ABC"),
                      ("איזה פריט יוצא ראשון?", ["מכניסים את A, אחר כך B ואז C", "הפעולה pop מחזירה את C, שנכנס אחרון", "עכשיו B נמצא למעלה"], "AB-"),
                      ("מה קורה כשהמחסנית ריקה?", ["אין פריט שאפשר להחזיר", "הפעולה pop צריכה לדווח על שגיאה", "לכן בודקים לפני שקוראים ל-pop"], "")])}
face = "".join(f"@font-face{{font-family:Plex;font-weight:{w};src:url('{(FONTS / f'ibm-plex-sans-hebrew-{s}-{w}-normal.woff2').as_uri()}');unicode-range:{r}}}"
               for w in (400, 700) for s, r in (("hebrew", "U+590-5FF"), ("latin", "U+0-58F")))
css = face + """@page{size:1280px 720px;margin:0} *{box-sizing:border-box;margin:0;padding:0}
body{font-family:Plex;-webkit-print-color-adjust:exact}
section{position:relative;width:1280px;height:720px;background:#0b2e3a;color:#fff;break-after:page;overflow:hidden}
section:last-child{break-after:auto} section>*{position:absolute}
.head,h1,ul{inset-inline-start:76px} .head{top:64px;font-size:24px;font-weight:700;color:#ffb27a} h1{top:116px;font-size:64px;line-height:1.25}
ul{top:290px;list-style:none;font-size:34px} li{height:84px;line-height:84px;padding-inline-start:44px;position:relative}
li:before{content:'';position:absolute;inset-inline-start:0;top:33px;width:18px;height:18px;background:#7fd6c2}
.pile{right:96px;bottom:84px;width:270px;height:372px;border:6px solid #7fd6c2;border-top:0;display:flex;flex-direction:column-reverse;gap:10px;padding:12px}
.pile b{height:106px;display:grid;place-items:center;background:#ffb27a;color:#0b2e3a;font-size:52px} .pile b.out{position:relative;top:-94px;transform:rotate(-7deg);background:#fff}
[dir=rtl] .pile{right:auto;left:96px}
.no{bottom:48px;inset-inline-start:76px;font-size:20px;color:#7fd6c2}"""


def deck(language: str) -> str:
    head, slides = SLIDES[language]
    body = "".join(f"<section><div class=head>{head}</div><h1>{title}</h1><ul>" + "".join(f"<li>{line}</li>" for line in lines)
                   + "</ul><div class=pile dir=ltr>" + "".join(f"<b{' class=out' if name == '-' else ''}>{'C' if name == '-' else name}</b>" for name in pile)
                   + f"</div><div class=no><bdo dir=ltr>{number} / {len(slides)}</bdo></div></section>"
                   for number, (title, lines, pile) in enumerate(slides, 1))
    return (f"<!doctype html><html lang={language} dir={'rtl' if language == 'he' else 'ltr'}><meta charset=utf-8>"
            f"<title>SmartClass Live</title><style>{css}</style><body>{body}")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as play:
        browser = play.chromium.launch()
        for language, name in (("en", "demo.pdf"), ("he", "demo-he.pdf")):
            page = Path(folder, f"{language}.html")
            page.write_text(deck(language), encoding="utf-8")
            tab = browser.new_page()
            tab.goto(page.as_uri())
            tab.evaluate("document.fonts.ready")
            tab.pdf(path=str(ROOT / "examples" / name), prefer_css_page_size=True, print_background=True)
        browser.close()
