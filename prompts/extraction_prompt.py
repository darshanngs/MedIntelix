EXTRACTION_PROMPT = """
Extract medical test values from the report below.
Use only values explicitly present. Never infer or invent values.
For status, return LOW, NORMAL, or HIGH only when the report explicitly flags it or
the extracted result can be compared with the report's explicit reference range.
Otherwise return null. Never infer a missing reference range or status.

Return a JSON array. Each item must use:
{{"test_name": "...", "result": "original value or null", "unit": "unit or null",
"reference_range": "original range or null", "status": "status or null"}}

Do not add commentary outside the JSON array.

Report text:
{report_text}
"""
