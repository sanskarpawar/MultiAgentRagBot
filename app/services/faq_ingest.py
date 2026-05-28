from io import BytesIO

from openpyxl import load_workbook


def parse_faq_xlsx(content: bytes) -> list[dict[str, str]]:
    workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    sheet = workbook.active
    if sheet is None:
        raise ValueError("Workbook has no active sheet")

    rows = sheet.iter_rows(values_only=True)
    header_row = next(rows, None)
    if not header_row:
        raise ValueError("XLSX file is empty")

    headers = [str(cell).strip().lower() if cell is not None else "" for cell in header_row]
    try:
        question_idx = headers.index("question")
        answer_idx = headers.index("answer")
    except ValueError as exc:
        raise ValueError("XLSX must contain 'Question' and 'Answer' columns") from exc

    records: list[dict[str, str]] = []
    for row_index, row in enumerate(rows, start=2):
        if row is None:
            continue
        question = row[question_idx] if question_idx < len(row) else None
        answer = row[answer_idx] if answer_idx < len(row) else None
        if question is None or answer is None:
            continue
        question_text = str(question).strip()
        answer_text = str(answer).strip()
        if not question_text or not answer_text:
            continue
        records.append(
            {
                "row_index": str(row_index),
                "question": question_text,
                "answer": answer_text,
                "document": f"Question: {question_text}\nAnswer: {answer_text}",
            }
        )

    workbook.close()
    if not records:
        raise ValueError("No FAQ rows found in XLSX")
    return records
