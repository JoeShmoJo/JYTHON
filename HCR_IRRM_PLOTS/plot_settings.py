"""Shared presentation settings for all three report tabs and PNG exports."""
import re

YEARS_AXIS_TITLE = "% Years"


def apply_axis_titles(layout):
    for key, axis in layout.items():
        if not re.fullmatch(r"xaxis\d*", key) or not isinstance(axis, dict):
            continue
        title = axis.get("title")
        text = title.get("text") if isinstance(title, dict) else title
        if not isinstance(text, str):
            continue
        plain = re.sub(r"<[^>]+>|&nbsp;", " ", text.lower())
        if (re.search(r"\byears?\b", plain)
                and re.search(r"\b(?:at\s+or\s+above|met\s+or\s+exceeded)\b", plain)
                and re.search(r"%|\bpercent(?:age)?\b", plain)):
            if isinstance(title, dict):
                title["text"] = YEARS_AXIS_TITLE
            else:
                axis["title"] = YEARS_AXIS_TITLE
