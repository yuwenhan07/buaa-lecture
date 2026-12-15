// Local functional test only. Intercept all requests, never contact the course.
const fs=require('fs'),assert=require('node:assert/strict'),path=require('path');
const {pathToFileURL}=require('url');
const dir=path.join(require('os').homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules');
const {chromium}=require(require.resolve('playwright',{paths:[__dirname,process.cwd(),dir]}));
const [file,work,shots]=process.argv.slice(2), d=JSON.parse(fs.readFileSync(work)), ref=new URL(d.url);
function sec(t){return String(t).split(':').reduce((a,b)=>60*a+Number(b),0)}
(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true});
  try{
    for(const width of [390,1366]){
      const ctx=await browser.newContext({viewport:{width,height:920},offline:true});
      const errors=[],requests=[];
      await ctx.route(/^https?:/,async r=>{requests.push(r.request().url());await r.fulfill({contentType:'text/plain',body:'mock'})});
      const p=await ctx.newPage();p.on('pageerror',e=>errors.push(e.message));p.setDefaultTimeout(4500);
      await p.goto(pathToFileURL(path.resolve(file)).href);
      await p.evaluate(()=>document.fonts.ready);
      assert.equal(requests.length,0);
      assert.equal(await p.locator('article').count(),d.cards.length);
      if(shots){fs.mkdirSync(shots,{recursive:true});await p.screenshot({path:path.join(shots,width+'.png')})}
      for(const quiz of await p.locator('details summary').all())await quiz.click();
      const result=await p.evaluate(()=>({badMath:!!document.querySelector('[data-math-error],.katex-error')||document.body.innerText.includes('\\(')||document.body.innerText.includes('\\['),
        overflow:document.documentElement.scrollWidth>innerWidth,
        broken:[...document.querySelectorAll('a[href^="#"]')].some(a=>!document.getElementById(a.hash.slice(1))),
        media:document.querySelectorAll('iframe,audio,video').length,
        links:[...document.querySelectorAll('a.play')].map(a=>[a.href,a.querySelector('time').innerText])}));
      assert(!result.badMath&&!result.overflow&&!result.broken&&!result.media,JSON.stringify({...result,links:undefined}));
      const expected=d.cards.flatMap(c=>[c.ref,...(c.steps||[]).map(s=>s.ref),c.quiz?.ref].filter(Boolean)).map(k=>d.evidence.find(v=>v.id===k)).filter(a=>a.kind!=="pdf").map(a=>sec(a.t));
      assert.deepEqual(result.links.map(pair=>sec(pair[1])),expected);
      for(const [href,t] of result.links){
        const url=new URL(href);assert.equal(url.origin+url.pathname,'https://classroom.msa.buaa.edu.cn/livingroom');
        for(const key of ['tenant_code','course_id','sub_id'])assert.equal(url.searchParams.get(key),ref.searchParams.get(key));
        for(const key of url.searchParams.keys())assert(['tenant_code','course_id','sub_id','language','sub_public','note_play'].includes(key));
        assert.equal(url.searchParams.get('note_play'),String(sec(t)));assert(sec(t)<sec(d.duration));
      }
      for(const btn of await p.locator("button.pdf").all()){
        await btn.click();assert(await p.locator("dialog[open] img").evaluate(x=>x.complete&&x.naturalWidth>0));
        await p.locator("dialog[open] button").click();
      }
      const testTime=Math.min(3657,sec(d.duration)-1);
      await p.locator(".jump input").fill(String(testTime));
      const [target]=await Promise.all([ctx.waitForEvent('page',{timeout:5000}),p.locator('.jump button').click()]);
      await target.waitForLoadState();
      const manual=new URL(requests.at(-1));
      assert.equal(manual.searchParams.get('note_play'),String(testTime));assert.equal(manual.searchParams.get('sub_id'),ref.searchParams.get('sub_id'));await target.close();
      if(result.links.length)for(const i of new Set([0,Math.floor(result.links.length/2),result.links.length-1])){
        const [tab]=await Promise.all([ctx.waitForEvent('page',{timeout:5000}),p.locator('a.play').nth(i).click()]);
        await tab.waitForLoadState();assert.equal(requests.at(-1),result.links[i][0]);await tab.close();
      }
      assert.deepEqual(errors,[]);
      console.log({width,links:expected.length,times:new Set(expected).size,clicksIntercepted:requests.length});
      await ctx.close();
    }
  }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
