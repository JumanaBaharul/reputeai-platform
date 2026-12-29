"""Bounded, read-only preview for a single registered location."""

from datetime import date
from io import BytesIO
from zipfile import ZipFile

from openpyxl import load_workbook
from pydantic import ValidationError

from backend.workflow import Fault, Review

HEADERS = [
    "Review ID",
    "GBP Location ID",
    "Business Name",
    "Brand Name",
    "Business Category",
    "Review Text",
    "Star Rating",
    "Reviewer Name",
    "Review Date",
]


def preview(data: bytes, business: dict, existing: set[str]) -> list[dict]:
    if len(data) > 1_000_000:
        raise Fault("FILE_TOO_LARGE", 413)
    with ZipFile(BytesIO(data)) as z:
        if (
            len(z.infolist()) > 100
            or sum(x.file_size for x in z.infolist()) > 5_000_000
        ):
            raise Fault("FILE_TOO_LARGE", 413)
    wb = load_workbook(BytesIO(data), read_only=True, data_only=False, keep_links=False)
    try:
        sheet = wb.worksheets[0]
        sheet.reset_dimensions()
        rows = sheet.iter_rows(values_only=True)
        if list(next(rows, ())) != HEADERS:
            raise Fault("CHECK_COLUMN_HEADERS", 422)
        result = []
        for n, values in enumerate(rows, 2):
            if n > 21:
                raise Fault("LIMIT_20_REVIEWS", 422)
            if not any(x is not None for x in values):
                continue
            try:
                rid, loc, name, brand, category, body, stars, author, when = values
                if [loc, name, brand, category] != [
                    business[k]
                    for k in (
                        "gbp_location_id",
                        "business_name",
                        "brand_name",
                        "business_category",
                    )
                ] or not loc:
                    result.append(dict(row=n, error="Store mismatch"))
                    continue
                if isinstance(when, date):
                    when = when.strftime("%Y-%m-%d")
                if (
                    stars is None
                    or not when
                    or any(isinstance(x, str) and x.startswith("=") for x in values)
                ):
                    raise ValueError
                review = Review(
                    business=business,
                    review_id=rid,
                    source="excel",
                    review_text=body,
                    star_rating=stars,
                    reviewer_name=author,
                    review_date=when,
                )
                if rid in existing:
                    result.append(dict(row=n, error="Duplicate ID"))
                else:
                    existing.add(rid)
                    result.append(dict(row=n, review=review.model_dump()))
            except (ValidationError, ValueError, TypeError):
                result.append(dict(row=n, error="Invalid cells"))
        return result
    finally:
        wb.close()
