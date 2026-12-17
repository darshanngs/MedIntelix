import re

from modules.groq_client import GroqClient
from prompts.extraction_prompt import EXTRACTION_PROMPT


def _as_status(result, reference_range):
    if result is None or not reference_range:
        return "Reference range not supplied"
    number = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
    match = re.search(rf"({number})\s*(?:to|–|—|-)\s*({number})", str(reference_range).replace(",", ""), re.I)
    try:
        value = float(str(result).replace(",", "").strip())
        if match:
            low, high = float(match.group(1)), float(match.group(2))
            if value < low:
                return "LOW"
            if value > high:
                return "HIGH"
            return "NORMAL"
    except (TypeError, ValueError):
        pass
    return "Interpret using supplied reference range"


def _normalize_reported_status(status, result, reference_range):
    # A numeric comparison against the laboratory interval takes precedence over
    # model-provided classification text.
    calculated = _as_status(result, reference_range)
    if calculated in {"LOW", "NORMAL", "HIGH"}:
        return calculated
    label = re.sub(r"[^a-z]+", " ", str(status or "").lower()).strip()
    if label in {"low", "below range", "below reference range", "below supplied reference range"}:
        return "LOW"
    if label in {"normal", "within range", "within reference range", "within supplied reference range"}:
        return "NORMAL"
    if label in {"high", "above range", "above reference range", "above supplied reference range"}:
        return "HIGH"
    return calculated


def deterministic_extract(text):
    values = []
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    pattern = re.compile(
        r"^([A-Za-z][A-Za-z0-9 _().\-/]{1,70}?)\s*[:=]\s*"
        r"([-+]?(?:\d+(?:[,.]\d+)*)\s*(?:[%a-zA-Zµ\/²³.-]+(?:\s*/\s*[a-zA-Z]+)?)?)"
        r"(?:\s*[\t ]+)?(?:Reference Range|Range)\s*:?\s*"
        r"([0-9<>.=+\-\s,]+)"
        r"?",
        re.IGNORECASE,
    )
    range_pattern = re.compile(
        r"(?:reference\s*range|normal\s*range|range)\s*:?\s*([0-9<>+=.\-\s]+)",
        re.IGNORECASE,
    )
    for line in lines:
        match = re.match(
            r"^([A-Za-z][A-Za-z0-9 _().\-/]{1,70}?)\s*[:=]\s*"
            r"([-+]?(?:\d+(?:[,.]\d+)*)\s*[^\t ]*)",
            line,
        )
        if not match:
            continue
        test_name = match.group(1).strip()
        remainder = match.group(2).strip()
        range_match = range_pattern.search(line)
        ref_range = range_match.group(1).strip() if range_match else None
        result_match = re.match(r"([-+]?(?:\d+(?:[,.]\d+)*))", remainder)
        result = result_match.group(1) if result_match else remainder
        unit = remainder[len(result):].strip() if result_match else None
        unit = unit or None
        values.append(
            {
                "test_name": test_name,
                "result": result,
                "unit": unit,
                "reference_range": ref_range,
                "status": _as_status(result, ref_range),
            }
        )
    return values


def extract_medical_values(text, use_ai=True):
    values = deterministic_extract(text)
    if use_ai:
        client = GroqClient()
        if client.is_configured():
            try:
                ai_values = client.extract_json(
                    EXTRACTION_PROMPT.format(report_text=text[:12000])
                )
                if ai_values:
                    normalized = []
                    for item in ai_values:
                        if not isinstance(item, dict) or not item.get("test_name"):
                            continue
                        result = item.get("result")
                        reference_range = item.get("reference_range")
                        normalized.append(
                            {
                                "test_name": item["test_name"].strip(),
                                "result": result,
                                "unit": item.get("unit"),
                                "reference_range": reference_range,
                                "status": _normalize_reported_status(item.get("status"), result, reference_range),
                            }
                        )
                    if normalized:
                        values = normalized
            except Exception:
                pass
    return values
