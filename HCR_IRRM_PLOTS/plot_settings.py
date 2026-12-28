"""Shared presentation settings for all three report tabs and PNG exports."""
import re

YEARS_AXIS_TITLE = "% Years"
TIME_AXIS_TITLE = "% Time"


def apply_axis_titles(layout):
    for key, axis in layout.items():
        if not re.fullmatch(r"xaxis\d*", key) or not isinstance(axis, dict):
            continue
        title = axis.get("title")
        text = title.get("text") if isinstance(title, dict) else title
        if not isinstance(text, str):
            continue
        plain = re.sub(r"<[^>]+>|&nbsp;", " ", text.lower())
        if not re.search(r"%|\bpercent(?:age)?\b", plain):
            continue
        if re.search(r"\btime\b", plain):
            label = TIME_AXIS_TITLE
        elif (re.search(r"\byears?\b", plain)
              and re.search(r"\b(?:at\s+or\s+above|met\s+or\s+exceeded)\b", plain)):
            label = YEARS_AXIS_TITLE
        else:
            continue
        if isinstance(title, dict):
            title["text"] = label
        else:
            axis["title"] = label
