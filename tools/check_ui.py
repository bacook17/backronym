"""Optional end-to-end check against the installed BACKRONYM package."""

from shutil import which
from threading import Thread

from playwright.sync_api import sync_playwright

from backronym.server import LocalServer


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
    page.click("#refine-toggle")
    page.fill("#refine-text", "Framework")
    page.click("#refine-exclude")
    page.wait_for_selector(".result-card")
    assert "Framework" not in page.locator("#result-list").inner_text()
    page.select_option("#max-internal", "0")
    page.click("#generate")
    page.get_by_text("No matching names", exact=True).wait_for()
    for example, target in [("disks", "FRIDAY"), ("transit", "MESA")]:
        page.click(f'[data-example="{example}"]')
        page.click("#generate")
        page.wait_for_selector(".result-card")
        marks = page.locator(".result-card").first.locator("mark")
        assert "".join(marks.all_inner_texts()).upper() == target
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
