"""Hides names and emails before a text leaves the server or reaches classmates."""
import re


def name_pattern(name: str) -> str:
    """One word is hidden only where it stands alone. A full name also with the last name first, inside the name of a file
    (hw1_dana_levi) and after the letters that Hebrew puts before a name (לדנה לוי)."""
    words = [re.escape(word) for word in name.split()]
    if len(words) == 1:
        return rf"(?<!\w){words[0]}(?!\w)"
    orders = "|".join(r"[\s_.,-]{0,5}".join(order) for order in (words, [words[-1], *words[:-1]]))
    return rf"(?<![^\W\d_])([ושהכלבמ]{{0,3}})(?:{orders})(?![^\W\d_])"


def redact(text: str, names) -> str:
    """Remove emails and the given student names before text goes to Gemini or to classmates."""
    text = re.sub(r"[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63})+", "[email]", text)
    small = text.lower()
    for name in names:
        words = (name or "").split()
        if words and all(word.lower() in small for word in words):  # a whole course of names, and only a few are in one work
            text = re.sub(
                name_pattern(name), lambda found: (found[1] if found.re.groups else "") + "[student]", text, flags=re.IGNORECASE
            )
    return text
