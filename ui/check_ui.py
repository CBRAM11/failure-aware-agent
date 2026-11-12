"""Browser check of the web UI: every screen loads with the real results, without console errors.

    python ui/check_ui.py [--base http://127.0.0.1:8000] [--shots DIR] [--theme dark|light] [--live] [--custom]

Needs the backend running (start_ui.ps1) and `pip install playwright`; uses the installed Microsoft Edge
(or Chrome), so no browser download is needed.
  --live    also run t24 live with the offline scripted LLM
  --custom  also build a new broken repo (benchmark/custom) and run it live with the scripted LLM
Besides the five screens it checks the glossary, the first-visit intro (shown once, skippable), the
"What am I looking at?" help, the guided story and presentation mode.
"""
import argparse
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

PAGES = [
    ("overview", "/", ["Failure-Aware Self-Learning Agent", "Finding the cause before retrying", "How the agent works", "Key findings",
                       "Our agent (diagnosis + memory)", "Diagnosis only, no memory", "on the same tasks"]),
    ("run", "/run?task=t24&mode=full&seed=0", ["t24", "Lessons from earlier tasks", "Lesson blocked",
                                               "this repo has a local file framekit.py", "PASS", "Build a new broken repo",
                                               "not part of the evaluation"]),
    ("compare", "/compare?task=t24&a=full&b=full_noctx&seed=0", ["Our agent without the safety check", "failed checks",
                                                                "Fixes tried", "On t24 in Run 1"]),
    ("memory", "/memory?mode=full&seed=0", ["Trust score", "Blocked lessons", "Local file with the package",
                                            "Failure type"]),
    ("results", "/results", ["Tasks fixed per version", "Difference on the same tasks", "First time vs. seen before",
                             "Trap tasks", "Cost per task", "Progress over the task list", "Just retries",
                             "no memory,", "beats the three simpler methods"]),
    ("glossary", "/glossary", ["Glossary", "Failed checks", "likely range", "version with one part removed",
                               "Error type"]),
    ("story", "/run?story=3", ["Guided story", "part 3 of 3", "Refusing it when it does not fit", "Lesson blocked"]),
    ("story1", "/run?story=1", ["Guided story", "part 1 of 3", "Learning a lesson", "is the first",
                                "chosen automatically from the recorded runs"]),
]
# Runs before every page script (a statement, not a function): returning visitors skip the intro.
SEEN_INTRO = "try { localStorage.setItem('faa-intro-seen', '1'); localStorage.setItem('faa-present', '0') } catch (e) {}"


def launch(p):
    for channel in ("msedge", "chrome", None):
        try:
            return p.chromium.launch(channel=channel) if channel else p.chromium.launch()
        except Exception:  # noqa: BLE001 - try the next installed browser
            continue
    sys.exit("No Edge/Chrome found for Playwright (or run: playwright install chromium)")


def watch(page):
    errors = []
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("pageerror", lambda e: errors.append(str(e)))
    return errors


