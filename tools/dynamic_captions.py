"""Convert static Figure and Table numbering in a DOCX copy. Requires python-docx."""

from collections import Counter
from docx.text.paragraph import Paragraph
import argparse
from copy import deepcopy
from pathlib import Path
import re
from io import BytesIO
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


def check(ok, message):
    if not ok:
        raise ValueError(message)


def element(tag, **attrs):
    node = OxmlElement("w:" + tag)
    for key, value in attrs.items():
        node.set(qn("w:" + key), str(value))
    return node


def replace_number(p, start, end, name, kind, ident):
    # Locate exact w:t slices using the installed python-docx text semantics.
    # Assigning Run.text would silently discard drawings, breaks and markers.
    slices = []
    pos = 0
    for run in p.runs:
        stop = pos + len(run.text)
        if pos < end and stop > start:
            cursor = pos
            for child in run._r:
                if child.tag == qn("w:rPr"):
                    continue
                if child.tag == qn("w:t"):
                    text = child.text or ""
                    if text and cursor < end and cursor + len(text) > start:
                        slices.append(
                            (
                                run,
                                child,
                                max(0, start - cursor),
                                min(len(text), end - cursor),
                            )
                        )
                else:
                    probe = element("r")
                    probe.append(deepcopy(child))
                    text = probe.text
                cursor += len(text)
            check(cursor == stop, "Cannot map run to visible text")
        pos = stop
    check(slices, "No editable number")
    first, anchor, left, right = slices[0]
    number = "".join(t.text[a:b] for _, t, a, b in slices)
    check(number == p.text[start:end] and number.isdigit(), "Number offset mismatch")

    def styled():
        node = element("r")
        if first._r.rPr is not None:
            node.append(deepcopy(first._r.rPr))
        return node

    nodes = []
    if kind:
        nodes.append(element("bookmarkStart", id=ident, name=name))
    code = f" SEQ {kind} \\* ARABIC " if kind else f" REF {name} \\h "
    for tag, value in [
        ("fldChar", "begin"),
        ("instrText", code),
        ("fldChar", "separate"),
        ("t", number),
        ("fldChar", "end"),
    ]:
        node = styled()
        if tag == "fldChar":
            node.append(element(tag, fldCharType=value))
        else:
            child = element(tag)
            child.set(qn("xml:space"), "preserve")
            child.text = value
            node.append(child)
        nodes.append(node)
    if kind:
        nodes.append(element("bookmarkEnd", id=ident))

    def set_text(t, value):
        t.text = value
        if value != value.strip():
            t.set(qn("xml:space"), "preserve")

    # Preserve all siblings exactly once and in order, even when a later
    # portion of the same run contains more digits or an embedded object.
    for _, t, a, b in slices[1:]:
        set_text(t, t.text[:a] + t.text[b:])
    tail = anchor.text[right:]
    following = list(anchor.itersiblings())
    if tail or following:
        suffix = styled()
        suffix.attrib.update(first._r.attrib)
        if tail:
            rest = deepcopy(anchor)
            set_text(rest, tail)
            suffix.append(rest)
        for child in following:
            suffix.append(child)
        nodes.append(suffix)
    set_text(anchor, anchor.text[:left])
    for node in reversed(nodes):
        first._r.addnext(node)



CAP = re.compile(r"^\s*(Figure|Table)\s+([0-9]+)\s*:\s*\S", re.I)
REF = re.compile(
    r"\b(Figure|Table)s?\s+([0-9]+(?:\s*(?:,\s*(?:(?:and|or)\s+)?|"
    r"(?:and|or|through|to)\s+|[&–-]\s*)(?:\1s?\s+)?[0-9]+)*)\b",
    re.I,
)
MENTION = re.compile(r"\b(?:Fig\.?|Figures?|Tables?)\s+(?:[A-Z][.-]?)?\d", re.I)


