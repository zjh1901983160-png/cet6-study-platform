"""Offline browser regression tests. Run with python tests/study.py after installing Playwright and Chromium."""
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

SITE = (Path(__file__).resolve().parents[1] / "index.html").as_uri()


def check(p):
    errors = []
    requests = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("websocket", lambda socket: requests.append(socket.url))
    p.on("dialog", lambda d: d.accept())
    p.set_default_timeout(10000)
    js = p.evaluate
    click = p.click
    p.goto(SITE)
    assert not errors, errors
    assert p.locator("#hudDays").text_content() == "设置"
    assert '优先练习仔细阅读' in p.locator("#routeCallout").inner_text()
    p.fill('#in-care','10')
    assert '优先练习写作与翻译' in p.locator("#routeCallout").inner_text()
    p.fill('#in-care','5')
    click('#startPractice')
    assert p.locator("#examList article").count() == 12
    # Independent denominators for complete, incomplete, unkeyed and non-listening sets.
    totals = js("""() => EXAMS.exams.map(p => [p.id, ...['full','listening','reading','writing','translation'].map(mode => {
      const answers = {};
      for(let i=1;i<=55;i++) answers[i] = examKeyOf(p,i);
      const result = gradeExam(p,{mode,answers});
      if(result.correct !== result.total || result.wrong.length || result.missed.length) throw Error(p.id);
      if(result.total + result.pending !== examNumbers(p,mode).length) throw Error(mode);
      return result.total;
    })])""")
    print("按试卷、整套、听力、阅读、写作、翻译统计可判题数", totals, flush=True)
    assert all(full == listen + read and write == trans == 0 for _, full, listen, read, write, trans in totals)
    assert ["2025-06-1", 55, 25, 30, 0, 0] in totals
    assert ["2024-12-3", 30, 0, 30, 0, 0] in totals
    assert ["2025-12-1", 0, 0, 0, 0, 0] in totals
    assert ["2024-12-1", 54, 25, 29, 0, 0] in totals
    assert ["2025-06-3", 18, 0, 18, 0, 0] in totals
    assert js("""() => EXAMS.exams.every(p => {
      const s = {answers:{},mode:"full"};
      const div = document.createElement("div");
      div.innerHTML = EXAM_MODE_PARTS.full.map(k=>examPartHTML(p,k,s)).join("");
      return examNumbers(p,"full").every(n=>div.querySelector("#q"+n));
    })""")
    click('[data-eopen="2025-06-1"]')
    click('[data-emode="reading"]')
    assert p.locator("[data-goto]").count() == 30
    p.select_option('[data-blank="26"]', "A")
    p.select_option('[data-match="36"]', "A")
    click('[data-pick="46"][data-letter="C"]')
    click('#examPause')
    time = js("state.examSession.left")
    assert not p.locator("#examBody").is_visible()
    click('#examQuit')
    assert p.locator("#examList").is_visible()
    p.reload()
    click('[data-resume="2025-06-1"][data-range="reading"]')
    assert js("state.examSession.left") <= time
    assert js("state.examSession.answers") == {"26":"A", "36":"A", "46":"C"}
    click('[data-emode="writing"]')
    p.fill("#examEssay", "Example text & </textarea><b>here</b>")
    click('#examSubmit')
    assert not p.locator(".score-box").count()
    assert p.locator("#examEssay").input_value().endswith("<b>here</b>")
    assert js("document.querySelector('#examEssay').readOnly")
    p.reload()
    assert p.locator("#examBody details").count() == 1
    click("[data-ehome]")
    click('[data-resume="2025-06-1"][data-range="reading"]')
    click('#examSubmit')
    result = js("state.examSession.result.score")
    assert result["total"] == 30 and len(result["missed"]) == 27
    assert 26 in result["wrong"]
    assert js("""() => [...document.querySelectorAll('#examBody select,#examBody button')].every(b=>b.disabled)""")
    click('[data-efavall]')
    click('[data-view="wrong"]')
    assert p.locator("#wrongList article").count() == len(result["wrong"])
    click('[data-f="cloze"]')
    assert p.locator(".solution").count() == 1
    assert not js("document.querySelector('.solution').open")
    click("[data-practice]")
    click('[data-retry="J"]')
    assert "1/1" in p.locator(".retry-count").text_content()
    assert js("state.examSession.result.score") == result
    p.reload()
    assert "1/1" in p.locator(".retry-count").last.text_content()
    click('[data-view="exam"]')
    click('[data-ehome]')
    click('[data-eopen="2025-12-3"]')
    assert not p.locator('[data-emode="listening"]').count()
    assert p.locator("[data-goto]").count() == 30
    click('#examSubmit')
    assert '暂无可用答案' in p.locator("#examRoom").inner_text()
    click('[data-ehome]')
    click('[data-eopen="2026-06-1"]')
    click('[data-emode="reading"]')
    p.select_option('[data-blank="27"]', "A")
    js("state.examSession.deadline = Date.now()-1; saveExamSession()")
    p.reload()
    assert js("state.examSession.result.auto")
    assert js("state.examSession.result.score.pending") > 0
    assert not js("state.examSession.result.score.wrong.length")
    assert not p.locator('[data-goto="27"].bad').count()
    print("通过作答、暂停、换项、重载、漏答、重练与超时检查", flush=True)
    click('[data-view="writing"]')
    for kind, selector in [('essay','[data-paperdoc]'), ('trans','[data-paperdoc2]')]:
        click(f'[data-sub="{kind}"]')
        assert p.locator(selector).count() == 9
        p.locator(selector).first.click()
        assert p.locator(f"#{kind}Pane .doc-body").inner_text()
    click('[data-view="plan"]')
    for days, week in [(65,1), (59,1), (58,2), (3,9), (2,10), (0,10), (-1,0), (70,0)]:
        date = js(f"addDays({days})")
        p.fill("#goalDate",date)
        click('#dateForm button[type="submit"]')
        assert js("document.querySelector('.week.current .wk')?.textContent || ''") == (f"W{week}" if week else "")
    js("""localStorage.setItem('cet6.tasks',JSON.stringify({'w1:0':true})); localStorage.removeItem('cet6.goalDate')""")
    p.reload()
    assert p.locator('#goalDate').input_value() == '2026-12-12'
    assert p.locator('[data-task="w1:0"]').get_attribute('aria-pressed') == 'true'
    click('#clearDate')
    assert p.locator('[data-task="self/w1:0"]').get_attribute('aria-pressed') == 'false'
    click('[data-task="self/w1:1"]')
    p.reload()
    assert p.locator('[data-task="self/w1:1"]').get_attribute('aria-pressed') == 'true'
    assert js("""() => {
      const w = wordPool()[0].w;
      state.words[w]={s:4,ok:4,ng:0,due:todayKey()};
      buildTodayQueue(true);
      return state.wordDay.queue[0] === w;
    }""")
    click('[data-view="words"]')
    js("state.wordDay.queue.length = 1; renderWords();")
    click('#wordStart')
    click('#wordShow')
    click('#wordSkip')
    assert "跳过 1 次" in p.locator("#wordSession").inner_text()
    assert not requests, requests
    assert js("""async () => {
      const a = await privateRoom('ab'.repeat(32)), b = await privateRoom('cd'.repeat(32));
      const doc=cloudSnapshot(), text=await sealProgress(a.key, doc);
      if (a.topic===b.topic || "examSession" in doc.data || text.includes("scores")) return false;
      if (JSON.stringify(await openProgress(a.key,text))!==JSON.stringify(doc)) return false;
      try { await openProgress(b.key,text); return false; } catch { return true; }
    }""")
    assert not errors, errors
    print("通过计划边界、旧记录、背词、加密和默认离线检查", flush=True)


