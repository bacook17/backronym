"""Exercise both naming pages in headless Chromium with all requests intercepted."""

import json
from pathlib import Path
from shutil import which
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


SITE = "https://backronym.test"
PUBLIC = Path(__file__).resolve().parents[1] / "public"
NAME = "Bayesian Estimates of Asteroid Masses"
RATING = dict(faithful=True, precision=3, clarity=4, flair=1, reason="Names the method.")
TERMS = ["mass", "x" * 64]


def callback(route, target):
    # Playwright can skip interception after a 302. Keep the next navigation in the test.
    route.fulfill(content_type="text/html", body=f"<script>location.replace({json.dumps(target)})</script>")


def complete(route, reply):
    choice = {"finish_reason": "stop", "message": {"content": json.dumps(reply)}}
    return route.fulfill(
        headers={"Access-Control-Allow-Origin": SITE},
        json={"choices": [choice], "usage": {"cost": 0.001}},
    )


def answer(route, requests):
    request = route.request
    url = urlsplit(request.url)
    if url.hostname == "backronym.test":
        asset = PUBLIC / url.path.lstrip("/")
        if asset.is_dir():
            asset /= "index.html"
        if asset.is_file() and asset.resolve().is_relative_to(PUBLIC):
            return route.fulfill(path=asset)
    if url.hostname == "openrouter.ai":
        if url.path == "/auth":
            query = parse_qs(url.query)
            assert query["callback_url"] == [SITE + "/connect/"]
            target = SITE + "/connect/?code=test&state=" + query["state"][0]
            return callback(route, target)
        headers = {"Access-Control-Allow-Origin": SITE}
        if url.path == "/api/v1/auth/keys":
            return route.fulfill(headers=headers, json={"key": "sk-or-" + "example" * 4})
        if url.path == "/api/v1/chat/completions":
            requests.append(request.post_data)
            project = json.loads(request.post_data_json["messages"][1]["content"])
            if set(project) == {"description"}:
                return complete(route, {"terms": TERMS})
            if "optional_vocabulary" in project:
                return complete(route, {"names": [NAME, NAME.lower(), "Invalid draft"]})
            if "names" in project:
                return complete(route, {"reviews": [dict(RATING, id=0)]})
            reply = {"reviews": [dict(RATING, phrase=NAME)], "question": ""}
            if "original" in project:
                reply["original"] = RATING
                reply["reviews"][0]["phrase"] = "Bayesian Estimation of Asteroid Masses"
            return complete(route, reply)
    route.abort()
    raise AssertionError(f"Unexpected request to {url.hostname}{url.path}")


def decline(route):
    state = parse_qs(urlsplit(route.request.url).query)["state"][0]
    target = SITE + "/connect/?error=access_denied&state=" + state
    callback(route, target)


def fits(page, stage):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), stage
    assert page.evaluate("[...document.querySelectorAll('dialog[open]')].every("
                         "d => d.scrollWidth <= d.clientWidth)"), stage
    assert page.evaluate("[...document.querySelectorAll('dialog[open] pre, #requestSummary')].every("
                         "d => d.scrollWidth <= d.clientWidth)"), stage


