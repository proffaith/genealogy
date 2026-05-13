"""Render a pedigree (ancestor) chart from a FamilyData + chosen subject.

Lays out a classical 4- or 5-generation pedigree chart:
- Subject at the left, in column 1
- Father drawn above, mother below; each generation doubles to the right
- Ahnentafel position numbers in each box
- Empty boxes for ancestors not found in the data

Outputs PNG and PDF in the chosen output directory.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Optional

# Force the non-interactive "Agg" backend BEFORE pyplot is imported.
# Two reasons:
#   1. We only render to PNG/PDF files; we never display plots on screen.
#   2. PyInstaller's static analysis can't always detect matplotlib's
#      dynamically-loaded backend modules, so being explicit avoids
#      "No module named matplotlib.backends.backend_*" at runtime.
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

from schema import FamilyData, Person  # noqa: E402


# ---- Aesthetics ----
INK = "#1a1a1a"
ACCENT = "#5a3a1a"
SUBTLE = "#8a6a3a"
EMPTY_INK = "#b8a98c"
LINE_COLOR = "#8a6a3a"
BG = "white"
BOX_FILL = "#faf6ef"
BOX_EDGE = "#8a6a3a"
EMPTY_FILL = "#f4efe5"
EMPTY_EDGE = "#d0c0a0"


def _parents_of(family: FamilyData, child_id: str) -> tuple[Optional[Person], Optional[Person]]:
    """Return (father, mother) for a given child id.

    Father = husband side; mother = wife side. Falls back to other heuristics
    (maiden name presence) when no marriage record links the parents.
    """
    parent_ids = [pc.parent for pc in family.parent_child if pc.child == child_id]
    if not parent_ids:
        return None, None

    fathers: list[str] = []
    mothers: list[str] = []
    unclassified: list[str] = []
    for pid in parent_ids:
        is_husband = any(m.husband == pid for m in family.marriages)
        is_wife = any(m.wife == pid for m in family.marriages)
        if is_husband and not is_wife:
            fathers.append(pid)
        elif is_wife and not is_husband:
            mothers.append(pid)
        else:
            unclassified.append(pid)

    # Use maiden_name as a tiebreaker for unclassified
    for pid in unclassified:
        p = family.person_by_id(pid)
        if p and p.maiden_name:
            mothers.append(pid)
        else:
            fathers.append(pid)

    # If multiple of each, prefer a husband/wife pair that is married
    if len(fathers) > 1 or len(mothers) > 1:
        for m in family.marriages:
            if m.husband in fathers and m.wife in mothers:
                return family.person_by_id(m.husband), family.person_by_id(m.wife)

    father = family.person_by_id(fathers[0]) if fathers else None
    mother = family.person_by_id(mothers[0]) if mothers else None
    return father, mother


def _build_ahnentafel(
    family: FamilyData, subject_id: str, num_generations: int
) -> dict[int, Optional[Person]]:
    """Walk parents upward from the subject and fill an Ahnentafel dict."""
    ahnen: dict[int, Optional[Person]] = {1: family.person_by_id(subject_id)}
    if ahnen[1] is None:
        raise ValueError(f"Subject id {subject_id!r} not found in family data")

    last_internal = 2 ** (num_generations - 1) - 1
    for pos in range(1, last_internal + 1):
        person = ahnen.get(pos)
        if person is None:
            continue
        father, mother = _parents_of(family, person.id)
        ahnen[2 * pos] = father
        ahnen[2 * pos + 1] = mother
    return ahnen


def _format_dates(p: Person) -> str:
    if p.birth_year and p.death_year:
        return f"{p.birth_year} – {p.death_year}"
    if p.birth_year:
        return f"b. {p.birth_year}"
    if p.death_year:
        return f"d. {p.death_year}"
    return ""


def _format_place(p: Person) -> str:
    if p.birth_place and p.death_place and p.birth_place != p.death_place:
        return f"{p.birth_place} → {p.death_place}"
    return p.birth_place or p.death_place or ""


def render_pedigree(
    family: FamilyData,
    subject_id: str,
    num_generations: int,
    title: str,
    subtitle: str,
    footer: str,
    outfile_base: str | Path,
    continuation: Optional[dict[int, str]] = None,
) -> tuple[Path, Path]:
    """Render a single pedigree chart. Returns (png_path, pdf_path)."""
    if num_generations not in (4, 5):
        raise ValueError("num_generations must be 4 or 5")

    ahnen = _build_ahnentafel(family, subject_id, num_generations)

    fig_w = 22 if num_generations == 5 else 18
    fig_h = 14 if num_generations == 5 else 11

    fig, ax = plt.subplots(figsize=(fig_w, fig_h))
    ax.set_xlim(0, fig_w)
    ax.set_ylim(0, fig_h)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.patch.set_facecolor(BG)

    title_area = 1.6
    footer_area = 0.7
    chart_top = fig_h - title_area
    chart_bot = footer_area
    chart_h = chart_top - chart_bot

    chart_w = fig_w - 0.5
    col_w = chart_w / num_generations
    col_xs = [0.25 + col_w * (c + 0.5) for c in range(num_generations)]
    box_w = col_w * 0.86
    box_h_by_col = (
        [0.95, 0.90, 0.85, 0.78, 0.66]
        if num_generations == 5
        else [0.9, 0.85, 0.80, 0.70]
    )

    def y_for(position: int) -> float:
        c = int(math.log2(position))
        n_in_col = 2 ** c
        idx = position - n_in_col
        band_h = chart_h / n_in_col
        return chart_top - (idx + 0.5) * band_h

    def draw_box(position: int) -> None:
        person = ahnen.get(position)
        c = int(math.log2(position))
        x_c = col_xs[c]
        y_c = y_for(position)
        bw = box_w
        bh = box_h_by_col[c]

        is_empty = person is None
        fill = EMPTY_FILL if is_empty else BOX_FILL
        edge = EMPTY_EDGE if is_empty else BOX_EDGE
        lw = 0.7 if is_empty else 1.3

        box = FancyBboxPatch(
            (x_c - bw / 2, y_c - bh / 2), bw, bh,
            boxstyle="round,pad=0.03,rounding_size=0.08",
            linewidth=lw, edgecolor=edge, facecolor=fill,
        )
        ax.add_patch(box)

        # Ahnentafel position number, top-left corner
        ax.text(
            x_c - bw / 2 + 0.10, y_c + bh / 2 - 0.10,
            f"{position}", ha="left", va="top",
            fontsize=8, color=SUBTLE, fontweight="bold",
        )

        compact = c == num_generations - 1

        if person is not None:
            name_fs = 10 if compact else 12
            dates_fs = 8 if compact else 9.5
            place_fs = 7.5 if compact else 9

            ax.text(
                x_c, y_c + bh * 0.25,
                person.name, ha="center", va="center",
                fontsize=name_fs, fontweight="bold", color=INK, family="serif",
            )
            dates = _format_dates(person)
            if dates:
                ax.text(
                    x_c, y_c - bh * 0.02,
                    dates, ha="center", va="center",
                    fontsize=dates_fs, color=INK, family="serif",
                )
            place = _format_place(person)
            if place:
                ax.text(
                    x_c, y_c - bh * 0.27,
                    place, ha="center", va="center",
                    fontsize=place_fs, color="#555", style="italic", family="serif",
                )
        else:
            ax.text(
                x_c, y_c, "—", ha="center", va="center",
                fontsize=12, color=EMPTY_INK,
            )

        if continuation and position in continuation:
            ax.text(
                x_c + bw / 2 + 0.12, y_c,
                continuation[position],
                ha="left", va="center",
                fontsize=10, fontweight="bold",
                color=ACCENT, family="serif",
            )

    def draw_connector(child_pos: int) -> None:
        c_child = int(math.log2(child_pos))
        if c_child >= num_generations - 1:
            return
        father_pos = 2 * child_pos
        mother_pos = 2 * child_pos + 1
        x_child = col_xs[c_child] + box_w / 2
        x_parent = col_xs[c_child + 1] - box_w / 2
        x_fork = (x_child + x_parent) / 2
        y_child = y_for(child_pos)
        y_f = y_for(father_pos)
        y_m = y_for(mother_pos)
        ax.plot([x_child, x_fork], [y_child, y_child], color=LINE_COLOR, lw=1.0)
        ax.plot([x_fork, x_fork], [y_f, y_m], color=LINE_COLOR, lw=1.0)
        ax.plot([x_fork, x_parent], [y_f, y_f], color=LINE_COLOR, lw=1.0)
        ax.plot([x_fork, x_parent], [y_m, y_m], color=LINE_COLOR, lw=1.0)

    # Title block
    ax.text(
        fig_w / 2, fig_h - 0.6,
        title,
        ha="center", va="center",
        fontsize=26, fontweight="bold", color=INK, family="serif",
    )
    ax.text(
        fig_w / 2, fig_h - 1.15,
        subtitle,
        ha="center", va="center",
        fontsize=13, style="italic", color=ACCENT, family="serif",
    )

    last_pos = 2 ** num_generations - 1
    last_internal = 2 ** (num_generations - 1) - 1
    for pos in range(1, last_pos + 1):
        draw_box(pos)
    for pos in range(1, last_internal + 1):
        draw_connector(pos)

    ax.text(
        fig_w / 2, 0.3,
        footer,
        ha="center", va="center",
        fontsize=9, color="#555", style="italic", family="serif",
    )

    base = Path(outfile_base)
    png_path = base.with_suffix(".png")
    pdf_path = base.with_suffix(".pdf")
    plt.savefig(pdf_path, bbox_inches="tight", facecolor=BG)
    plt.savefig(png_path, dpi=200, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    return png_path, pdf_path
