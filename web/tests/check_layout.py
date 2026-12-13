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
            return route.fulfill(status=302, headers={"Location": target})
        headers = {"Access-Control-Allow-Origin": SITE}
        if url.path == "/api/v1/auth/keys":
            return route.fulfill(headers=headers, json={"key": "sk-or-" + "example" * 4})
        if url.path == "/api/v1/chat/completions":
            requests.append(request.post_data)
            project = json.loads(request.post_data_json["messages"][1]["content"])
            reply = {"reviews": [dict(RATING, phrase=NAME)], "question": ""}
            if "original" in project:
                reply["original"] = RATING
                reply["reviews"][0]["phrase"] = "Bayesian Estimation of Asteroid Masses"
            choice = {"finish_reason": "stop", "message": {"content": json.dumps(reply)}}
            return route.fulfill(headers=headers, json={"choices": [choice]})
    route.abort()
    raise AssertionError(f"Unexpected request to {url.hostname}{url.path}")


def decline(route):
    state = parse_qs(urlsplit(route.request.url).query)["state"][0]
    target = SITE + "/connect/?error=access_denied&state=" + state
    route.fulfill(status=302, headers={"Location": target})


def fits(page, stage):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), stage
    assert page.evaluate("[...document.querySelectorAll('dialog[open]')].every("
                         "d => d.scrollWidth <= d.clientWidth)"), stage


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
    find("#revise").click()
    expect(find("#original")).to_have_value(NAME)
    find("#account").click()
    find("#disconnect").click()
    expect(find("#account")).to_have_text("Connect OpenRouter")
    assert not errors, errors
    assert len(requests) == 3
    context.close()
    print(f"Passed at {width} x {height}")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"), headless=True)
        for width, height in ((1400, 930), (390, 844), (320, 750)):
            check(browser, width, height)
        browser.close()
