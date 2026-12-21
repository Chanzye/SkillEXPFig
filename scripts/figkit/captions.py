"""Structured figure titles, publication captions, LaTeX snippets, bilingual review sheets, and verification."""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Mapping, Sequence

PLACEHOLDER_RE = re.compile(r"\b(?:todo|tbd|fixme|placeholder|lorem\s+ipsum|insert\s+caption)\b", re.I)
LABEL_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.:-]*$")


def escape_latex_text(text: str) -> str:
    """Escape bare `%` and `&` in prose while preserving existing escapes and `$...$` math spans."""
    parts = re.split(r"(\$.*?\$)", str(text))
    out: list[str] = []
    for idx, seg in enumerate(parts):
        if idx % 2 == 1:
            # Inside inline math `$...$`: only escape bare `%`
            seg = re.sub(r"(?<!\\)%", r"\\%", seg)
            out.append(seg)
        else:
            seg = re.sub(r"(?<!\\)%", r"\\%", seg)
            seg = re.sub(r"(?<!\\)&", r"\\&", seg)
            out.append(seg)
    return "".join(out)


def _strip_end_punct(text: str) -> str:
    return str(text).strip().rstrip(".。")


def _word_count(text: str) -> int:
    # Count Latin words or CJK characters reasonably
    s = str(text).strip()
    latin = re.findall(r"[A-Za-z0-9]+(?:[-./'][A-Za-z0-9]+)*", s)
    cjk = re.findall(r"[\u4e00-\u9fff]", s)
    return len(latin) + len(cjk)


def _balanced_braces(text: str) -> bool:
    depth = 0
    escaped = False
    for ch in text:
        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


@dataclass(frozen=True)
class FigureCaption:
    """Publication-grade figure title + caption bundle with LaTeX label and optional Chinese review copy."""
    figure: str
    title: str
    caption: str
    label: str = ""
    title_zh: str = ""
    caption_zh: str = ""
    panel_titles: dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        fig = str(self.figure).strip()
        if fig.endswith((".svg", ".pdf", ".png", ".tex", ".txt", ".json")):
            fig = Path(fig).stem
        if not fig:
            raise ValueError("Figure stem cannot be empty")
        title = " ".join(str(self.title).strip().split())
        cap = " ".join(str(self.caption).strip().split())
        lbl = str(self.label).strip() or f"fig:{fig}"
        if not lbl.startswith("fig:"):
            lbl = f"fig:{lbl}"
        object.__setattr__(self, "figure", fig)
        object.__setattr__(self, "title", title)
        object.__setattr__(self, "caption", cap)
        object.__setattr__(self, "label", lbl)
        object.__setattr__(self, "title_zh", " ".join(str(self.title_zh).strip().split()))
        object.__setattr__(self, "caption_zh", " ".join(str(self.caption_zh).strip().split()))
        object.__setattr__(self, "panel_titles", dict(self.panel_titles or {}))

    def validate(self) -> list[str]:
        """Return a list of validation errors (empty list means valid)."""
        errs: list[str] = []
        t_words = _word_count(self.title)
        c_words = _word_count(self.caption)
        if not self.title or t_words < 2:
            errs.append(f"{self.figure}: title is missing or too short (need >=2 words declarative title).")
        elif t_words > 28:
            errs.append(f"{self.figure}: title is overly long ({t_words} words > 28); keep lead-in title concise.")
        if not self.caption or c_words < 15:
            errs.append(
                f"{self.figure}: caption body is too short ({c_words} words < 15); explain visual encoding, "
                "key quantitative findings/counterexamples, and scope/denominators."
            )
        for field_name, val in (("title", self.title), ("caption", self.caption),
                                ("title_zh", self.title_zh), ("caption_zh", self.caption_zh)):
            if val and PLACEHOLDER_RE.search(val):
                errs.append(f"{self.figure}: {field_name} contains placeholder text.")
        if not LABEL_RE.fullmatch(self.label):
            errs.append(f"{self.figure}: invalid LaTeX label '{self.label}'.")
        tex = self.to_latex()
        if not _balanced_braces(tex):
            errs.append(f"{self.figure}: unbalanced LaTeX braces in generated caption.")
        return errs

    def to_latex(self) -> str:
        """Render drop-in LaTeX `\\caption{\\textbf{Title.} Body}` + `\\label{...}` snippet."""
        t_clean = escape_latex_text(_strip_end_punct(self.title))
        c_clean = escape_latex_text(self.caption)
        if c_clean and c_clean[-1] not in ".!?。！？":
            c_clean += "."
        return f"\\caption{{\\textbf{{{t_clean}.}} {c_clean}}}\n\\label{{{self.label}}}\n"

    def to_text(self) -> str:
        """Render clean plain-text title + caption for human review."""
        t_clean = _strip_end_punct(self.title) + "."
        c_clean = self.caption
        if c_clean and c_clean[-1] not in ".!?。！？":
            c_clean += "."
        lines = [t_clean, "", c_clean]
        if self.title_zh or self.caption_zh:
            lines.extend(["", f"中文标题：{self.title_zh}" if self.title_zh else "", self.caption_zh])
        return "\n".join(ln for ln in lines if ln is not None).strip() + "\n"

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "figure": self.figure,
            "label": self.label,
            "title": self.title,
            "caption": self.caption,
        }
        if self.title_zh:
            payload["title_zh"] = self.title_zh
        if self.caption_zh:
            payload["caption_zh"] = self.caption_zh
        if self.panel_titles:
            payload["panel_titles"] = dict(self.panel_titles)
        return payload

    def sha256(self) -> str:
        raw = json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()


