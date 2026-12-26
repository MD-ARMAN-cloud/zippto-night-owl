"""Optional local browser checks. Run with Playwright and Chromium against the running app."""
from pathlib import Path
from time import perf_counter
from playwright.sync_api import sync_playwright

OUT=Path(__file__).resolve().parents[1]/'reports/figures/dashboard'
URL='http://127.0.0.1:8501'
NAMES=['overview','night_day','profitability','explorer','experiment','quality','growth','ask_owl']
LAST=['Exact metrics and download']*4+['Weekly, city and incremental results','The 12 official questions','Cohort definitions and adjustment','How Ask Owl works']


def settle(p):
    p.wait_for_timeout(850)
    assert not p.locator('[data-testid=stException]').count(),p.locator('body').inner_text()[-400:]


def visit(p,i):
    option=p.locator('.st-key-nav [data-testid=stRadioOption]').nth(i)
    name=option.inner_text()
    option.click()
    p.locator('.mast h1').get_by_text(name,exact=True).wait_for(timeout=18000)
    p.get_by_text(LAST[i],exact=True).first.wait_for(state='attached')
    p.locator('[data-testid=stMain]').evaluate('el=>el.scrollTop=0')
    settle(p)


def measure(p):
    return p.evaluate("""()=>{let n=document.querySelector('[data-testid=stMain]');
      return {height:n.scrollHeight,overflow:n.scrollWidth-n.clientWidth,clipped:
      [...document.querySelectorAll('.kpi,.kpi strong,.note,.mast,.chart-title,.js-plotly-plot,.network,.evidence>div,.strategy,.strategy td')]
      .filter(e=>e.scrollWidth-e.clientWidth>2||e.getBoundingClientRect().right>window.innerWidth+2)
      .map(e=>e.innerText.slice(0,40))}}""")


def label_check(p):
    # Check the actual rendered text, including small screens where stacked
    # labels with insufficient room are automatically hidden by Plotly.
    return p.evaluate("""()=>{let issues=[],values=0;
      for (const plot of document.querySelectorAll('.js-plotly-plot')){
        const rect=plot.getBoundingClientRect();
        const boxes=[...plot.querySelectorAll('.annotation-text,.xtick text,.ytick text,.bartext')]
          .filter(t=>t.getBoundingClientRect().width>0 && getComputedStyle(t).opacity!='0')
          .map(t=>({r:t.getBoundingClientRect(),text:t.textContent}));
        for (let i=0;i<boxes.length;i++){
          const {r,text}=boxes[i];
          if(r.left<rect.left-2||r.right>rect.right+2)issues.push(['clipped',text]);
          for (const other of boxes.slice(i+1)){
            const b=other.r;
            if(Math.min(r.right,b.right)-Math.max(r.left,b.left)>2 &&
               Math.min(r.bottom,b.bottom)-Math.max(r.top,b.top)>2)
              issues.push([text,other.text]);
          }
        }
        values+=plot.querySelectorAll('.annotation-text').length;
      }
      return {values,issues}}""")


