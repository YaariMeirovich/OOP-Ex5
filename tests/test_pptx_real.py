"""One real PowerPoint conversion. It needs LibreOffice, so it runs in GitHub Actions and is skipped without it."""
import io
import os
import shutil

import pytest
from pptx import Presentation

from backend.classroom import media


@pytest.mark.skipif(not (os.getenv("SOFFICE") or shutil.which("soffice")), reason="LibreOffice is not installed")
def test_real_pptx_becomes_slides():
    deck = Presentation()
    for title in ("Stacks", "מחסנית", "Queues"):
        deck.slides.add_slide(deck.slide_layouts[5]).shapes.title.text = title
    file = io.BytesIO()
    deck.save(file)
    try:
        assert media.save_deck(990, "deck.pptx", file.getvalue()) == 3
        assert "Stacks" in media.slide_texts(990)[0]
    finally:
        media.remove(990)
