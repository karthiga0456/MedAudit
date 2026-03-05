"""
PerceptionAgent
===============
Stage 1 of the pipeline.

Responsibilities
----------------
* OCR raw bill images / PDFs via Tesseract (or pytesseract wrapper)
* Normalise the text into a structured JSON bill
* Extract: patient info, hospital info, individual line items,
  GST breakdown, total amounts, admission/discharge dates
* Detect duplicate line items within the raw scan
* Emit structured bill_data into AgentContext

Indian-healthcare specifics
---------------------------
* Handles ₹ and "Rs." currency symbols
* Parses CGST / SGST / IGST columns
* Detects ABHA ID and Ayushman Bharat references
* City/tier tagging from a built-in hospital-city mapping
"""
from __future__ import annotations

import re
import logging
from collections import Counter
from typing import Any

from .base import BaseAgent, AgentContext

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Regex helpers
# ---------------------------------------------------------------------------

_INR_RE = re.compile(r"(?:₹|Rs\.?)\s*([\d,]+(?:\.\d{1,2})?)", re.IGNORECASE)
_DATE_RE = re.compile(
    r"\b(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})\b"
    r"|\b(\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4})\b",
    re.IGNORECASE,
)
_ABHA_RE = re.compile(r"\bABHA[-\s]?ID\b[:\s]+([0-9\-]{14,17})", re.IGNORECASE)
_AB_RE = re.compile(r"ayushman\s+bharat|pmjay|ab[-\s]pmjay", re.IGNORECASE)
_GST_RE = re.compile(
    r"(CGST|SGST|IGST)\s*[@\(]?([\d.]+)%?\)?\s*[:\-]?\s*(?:₹|Rs\.?)?\s*([\d,]+(?:\.\d{1,2})?)",
    re.IGNORECASE,
)
_LINE_ITEM_RE = re.compile(
    r"^(?P<name>[A-Za-z0-9 /\(\)\-\+]{4,60}?)\s+"
    r"(?P<qty>\d{1,3})\s*[xX×]?\s*"
    r"(?:₹|Rs\.?)?\s*(?P<unit>[\d,]+(?:\.\d{1,2})?)\s*"
    r"(?:₹|Rs\.?)?\s*(?P<total>[\d,]+(?:\.\d{1,2})?)\s*$",
    re.MULTILINE,
)

# Known Indian city keywords (used for tier tagging)
_CITY_TIERS: dict[str, tuple[str, str]] = {
    "mumbai": ("Mumbai", "metro"),
    "delhi": ("Delhi", "metro"),
    "new delhi": ("Delhi", "metro"),
    "bangalore": ("Bangalore", "metro"),
    "bengaluru": ("Bangalore", "metro"),
    "hyderabad": ("Hyderabad", "metro"),
    "chennai": ("Chennai", "metro"),
    "kolkata": ("Kolkata", "metro"),
    "pune": ("Pune", "tier1"),
    "ahmedabad": ("Ahmedabad", "tier1"),
    "jaipur": ("Jaipur", "tier1"),
    "lucknow": ("Lucknow", "tier1"),
    "gurugram": ("Gurugram", "tier1"),
    "noida": ("Noida", "tier1"),
    "coimbatore": ("Coimbatore", "tier2"),
    "nagpur": ("Nagpur", "tier2"),
    "indore": ("Indore", "tier2"),
    "bhopal": ("Bhopal", "tier2"),
}


def _parse_inr(text: str) -> float:
    """Return last ₹ amount found in text, or 0.0."""
    matches = _INR_RE.findall(text)
    if not matches:
        return 0.0
    return float(matches[-1].replace(",", ""))


def _extract_dates(text: str) -> list[str]:
    return [m.group(0) for m in _DATE_RE.finditer(text)]


def _detect_city(text: str) -> tuple[str, str]:
    lower = text.lower()
    for kw, (city, tier) in _CITY_TIERS.items():
        if kw in lower:
            return city, tier
    return "Unknown", "unknown"


def _extract_gst(text: str) -> dict[str, float]:
    gst: dict[str, float] = {"cgst": 0.0, "sgst": 0.0, "igst": 0.0}
    for m in _GST_RE.finditer(text):
        tag = m.group(1).lower()
        amount = float(m.group(3).replace(",", ""))
        gst[tag] = gst.get(tag, 0.0) + amount
    return gst


def _extract_line_items(text: str) -> list[dict]:
    items = []
    for m in _LINE_ITEM_RE.finditer(text):
        name = m.group("name").strip()
        qty = int(m.group("qty"))
        unit_price = float(m.group("unit").replace(",", ""))
        total = float(m.group("total").replace(",", ""))
        items.append({
            "item_name": name,
            "quantity": qty,
            "unit_price_inr": unit_price,
            "total_price_inr": total,
        })
    return items


def _detect_duplicates(items: list[dict]) -> list[str]:
    names = [i["item_name"].lower() for i in items]
    counts = Counter(names)
    return [name for name, cnt in counts.items() if cnt > 1]


def _extract_patient_name(text: str) -> str:
    patterns = [
        r"Patient\s*Name\s*[:\-]\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})",
        r"Name\s*[:\-]\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})",
    ]
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            return m.group(1).strip()
    return "Unknown Patient"