def run(browser,width,height):
    p=browser.new_page(viewport={'width':width,'height':height},device_scale_factor=1,accept_downloads=True)
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    t=perf_counter()
    p.goto(URL)
    p.locator('.js-plotly-plot').first.wait_for(timeout=30000)
    print('Width',width,'first chart in seconds',round(perf_counter()-t,2),flush=True)
    for i,name in enumerate(NAMES):
        if i:
            if width<600:
                p.locator('[data-testid=stExpandSidebarButton], [data-testid=stSidebarCollapsedControl], [data-testid=stExpandSidebarButton] button').first.click(timeout=5000)
            visit(p,i)
            if width<600:
                p.mouse.click(width-10,100)
                settle(p)
        else:
            settle(p)
        if i==3:
            p.locator('.st-key-box_drill .js-plotly-plot').wait_for(timeout=18000)
        if name=='ask_owl':
            dest=OUT/('mobile' if width<600 else 'desktop')
            p.screenshot(path=dest/'ask_owl_welcome.png')
            p.get_by_text('Why are night deliveries losing money?',exact=True).first.click()
            p.locator('.owl-line').wait_for(timeout=15000)
            settle(p)
            assert '6,31,513.43' in p.locator('.owl-line').first.inner_text()
        p.get_by_text(LAST[i],exact=True).first.wait_for(state='attached')
        p.wait_for_timeout(550)
        before=measure(p)
        assert before['overflow']<=1 and not before['clipped'],before
        print(width,name,before,flush=True)
        dest=OUT/('mobile' if width<600 else 'desktop')
        dest.mkdir(parents=True,exist_ok=True)
        p.set_viewport_size({'width':width,'height':max(height,before['height']+12)})
        p.wait_for_timeout(700)
        final=measure(p)
        if final['height']>p.viewport_size['height']:
            p.set_viewport_size({'width':width,'height':final['height']+14})
            p.wait_for_timeout(650)
        assert measure(p)['height'] <= p.viewport_size['height']+1
        labels=label_check(p)
        print(name,'chart labels',labels,flush=True)
        assert not labels['issues'] and labels['values']>0
        if i==3:
            assert p.locator('.strategy tbody tr').count()>0
            assert p.locator('[data-testid=stMain] [data-testid=stCaptionContainer]').first.evaluate(
                'el=>getComputedStyle(el).opacity')=='1'
        p.screenshot(path=dest/(name+'.png'))
        p.set_viewport_size({'width':width,'height':height})
        settle(p)
        if name=='ask_owl':
            entry=p.locator('.st-key-owl_entry textarea').first
            entry.fill('What about Mumbai?')
            entry.press('Enter')
            p.get_by_text('Earlier conversation · 1',exact=True).wait_for(timeout=18000)
            settle(p)
            assert 'Mumbai' in p.locator('.st-key-box_owl_1').inner_text()
            assert measure(p)['overflow']<=1
            p.locator('.st-key-box_owl_1').get_by_text('Evidence and methodology',exact=True).click()
            with p.expect_download(timeout=10000) as evidence:
                p.locator('.st-key-box_owl_1').get_by_text('Download evidence',exact=True).click()
            assert b'orders' in evidence.value.path().read_bytes()
            p.get_by_text('Clear conversation',exact=True).click()
            settle(p)
            assert p.locator('.owl-line').count()==0
            print('Ask Owl follow-up, CSV and clear passed',flush=True)
            entry.fill('Compare Hyderabad and Bengaluru night profitability during the third week.')
            entry.press('Enter')
            p.locator('.owl-line').first.wait_for(timeout=15000)
            settle(p)
            response=p.locator('.st-key-box_owl_0').inner_text()
            assert all(s in response for s in ['846.76','33,093.98','W3']),response
            assert measure(p)['overflow']<=1
            p.locator('.st-key-box_owl_0').screenshot(path=dest/'ask_owl_third_week.png')
            print('Verified corrected third-week comparison',width,flush=True)
    if width>600:
        if 'growth' in NAMES:
            visit(p,6)
            p.locator('.st-key-forecast_policy [data-testid=stRadioOption]').nth(1).click()
            p.get_by_text('Conditional scenario · Network',exact=True).wait_for()
            settle(p)
            with p.expect_download(timeout=8000) as forecast:
                p.get_by_text('Download daily, weekly and total results',exact=True).click()
            assert b'All paid' in forecast.value.path().read_bytes()
            visit(p,5)
        with p.expect_download(timeout=8000) as event:
            p.get_by_text('Download answers and SQL',exact=True).click()
        assert b'question_number' in event.value.path().read_bytes()
        visit(p,0)
        p.locator('.st-key-band [data-testid=stRadioOption]').nth(1).click()
        p.locator('.scope').get_by_text('Night',exact=True).wait_for()
        settle(p)
        assert 'Night' in p.locator('.scope').inner_text()
        visit(p,2)
        lever=p.locator('.st-key-scenario_demand input[type=range]')
        lever.press('ArrowRight')
        settle(p)
        assert lever.input_value()=='5'
        p.locator('.st-key-reset_scenario button').click()
        settle(p)
        assert lever.input_value()=='0'
        p.locator('.st-key-reset button').click()
        p.get_by_text('All post-launch orders',exact=True).first.wait_for()
        print('Download, navigation, band filter and scenario reset passed.',flush=True)
    print('Page errors',errors,flush=True)
    assert not errors
    p.close()


if __name__=='__main__':
    with sync_playwright() as pw:
        b=pw.chromium.launch()
        run(b,1440,980)
        run(b,390,844)
        b.close()