def report(tag, name, missing, errors, overflow, failures):
    status = "ok" if not (missing or errors or overflow) else "FAIL"
    print(f"[{tag}] {name:<9} {status}" + (f"  missing={missing}" if missing else "")
          + (f"  console={errors[:3]}" if errors else "") + ("  horizontal-overflow" if overflow else ""))
    if status != "ok":
        failures.append((tag, name))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--shots", default=None, help="save a full-page screenshot per screen here")
    ap.add_argument("--live", action="store_true", help="also run t24 live with the scripted LLM")
    ap.add_argument("--custom", action="store_true", help="also build a new broken repo and run it live (scripted)")
    ap.add_argument("--theme", default="dark", choices=["dark", "light"])
    args = ap.parse_args()
    shots = Path(args.shots) if args.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    failures = []
    with sync_playwright() as p:
        browser = launch(p)
        for width, tag in ((1440, "desktop"), (390, "mobile")):
            ctx = browser.new_context(viewport={"width": width, "height": 1000}, color_scheme=args.theme)
            ctx.add_init_script(SEEN_INTRO)
            for name, path, expect in PAGES:
                page = ctx.new_page()
                errors = watch(page)
                page.goto(args.base + path)
                page.wait_for_load_state("networkidle")
                if name in ("run", "compare", "story", "story1"):  # let the replay play to the end
                    page.get_by_role("button", name="Jump to end").first.click()
                page.wait_for_timeout(1200)
                text = page.inner_text("body").lower()  # some labels are uppercased by CSS
                missing = [e for e in expect if e.lower() not in text]
                if name != "glossary" and "data-takeaway" not in page.content():
                    missing.append("<takeaway>")
                overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1")
                report(tag, name, missing, errors, overflow, failures)
                if shots:
                    page.screenshot(path=str(shots / f"{tag}-{name}.png"), full_page=True)
                page.close()
            ctx.close()

        # First visit: the intro shows, steps through, and is skippable; the help popover opens.
        ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, color_scheme=args.theme)
        page = ctx.new_page()
        errors = watch(page)
        page.goto(args.base + "/results")
        page.wait_for_load_state("networkidle")
        missing = []
        if not page.get_by_text("What the agent does").is_visible():
            missing.append("intro step 1")
        if shots:
            page.screenshot(path=str(shots / "intro.png"))
        page.get_by_role("button", name="Next").click()
        page.wait_for_timeout(600)  # the steps slide in
        if not page.get_by_text("What a task is").is_visible():
            missing.append("intro step 2")
        page.get_by_role("button", name="Skip intro").click()
        page.wait_for_timeout(400)
        if page.get_by_text("What a task is").count():
            missing.append("intro closes")
        page.get_by_role("button", name="What am I looking at?").first.click()
        page.wait_for_timeout(300)
        if "A dot is the average" not in page.inner_text("body"):
            missing.append("help popover")
        if shots:
            page.screenshot(path=str(shots / "help.png"))
        page.reload()
        page.wait_for_load_state("networkidle")
        if page.get_by_text("What the agent does").count():
            missing.append("intro shown only once")
        report("first", "intro+help", missing, errors, False, failures)

        # Live mode: "Run live" (never a Stop) before a run, Groq by default, practice-mode note when chosen.
        page.goto(args.base + "/run?task=t24&mode=full&seed=0&source=live")
        page.wait_for_load_state("networkidle")
        missing = []
        if page.get_by_role("button", name="Stop").count():
            missing.append("no Stop before a run")
        if not page.get_by_role("button", name="Run live").count():
            missing.append("Run live button")
        if "Real AI (Groq, gpt-oss-120b)" not in page.inner_text("body"):
            missing.append("Groq default")
        if page.locator("[data-practice-note]").count():
            missing.append("practice note hidden for Groq")
        page.goto(args.base + "/run?task=t24&mode=full&seed=0&source=live&provider=scripted")
        page.wait_for_load_state("networkidle")
        if not page.locator("[data-practice-note]").is_visible():
            missing.append("practice note")
        # Overview: Reflect node hidden until "show baseline steps"
        page.goto(args.base + "/")
        page.wait_for_load_state("networkidle")
        if page.locator(".react-flow__node", has_text="Reflect").count():
            missing.append("Reflect hidden by default")
        page.get_by_label("show baseline steps").check()
        page.wait_for_timeout(300)
        if not page.locator(".react-flow__node", has_text="Reflect").count():
            missing.append("Reflect shown by toggle")
        # Sidebar column fills the whole (long) page
        page.goto(args.base + "/results")
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(800)
        h = page.evaluate("[document.querySelector('[data-sidebar-column]').getBoundingClientRect().height, document.documentElement.scrollHeight]")
        if h[0] + 2 < h[1]:
            missing.append(f"sidebar full height {h}")
        report("checks", "live+graph", missing, errors, False, failures)

        # Presentation mode: no sidebar, big caption, autoplay.
        page.goto(args.base + "/run?story=1")
        page.wait_for_load_state("networkidle")
        page.get_by_role("button", name="Presentation mode").first.click()
        page.wait_for_timeout(2500)
        missing = []
        if page.locator("aside").count():
            missing.append("sidebar hidden")
        if not page.locator("[data-caption]").first.is_visible():
            missing.append("caption")
        if page.evaluate("getComputedStyle(document.documentElement).fontSize") != "18px":
            missing.append("larger font")
        if shots:
            page.screenshot(path=str(shots / "presentation.png"), full_page=True)
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)
        if not page.locator("aside").count():
            missing.append("Esc leaves presentation")
        report("present", "story", missing, errors, False, failures)
        ctx.close()

        if args.live:
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, color_scheme=args.theme)
            ctx.add_init_script(SEEN_INTRO)
            page = ctx.new_page()
            page.goto(args.base + "/run?task=t24&mode=full&seed=0&source=live&provider=scripted&memory=recorded")
            page.wait_for_load_state("networkidle")
            page.get_by_role("button", name="Run live").click()
            page.get_by_text("PASS", exact=True).wait_for(timeout=180_000)
            text = page.inner_text("body")
            ok = "check passed" in text and "Lesson reused" in text
            print(f"[live]    t24 scripted {'ok' if ok else 'FAIL'}")
            if shots:
                page.screenshot(path=str(shots / "live-t24.png"), full_page=True)
            if not ok:
                failures.append(("live", "t24"))
            ctx.close()

        if args.custom:
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, color_scheme=args.theme)
            ctx.add_init_script(SEEN_INTRO)
            page = ctx.new_page()
            errors = watch(page)
            page.goto(args.base + "/run?task=t24&mode=full&seed=0&provider=scripted&memory=recorded")
            page.wait_for_load_state("networkidle")
            page.get_by_role("button", name="Build the broken repo").click()
            page.get_by_text("Must print:").wait_for(timeout=180_000)
            tid = page.url.split("task=")[1].split("&")[0]
            page.get_by_role("button", name="Run live").click()
            page.locator("text=/^(PASS|FAIL)$/").first.wait_for(timeout=240_000)
            text = page.inner_text("body")
            ok = "new task · not part of the evaluation" in text and not errors
            print(f"[custom]  {tid} built and run live (scripted): {'ok' if ok else 'FAIL'}"
                  f"  result={'PASS' if 'Fixed: the demo' in text else 'FAIL'}" + (f"  console={errors[:2]}" if errors else ""))
            if shots:
                page.screenshot(path=str(shots / "custom-task.png"), full_page=True)
            if not ok:
                failures.append(("custom", tid))
            ctx.close()
        browser.close()
    print("ALL SCREENS OK" if not failures else f"FAILED: {failures}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