def check_sync(browser):
    """Two independent profiles and a retained-message transport in memory."""
    first, second = [browser.new_page(offline=True, viewport={"width":390,"height":844}) for _ in range(2)]
    errors = []
    for page in (first, second):
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("dialog", lambda d: d.accept())
        page.set_default_timeout(7000)
        page.goto(SITE+"#plan")
        page.evaluate("""() => {
          window.retained = null;
          mqttOpen = async () => ({
            subscribe(topic){ this.onMessage(window.retained?.[topic] || ""); },
            async publish(topic, text){ window.retained = {[topic]:text}; },
            close(){}
          });
        }""")
    first.fill("#goalDate","2027-03-10")
    first.click("#dateForm button[type=submit]")
    first.click('[data-task="2027-03-10/w1:1"]')
    first.click("#syncCreate")
    first.wait_for_function("sync.at && !sync.busy")
    first.click("#syncShow")
    code = first.input_value("#syncCode")
    envelope = first.evaluate("window.retained")
    assert len(code) == 64 and "2027-03-10" not in str(envelope) and code not in str(envelope)
    second.evaluate("v=>window.retained=v",envelope)
    second.fill("#syncInput",code)
    second.click("#syncJoin")
    second.wait_for_function("sync.at && !sync.busy")
    assert second.input_value("#goalDate") == "2027-03-10"
    assert second.locator('[data-task="2027-03-10/w1:1"]').get_attribute("aria-pressed") == "true"
    second.click("#syncOff")
    assert second.evaluate('!sync.code && !!state.taskDone["2027-03-10/w1:1"]')
    first.click("#syncOff")
    for width in (320,390,1280):
        first.set_viewport_size({"width":width, "height":850})
        for view in ("plan","words","exam","real","writing","dx","wrong"):
            first.evaluate("v=>switchView(v)",view)
            assert first.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), (width,view)
        first.evaluate('switchView("exam"); openExam("2025-06-1","reading")')
        first.evaluate('document.querySelector("#q46").scrollIntoView({block:"center"})')
        assert first.evaluate("""() => {
          const bar = document.querySelector(".exam-hud").getBoundingClientRect();
          return bar.top >= document.querySelector(".tabs").getBoundingClientRect().bottom - 1 &&
            bar.bottom < document.querySelector("#q46").getBoundingClientRect().top &&
            document.documentElement.scrollWidth <= innerWidth;
        }""")
        first.evaluate("examHome()")
    assert not errors, errors
    print("通过独立设备模拟同步与手机、桌面布局检查", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pl:
        browser = pl.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        page = browser.new_page(timezone_id="Asia/Shanghai", offline=True, reduced_motion="reduce")
        check(page)
        page.close()
        check_sync(browser)
        browser.close()
