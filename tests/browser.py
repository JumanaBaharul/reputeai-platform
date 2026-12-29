"""Read-only browser exercise against the local synthetic workspace."""

import io
import json
import sys
import zipfile
from pathlib import Path

from openpyxl import load_workbook
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 960})
    errors = []
    page.on("pageerror", lambda e: errors.append(e))
    page.set_default_timeout(9000)
    page.goto("http://127.0.0.1:" + ("5175" if "dev" in sys.argv else "8003"))
    login = json.loads(Path("private/login.json").read_text())
    page.get_by_label("Username").fill(login["username"])
    page.get_by_label("Password").fill(login["password"])
    page.keyboard.press("Enter")
    page.get_by_text("RA-CEDAR-001", exact=True).first.click()
    page.get_by_role("button", name="New review").wait_for()
    page.locator("footer .Ready").first.wait_for()
    if "edit" in sys.argv:
        assert page.locator("article .blocked").count() == 1
        assert page.get_by_role("button", name="Approve revision").is_disabled()
        page.get_by_label("Response", exact=True).fill(
            "Your note will mean a lot to the team at Cedar East. We're delighted that your server made the seasonal choices easy to understand and that your bowl of roasted pumpkin soup reached the table good and hot. Thank you for sharing both details."
        )
        page.get_by_label("Reason for edit or decision").fill(
            "Address both the menu guidance and serving temperature in original wording."
        )
        page.get_by_role("button", name="Save and validate").click()
        page.locator("article .validating").wait_for()
    page.locator(".aspects button").first.focus()
    page.keyboard.press("Enter")
    assert page.locator("mark").count() > 0
    Path("artifacts").mkdir(exist_ok=True)
    for width in [1440, 1024, 768, 640, 320]:
        page.set_viewport_size({"width": width, "height": 900})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), width
        if width in [1440, 320]:
            page.screenshot(path=f"artifacts/overview-{width}.png", full_page=True)
    page.set_viewport_size({"width": 1440, "height": 960})
    with page.expect_download() as download:
        page.get_by_role("link", name="Download Excel", exact=False).click()
    with zipfile.ZipFile(download.value.path()) as z:
        for name in z.namelist():
            wb = load_workbook(io.BytesIO(z.read(name)))
            print(name, [(s.title, s.max_row, s.max_column) for s in wb])
            assert wb.worksheets[0]["A2"].value == "RA-CEDAR-001"
    page.get_by_role("button", name="Quality", exact=True).click()
    page.get_by_text("Run ", exact=False).first.wait_for()
    page.get_by_role("button", name="Activity").click()
    page.get_by_text("Run ", exact=False).first.wait_for()
    page.get_by_role("button", name="New review").click()
    page.get_by_text("Import Excel instead").click()
    page.get_by_label("Preview workbook").set_input_files("samples/Cedar.xlsx")
    page.get_by_text("1 ready · Duplicate IDs 1 · 2 invalid", exact=False).wait_for()
    page.get_by_role("button", name="Cancel").click()
    page.get_by_label("Brand and store").select_option("s2")
    page.get_by_text("RA-WEST-002", exact=True).first.wait_for()
    assert page.get_by_text("RA-CEDAR-001", exact=True).count() == 0
    page.locator("footer .Ready").first.wait_for()
    page.screenshot(path="artifacts/west.png", full_page=True)
    page.get_by_role("button", name="New review").click()
    page.get_by_label("Review text").fill("சேவை நன்றாக இருந்தது")
    page.get_by_role("button", name="Cancel").click()
    page.get_by_label("Sign out").click()
    page.get_by_label("Username").wait_for()
    assert not errors
    browser.close()
    print("Browser checks passed")
