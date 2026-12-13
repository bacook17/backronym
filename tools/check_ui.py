"""Optional end-to-end check against the installed BACKRONYM package."""

from shutil import which
from threading import Thread

from playwright.sync_api import sync_playwright

from backronym.server import LocalServer


def select_text(locator, text):
    locator.evaluate(
        """(phrase, text) => {
            const start = phrase.textContent.indexOf(text);
            if (start < 0) throw new Error(`Missing test phrase ${text}`);
            const end = start + text.length;
            const range = document.createRange();
            const walker = document.createTreeWalker(phrase, NodeFilter.SHOW_TEXT);
            let offset = 0;
            while (walker.nextNode()) {
                const node = walker.currentNode;
                const next = offset + node.length;
                if (offset <= start && start < next) range.setStart(node, start - offset);
                if (offset < end && end <= next) {
                    range.setEnd(node, end - offset);
                    break;
                }
                offset = next;
            }
            const selection = window.getSelection();
            selection.removeAllRanges();
            selection.addRange(range);
        }""",
        text,
    )


def check_page(browser, url, width, height):
    page = browser.new_page(
        viewport={"width": width, "height": height},
        permissions=["clipboard-read", "clipboard-write"],
    )
    page.set_default_timeout(10000)
    errors, requests = [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.on("request", lambda request: requests.append(request.url))
    page.goto(url)
    page.locator('[data-state="ready"]').wait_for()
    page.click("#generate")
    page.wait_for_selector(".result-card")
    first = page.locator(".result-phrase").first
    assert "Fitting Radio Interferometric Data" in first.inner_text()
    for card in page.locator(".result-card").all():
        assert "".join(card.locator("mark").all_inner_texts()).upper() == "FRIDAY"
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator(".copy").first.click()
    page.get_by_text("Copied", exact=True).wait_for()
    assert page.evaluate("navigator.clipboard.readText()") == first.inner_text()

    select_text(first, "Autodiff in Python")
    keep = page.get_by_role("button", name="Keep selection", exact=True)
    keep.wait_for()
    select_text(first, "Autodif")
    keep.wait_for(state="hidden")
    select_text(first, "Autodiff in Python")
    keep.click()
    assert page.input_value("#locks") == "Radio Interferometric Data, Autodiff in Python"
    page.get_by_text("The brief has changed.", exact=False).wait_for()
    assert requests.count(f"{url}api/generate") == 1
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    with page.expect_request(f"{url}api/generate") as submitted:
        page.click("#generate")
    assert submitted.value.post_data_json["locks"] == ["Radio Interferometric Data", "Autodiff in Python"]
    page.wait_for_selector(".result-card")
    assert all("Autodiff in Python" in phrase for phrase in page.locator(".result-phrase").all_inner_texts())

    remove = page.get_by_role("button", name="Remove Autodiff in Python from kept terms")
    remove.focus()
    page.keyboard.press("Enter")
    remove.wait_for(state="detached")
    assert page.input_value("#locks") == "Radio Interferometric Data"
    assert requests.count(f"{url}api/generate") == 2

    page.click("#refine-toggle")
    page.fill("#refine-text", "Framework")
    page.click("#refine-exclude")
    page.wait_for_selector(".result-card")
    assert "Framework" not in page.locator("#result-list").inner_text()
    page.select_option("#max-internal", "0")
    page.click("#generate")
    page.get_by_text("No matching names", exact=True).wait_for()
    for example, target in [("disks", "FRIDAY"), ("transit", "MESA"), ("dust", "MIST")]:
        page.click(f'[data-example="{example}"]')
        page.click("#generate")
        page.wait_for_selector(".result-card")
        marks = page.locator(".result-card").first.locator("mark")
        assert "".join(marks.all_inner_texts()).upper() == target
        if example == "dust":
            assert page.input_value("#max-internal") == "0"
            assert page.input_value("#locks") == "Silicate Temperatures"
            assert "Interstellar Silicate Temperatures" in first.inner_text()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    for language in ("C++", "C#"):
        page.fill("#target", "CPR")
        page.fill("#locks", "")
        page.fill("#description", f"{language} Pulsar Reconstruction")
        page.click("#generate")
        page.get_by_text(f"{language} Pulsar Reconstruction", exact=True).first.wait_for()
        select_text(first, language)
        keep.wait_for()
        select_text(first, "C")
        keep.wait_for(state="hidden")
        select_text(first, language)
        keep.click()
        assert page.input_value("#locks") == language
        page.click("#generate")
        page.wait_for_selector(".result-card")
        assert first.inner_text() == f"{language} Pulsar Reconstruction"

    page.fill("#target", "DIFFU")
    page.fill("#description", "Diffusion")
    page.fill("#locks", "")
    page.select_option("#max-internal", "3")
    page.click("#generate")
    page.locator("#empty-description").filter(has_text="Try allowing 4 internal letters.").wait_for()
    page.select_option("#max-internal", "4")
    with page.expect_request(f"{url}api/generate") as submitted:
        page.click("#generate")
    assert submitted.value.post_data_json["max_internal"] == 4
    page.wait_for_selector(".result-card")
    assert first.inner_text() == "Diffusion"
    page.fill("#target", "USBS")
    page.fill("#locks", "Ultraviolet Spectroscopy, Blue Stragglers")
    page.select_option("#max-internal", "0")
    page.fill("#description", "We use ultraviolet spectroscopy for horizontal branch stars "
              "and optical photometry for blue stragglers.")
    with page.expect_request(f"{url}api/generate") as original:
        page.click("#generate")
    answer = page.get_by_role("textbox", name="Ultraviolet Spectroscopy")
    answer.wait_for()
    assert answer.input_value() == ""
    assert "blue stragglers" not in page.locator("#clarification").inner_text().lower()
    assert not page.locator(".result-card").count()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    answer.fill("horizontal branch stars")
    with page.expect_request(f"{url}api/generate") as retry:
        answer.press("Enter")
    assert retry.value.post_data_json == {**original.value.post_data_json, "observed_object": "horizontal branch stars"}
    page.locator("#empty-description").filter(has_text="does not match").wait_for()
    assert not page.locator(".result-card").count()
    assert answer.input_value() == "horizontal branch stars"
    assert answer.evaluate("input => document.activeElement === input")
    page.click("#generate")
    answer.wait_for()
    assert answer.input_value() == ""
    answer.fill("old answer")
    page.fill("#description", "We use ultraviolet spectroscopy for blue stragglers "
              "and optical photometry for horizontal branch stars.")
    assert page.locator("#clarification").is_hidden()
    assert page.input_value("#observed-object") == ""
    with page.expect_request(f"{url}api/generate") as edited:
        page.click("#generate")
    assert "observed_object" not in edited.value.post_data_json
    page.wait_for_selector(".result-card")
    assert first.inner_text() == "Ultraviolet Spectroscopy of Blue Stragglers"
    assert "".join(first.locator("mark").all_inner_texts()).upper() == "USBS"

    page.fill("#target", "TPHJ")
    page.fill("#locks", "Transit Photometry, Hot Jupiters")
    page.fill("#description", "For the hot Jupiters in our sample, we combined transit photometry "
              "with radial velocities to work out the bulk densities.")
    with page.expect_request(f"{url}api/generate") as original:
        page.click("#generate")
    answer = page.get_by_role("textbox", name="Transit Photometry")
    answer.wait_for()
    assert answer.input_value() == ""
    answer.fill("   ")
    assert not answer.evaluate("input => input.checkValidity()")
    answer.fill("hot Jupiters and brown dwarfs")
    answer.press("Enter")
    page.locator("#empty-description").filter(has_text="does not match").wait_for()
    assert not page.locator(".result-card").count()
    assert answer.input_value() == "hot Jupiters and brown dwarfs"
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    answer.fill("bulk densities of hot Jupiters")
    # A broken response must not throw away the researcher's correction.
    page.route("**/api/generate", lambda route: route.fulfill(status=200, body="{"), times=1)
    answer.press("Enter")
    page.locator("#empty-description").filter(has_text="local engine").wait_for()
    assert answer.input_value() == "bulk densities of hot Jupiters"
    assert answer.evaluate("input => document.activeElement === input")
    with page.expect_request(f"{url}api/generate") as retry:
        page.get_by_role("button", name="Try again").click()
    assert retry.value.post_data_json == {**original.value.post_data_json, "observed_object": "bulk densities of hot Jupiters"}
    page.wait_for_selector(".result-card")
    assert first.inner_text() == "Transit Photometry of Hot Jupiters"
    assert page.input_value("#description") == original.value.post_data_json["description"]
    assert page.input_value("#locks") == "Transit Photometry, Hot Jupiters"
    assert page.locator("#result-note").filter(has_text="The brief has changed").is_hidden()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert all(u.startswith(url) for u in requests), requests
    assert not errors, errors
    page.close()
    print(f"Checked local naming at {width} × {height}")


def main():
    with LocalServer(0) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/"
            browser = pw.chromium.launch(executable_path=which("chromium"), headless=True)
            for width, height in [(1400, 930), (390, 844), (320, 750)]:
                check_page(browser, url, width, height)
            browser.close()
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