def check_creation(page, requests):
    find = page.locator
    if not find("#locks").is_visible():
        find("#advanced summary").click()
    find("#locks").fill("")
    find("#banned").fill("")
    brief = find("#brief").input_value()
    sent = len(requests)

    def approve(number, expected):
        expect(find("#step")).to_have_text(f"Step {number} of 3")
        expect(find("#confirm")).to_have_text(f"Send step {number} to OpenRouter")
        expect(find("#confirm")).to_be_enabled()
        expect(find("#billing")).to_contain_text("charge for each")
        if number > 1:
            expect(find("#provider")).to_be_disabled()
            expect(find("#charges")).to_contain_text(f"${(number - 1) * 0.001:.5f}")
        if not find("#payload").is_visible():
            find("#exact summary").click()
        preview = find("#payload").text_content()
        assert json.loads(json.loads(preview)["messages"][1]["content"]) == expected
        fits(page, f"creation step {number}")
        assert len(requests) == sent + number - 1
        find("#confirm").click()
        if number < 3:
            expect(find("#step")).to_have_text(f"Step {number + 1} of 3")
        else:
            expect(find("#send")).to_be_hidden()
        assert requests[-1] == preview and len(requests) == sent + number

    find("#action").click()
    approve(1, {"description": brief})
    find("#back").click()
    expect(find("#send")).to_be_hidden()
    expect(find("#payload")).to_have_text("")
    expect(find("#stopped")).to_contain_text("$0.00100")
    assert len(requests) == sent + 1
    sent += 1
    find("#action").click()
    approve(1, {"description": brief})
    approve(2, dict(target="BEAM", description=brief, max_internal=0,
                    locks=[], banned=[], optional_vocabulary=TERMS))
    approve(3, dict(description=brief, names=[dict(id=0, phrase=NAME)]))
    expect(find("#origin")).to_contain_text("Total $0.00300")
    expect(find("#rows .points")).to_have_count(1)
    expect(find("#rows .points")).to_have_text("88/100")
    expect(find("#stopped")).to_be_hidden()
    assert json.loads(find("#report").text_content())["returned"] == 3
    fits(page, "ranked creation")

    # Stop after the writer if nothing passes. A malformed reply also ends the attempt.
    for malformed in (False, True):
        sent = len(requests)
        find("#action").click()
        approve(1, {"description": brief})

        def empty(route):
            requests.append(route.request.post_data)
            return complete(route, {"names": None if malformed else ["Invalid draft"]})

        page.route("https://openrouter.ai/api/v1/chat/completions", empty, times=1)
        find("#confirm").click()
        if malformed:
            expect(find("#sendStatus")).to_contain_text("No automatic retry")
            expect(find("#payload")).to_have_text("")
            expect(find("#charges")).to_contain_text("$0.00200")
            fits(page, "invalid reply")
            find("#back").click()
        else:
            expect(find("#send")).to_be_hidden()
            expect(find("#guidance")).to_contain_text("spelling check")
            expect(find("#relax")).to_be_hidden()
            expect(find("#rows button")).to_have_count(0)
            expect(find("#origin")).to_contain_text("Total $0.00200")
            fits(page, "empty creation")
        assert len(requests) == sent + 2


def check_pending_press(page, requests, mobile):
    """A press begun during an earlier send cannot authorize its successor."""
    find = page.locator
    find("#brief").fill("We infer masses from observations with a telescope. " * 30)
    find("#budget").select_option("1")
    find("#action").click()
    pending = []
    sent = len(requests)
    page.route("https://openrouter.ai/api/v1/chat/completions", lambda route: pending.append(route), times=1)
    with page.expect_request("**/chat/completions"):
        find("#confirm").click()
    expect(find("#confirm")).to_be_disabled()
    box = find("#confirm").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] * 0.72
    if mobile:
        session = page.context.new_cdp_session(page)
        session.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
    else:
        page.mouse.move(x, y)
        page.mouse.down()

    first, = pending
    requests.append(first.request.post_data)
    complete(first, {"terms": ["mass"]})
    expect(find("#step")).to_have_text("Step 2 of 3")
    expect(find("#confirm")).to_be_enabled()
    if mobile:
        session.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        session.detach()
    else:
        page.mouse.up()
    # A deliberate keyboard activation must still work once this preview is visible.
    assert find("#confirm").is_enabled()
    expect(find("#step")).to_have_text("Step 2 of 3")
    assert len(requests) == sent + 1
    find("#confirm").press("Enter")
    expect(find("#step")).to_have_text("Step 3 of 3")
    assert len(requests) == sent + 2
    if mobile:
        find("#confirm").tap()
    else:
        find("#confirm").press("Space")
    expect(find("#send")).to_be_hidden()
    assert len(requests) == sent + 3