def paragraphs(doc):
    # XML order includes nested table cells exactly once.
    for i, node in enumerate(
        doc.element.body.xpath(".//w:p[not(ancestor::w:txbxContent)]"), 1
    ):
        yield f"P{i}" + (" (cell)" if node.xpath("ancestor::w:tc") else ""), Paragraph(
            node, doc
        )


def compact(text):
    return " ".join(text.split())


def analyze(doc, problems, notes):
    root = doc.element
    if root.xpath(".//w:ins|.//w:del|.//w:moveFrom|.//w:moveTo"):
        problems.append("Review tracked changes before converting.")
    codes = root.xpath(".//w:instrText/text()|.//w:fldSimple/@w:instr")
    if re.search(r"\bSEQ\s+\"?(?:Figure|Table)\b", "".join(codes), re.I):
        problems.append(
            "Existing Figure/Table sequence fields found. Use the original static document."
        )
    marks = root.xpath(".//w:bookmarkStart")
    names = {m.get(qn("w:name"), "").lower() for m in marks}
    ident = max([int(m.get(qn("w:id"))) for m in marks] + [0])
    counts = Counter()
    caps, refs, plan = {}, [], {}
    for loc, p in paragraphs(doc):
        text = p.text
        cap = CAP.match(text)
        edits = []
        if cap:
            kind, n = cap[1].title(), int(cap[2])
            counts[kind] += 1
            key = (kind, n)
            name = ("fig" if kind == "Figure" else "tbl") + f"_{n:02d}"
            if counts[kind] != n or cap[2] != str(n):
                problems.append(
                    f"{loc} expected {kind} {counts[kind]}, found {compact(text)}"
                )
            if name in names or key in caps:
                problems.append(f"{loc} duplicate caption or bookmark {name}")
            ident += 1
            caps[key] = (loc, compact(text), name)
            edits.append((*cap.span(2), name, kind, ident))
        covered = []
        for m in REF.finditer(text, cap.end(2) if cap else 0):
            if re.match(r"\.\d", text[m.end() :]):
                continue
            kind = m[1].title()
            digits = list(re.finditer(r"[0-9]+", m[2]))
            keys = [(kind, int(d[0])) for d in digits]
            refs.append((loc, m[0], compact(text), keys))
            covered.append(m.span())
            for d, key in zip(digits, keys):
                a = m.start(2) + d.start()
                if d[0] != str(key[1]):
                    problems.append(f"{loc} review leading zeros in {m[0]}")
                edits.append((a, a + len(d[0]), key, None, None))
        for m in MENTION.finditer(text, cap.end(2) if cap else 0):
            if not any(a <= m.start() < b for a, b in covered):
                notes.append(f"{loc} check unrecognized wording | {compact(text)}")
                break
        if edits:
            if (
                p._p.xpath(".//w:fldChar|.//w:fldSimple|.//w:hyperlink|ancestor::w:sdt")
                or "".join(r.text for r in p.runs) != text
            ):
                problems.append(
                    f"{loc} existing field, link or complex content | {compact(text)}"
                )
            plan[loc] = (p, edits)
    if not caps:
        problems.append(
            "No standard captions found. Expected Figure 1: Title or Table 1: Title."
        )
    for loc, phrase, _, keys in refs:
        for key in keys:
            if key not in caps:
                problems.append(f"{loc} missing {key[0]} {key[1]} for {phrase}")
    return caps, refs, plan


