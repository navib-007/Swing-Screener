"""Verify the actual Streamlit component's manual sell controls in Chromium."""
import re

from playwright.sync_api import expect, sync_playwright


with sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    page = browser.new_page(viewport={"width": 390, "height": 844})
    expect.set_options(timeout=15000)
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto("http://127.0.0.1:18501", wait_until="domcontentloaded")
    active = page.locator(".position").first
    expect(active).to_contain_text("AAA")
    active.click()
    details = page.get_by_role("dialog", name="AAA")
    expect(details.get_by_text("Trend supports holding")).to_be_visible()
    expect(details.get_by_text("To target", exact=False)).to_be_visible()
    details.get_by_role("button", name="Queue paper sell").click()
    expect(active).to_contain_text("Exit queued")
    active.click()
    details.get_by_role("button", name="Cancel pending exit").click()
    expect(active).not_to_contain_text("Exit queued")

    active.click()
    details.get_by_role("button", name="Queue paper sell").click()
    expect(active).to_contain_text("Exit queued")
    page.get_by_role("button", name="Update prices").click()
    expect(page.get_by_text(re.compile("AAA.*Manual exit.*₹103 at the close"))).to_be_visible()
    expect(active).to_contain_text("BBB")
    expect(active).to_contain_text("At close")
    assert not errors, errors
    print("Verified hold review, queue, cancel, close fill and replacement on the dashboard")
    browser.close()
