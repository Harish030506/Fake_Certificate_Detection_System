"""
Field Extractor
---------------
Extracts structured certificate fields from raw OCR text using:
  - Regex patterns (primary)
  - Keyword proximity heuristics (secondary)
  - Fallback: best-effort line scanning

Fields extracted:
  name, university, degree, marks, certificate_id
"""

from __future__ import annotations

import re
import logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
#  Data class                                                                  #
# --------------------------------------------------------------------------- #
@dataclass
class CertificateFields:
    name: str = ""
    university: str = ""
    degree: str = ""
    marks: str = ""
    certificate_id: str = ""

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "university": self.university,
            "degree": self.degree,
            "marks": self.marks,
            "certificate_id": self.certificate_id,
        }

    def completeness_score(self) -> float:
        """Fraction of non-empty fields (0–1)."""
        values = [self.name, self.university, self.degree, self.marks, self.certificate_id]
        filled = sum(1 for v in values if v.strip())
        return filled / len(values)


# --------------------------------------------------------------------------- #
#  Compiled patterns                                                           #
# --------------------------------------------------------------------------- #
_NAME_PATTERNS = [
    # "This is to certify that [NAME]" followed by a verb
    re.compile(
        r"(?:certif(?:y|ied)\s+that|awarded\s+to|presented\s+to|conferred\s+(?:upon|to)"
        r"|this\s+is\s+to\s+certify\s+that)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})"
        r"(?=\s+(?:has|have|is|was|for|in|\n|$))",
        re.IGNORECASE,
    ),
    # Fallback without look-ahead
    re.compile(
        r"(?:certif(?:y|ied)\s+that|awarded\s+to|presented\s+to|conferred\s+(?:upon|to)"
        r"|this\s+is\s+to\s+certify\s+that)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})",
        re.IGNORECASE,
    ),
    # "Name: John Doe"
    re.compile(r"^name\s*[:\-]\s*(.+)$", re.IGNORECASE | re.MULTILINE),
    # "Student / Candidate: ..."
    re.compile(r"(?:student|candidate|recipient|graduate)\s*[:\-]\s*(.+)", re.IGNORECASE),
]

# University patterns — handle ALL-CAPS, Title-Case, mixed
_UNIVERSITY_PATTERNS = [
    # Explicit label first
    re.compile(r"(?:university|college|institute|school)\s*[:\-]\s*(.+)", re.IGNORECASE),
    re.compile(r"(?:issued\s+by|awarded\s+by)\s+(.+)", re.IGNORECASE),
    # Named institution with keyword anywhere in the phrase (case-insensitive)
    re.compile(
        r"((?:[A-Z][A-Z\s]{0,40})"
        r"(?:UNIVERSITY|COLLEGE|INSTITUTE|SCHOOL|ACADEMY|POLYTECHNIC)"
        r"(?:\s+OF\s+[A-Z][A-Z\s]{0,40})?)",
        re.IGNORECASE,
    ),
    # "University / College of ..."
    re.compile(
        r"((?:University|College|Institute|School|Academy)\s+of\s+[A-Za-z\s]{3,40})",
        re.IGNORECASE,
    ),
]

_DEGREE_PATTERNS = [
    re.compile(
        r"\b(Bachelor(?:'s)?(?:\s+of\s+[A-Za-z][A-Za-z\s]{2,40})?|"
        r"Master(?:'s)?(?:\s+of\s+[A-Za-z][A-Za-z\s]{2,40})?|"
        r"Doctor(?:\s+of\s+[A-Za-z][A-Za-z\s]{2,40})?|PhD|"
        r"Associate(?:'s)?(?:\s+of\s+[A-Za-z][A-Za-z\s]{2,30})?|"
        r"Diploma(?:\s+in\s+[A-Za-z][A-Za-z\s]{2,30})?|"
        r"Certificate(?:\s+in\s+[A-Za-z][A-Za-z\s]{2,30})?|"
        r"B\.?(?:Sc|Tech|E|Com|A)\.?(?:\s+[A-Za-z\s]{2,30})?|"
        r"M\.?(?:Sc|Tech|E|Com|A|BA|Phil)\.?(?:\s+[A-Za-z\s]{2,30})?)"
        r"(?=[\s\n,.]|$)",
        re.IGNORECASE,
    ),
    re.compile(r"(?:degree|programme|course|qualification)\s*[:\-]\s*(.+)", re.IGNORECASE),
]