def build(doc, caps, plan):
    before = {loc: p.text for loc, p in paragraphs(doc)}
    expected = {}
    for loc, (p, edits) in plan.items():
        expected[loc] = []
        for start, end, target, kind, ident in sorted(edits, reverse=True):
            name = target if kind else caps[target][2]
            try:
                replace_number(p, start, end, name, kind, ident)
            except ValueError as exc:
                raise ValueError(f"{loc} {exc}") from exc
            expected[loc].insert(0, ("SEQ", kind) if kind else ("REF", name))
    buf = BytesIO()
    doc.save(buf)
    copy = Document(BytesIO(buf.getvalue()))
    after = dict(paragraphs(copy))
    check(
        before == {loc: p.text for loc, p in after.items()},
        "Visible paragraph text changed",
    )
    for loc, fields in expected.items():
        node = after[loc]._p
        actual = [tuple(c.split()[:2]) for c in node.xpath("./w:r/w:instrText/text()")]
        check(actual == fields, f"{loc} field verification failed")
    for (kind, n), (loc, _, name) in caps.items():
        marks = after[loc]._p.xpath(f'./w:bookmarkStart[@w:name="{name}"]')
        check(len(marks) == 1, f"{loc} missing bookmark {name}")
        mark = marks[0]
        span = list(mark.itersiblings())[:6]
        check(
            len(span) == 6
            and span[-1].tag == qn("w:bookmarkEnd")
            and span[-1].get(qn("w:id")) == mark.get(qn("w:id"))
            and span[1].xpath("./w:instrText/text()")[0].split()[:2] == ["SEQ", kind]
            and span[3].xpath("./w:t/text()") == [str(n)],
            f"{loc} invalid bookmark {name}",
        )
    return buf.getvalue()


def convert(src):
    src = src.resolve()
    check(
        src.is_file() and src.suffix.lower() == ".docx",
        "Provide an existing .docx file",
    )
    i = 1
    while True:
        base = src.stem + "_DYNAMIC" + (f"_{i}" if i > 1 else "")
        out = src.with_name(base + ".docx")
        audit = src.with_name(base + "_audit.txt")
        if not out.exists() and not audit.exists():
            break
        i += 1
    doc = Document(str(src))
    problems, notes = [], []
    caps, refs, plan = analyze(doc, problems, notes)
    uses = Counter(key for _, _, _, keys in refs for key in keys)
    for key, (loc, text, _) in caps.items():
        if not uses[key]:
            notes.append(f"{loc} no explicit reference found | {text}")
    if not problems:
        try:
            data = build(doc, caps, plan)
            with out.open("xb") as stream:
                stream.write(data)
        except (ValueError, OSError) as exc:
            problems.append(str(exc))
    counts = Counter(k for k, n in caps)
    lines = [
        "WORD CAPTION AND REFERENCE AUDIT",
        str(src),
        "STOPPED | No verified copy" if problems else f"VERIFIED | {out.name}",
        f"{counts['Figure']} figures | {counts['Table']} tables | {len(refs)} reference phrases | {sum(uses.values())} explicit reference numbers",
        "",
        "CHECK FIRST",
        *(problems + notes or ["No issues detected."]),
    ]
    if not problems:
        lines += [
            "Saved copy reopened. Paragraph text, SEQ and REF codes and target bookmarks checked."
        ]
    lines += ["", "CAPTIONS | location, bookmark, explicit references, caption"]
    for key, (loc, text, name) in caps.items():
        lines.append(f"{loc} | {name} | {uses[key]} | {text}")
    lines += ["", "REFERENCE MAP | phrase, surrounding text, destination"]
    for i, (loc, phrase, text, keys) in enumerate(refs, 1):
        lines.extend(["", f"{i}. {loc} | {compact(phrase)}", f"   {text}"])
        for key in keys:
            dest, title, name = caps.get(key, ("-", f"MISSING {key[0]} {key[1]}", "-"))
            lines.append(f"   -> {dest} | {name} | {title}")
    lines += [
        "",
        "Scope covers main body and table paragraphs in document order.",
        "Headers, footers, notes and text boxes are excluded. Ranges link printed endpoints only.",
        "Check destinations and layout in Word. Press Ctrl+A then F9 twice and check for field errors.",
    ]
    with audit.open("x", encoding="utf-8-sig") as stream:
        stream.write("\n".join(lines) + "\n")
    print(lines[2], lines[3], f"Audit: {audit}", sep="\n")
    if problems:
        raise ValueError(problems[0])
    return out, audit


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?")
    args = parser.parse_args()
    try:
        convert(
            Path((args.source or input("Path to Word document: ")).strip().strip('"'))
        )
    except (ValueError, OSError) as error:
        parser.exit(2, f"STOPPED: {error}\n")
