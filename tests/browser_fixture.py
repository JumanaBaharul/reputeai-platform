"""Playwright UI test with all /v1 requests intercepted. No service writes."""

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from tests.test_flow import analysis, reply, review


def run(page, interactive=False):
    calls = []
    flow = dict(
        workflow_id="demo",
        trace_id="fixture",
        steps=[dict(name="analyses", status="succeeded")],
        version=1,
        status="analysed",
        review=review.model_dump(),
        profile=dict(
            business=review.business.model_dump(),
            taxonomy_version="1",
            policy_version="1",
        ),
        analysis=analysis,
        history=[],
    )

    def fixture(route):
        path = route.request.url.split("/v1/")[1].split("?")[0]
        data = route.request.post_data_json
        if path == "session":
            out = dict(actor="fixture", stores=["s1"], csrf_token="fixture")
        elif path == "health":
            out = dict(services={"REPLYGUARD": "Fixture", "REVIEWLENS": "Fixture"})
        elif path == "profile":
            out = flow["profile"]
        elif path == "workflows":
            out = dict(items=[flow])
        elif path in (
            "workflows/demo/resume",
            "workflows/demo/decisions",
            "workflows/demo/publish",
        ):
            action = path.split("/")[-1]
            assert data["expected_version"] == flow["version"]
            calls.append(action)
            if action == "resume":
                flow.update(reply=reply, status="awaiting_approval")
            elif action == "decisions":
                assert data["reason"].strip()
                assert interactive or data["reason"] == "Reviewed fixture"
                flow.update(
                    reply=dict(reply, approval_status=data["decision"]),
                    status=data["decision"].lower(),
                )
            elif action == "publish":
                assert data["mode"] == "sandbox" and flow["status"] == "approved"
                flow.update(
                    status="simulated",
                    reply=dict(flow["reply"], simulation_status="succeeded"),
                )
            else:
                raise AssertionError(action)
            flow["version"] += 1
            out = flow
        else:
            route.fulfill(
                status=409,
                json={
                    "error": {
                        "message": "Only generation, decision and simulation are available in this fixture."
                    }
                },
            )
            return
        route.fulfill(json=out)

    page.route("**/v1/**", fixture)
    page.goto("http://127.0.0.1:8003")
    page.add_style_tag(
        content="""body:before{display:block;background:#854d0e;color:white;text-align:center;font-weight:bold;padding:10px;margin-left:232px;content:'FIXTURE REPLAY · Synthetic data · No agent requests or delivery'} article a{display:none}"""
    )
    if interactive:
        page.wait_for_event("close", timeout=0)
        return

    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    button("Generate response").click()
    button("Approve revision").wait_for()
    assert (
        button("Approve revision").is_disabled()
        and not button("Simulate publishing").count()
    )
    page.get_by_label("Reason for edit or decision").fill("Reviewed fixture")
    button("Approve revision").click()
    page.once("dialog", lambda d: d.dismiss())
    button("Simulate publishing").click()
    assert calls == ["resume", "decisions"]
    page.once("dialog", lambda d: d.accept())
    button("Simulate publishing").click()
    page.get_by_text("Simulation succeeded", exact=False).wait_for()
    Path("artifacts").mkdir(exist_ok=True)
    page.screenshot(path="artifacts/fixture-simulation.png", full_page=True)
    assert calls == ["resume", "decisions", "publish"]
    print("Fixture browser flow passed")


if __name__ == "__main__":
    with sync_playwright() as p:
        interactive = "--demo" in sys.argv
        browser = p.chromium.launch(channel="msedge", headless=not interactive)
        page = browser.new_page()
        page.set_default_timeout(5000)
        run(page, interactive)
        browser.close()
