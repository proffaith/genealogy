"""Faith Family Chart Maker — desktop GUI.

Pipeline:
  1. Choose a Word .docx
  2. Pick a chapter
  3. Read the chapter via Claude (extract people + relationships to JSON)
  4. Review the people list
  5. Pick a subject and generation count
  6. Render a PNG/PDF pedigree chart to the same folder as the Word doc

Designed for an elderly non-technical user on Windows 11. Single window,
sequential steps, big buttons, plain language, no terminals.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import traceback
from pathlib import Path
from tkinter import Tk, ttk, filedialog, messagebox, StringVar, IntVar, END
from tkinter import scrolledtext

import config
import extract
import render
from schema import FamilyData


APP_TITLE = "Faith Family Chart Maker"


def open_in_explorer(path: Path) -> None:
    """Open a file or folder in the OS's native file viewer."""
    if sys.platform == "win32":
        os.startfile(str(path))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.run(["open", str(path)], check=False)
    else:
        subprocess.run(["xdg-open", str(path)], check=False)


class ChartMakerApp:
    def __init__(self, root: Tk) -> None:
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("780x720")

        # State
        self.doc_path: Path | None = None
        self.doc_text: str = ""
        self.chapters: list[dict] = []
        self.family: FamilyData | None = None

        # Variables for widgets
        self.var_doc_label = StringVar(value="No file chosen yet.")
        self.var_chapter = StringVar()
        self.var_subject = StringVar()
        self.var_generations = IntVar(value=5)
        self.var_status = StringVar(value="Ready.")

        self._build_ui()
        self._sync_step_enablement()

    # ----- UI construction -----

    def _build_ui(self) -> None:
        # Style
        style = ttk.Style()
        try:
            style.theme_use("vista" if sys.platform == "win32" else "clam")
        except Exception:
            pass
        style.configure("Step.TLabel", font=("Segoe UI", 11, "bold"))
        style.configure("Title.TLabel", font=("Segoe UI", 16, "bold"))
        style.configure("Big.TButton", font=("Segoe UI", 11), padding=6)

        outer = ttk.Frame(self.root, padding=14)
        outer.pack(fill="both", expand=True)

        # Title bar with Settings link
        header = ttk.Frame(outer)
        header.pack(fill="x", pady=(0, 8))
        ttk.Label(header, text=APP_TITLE, style="Title.TLabel").pack(side="left")
        ttk.Button(
            header, text="Settings…", command=self.open_settings
        ).pack(side="right")

        ttk.Separator(outer).pack(fill="x", pady=(0, 10))

        # Step 1: choose document
        step1 = ttk.LabelFrame(outer, text="Step 1 — Choose a Word document", padding=10)
        step1.pack(fill="x", pady=4)
        ttk.Button(
            step1, text="Browse for .docx…", style="Big.TButton",
            command=self.choose_document,
        ).pack(side="left")
        ttk.Label(step1, textvariable=self.var_doc_label).pack(side="left", padx=10)

        # Step 2: chapter dropdown
        step2 = ttk.LabelFrame(outer, text="Step 2 — Pick a chapter", padding=10)
        step2.pack(fill="x", pady=4)
        self.chapter_combo = ttk.Combobox(
            step2, textvariable=self.var_chapter, state="disabled", width=60,
        )
        self.chapter_combo.pack(side="left", fill="x", expand=True)
        self.read_button = ttk.Button(
            step2, text="Read this chapter", style="Big.TButton",
            state="disabled", command=self.read_chapter,
        )
        self.read_button.pack(side="left", padx=8)

        # Step 3: review
        step3 = ttk.LabelFrame(outer, text="Step 3 — Review the people found", padding=10)
        step3.pack(fill="both", expand=True, pady=4)
        self.summary_label = ttk.Label(step3, text="(Read a chapter first.)")
        self.summary_label.pack(anchor="w")
        self.people_text = scrolledtext.ScrolledText(
            step3, height=10, font=("Segoe UI", 10), wrap="word",
        )
        self.people_text.pack(fill="both", expand=True, pady=(4, 0))
        self.people_text.configure(state="disabled")

        # Step 4: chart
        step4 = ttk.LabelFrame(outer, text="Step 4 — Make a chart", padding=10)
        step4.pack(fill="x", pady=4)

        line1 = ttk.Frame(step4)
        line1.pack(fill="x", pady=2)
        ttk.Label(line1, text="Chart subject:").pack(side="left")
        self.subject_combo = ttk.Combobox(
            line1, textvariable=self.var_subject, state="disabled", width=50,
        )
        self.subject_combo.pack(side="left", padx=8, fill="x", expand=True)

        line2 = ttk.Frame(step4)
        line2.pack(fill="x", pady=2)
        ttk.Label(line2, text="Generations:").pack(side="left")
        ttk.Radiobutton(line2, text="4", variable=self.var_generations, value=4).pack(side="left", padx=4)
        ttk.Radiobutton(line2, text="5", variable=self.var_generations, value=5).pack(side="left", padx=4)
        self.generate_button = ttk.Button(
            line2, text="Generate chart", style="Big.TButton",
            state="disabled", command=self.generate_chart,
        )
        self.generate_button.pack(side="right")

        # Status bar
        ttk.Separator(outer).pack(fill="x", pady=(8, 4))
        ttk.Label(outer, textvariable=self.var_status, foreground="#555").pack(anchor="w")

    def _sync_step_enablement(self) -> None:
        # Step 2
        if self.chapters:
            self.chapter_combo.configure(state="readonly")
            self.read_button.configure(state="normal")
        else:
            self.chapter_combo.configure(state="disabled")
            self.read_button.configure(state="disabled")

        # Step 4
        if self.family and self.family.people:
            self.subject_combo.configure(state="readonly")
            self.generate_button.configure(state="normal")
        else:
            self.subject_combo.configure(state="disabled")
            self.generate_button.configure(state="disabled")

    # ----- Actions -----

    def choose_document(self) -> None:
        path = filedialog.askopenfilename(
            title="Choose a Word document",
            filetypes=[("Word document (.docx)", "*.docx"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            self.doc_path = Path(path)
            self.doc_text = extract.read_docx(self.doc_path)
            self.chapters = extract.detect_chapters(self.doc_text)
        except Exception as e:
            self._show_error("Could not read the document", e)
            return

        self.var_doc_label.set(self.doc_path.name)
        headings = [c["heading"] for c in self.chapters]
        self.chapter_combo["values"] = headings
        if headings:
            self.var_chapter.set(headings[0])
        self.var_status.set(f"Found {len(headings)} section(s).")
        # Clear downstream state
        self.family = None
        self._refresh_people_view()
        self._sync_step_enablement()

    def read_chapter(self) -> None:
        if not self.chapters:
            return
        api_key = config.get_api_key()
        if not api_key:
            messagebox.showinfo(
                APP_TITLE,
                "Please add your Anthropic API key first (Settings… in the top right).",
            )
            return

        heading = self.var_chapter.get()
        chapter = next((c for c in self.chapters if c["heading"] == heading), None)
        if not chapter:
            return
        chapter_text = extract.extract_chapter_text(self.doc_text, chapter)

        self.var_status.set("Reading the chapter… (this takes 10–30 seconds)")
        self.read_button.configure(state="disabled")
        self.subject_combo.configure(state="disabled")
        self.generate_button.configure(state="disabled")

        def worker():
            try:
                fam = extract.extract_family(chapter_text, api_key)
            except Exception as e:
                self.root.after(0, lambda: self._show_error("The chapter could not be read", e))
                self.root.after(0, lambda: self.var_status.set("Ready."))
                self.root.after(0, self._sync_step_enablement)
                return
            self.root.after(0, lambda: self._on_extraction_done(fam))

        threading.Thread(target=worker, daemon=True).start()

    def _on_extraction_done(self, family: FamilyData) -> None:
        self.family = family
        self._refresh_people_view()
        # Populate subject dropdown with all named people
        names = sorted(p.name for p in family.people)
        self.subject_combo["values"] = names
        if names:
            self.var_subject.set(names[0])
        self.var_status.set(f"Found {len(family.people)} people. Review the list and pick a chart subject.")
        self._sync_step_enablement()

    def _refresh_people_view(self) -> None:
        self.people_text.configure(state="normal")
        self.people_text.delete("1.0", END)
        if not self.family:
            self.summary_label.configure(text="(Read a chapter first.)")
        else:
            self.summary_label.configure(text=self.family.summary or "")
            for p in self.family.people:
                bits = [p.name]
                dates = ""
                if p.birth_year and p.death_year:
                    dates = f"({p.birth_year}–{p.death_year})"
                elif p.birth_year:
                    dates = f"(b. {p.birth_year})"
                elif p.death_year:
                    dates = f"(d. {p.death_year})"
                if dates:
                    bits.append(dates)
                if p.birth_place:
                    bits.append(f"of {p.birth_place}")
                self.people_text.insert(END, " ".join(bits) + "\n")
        self.people_text.configure(state="disabled")

    def generate_chart(self) -> None:
        if not self.family or not self.doc_path:
            return
        subject_name = self.var_subject.get()
        subject = next(
            (p for p in self.family.people if p.name == subject_name), None
        )
        if not subject:
            messagebox.showerror(APP_TITLE, "Could not find that person in the list.")
            return

        gens = self.var_generations.get()
        out_dir = self.doc_path.parent
        safe_name = "".join(c if c.isalnum() else "_" for c in subject.name).strip("_")
        outfile_base = out_dir / f"Pedigree_{safe_name}_{gens}gen"

        self.var_status.set("Drawing the chart…")
        self.generate_button.configure(state="disabled")
        try:
            png, pdf = render.render_pedigree(
                family=self.family,
                subject_id=subject.id,
                num_generations=gens,
                title=f"Pedigree Chart — {subject.name}",
                subtitle=f"{gens} generations of direct ancestors",
                footer=(
                    f"Generated from “{self.doc_path.name}” by Faith Family Chart Maker."
                ),
                outfile_base=outfile_base,
            )
        except Exception as e:
            self._show_error("Could not draw the chart", e)
            self.var_status.set("Ready.")
            self._sync_step_enablement()
            return

        self.var_status.set(f"Saved {png.name} next to your Word document.")
        self._sync_step_enablement()

        if messagebox.askyesno(
            APP_TITLE,
            f"Chart saved as:\n\n{png.name}\n\n"
            f"in the folder:\n{png.parent}\n\nOpen it now?",
        ):
            open_in_explorer(png)

    # ----- Settings -----

    def open_settings(self) -> None:
        win = ttk.Frame(self.root)
        # Modal-ish dialog using Toplevel
        from tkinter import Toplevel
        top = Toplevel(self.root)
        top.title("Settings — " + APP_TITLE)
        top.geometry("520x230")
        top.transient(self.root)
        top.grab_set()

        frm = ttk.Frame(top, padding=14)
        frm.pack(fill="both", expand=True)

        ttk.Label(
            frm,
            text="Anthropic API key",
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            frm,
            text="This is needed to read the chapters. Get one at console.anthropic.com.",
            foreground="#555",
        ).pack(anchor="w", pady=(0, 6))

        key_var = StringVar(value=config.get_api_key() or "")
        entry = ttk.Entry(frm, textvariable=key_var, show="•", width=60)
        entry.pack(fill="x", pady=4)

        show_var = StringVar(value="•")

        def toggle_show():
            new = "" if show_var.get() == "•" else "•"
            entry.configure(show=new)
            show_var.set(new)

        ttk.Button(frm, text="Show / hide", command=toggle_show).pack(anchor="w", pady=2)

        msg = StringVar(value="")
        ttk.Label(frm, textvariable=msg, foreground="#076").pack(anchor="w", pady=(8, 0))

        def save():
            config.set_api_key(key_var.get())
            msg.set("Saved.")
            top.after(700, top.destroy)

        bar = ttk.Frame(frm)
        bar.pack(fill="x", side="bottom", pady=(10, 0))
        ttk.Button(bar, text="Cancel", command=top.destroy).pack(side="right")
        ttk.Button(bar, text="Save", command=save).pack(side="right", padx=6)

    # ----- Error display -----

    def _show_error(self, title: str, err: Exception) -> None:
        # User-friendly message + technical detail tucked away
        detail = "".join(traceback.format_exception_only(type(err), err)).strip()
        messagebox.showerror(
            APP_TITLE,
            f"{title}.\n\nDetails: {detail}\n\n"
            "If this keeps happening, please send Tim a screenshot.",
        )


def main() -> None:
    root = Tk()
    ChartMakerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