def check(browser, width, height):
    context = browser.new_context(
        viewport={"width": width, "height": height},
        is_mobile=width < 500, has_touch=width < 500, service_workers="block",
    )
    context.set_default_timeout(10000)
    requests, errors = [], []
    context.route("**/*", lambda route: answer(route, requests))
    page = context.new_page()
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(SITE + "/#generate")
    expect(page.locator("#account")).to_be_in_viewport(ratio=1)
    expect(page.locator("#generate")).to_be_in_viewport(ratio=1)
    expect(page.locator("#revise")).to_be_in_viewport(ratio=1)
    assert page.locator("header img").evaluate("img => img.complete && img.naturalWidth > 0")
    page.goto(SITE + "/#review")
    find = page.locator
    expect(find("#original")).to_be_visible()
    expect(find("#revise")).to_have_attribute("aria-current", "page")
    for link in ("#generate", "#revise"):
        expect(find(link)).to_be_visible()
        expect(find(link)).to_be_in_viewport(ratio=1)
    fits(page, "review")
    find("#generate").click()
    expect(find("#original")).to_be_hidden()
    expect(find("#generate")).to_have_attribute("aria-current", "page")
    expect(find("#advanced")).not_to_have_attribute("open", "")
    find("#case").select_option("FRIDAY")
    second = find("#rows button").nth(1)
    second.click()
    expect(find("#expansion")).to_have_text(second.locator("span").first.inner_text())
    fits(page, "recorded suggestions")
    find("#new").click()
    find("#target").fill("BEAM")
    find("#brief").fill("We use Bayesian inference to estimate asteroid masses.")
    find("#advanced summary").click()
    find("#locks").fill("Asteroid Masses")
    find("#banned").fill("Brightness")
    find("#budget").select_option("0")
    fits(page, "advanced options")
    find("#action").click()
    expect(find("#authorize")).to_be_visible()
    fits(page, "connect")
    context.route("https://openrouter.ai/auth?*", decline, times=1)
    with context.expect_page() as declined:
        find("#authorize").click()
    expect(find("#loginStatus")).to_contain_text("not completed")
    expect(declined.value).to_have_url(SITE + "/connect/")
    declined.value.close()
    expect(find("#send")).to_be_hidden()
    fits(page, "declined sign-in")
    find("#login .close").click()
    find("#action").click()
    find("#authorize").click()
    expect(find("#send")).to_be_visible()
    find("#provider").select_option(index=1)
    find("#back").click()
    assert not requests
    find("#action").click()
    expect(find("#send")).to_be_visible()
    for reviewing in (False, True):
        if not find("#payload").is_visible():
            find("#send summary").click()
        expect(find("#confirm")).to_be_enabled()
        preview = find("#payload").text_content()
        project = json.loads(json.loads(preview)["messages"][1]["content"])
        assert project.get("original") == (NAME if reviewing else None)
        assert project["locks"] == ["Asteroid Masses"]
        assert project["banned"] == ["Brightness"]
        assert project["max_internal"] == 0
        fits(page, "request preview")
        assert len(requests) == int(reviewing)
        find("#confirm").click()
        expect(find("#send")).to_be_hidden()
        assert requests[-1] == preview and len(requests) == int(reviewing) + 1
        expect(find("#rows .points").first).to_have_text("88/100")
        find("#diagnostics summary").click()
        fits(page, "checked results")
        if not reviewing:
            expect(find("#expansion")).to_have_text(NAME)
            find("#improve").click()
            expect(find("#original")).to_have_value(NAME)
            find("#action").click()
            expect(find("#send")).to_be_visible()
    find("#rows button").last.click()
    expect(find("#expansion")).to_have_text("Bayesian Estimation of Asteroid Masses")
    find("#generate").click()
    expect(find("#expansion")).to_have_text(NAME)
    find("#more").click()
    expect(find("#requestSummary")).to_contain_text(NAME)
    fits(page, "more options preview")
    assert len(requests) == 2
    find("#confirm").click()
    expect(find("#fresh")).to_be_visible()
    find("#historyPanel summary").click()
    expect(find("#earlier button")).to_have_count(1)
    fits(page, "repeats only")
    assert len(requests) == 3
    check_creation(page, requests)
    check_pending_press(page, requests, width < 500)
    find("#revise").click()
    expect(find("#original")).to_have_value(NAME)
    find("#account").click()
    find("#disconnect").click()
    expect(find("#account")).to_have_text("Connect OpenRouter")
    assert not errors, errors
    assert len(requests) == 14
    context.close()
    print(f"Passed at {width} x {height}")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"), headless=True)
        for width, height in ((1400, 930), (390, 844), (320, 750)):
            check(browser, width, height)
        browser.close()
