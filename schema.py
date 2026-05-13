"""Data schema for extracted family genealogy.

A `FamilyData` is what the LLM returns and what the renderer consumes.

Structure:
- people: every person mentioned, with whatever details the source gave
- marriages: husband/wife pairs (using person ids)
- parent_child: parent → child links (using person ids)

Marriages and parent_child are separate so a person can have multiple
spouses (with different children per spouse) — common in 19th-century records.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict, field
from typing import Optional


@dataclass
class Person:
    id: str
    name: str
    maiden_name: Optional[str] = None
    birth_year: Optional[str] = None
    birth_place: Optional[str] = None
    death_year: Optional[str] = None
    death_place: Optional[str] = None
    notes: Optional[str] = None


@dataclass
class Marriage:
    husband: str  # person id
    wife: str     # person id
    date: Optional[str] = None
    place: Optional[str] = None


@dataclass
class ParentChild:
    parent: str  # person id
    child: str   # person id


@dataclass
class FamilyData:
    summary: str
    people: list[Person] = field(default_factory=list)
    marriages: list[Marriage] = field(default_factory=list)
    parent_child: list[ParentChild] = field(default_factory=list)

    def person_by_id(self, pid: str) -> Optional[Person]:
        for p in self.people:
            if p.id == pid:
                return p
        return None

    def fathers_of(self, child_id: str) -> list[Person]:
        father_ids = {pc.parent for pc in self.parent_child if pc.child == child_id}
        out: list[Person] = []
        for fid in father_ids:
            p = self.person_by_id(fid)
            if not p:
                continue
            # A father appears as a husband somewhere
            if any(m.husband == fid for m in self.marriages):
                out.append(p)
            elif not any(m.wife == fid for m in self.marriages):
                # If we can't tell, assume parent is father (the patriline bias is
                # appropriate here — the memoir documents fathers more reliably)
                out.append(p)
        return out

    def mothers_of(self, child_id: str) -> list[Person]:
        parent_ids = {pc.parent for pc in self.parent_child if pc.child == child_id}
        out: list[Person] = []
        for pid in parent_ids:
            p = self.person_by_id(pid)
            if not p:
                continue
            if any(m.wife == pid for m in self.marriages):
                out.append(p)
        return out

    def spouse_of(self, person_id: str) -> Optional[Person]:
        for m in self.marriages:
            if m.husband == person_id:
                return self.person_by_id(m.wife)
            if m.wife == person_id:
                return self.person_by_id(m.husband)
        return None

    # --- Serialization ---

    def to_json(self) -> str:
        return json.dumps(
            {
                "summary": self.summary,
                "people": [asdict(p) for p in self.people],
                "marriages": [asdict(m) for m in self.marriages],
                "parent_child": [asdict(pc) for pc in self.parent_child],
            },
            indent=2,
            ensure_ascii=False,
        )

    @classmethod
    def from_dict(cls, d: dict) -> FamilyData:
        return cls(
            summary=d.get("summary", ""),
            people=[Person(**p) for p in d.get("people", [])],
            marriages=[Marriage(**m) for m in d.get("marriages", [])],
            parent_child=[ParentChild(**pc) for pc in d.get("parent_child", [])],
        )

    @classmethod
    def from_json(cls, raw: str) -> FamilyData:
        return cls.from_dict(json.loads(raw))


def validate(data: FamilyData) -> list[str]:
    """Return a list of problems. Empty list = clean."""
    issues: list[str] = []
    ids = {p.id for p in data.people}

    # Duplicate ids
    if len(ids) != len(data.people):
        seen: set[str] = set()
        for p in data.people:
            if p.id in seen:
                issues.append(f"duplicate person id: {p.id}")
            seen.add(p.id)

    for m in data.marriages:
        if m.husband not in ids:
            issues.append(f"marriage references unknown husband id: {m.husband}")
        if m.wife not in ids:
            issues.append(f"marriage references unknown wife id: {m.wife}")

    for pc in data.parent_child:
        if pc.parent not in ids:
            issues.append(f"parent_child references unknown parent id: {pc.parent}")
        if pc.child not in ids:
            issues.append(f"parent_child references unknown child id: {pc.child}")

    return issues
