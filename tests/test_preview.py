from io import BytesIO
from pathlib import Path

from openpyxl import Workbook

from backend.preview import HEADERS, preview
from tests.test_flow import review


def sample():
    wb = Workbook()
    ws = wb.active
    ws.append(HEADERS)
    row = [
        "0007",
        "001",
        "Cedar East",
        "Cedar",
        "Restaurant",
        "The entrance was easy to find.",
        4,
        None,
        "2026-12-29",
    ]
    ws.append(row)
    ws.append(row)
    ws.append(["0008", "002", "Cedar West", *row[3:]])
    ws.append(["0009", *row[1:6], 7, None, row[-1]])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_preview():
    rows = preview(sample(), review.business.model_dump(), set())
    assert rows[0]["review"]["review_id"] == "0007"
    assert [x["error"] for x in rows[1:]] == [
        "Duplicate ID",
        "Store mismatch",
        "Invalid cells",
    ]


if __name__ == "__main__":
    Path("samples").mkdir(exist_ok=True)
    Path("samples/Cedar.xlsx").write_bytes(sample())
