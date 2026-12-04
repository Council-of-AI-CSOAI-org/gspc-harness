"""Live browser verification of the new Reports view. No writes to the service."""
import json
from datetime import datetime,timezone
from playwright.sync_api import sync_playwright
URL="https://gspc-continuous-research-20261203.nicholastempleman.workers.dev"
with sync_playwright() as p:
    browser=p.chromium.launch(channel="chrome",headless=True)
    rows=[]
    try:
        for width,height in [(1440,900),(390,844)]:
            ctx=browser.new_context(viewport={"width":width,"height":height})
            page=ctx.new_page();errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(URL,wait_until="domcontentloaded",timeout=20000)
            page.locator("#metrics .metric").first.wait_for(timeout=20000)
            page.get_by_role("tab",name="Reports",exact=True).click()
            page.locator("#report-list tr").first.wait_for(timeout=15000)
            assert page.locator("#report-list tr").count()==48
            assert "COMMITTED_IN_OBSERVATION_RECEIPT" in page.locator("#report-manifest").inner_text()
            page.get_by_role("button",name="Verify",exact=True).first.click()
            page.locator("#report-result").get_by_text("MATCH — axis/governance exact report bytes verified",exact=True).wait_for(timeout=15000)
            page.get_by_role("link",name="Read full report",exact=True).wait_for()
            href=page.get_by_role("link",name="Read full report",exact=True).get_attribute("href")
            result=page.request.get(href if href.startswith("https://") else URL+href,timeout=15000);assert result.status==200 and "### watchdog-ingest" in result.text()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth+1")
            assert not errors,errors
            rows.append({"viewport":[width,height],"report_rows":48,"browser_report_sha256_match":True,"markdown_export":True,"no_horizontal_page_overflow":True,"page_errors":errors})
            ctx.close()
    finally:browser.close()
print(json.dumps({"schema":"csoai.gspc-report-browser-readback/0.1","observed_at":datetime.now(timezone.utc).isoformat(),"scope":"FIRST_PARTY_BROWSER_ACCEPTANCE","outcomes":rows},indent=2))
