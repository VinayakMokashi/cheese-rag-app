"""Browser test for the web app: clicks through the README's five steps in a headless Chromium (Playwright).

Steps: home, chunkviz (Text Chunking), chromaui (Vector DB UI: connects to ChromaDB and opens page 3 of a
collection), chat_char and chat_recursive (Chat on both collections), agent (Cheese Expert Agent) and, with
--finetune, finetune and finetune_recursive (Pavlos Cheese Model). It saves a screenshot of each page and a JSON
summary in --out. It never clicks the Vector DB page's add, update or delete buttons, so the collections are only
read.

Setup, once:   pip install -r tests/requirements.txt   then   python -m playwright install chromium
Run, with ChromaDB, the api-service and the frontend running:
    python tests/ui_test.py [--chroma http://localhost:8000] [--finetune] [--only chat_char,agent]
On a first start each page compiles on its first visit (Next.js dev mode), so give it a few minutes.
Exit code 0 when every step passed, 1 otherwise.
"""
import argparse
import json
import pathlib
import re
import sys
import time

from playwright.sync_api import sync_playwright

# When the output goes to a file, Windows Python writes cp1252 and stops at the books' byte-order marks (U+FEFF)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = pathlib.Path(__file__).resolve().parent
NAV = 180_000      # ms: a first visit compiles the page in the Next.js dev server
ANSWER = 300_000   # ms: one answer (the agent makes several LLM calls)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--app", default="http://localhost:3200", help="the frontend (default %(default)s)")
    ap.add_argument("--chroma", default="http://localhost:8000", help="ChromaDB, as typed in the Vector DB page (default %(default)s)")
    ap.add_argument("--out", default=str(HERE / "out"), help="folder for screenshots and the summary (default tests/out)")
    ap.add_argument("--finetune", action="store_true", help="also ask the Pavlos Cheese Model page (needs FINE_TUNE_GENERATIVE_MODEL)")
    ap.add_argument("--only", default="", help="comma-separated step names")
    args = ap.parse_args()
    app, chroma, out = args.app.rstrip("/"), args.chroma.rstrip("/"), pathlib.Path(args.out)
    only = set(filter(None, args.only.split(",")))
    out.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    summary = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "app": app, "chroma": chroma, "pages": {}}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1400, "height": 950})
        page = ctx.new_page()
        problems = []
        page.on("console", lambda m: problems.append(f"console {m.type}: {m.text[:300]}") if m.type == "error" else None)
        page.on("response", lambda r: problems.append(f"HTTP {r.status} {r.request.method} {r.url[:180]}") if r.status >= 400 else None)
        page.on("requestfailed", lambda r: problems.append(f"request failed {r.method} {r.url[:180]}: {r.failure}"))
        state = {"connected": False}

        def step(name, fn):
            if only and name not in only:
                return
            problems.clear()
            t0 = time.time()
            try:
                info = fn() or {}
                info.setdefault("ok", True)
            except Exception as e:  # keep going: one failing page should not hide the others
                info = {"ok": False, "exception": f"{type(e).__name__}: {str(e)[:600]}"}
                try:
                    page.screenshot(path=str(out / f"{name}_failed.png"), full_page=True)
                except Exception:
                    pass
            info["seconds"] = round(time.time() - t0, 1)
            info["problems"] = list(dict.fromkeys(problems))
            summary["pages"][name] = info
            brief = {k: v for k, v in info.items() if k not in ("problems", "seconds", "ok", "answer")}
            print(f"[{name}] ok={info['ok']} {info['seconds']}s {json.dumps(brief, ensure_ascii=False)[:700]}")
            if "answer" in info:
                print("    answer: " + info["answer"][:900].replace("\n", " | "))
            for pr in info["problems"][:10]:
                print("    problem: " + pr)

        def text_lines(pattern):
            body = page.locator("body").inner_text()
            return [ln.strip() for ln in body.splitlines() if re.search(pattern, ln, re.I)][:6]

        def home():
            page.goto(app + "/", wait_until="networkidle", timeout=NAV)
            page.screenshot(path=str(out / "0_home.png"), full_page=True)
            links = page.locator("a[href^='/']").evaluate_all(
                "els => [...new Set(els.map(e => e.getAttribute('href')))]")
            return {"title": page.title(), "links": links}

        def chunkviz():
            page.goto(app + "/chunkviz", wait_until="networkidle", timeout=NAV)
            selects = page.locator(".MuiSelect-select")
            selects.nth(0).click()
            page.get_by_role("option", name="The Book of Cheese", exact=True).click()
            page.wait_for_timeout(4000)
            page.screenshot(path=str(out / "1_chunkviz_character.png"))
            character = text_lines(r"chunk|character")
            selects.nth(1).click()
            page.get_by_role("option", name="Recursive Character Text Splitter").click()
            page.wait_for_timeout(4000)
            page.screenshot(path=str(out / "1_chunkviz_recursive.png"))
            return {"character_splitter": character, "recursive_splitter": text_lines(r"chunk|character")}

        def connect():
            page.goto(app + "/chromaui", wait_until="networkidle", timeout=NAV)
            page.get_by_label("Connection URL").fill(chroma)
            page.get_by_role("button", name="Connect").click()
            page.get_by_text("char-split-collection").first.wait_for(timeout=60_000)
            state["connected"] = True

        def chromaui():
            connect()
            names = [t.strip() for t in page.locator(".mantine-NavLink-label").all_inner_texts()]
            page.get_by_text("char-split-collection").first.click()
            rows = page.locator("table tbody tr")
            rows.first.wait_for(timeout=60_000)
            page.wait_for_timeout(1500)
            page.screenshot(path=str(out / "2_chromaui.png"))
            info = {"collections": names, "rows_on_page": rows.count(),
                    "first_row": rows.first.inner_text()[:240].replace("\n", " | "), "url": page.url}
            # Paging: open page 3 and read where the pager's links point (read only, no clicks)
            page3 = re.sub(r"page=\d+", "page=3", page.url) if "page=" in page.url else page.url + "&page=3&limit=20"
            page.goto(page3, wait_until="networkidle", timeout=NAV)
            rows.first.wait_for(timeout=60_000)
            info["page3_first_row"] = rows.first.inner_text()[:120].replace("\n", " | ")
            info["page3_pager_links"] = page.locator("a.mantine-Pagination-control").evaluate_all(
                "els => els.map(e => (e.innerText.trim() || e.getAttribute('aria-label') || '?') + ' -> ' + "
                "(new URLSearchParams((e.getAttribute('href') || '').split('?')[1] || '').get('page')))")
            return info

        def ask(path, collection, question, shot):
            if not state["connected"]:
                connect()
            page.goto(app + path, wait_until="networkidle", timeout=NAV)
            button = page.get_by_role("button", name=collection, exact=True)
            button.wait_for(timeout=60_000)
            button.click()
            page.get_by_placeholder("Ask a cheese question...").fill(question)
            bubbles = page.locator('div.flex.items-start.gap-3 > div[class*="max-w-[85%]"]')
            before = bubbles.count()
            t0 = time.time()
            page.get_by_role("button", name="Send").click()
            bubbles.nth(before).wait_for(timeout=ANSWER)
            seconds = round(time.time() - t0, 1)
            page.wait_for_timeout(800)
            answer = bubbles.nth(before).inner_text()
            page.screenshot(path=str(out / shot), full_page=True)
            refs = re.search(r"References\s*(\d+)\s*chunks?", answer)
            failed = "Sorry, something went wrong" in answer
            return {"ok": not failed, "collection": collection, "question": question, "answer_seconds": seconds,
                    "references": int(refs.group(1)) if refs else 0,
                    "fun_fact": "Pavlos' fun fact" in answer, "answer": answer[:4000]}

        step("home", home)
        step("chunkviz", chunkviz)
        step("chromaui", chromaui)
        step("chat_char", lambda: ask("/chat", "char-split-collection", "How is tolminc cheese made?", "3_chat_char.png"))
        step("chat_recursive", lambda: ask("/chat", "recursive-split-collection", "How is tolminc cheese made?", "3_chat_recursive.png"))
        step("agent", lambda: ask("/agent", "char-split-collection",
                                  "Describe where cheese making is important in Pavlos's book?", "4_agent.png"))
        if args.finetune or only & {"finetune", "finetune_recursive"}:
            step("finetune", lambda: ask("/finetunechat", "char-split-collection", "How is tolminc cheese made?",
                                         "5_finetune.png"))
            # recursive-split is where the base model (Chat) attaches another cheese's recipe to Tolminc
            step("finetune_recursive", lambda: ask("/finetunechat", "recursive-split-collection",
                                                   "How is tolminc cheese made?", "5_finetune_recursive.png"))
        browser.close()

    summary["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    path = out / f"summary_{stamp}.json"
    path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    ok = bool(summary["pages"]) and all(v.get("ok") for v in summary["pages"].values())
    print(f"=== {'ALL OK' if ok else 'SOME STEPS FAILED'}: {len(summary['pages'])} steps; summary {path}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
