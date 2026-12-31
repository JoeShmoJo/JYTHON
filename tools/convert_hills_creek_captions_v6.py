"""Run beside docx_caption_reference_audit.py using the original, unconverted DOCX."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
from io import BytesIO
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
import docx_caption_reference_audit as audit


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
                        slices.append((run, child, max(0,start-cursor), min(len(text),end-cursor)))
                else:
                    probe = element("r")
                    probe.append(deepcopy(child))
                    text = probe.text
                cursor += len(text)
            check(cursor == stop, "Cannot map run to visible text")
        pos = stop
    check(slices, "No editable number")
    first, anchor, left, right = slices[0]
    number = "".join(t.text[a:b] for _,t,a,b in slices)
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
    for tag, value in [("fldChar","begin"),("instrText",code),("fldChar","separate"),
                       ("t",number),("fldChar","end")]:
        node = styled()
        if tag == "fldChar":
            node.append(element(tag, fldCharType=value))
        else:
            child = element(tag)
            child.set(qn("xml:space"),"preserve")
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


def convert(src, catalog, out):
    approved = json.loads(catalog.read_text(encoding="utf-8-sig"))
    raw = src.read_bytes()
    current = audit.audit(BytesIOWithName(raw, src.name))
    for group in ("captions","references"):
        if current[group] != approved[group]:
            for item in approved[group] if group == "references" else sum(approved[group].values(), []):
                actual = current[group] if group == "references" else current[group][item["kind"]]
                if item not in actual:
                    candidates = [x for x in actual if x["paragraph_index"] == item["paragraph_index"]]
                    raise ValueError(f"{group} changed. Catalog {item!r}. Current {candidates!r}")
            raise ValueError(f"New or reordered {group}. Re-audit the source.")
    summary = current["summary"]
    check(not summary["duplicate_caption_numbers"] and not summary["references_for_manual_review"],
          f"Resolve duplicate captions or unknown references first: {summary}")
    doc = Document(BytesIO(raw))
    root = doc.element
    check(not root.xpath(".//w:ins|.//w:del|.//w:moveFrom|.//w:moveTo"), "Review tracked changes first")
    bookmarks = root.xpath(".//w:bookmarkStart")
    names = {n.get(qn("w:name"),"").lower() for n in bookmarks}
    ident = max([int(n.get(qn("w:id"))) for n in bookmarks]+[0])
    plan = []
    seen = set()
    seq = {"Figure":0,"Table":0}
    phrases = 0
    for loc, _, p in audit.iter_document_paragraphs(doc):
        text = p.text
        offset = len(text)-len(text.lstrip())
        match = audit.CAPTION_RE.match(text.strip())
        edits = []
        if match:
            kind = audit.canonical_kind(match[1])
            n = int(match[2])
            seq[kind] += 1
            check(n == seq[kind], f"{loc}: expected {kind} {seq[kind]}, found {text!r}")
            name = audit.make_stable_id(kind,n)
            check(name.lower() not in names, f"Existing bookmark {name}")
            ident += 1
            edits.append((offset+match.start(2),offset+match.end(2),name,kind,ident))
        else:
            for kind, pattern in audit.REFERENCE_RES.items():
                for ref in pattern.finditer(text.strip()):
                    phrases += 1
                    for digit in re.finditer(r"\d+",ref[0]):
                        base = offset + ref.start()
                        name = audit.make_stable_id(kind,int(digit[0]))
                        edits.append((base+digit.start(),base+digit.end(),name,None,None))
        if not edits:
            continue
        check(p._p not in seen, f"{loc}: repeated merged cell")
        seen.add(p._p)
        check(not p._p.xpath(".//w:fldChar|.//w:fldSimple|.//w:hyperlink")
              and "".join(r.text for r in p.runs)==text, f"{loc}: existing field, link or complex text: {text!r}")
        plan.append((loc,p,text,edits))
    check(phrases == len(approved["references"]), "Reference count mismatch")
    targets = {e[2] for _,_,_,edits in plan for e in edits if e[3]}
    for loc,p,text,edits in plan:
        for edit in sorted(edits, reverse=True):
            check(edit[2] in targets, f"{loc}: missing {edit[2]}")
            try:
                replace_number(p,*edit)
            except ValueError as exc:
                raise ValueError(f"{loc}: {exc} in {text!r}") from exc
        check(p.text == text, f"{loc}: visible text changed")
    buffer = BytesIO()
    doc.save(buffer)
    reopened = Document(BytesIO(buffer.getvalue()))
    check([p.text for _,_,p in audit.iter_document_paragraphs(reopened)] ==
          [p.text for _,_,p in audit.iter_document_paragraphs(Document(BytesIO(raw)))],
          "Saved text differs from original")
    print(seq, phrases, "reference phrases validated")
    if out:
        with out.open("xb") as stream:
            stream.write(buffer.getvalue())
        print("Created",out)


class BytesIOWithName(BytesIO):
    def __init__(self, data, name):
        super().__init__(data)
        self.name = name


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parser.add_argument("--write",action="store_true")
    args = parser.parse_args()
    src = args.source
    try:
        convert(src,src.with_name(src.stem+"_caption_reference_catalog.json"),
                src.with_name(src.stem+"_DYNAMIC_V6.docx") if args.write else None)
    except (ValueError,OSError) as error:
        parser.exit(2,f"STOPPED: {error}\n")