def _extract_hospital_name(text: str) -> str:
    patterns = [
        r"^([A-Z][A-Za-z &'\-]+(?:Hospital|Healthcare|Clinic|Medical|Health|Centre|Center))",
        r"((?:Apollo|Fortis|Medanta|Max|Narayana|Kokilaben|AIIMS|Rainbow|Manipal|Columbia Asia)"
        r"[A-Za-z &'\-]*)",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.MULTILINE)
        if m:
            return m.group(1).strip()
    # Fallback: first non-empty title-case line
    for line in text.splitlines():
        stripped = line.strip()
        if len(stripped) > 6 and stripped.istitle():
            return stripped
    return "Unknown Hospital"


# ---------------------------------------------------------------------------
# OCR helper (Tesseract)
# ---------------------------------------------------------------------------

def _ocr_image(image_path: str) -> str:
    """
    Run Tesseract OCR on an image/PDF page.
    Returns extracted text or raises RuntimeError.
    """
    try:
        import pytesseract
        from PIL import Image
        img = Image.open(image_path)
        return pytesseract.image_to_string(img, lang="eng")
    except ImportError:
        raise RuntimeError(
            "pytesseract / Pillow not installed. "
            "Add them to requirements.txt."
        )


def _pdf_to_text(pdf_path: str) -> str:
    """
    Extract text from PDF: try pdfplumber first, fall back to OCR.
    """
    try:
        import pdfplumber
        text_parts: list[str] = []
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                extracted = page.extract_text()
                if extracted:
                    text_parts.append(extracted)
        if text_parts:
            return "\n".join(text_parts)
    except Exception as exc:
        logger.warning("pdfplumber failed (%s); trying OCR fallback", exc)

    # OCR fallback using pdf2image
    try:
        from pdf2image import convert_from_path
        import pytesseract
        pages = convert_from_path(pdf_path, dpi=200)
        return "\n".join(pytesseract.image_to_string(p, lang="eng") for p in pages)
    except Exception as exc:
        raise RuntimeError(f"PDF text extraction failed: {exc}") from exc


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------

class PerceptionAgent(BaseAgent):
    """
    Converts a raw bill file (or pre-extracted text) into a structured
    JSON representation consumed by downstream agents.
    """

    name = "PerceptionAgent"

    def _execute(self, ctx: AgentContext) -> dict[str, Any]:
        steps: list[str] = []

        # ── 1. Obtain raw text ──────────────────────────────────────────────
        raw_text = ctx.raw_text
        file_path: str | None = ctx.metadata.get("file_path")

        if not raw_text and file_path:
            steps.append(f"Reading file: {file_path}")
            if file_path.lower().endswith(".pdf"):
                raw_text = _pdf_to_text(file_path)
                steps.append("Extracted text from PDF via pdfplumber/OCR")
            else:
                raw_text = _ocr_image(file_path)
                steps.append("Extracted text via Tesseract OCR")
            ctx.raw_text = raw_text
        elif raw_text:
            steps.append("Using pre-supplied raw text (skip OCR)")
        else:
            steps.append("No file or text provided – generating empty skeleton")

        # ── 2. Extract structural components ───────────────────────────────
        steps.append("Parsing hospital name and location")
        hospital_name = _extract_hospital_name(raw_text)
        city, tier = _detect_city(raw_text)

        steps.append("Parsing patient demographics")
        patient_name = _extract_patient_name(raw_text)

        abha_match = _ABHA_RE.search(raw_text)
        abha_id = abha_match.group(1) if abha_match else None
        ayushman = bool(_AB_RE.search(raw_text))

        dates = _extract_dates(raw_text)
        admission_date = dates[0] if len(dates) > 0 else None
        discharge_date = dates[1] if len(dates) > 1 else None

        # ── 3. Parse line items ─────────────────────────────────────────────
        steps.append("Parsing line items from bill text")
        items = _extract_line_items(raw_text)
        steps.append(f"Identified {len(items)} line item(s)")

        # ── 4. GST breakdown ────────────────────────────────────────────────
        steps.append("Extracting GST components (CGST/SGST/IGST)")
        gst = _extract_gst(raw_text)

        # ── 5. Totals ───────────────────────────────────────────────────────
        if items:
            subtotal = sum(i["total_price_inr"] for i in items)
        else:
            subtotal = _parse_inr(raw_text)

        gst_total = sum(gst.values())
        grand_total = subtotal + gst_total if gst_total else _parse_inr(
            # look for "Total" line
            "\n".join(
                ln for ln in raw_text.splitlines()
                if re.search(r"\bTotal\b", ln, re.IGNORECASE)
            )
        ) or subtotal

        # ── 6. Duplicate detection ──────────────────────────────────────────
        steps.append("Checking for duplicate charge entries")
        duplicates = _detect_duplicates(items)
        if duplicates:
            steps.append(
                f"Duplicate items detected: {', '.join(duplicates)}"
            )
        else:
            steps.append("No duplicate items found")

        # ── 7. Assemble bill_data ───────────────────────────────────────────
        bill_data: dict[str, Any] = {
            "hospital_name": hospital_name,
            "city": city,
            "hospital_tier": tier,
            "patient_name": patient_name,
            "abha_id": abha_id,
            "ayushman_bharat_eligible": ayushman,
            "admission_date": admission_date,
            "discharge_date": discharge_date,
            "items": items,
            "item_count": len(items),
            "subtotal_inr": round(subtotal, 2),
            "gst": gst,
            "gst_total_inr": round(gst_total, 2),
            "grand_total_inr": round(grand_total, 2),
            "duplicate_item_names": duplicates,
            "duplicate_count": len(duplicates),
        }

        ctx.bill_data = bill_data
        steps.append(
            f"Perception complete – ₹{grand_total:,.2f} total, "
            f"{len(items)} items, {len(duplicates)} duplicates"
        )

        return {**bill_data, "_reasoning_steps": steps}
