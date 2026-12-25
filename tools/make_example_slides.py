"""Prints examples/demo-he.pdf once with Chromium. Not used by the app."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
W = Path("/tmp/work/w-hebrew-demo"); FONTS = W / "frontend/fonts"
SLIDES = [("זיהוי", "מי נרשם לנוכחות?", ["קוד במייל מאמת את הכניסה", "ההתחברות מזהה את הסטודנט", "קוד QR מזהה את ההרצאה"]),
          ("עדכון", "מה מתעדכן בזמן אמת?", ["השקופית מתחלפת אצל המרצה", "השרת שולח את המצב החדש", "כל הטלפונים המחוברים מתעדכנים"]),
          ("התאוששות", "מה קורה כשאין אינטרנט?", ["הטלפון מפספס שני עדכונים", "הטלפון מתחבר שוב להרצאה", "איזו שקופית צריכה להופיע?"])]
face = "".join(f"@font-face{{font-family:Plex;font-weight:{w};src:url('{(FONTS / f'ibm-plex-sans-hebrew-{s}-{w}-normal.woff2').as_uri()}');unicode-range:{r}}}"
               for w in (400, 700) for s, r in (("hebrew", "U+590-5FF"), ("latin", "U+0-58F")))
css = face + """@page{size:1280px 720px;margin:0} *{box-sizing:border-box;margin:0;padding:0}
body{font-family:Plex;-webkit-print-color-adjust:exact}
section{position:relative;width:1280px;height:720px;background:#0e1f3d;color:#fff;break-after:page;overflow:hidden}
section:last-child{break-after:auto} section>*{position:absolute;right:68px}
.head{top:62px;font-size:23px;font-weight:700;color:#5eead4} h1{top:140px;font-size:72px;line-height:1.3}
ul{top:318px;list-style:none;font-size:40px} li{height:77px;line-height:77px;padding-right:72px;position:relative}
li:before{content:'';position:absolute;right:12px;top:27px;width:24px;height:24px;border:2px solid #5eead4;border-radius:50%} li.on:before{background:#5eead4}
.line{left:68px;top:632px;height:2px;background:#34507a} .done{top:630px;height:5px;background:#5eead4}
.no{top:656px;left:80px;right:auto;font-size:18px;color:#5eead4;direction:ltr}"""
body = "".join(f"<section><div class=head>{head}</div><h1>{title}</h1><ul>" + "".join(f"<li{' class=on' if i == n else ''}>{x}</li>" for i, x in enumerate(items))
               + f"</ul><div class=line></div><div class=done style='width:{1144*(n+1)//3}px'></div><div class=no>0{n+1} / 03</div></section>" for n, (head, title, items) in enumerate(SLIDES))
Path("deck.html").write_text(f"<!doctype html><html lang=he dir=rtl><meta charset=utf-8><title>SmartClass Live</title><style>{css}</style><body>{body}", encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch(); g = b.new_page(); g.goto(Path("deck.html").resolve().as_uri()); g.evaluate("document.fonts.ready")
    g.pdf(path=str(W / "examples/demo-he.pdf"), prefer_css_page_size=True, print_background=True); b.close()
sys.path.insert(0, str(W))
import pypdfium2 as pdf
from backend.classroom import media
with pdf.PdfDocument(W / "examples/demo-he.pdf") as d:
    for page in d:
        t = page.get_textpage(); print(page.get_size(), repr(media.slide_title(t))); print(repr(t.get_text_bounded())); print(media.key_sentences(t.get_text_bounded()))
