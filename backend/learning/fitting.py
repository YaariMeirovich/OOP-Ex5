"""The material of a whole semester is longer than what one question may send to Gemini. Here it is decided what goes.

A lecture is {"lecture": its number or title, "slides": [{"slide": 3, "text": "..."}]}, and an assignment is {"assignment":
"..."}."""

import json
import random
import re

WORD = re.compile(r"[^\W\d_]{3,}")
PREFIXES = "ובהלכשמ"  # Hebrew writes and, in, the, to, as, that and from as one letter before the word


def size(item) -> int:
    return len(json.dumps(item, ensure_ascii=False)) + 2


def a_part_of_each(texts: list[dict], limit: int) -> list[dict]:
    """Questions on the whole course: every lecture gets the same room, and in a long one the slides are drawn by lot, so each
    round asks about others."""
    if sum(map(size, texts)) <= limit:
        return texts
    kept, left = {}, limit
    # what a short one does not need goes to the long ones
    for done, (number, item) in enumerate(sorted(enumerate(texts), key=lambda row: size(row[1]))):
        room = left // (len(texts) - done)
        if size(item) > room:
            if "assignment" in item:
                item = {**item, "assignment": item["assignment"][:max(room - 30, 0)]}
            else:
                chosen, free = [], room - size({**item, "slides": []})
                for slide in random.sample(item["slides"], len(item["slides"])):
                    if not chosen and size(slide) > free:
                        slide = {**slide, "text": slide["text"][:max(free - 40, 0)]}
                    if size(slide) <= free:
                        chosen.append(slide)
                        free -= size(slide)
                item = {**item, "slides": sorted(chosen, key=lambda slide: slide["slide"])}
        kept[number] = item
        left -= size(item)
    return [kept[number] for number in sorted(kept)]


def about(words: str, texts: list[dict], limit: int) -> list[dict]:
    """A question in the chat: first the slides that speak of it, from any lecture, up to half of the room. Then the others in
    their order."""
    if sum(map(size, texts)) <= limit:
        return texts
    slides = [(lecture, place) for lecture, item in enumerate(texts) for place in range(len(item["slides"]))]
    written = {key: texts[key[0]]["slides"][key[1]]["text"].lower() for key in slides}
    score = dict.fromkeys(slides, 0.0)
    for word in sorted(set(WORD.findall(words.lower())), key=len, reverse=True)[:60]:  # a long question is not slow either
        forms = [word, word[1:]] if word[0] in PREFIXES and len(word) > 3 else [word]
        found = [key for key in slides if any(form in written[key] for form in forms)]
        for key in found:
            score[key] += 1 / len(found)  # a word that is on every slide says nothing
    left, chosen = limit - sum(size({**item, "slides": []}) for item in texts), set()
    related = sorted((key for key in slides if score[key]), key=lambda key: -score[key])
    for keys, floor in ((related, left // 2), (slides, 0)):
        for key in keys:
            needed = size(texts[key[0]]["slides"][key[1]])
            if key not in chosen and left - needed >= floor:
                chosen.add(key)
                left -= needed
    return [{**item, "slides": kept} for lecture, item in enumerate(texts)
            if (kept := [slide for place, slide in enumerate(item["slides"]) if (lecture, place) in chosen])]
