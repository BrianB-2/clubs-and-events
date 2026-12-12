import asyncio, tempfile, urllib.request
from playwright.async_api import async_playwright
BASE = "https://brianb-2.github.io/clubs-and-events/"
for p in ["", "manifest.webmanifest", "sw.js", "icons/icon-192.png", "icons/icon-512.png", "icons/maskable-512.png"]:
    try:
        r = urllib.request.urlopen(BASE + p, timeout=20)
        b = r.read()
        print(p or "index", r.status, r.headers.get("content-type"), "cache-control:", r.headers.get("cache-control"), "bytes:", len(b),
              ("has manifest link" if b"rel=\"manifest\"" in b else "") if not p else "")
    except Exception as e:
        print(p, "ERR", e)
async def main():
    async with async_playwright() as pw:
        for name, mob in [("desktop", False), ("android-emulated", True)]:
            ctx = await pw.chromium.launch_persistent_context(tempfile.mkdtemp(), headless=True, is_mobile=mob, has_touch=mob,
                viewport={"width":412,"height":915} if mob else {"width":1280,"height":900},
                user_agent="Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36" if mob else None)
            pg = await ctx.new_page(); await pg.goto(BASE); await pg.wait_for_timeout(5000)
            cdp = await ctx.new_cdp_session(pg)
            m = await cdp.send("Page.getAppManifest")
            print(name, "manifest:", m.get("url"), "errors:", m.get("errors"))
            print(name, "installability:", (await cdp.send("Page.getInstallabilityErrors")).get("installabilityErrors"))
            print(name, "sw:", await pg.evaluate("navigator.serviceWorker.getRegistration().then(r=>r?(r.active?r.active.state:'not active')+' '+r.scope:'none')"))
            await ctx.close()
asyncio.run(main())