def coerce_caption(item: FigureCaption | Mapping[str, Any], *, default_figure: str = "") -> FigureCaption:
    if isinstance(item, FigureCaption):
        return item
    if isinstance(item, Mapping):
        fig = str(item.get("figure") or default_figure).strip()
        return FigureCaption(
            figure=fig,
            title=str(item.get("title", "")),
            caption=str(item.get("caption", "")),
            label=str(item.get("label", "")),
            title_zh=str(item.get("title_zh", "")),
            caption_zh=str(item.get("caption_zh", "")),
            panel_titles=dict(item.get("panel_titles") or {}),
        )
    raise TypeError(f"Expected FigureCaption or mapping, got {type(item).__name__}")


def write_caption(
    caption: FigureCaption | Mapping[str, Any],
    captions_dir: str | Path,
    *,
    strict: bool = True,
) -> dict[str, Path]:
    """Validate and write `<fig>.json`, `<fig>.tex`, and `<fig>.txt` into `captions_dir`."""
    cap = coerce_caption(caption)
    if strict:
        errs = cap.validate()
        if errs:
            raise ValueError("; ".join(errs))
    out_dir = Path(captions_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    p_json = out_dir / f"{cap.figure}.json"
    p_tex = out_dir / f"{cap.figure}.tex"
    p_txt = out_dir / f"{cap.figure}.txt"
    doc = cap.to_dict()
    doc["sha256"] = cap.sha256()
    p_json.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    p_tex.write_text(cap.to_latex(), encoding="utf-8")
    p_txt.write_text(cap.to_text(), encoding="utf-8")
    return {"json": p_json, "tex": p_tex, "txt": p_txt}


def _parse_tex_caption(tex_path: Path, figure_stem: str) -> FigureCaption:
    raw = tex_path.read_text(encoding="utf-8")
    m_lbl = re.search(r"\\label\{([^}]+)\}", raw)
    label = m_lbl.group(1).strip() if m_lbl else f"fig:{figure_stem}"
    m_cap = re.search(r"\\caption\{(.*)\}", raw, flags=re.S)
    if not m_cap:
        raise ValueError(f"{tex_path.name}: missing \\caption{{...}}")
    inner = m_cap.group(1).strip()
    # Trim trailing label line if captured greedily
    if "\\label{" in inner:
        inner = inner.split("\\label{", 1)[0].rstrip()
        if inner.endswith("}"):
            inner = inner[:-1].rstrip()
    m_tb = re.match(r"\\textbf\{([^}]+)\}\s*(.*)", inner, flags=re.S)
    if m_tb:
        title = m_tb.group(1).strip()
        body = m_tb.group(2).strip()
    else:
        parts = re.split(r"(?<=[.!?])\s+", inner, maxsplit=1)
        title = parts[0].strip()
        body = parts[1].strip() if len(parts) > 1 else ""
    return FigureCaption(figure=figure_stem, title=title, caption=body, label=label)


def _parse_txt_caption(txt_path: Path, figure_stem: str) -> FigureCaption:
    raw = txt_path.read_text(encoding="utf-8").strip()
    if not raw:
        raise ValueError(f"{txt_path.name}: empty caption file")
    blocks = [b.strip() for b in re.split(r"\n\s*\n", raw) if b.strip()]
    if len(blocks) >= 2:
        title = blocks[0]
        body = " ".join(blocks[1:])
    else:
        # Split on first sentence or bold lead-in `**Title.** Body`
        m_md = re.match(r"\*\*([^*]+)\*\*\s*(.*)", raw, flags=re.S)
        if m_md:
            title, body = m_md.group(1).strip(), m_md.group(2).strip()
        else:
            parts = re.split(r"(?<=[.!?。！？])\s+", raw, maxsplit=1)
            title = parts[0].strip()
            body = parts[1].strip() if len(parts) > 1 else ""
    return FigureCaption(figure=figure_stem, title=title, caption=body)


def load_caption(captions_dir: str | Path, figure_stem: str) -> FigureCaption:
    """Load a FigureCaption from `<dir>/<stem>.json`, falling back to `.tex` or `.txt`."""
    d = Path(captions_dir)
    stem = Path(figure_stem).stem
    p_json = d / f"{stem}.json"
    if p_json.is_file():
        doc = json.loads(p_json.read_text(encoding="utf-8"))
        return coerce_caption(doc, default_figure=stem)
    p_tex = d / f"{stem}.tex"
    if p_tex.is_file():
        return _parse_tex_caption(p_tex, stem)
    p_txt = d / f"{stem}.txt"
    if p_txt.is_file():
        return _parse_txt_caption(p_txt, stem)
    raise FileNotFoundError(f"Missing caption for '{stem}' in {d} (expected {stem}.json, {stem}.tex, or {stem}.txt)")


def compile_captions(
    captions_dir: str | Path,
    figures: Sequence[str] | None = None,
    *,
    paper_title: str = "",
    out_tex: str | Path | None = None,
    out_md: str | Path | None = None,
) -> dict[str, Any]:
    """Bundle all figure captions in `captions_dir` into `all_captions.tex` and `captions_bilingual.md`."""
    d = Path(captions_dir)
    if not d.is_dir():
        raise FileNotFoundError(f"Captions directory not found: {d}")
    if figures:
        stems = [Path(f).stem for f in figures]
    else:
        found: set[str] = set()
        for ext in ("*.json", "*.tex", "*.txt"):
            for p in d.glob(ext):
                if p.name in ("all_captions.tex", "captions_bilingual.md"):
                    continue
                found.add(p.stem)
        stems = sorted(found)
    if not stems:
        raise ValueError(f"No figure captions found in {d}")

    caps = [load_caption(d, st) for st in stems]
    errors: list[str] = []
    seen_labels: dict[str, str] = {}
    for c in caps:
        errors.extend(c.validate())
        if c.label in seen_labels:
            errors.append(f"Duplicate LaTeX label '{c.label}' shared by {seen_labels[c.label]} and {c.figure}")
        seen_labels[c.label] = c.figure
    if errors:
        raise ValueError("; ".join(errors))

    tex_path = Path(out_tex) if out_tex else (d / "all_captions.tex")
    md_path = Path(out_md) if out_md else (d / "captions_bilingual.md")

    tex_lines = ["% Copy each caption and label into its corresponding figure environment.\n"]
    md_lines = [f"# {paper_title} — Figure Titles & Captions\n" if paper_title else "# Figure Titles & Captions\n"]
    md_lines.append("Figure numbers are assigned automatically by LaTeX (`\\label{fig:...}`).\n")

    for idx, c in enumerate(caps, 1):
        tex_lines.append(f"% {c.figure}.pdf\n{c.to_latex()}")
        zh_hdr = f" · {c.title_zh}" if c.title_zh else ""
        md_lines.append(f"## Figure {idx} — `{c.figure}`{zh_hdr}\n")
        md_lines.append(f"- Label: `{c.label}`\n")
        t_clean = _strip_end_punct(c.title) + "."
        c_clean = c.caption if c.caption.endswith((".", "!", "?")) else (c.caption + ".")
        md_lines.append(f"**{t_clean}** {c_clean}\n")
        if c.caption_zh:
            md_lines.append(f"{c.caption_zh}\n")

    tex_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    tex_path.write_text("\n".join(tex_lines), encoding="utf-8")
    md_path.write_text("\n".join(md_lines), encoding="utf-8")
    return {
        "ok": True,
        "n_captions": len(caps),
        "all_captions_tex": str(tex_path),
        "captions_bilingual_md": str(md_path),
        "figures": [c.figure for c in caps],
    }


def verify_captions(svgs: Sequence[Path], captions_dir: str | Path) -> dict[str, Any]:
    """Verify every figure in `svgs` has a valid title + caption with unique LaTeX labels."""
    d = Path(captions_dir)
    errors: list[str] = []
    loaded: dict[str, dict[str, Any]] = {}
    seen_labels: dict[str, str] = {}
    for p in svgs:
        stem = Path(p).stem
        try:
            cap = load_caption(d, stem)
        except Exception as exc:
            errors.append(f"{Path(p).name}: {exc}")
            continue
        errs = cap.validate()
        if errs:
            errors.extend(errs)
        if cap.label in seen_labels:
            errors.append(f"{Path(p).name}: duplicate LaTeX label '{cap.label}' (already used by {seen_labels[cap.label]})")
        seen_labels[cap.label] = stem
        loaded[stem] = {
            "label": cap.label,
            "title": cap.title,
            "caption": cap.caption,
            "has_zh": bool(cap.title_zh or cap.caption_zh),
            "tex_exists": (d / f"{stem}.tex").is_file(),
            "txt_exists": (d / f"{stem}.txt").is_file(),
            "json_exists": (d / f"{stem}.json").is_file(),
            "title_words": _word_count(cap.title),
            "caption_words": _word_count(cap.caption),
        }
    return {
        "ok": len(errors) == 0 and len(loaded) == len(svgs),
        "captions_dir": str(d),
        "checked": len(loaded),
        "total": len(svgs),
        "captions": loaded,
        "errors": errors,
    }
