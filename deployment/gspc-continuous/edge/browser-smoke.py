"""Read-only browser acceptance for the isolated public GSPC research console."""
import hashlib,json,os
from datetime import datetime,timezone
from pathlib import Path
from playwright.sync_api import sync_playwright
URL="https://gspc-continuous-research-20261203.nicholastempleman.workers.dev"
with sync_playwright() as p:
    browser=p.chromium.launch(channel="chrome",headless=True)
    outcomes=[]
    try:
        for width,height in [(1440,900),(390,844)]:
            context=browser.new_context(viewport={"width":width,"height":height})
            page=context.new_page();errors=[];external=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.on("request",lambda r:external.append(r.url) if not r.url.startswith(URL+"/") and r.url!=URL else None)
            page.goto(URL,wait_until="domcontentloaded",timeout=25000)
            page.locator("#metrics .metric").first.wait_for(timeout=20000)
            ops=page.request.get(URL+"/api/operations",timeout=15000).json()
            assert ops["registry"]["state"]=="EXACT_ROSTER_MATCH" and len(ops["axes"])==34
            page.get_by_role("tab",name="34 axes").click()
            assert page.locator("#axis-list details").count()==34
            page.locator("#axis-search").fill("watchdog-ingest")
            assert page.locator("#axis-list details").count()==1
            page.locator("#axis-list details summary").first.click()
            assert page.locator("#axis-list").get_by_text("Proposed improvements",exact=True).is_visible()
            page.locator("#axis-search").fill("")
            page.locator("#axis-filter").select_option("held")
            held=sum(a["quotation"]!="NO_LISTED_HOLD" for a in ops["axes"])
            assert page.locator("#axis-list details").count()==held
            page.get_by_role("tab",name="Review queue").click()
            assert page.locator("#queue-list tr").count()==len(ops["review_queue"])
            page.locator("#queue-filter").select_option("P0")
            assert page.locator("#queue-list tr").count()==sum(t["priority"]=="P0" for t in ops["review_queue"])
            page.get_by_role("tab",name="Receipts").click()
            page.get_by_role("button",name="Verify bytes").first.click()
            page.get_by_text("MATCH — exact receipt bytes verified",exact=True).wait_for(timeout=15000)
            row=ops["history_rows"][0]
            receipt=page.request.get(URL+"/api/receipt/"+str(row["slot"]))
            digest=hashlib.sha256(receipt.body()).hexdigest()
            assert digest==row["body_sha256"]==receipt.headers["x-receipt-sha256"]
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth+1")
            page.get_by_role("tab",name="Overview").click()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth+1")
            assert not errors,errors
            assert not external,external
            outcomes.append({"viewport":[width,height],"axis_cards":34,"held_axis_filter":held,"review_candidates":len(ops["review_queue"]),"receipt_sha256":digest,"watchdog_detail":True,"no_horizontal_page_overflow":True,"page_errors":errors,"external_requests":external})
            context.close()
    finally:
        browser.close()
    print(json.dumps({"schema":"csoai.console-browser-smoke/0.1","url":URL,"observed_at":datetime.now(timezone.utc).isoformat(),"outcomes":outcomes,"scope":"FIRST_PARTY_READ_ONLY_BROWSER_TEST_NOT_EXTERNAL_ACCEPTANCE"},indent=2))