_MARKS_PATTERNS = [
    re.compile(r"\b(?:CGPA|GPA|Grade\s+Point)\s*[:\-]?\s*(\d+\.?\d*)", re.IGNORECASE),
    re.compile(r"\b(?:percentage|marks|score)\s*[:\-]?\s*(\d+\.?\d*\s*%?)", re.IGNORECASE),
    re.compile(
        r"\b(First\s+Class(?:\s+with\s+Distinction)?|Second\s+Class|"
        r"Distinction|Merit|Pass|Honors|Honours)\b",
        re.IGNORECASE,
    ),
    re.compile(r"(\d{1,3}(?:\.\d+)?\s*%)"),  # no trailing \b — % is non-word char
]

_CERT_ID_PATTERNS = [
    re.compile(
        r"(?:certificate\s*(?:no|number|id|#)|cert\.?\s*(?:no|id)|"
        r"serial\s*(?:no|number)|reg(?:istration)?\s*(?:no|number|id))\s*[:\-]?\s*"
        r"([A-Z0-9][-A-Z0-9/\\]{3,})",
        re.IGNORECASE,
    ),
    # Structural: must contain at least one digit group to avoid matching degree/university codes
    re.compile(r"\b([A-Z]{2,6}[-/][0-9]{2,10}(?:[-/][0-9A-Z]{2,10})*)\b"),
    re.compile(r"\b(\d{6,})\b"),
]


# --------------------------------------------------------------------------- #
#  Public extractor                                                            #
# --------------------------------------------------------------------------- #
def extract_fields(raw_text: str) -> CertificateFields:
    """Parse raw OCR text and return a CertificateFields instance."""
    text = _normalize(raw_text)
    fields = CertificateFields()

    fields.name = _extract_name(text)
    fields.university = _extract_university(text)
    fields.degree = _extract_degree(text)
    fields.marks = _extract_marks(text)
    fields.certificate_id = _extract_cert_id(text)

    logger.debug("Extracted fields: %s", fields.to_dict())
    return fields


# --------------------------------------------------------------------------- #
#  Private helpers                                                             #
# --------------------------------------------------------------------------- #
def _normalize(text: str) -> str:
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _first_match(patterns: list, text: str, group: int = 1) -> str:
    for pat in patterns:
        m = pat.search(text)
        if m:
            try:
                result = m.group(group).strip()
                return re.sub(r"\s+", " ", result)
            except IndexError:
                continue
    return ""


def _extract_name(text: str) -> str:
    candidate = _first_match(_NAME_PATTERNS, text)
    if candidate:
        candidate = re.sub(r"\b(Mr|Mrs|Ms|Dr|Prof)\.?\s*", "", candidate, flags=re.IGNORECASE)
        candidate = candidate.strip(" ,.")
        if len(candidate) > 60 or len(candidate.split()) > 6:
            return ""
        return _title_case(candidate)
    return ""


def _extract_university(text: str) -> str:
    # Check first 6 lines first (institution name usually at the top)
    first_lines = "\n".join(text.splitlines()[:6])
    for pat in _UNIVERSITY_PATTERNS:
        m = pat.search(first_lines)
        if m:
            try:
                candidate = m.group(1).strip()
            except IndexError:
                candidate = m.group(0).strip()
            candidate = candidate.split("\n")[0].strip(" ,.")
            if len(candidate) > 5:
                return _title_case(candidate)

    # Full text fallback
    for pat in _UNIVERSITY_PATTERNS:
        m = pat.search(text)
        if m:
            try:
                candidate = m.group(1).strip()
            except IndexError:
                candidate = m.group(0).strip()
            candidate = candidate.split("\n")[0].strip(" ,.")
            if len(candidate) > 5:
                return _title_case(candidate)
    return ""


def _extract_degree(text: str) -> str:
    candidate = _first_match(_DEGREE_PATTERNS, text)
    if candidate:
        return _title_case(candidate.strip(" ,."))
    return ""


def _extract_marks(text: str) -> str:
    for pat in _MARKS_PATTERNS:
        m = pat.search(text)
        if m:
            try:
                value = m.group(1).strip()
            except IndexError:
                value = m.group(0).strip()
            return value
    return ""


def _extract_cert_id(text: str) -> str:
    labeled = _first_match(_CERT_ID_PATTERNS[:1], text)
    if labeled:
        return labeled.upper()
    structural = _first_match(_CERT_ID_PATTERNS[1:], text)
    if structural:
        return structural.upper()
    return ""


def _title_case(s: str) -> str:
    words = s.split()
    result = []
    for w in words:
        # All-uppercase word (any length) → keep as-is (acronym: MIT, CGPA, B.SC)
        if w.isupper():
            result.append(w)
        # Mixed-case word (McArthur, DeVito) → keep as-is, already intentionally cased
        elif any(c.isupper() for c in w[1:]):
            result.append(w)
        # All-lowercase or first-char-only-upper → standard title capitalise
        else:
            result.append(w.capitalize())
    return " ".join(result)
