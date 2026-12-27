// Local functional test only. Intercept all requests, never contact the course.
const fs=require('fs'),assert=require('node:assert/strict'),path=require('path');
const {pathToFileURL}=require('url');
const dir=path.join(require('os').homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules');
const {chromium}=require(require.resolve('playwright',{paths:[__dirname,process.cwd(),dir]}));
const [file,work,shots]=process.argv.slice(2), record=JSON.parse(fs.readFileSync(work)), ref=new URL(record.url);
function sec(t){return String(t).split(':').reduce((a,b)=>60*a+Number(b),0)}
(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true});
  try{
    for(const [part,d] of (record.parts||[record]).entries())for(const width of [390,1366]){
      const ctx=await browser.newContext({viewport:{width,height:920},offline:true,reducedMotion:'reduce'});
      const errors=[],requests=[];
      await ctx.route(/^https?:/,async r=>{requests.push(r.request().url());await r.fulfill({contentType:'text/plain',body:'mock'})});
      const p=await ctx.newPage();p.on('pageerror',e=>errors.push(e.message));p.setDefaultTimeout(4500);
      await p.goto(pathToFileURL(path.resolve(file)).href);
      if(record.parts){
        assert.equal(await p.locator(".open").count(),record.clips);
        assert.equal(await p.locator(".native").count(),record.clips);
        if(!part){
          const [download]=await Promise.all([p.waitForEvent("download"),p.locator(".book").click()]);
          assert.equal(await download.failure(),null);
          const check=require("node:child_process").spawnSync("python3",["-B",path.join(__dirname,"mapbook.py"),"check",await download.path()],{encoding:"utf8"});
          assert.equal(check.status,0,check.stderr);
          assert(check.stdout.includes("　"+(record.clips+1)+" 张图"));
        }
        await p.locator(".open").nth(part).click();
        assert.equal(await p.locator(".jump").count(),0);
        assert((await p.locator(".part-index").textContent()).includes("第 "+(part+1)+" / "+record.clips+" 段"));
        const segments=await p.locator("a.play i").allTextContents();
        assert(segments.every(x=>x==="第 "+(part+1)+" 段"));
      }
      await p.evaluate(()=>document.fonts.ready);
      assert.equal(requests.length,0);
      assert.equal(await p.locator('article').count(),d.cards.length);
      if(shots){fs.mkdirSync(shots,{recursive:true});await p.screenshot({path:path.join(shots,(record.parts?'part'+(part+1)+'-':'')+width+'.png')})}
      if(d.mindmap)await checkMap(p,d.cards.map((_,i)=>"k"+(i+1)));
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
        assert.equal(url.searchParams.get('note_play'),record.parts?null:String(sec(t)));assert(sec(t)<sec(d.duration));
      }
      for(const btn of await p.locator("button.pdf").all()){
        await btn.click();assert(await p.locator("dialog[open] img").evaluate(x=>x.complete&&x.naturalWidth>0));
        await p.locator("dialog[open] button").click();
      }
      if(!record.parts){
        const testTime=Math.min(3657,sec(d.duration)-1);
        await p.locator(".jump input").fill(String(testTime));
        const [target]=await Promise.all([ctx.waitForEvent('page',{timeout:5000}),p.locator('.jump button').click()]);
        await target.waitForLoadState();
        const manual=new URL(requests.at(-1));
        assert.equal(manual.searchParams.get('note_play'),String(testTime));assert.equal(manual.searchParams.get('sub_id'),ref.searchParams.get('sub_id'));await target.close();
      }
      if(result.links.length)for(const i of new Set([0,Math.floor(result.links.length/2),result.links.length-1])){
        const [tab]=await Promise.all([ctx.waitForEvent('page',{timeout:5000}),p.locator('a.play').nth(i).click()]);
        await tab.waitForLoadState();assert.equal(requests.at(-1),result.links[i][0]);await tab.close();
      }
      if(record.parts){
        await p.locator(".part-index a").click();
        assert.equal(p.url(),pathToFileURL(path.resolve(file)).href);
      }
      assert.deepEqual(errors,[]);
      console.log({width,clip:part+1,links:expected.length,times:new Set(expected).size,clicksIntercepted:requests.length});
      await ctx.close();
    }
  }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});

