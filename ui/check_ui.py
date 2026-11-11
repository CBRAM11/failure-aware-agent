"""Browser check of the web UI: every screen loads with the real results, without console errors.

    python ui/check_ui.py [--base http://127.0.0.1:8000] [--shots DIR] [--live]

Needs the backend running (start_ui.ps1) and `pip install playwright`; uses the installed Microsoft Edge
(or Chrome), so no browser download is needed. --live also runs one task live with the offline scripted LLM.
"""
import argparse
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

PAGES = [
    ("overview", "/", ["Failure-Aware Self-Learning Agent", "Architecture", "Key findings", "diag_only"]),
    ("run", "/run?task=t24&mode=full&seed=0", ["t24", "Lessons", "context differs", "subject_is_local", "PASS"]),
    ("compare", "/compare?task=t24&a=full&b=full_noctx&seed=0", ["full_noctx", "retries", "Fix attempts"]),
    ("memory", "/memory?mode=full&seed=0", ["Confidence across the task order", "Blocking events", "subject_is_local"]),
    ("results", "/results", ["Success rate per mode", "Paired difference", "First encounter", "Trap tasks", "Cost per task", "Learning curve"]),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--shots", default=None, help="save a full-page screenshot per screen here")
    ap.add_argument("--live", action="store_true", help="also run t24 live with the scripted LLM")
    ap.add_argument("--theme", default="dark", choices=["dark", "light"])
    args = ap.parse_args()
    failures = []
    with sync_playwright() as p:
        browser = None
        for channel in ("msedge", "chrome", None):
            try:
                browser = p.chromium.launch(channel=channel) if channel else p.chromium.launch()
                break
            except Exception:  # noqa: BLE001 - try the next installed browser
                continue
        if browser is None:
            sys.exit("No Edge/Chrome found for Playwright (or run: playwright install chromium)")
        for width, tag in ((1440, "desktop"), (390, "mobile")):
            ctx = browser.new_context(viewport={"width": width, "height": 1000}, color_scheme=args.theme)
            for name, path, expect in PAGES:
                page = ctx.new_page()
                errors = []
                page.on("console", lambda m: m.type == "error" and errors.append(m.text))
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(args.base + path)
                page.wait_for_load_state("networkidle")
                if name == "run":  # let the replay play to the end
                    page.get_by_role("button", name="Jump to end").click()
                if name == "compare":
                    page.get_by_role("button", name="Jump to end").click()
                page.wait_for_timeout(1200)
                text = page.inner_text("body")
                missing = [e for e in expect if e not in text]
                overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1")
                status = "ok" if not (missing or errors or overflow) else "FAIL"
                print(f"[{tag}] {name:<8} {status}" + (f"  missing={missing}" if missing else "")
                      + (f"  console={errors[:3]}" if errors else "") + ("  horizontal-overflow" if overflow else ""))
                if status != "ok":
                    failures.append((tag, name))
                if args.shots:
                    Path(args.shots).mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=str(Path(args.shots) / f"{tag}-{name}.png"), full_page=True)
                page.close()
            ctx.close()
        if args.live:
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, color_scheme=args.theme)
            page = ctx.new_page()
            page.goto(args.base + "/run?task=t24&mode=full&seed=0&source=live&provider=scripted&memory=recorded")
            page.wait_for_load_state("networkidle")
            page.get_by_role("button", name="Run t24 live").click()
            page.get_by_text("PASS", exact=True).wait_for(timeout=180_000)
            text = page.inner_text("body")
            ok = "check passed" in text and "Retrieved" in text
            print(f"[live]    t24 scripted {'ok' if ok else 'FAIL'}")
            if args.shots:
                page.screenshot(path=str(Path(args.shots) / "live-t24.png"), full_page=True)
            if not ok:
                failures.append(("live", "t24"))
            ctx.close()
        browser.close()
    print("ALL SCREENS OK" if not failures else f"FAILED: {failures}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