// Check navigation against the actual cards, including branches revisited later.
async function checkMap(page, ids) {
  const tree=page.locator("#mindmap");
  const links=tree.locator(".mm-branch a");
  const targets=await links.evaluateAll(nodes=>nodes.map(n=>n.hash.slice(1)));
  if(JSON.stringify(targets.sort())!==JSON.stringify([...ids].sort()))throw Error("map/card mismatch");
  const toggle=tree.locator(".mm-all"), branch=tree.locator("button[aria-controls]").first();
  if(await tree.locator(".mm-branch a:visible").count())await toggle.click();
  if(await tree.locator(".mm-branch a:visible").count())throw Error("map did not collapse");
  await branch.click();
  if(!await links.first().isVisible())throw Error("branch did not expand");
  await branch.click();
  if(await tree.locator(".mm-branch a:visible").count())throw Error("branch did not close");
  const summaries=tree.locator(".mm-sum");
  if(await summaries.count() !== await tree.locator(".mm-sum:visible").count())throw Error("missing branch answers");
  await toggle.click();
  if(await tree.locator(".mm-branch a:visible").count()!==ids.length)throw Error("map did not expand");
  if(await tree.locator(".mm-recall").count()){
    const mask=tree.locator(".mm-recall");
    await mask.click();
    if(await tree.locator(".mm-point:visible,.mm-answer:visible,.mm-sum:visible").count())throw Error("answers visible");
    await mask.click();
    if(await tree.locator(".mm-point:visible").count()!==ids.length)throw Error("restore answers failed");
    const [download]=await Promise.all([page.waitForEvent("download"),tree.locator(".mm-download").click()]);
    if(!download.suggestedFilename().endsWith(".xmind") || await download.failure())throw Error("Xmind download failed");
    const bytes=fs.readFileSync(await download.path());
    if(bytes[0]!==80 || bytes[1]!==75 || !bytes.includes("content.json"))throw Error("invalid Xmind download");
    const check=require("node:child_process").spawnSync("python3",["-B",path.join(__dirname,"mapbook.py"),"check",await download.path()],{encoding:"utf8"});
    if(check.status!==0)throw Error(check.stderr || "Xmind link validation failed");
    await download.delete();
  }
  if(await tree.locator(".mm-practice").count()){
    for(const trial of await tree.locator(".mm-practice").all()){
      const label=await trial.getAttribute("href");await trial.click();
      const exercise=page.locator(label);
      const select=exercise.locator("select"), cases=exercise.locator(".row");
      if(await select.locator("option").count()!==await cases.count()+1)throw Error("exercise count");
      for(let i=0;i<await cases.count();i++){
        await select.selectOption({index:i+1});
        if(!await cases.nth(i).isVisible()||await exercise.locator(".row:visible").count()!==1)throw Error("exercise mismatch");
      }
      await select.selectOption({index:0});
      if(await exercise.locator(".row:visible").count())throw Error("exercise did not reset");
    }
  }
  const target=await links.last().getAttribute("href");
  await links.last().click();
  if(await page.evaluate(()=>location.hash)!==target)throw Error("map link failed");
  await page.locator(target+" .mm-back").click();
  if(await page.evaluate(()=>location.hash)!=="#mindmap")throw Error("return to map failed");
  await checkReader(page,ids);
}

// Search must include the card, and reading order follows the original recording.
async function checkReader(page, ids) {
  const field=page.locator(".mm-search");
  if(!await field.count())return; // A previously built map may have no single-node reader.
  await field.fill("__no_such_topic_47f3__");
  if(await page.locator(".mm-leaf:visible").count())throw Error("unmatched leaves were not hidden");
  await field.fill(await page.locator('.mm-leaf[data-n="1"] strong').textContent());
  await field.press("Enter");
  const active=async id=>{
    await page.waitForFunction(id=>document.querySelector("article.mm-active")?.id===id,id);
    if(await page.locator("article:visible").count()!==1)throw Error("expected a single reading target");
    if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw Error("reader overflow");
  };
  await active(ids[0]);
  if(ids.length>1){
    await page.locator(".mm-next").click();await active(ids[1]);
    await page.keyboard.press("ArrowLeft");await active(ids[0]);
  }
  await page.keyboard.press("Escape");
  await field.waitFor({state:"visible"});
  await field.fill("");
  if(await page.locator('.mm-leaf[aria-current="location"]:visible').getAttribute("href")!=="#"+ids[0])
    throw Error("failed to restore original node");
}
