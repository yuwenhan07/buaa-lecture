// Test the actual local page, including legacy packs. No network or persistent profile.
const fs = require("fs"), path = require("path"), {pathToFileURL} = require("url");
const [file, chrome, shots] = process.argv.slice(2);
const bundled = path.join(require("os").homedir(), ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules");
const {chromium} = require(require.resolve("playwright", {paths:[__dirname, process.cwd(), bundled]}));
async function check(browser,width) {
  const page = await browser.newPage({viewport:{width,height:900},offline:true});
  const errors = [], warnings = [], tested = [];
  page.setDefaultTimeout(8000);
  page.on("pageerror", e=>errors.push(e.message));
  await page.route(/^https?:/i,r=>r.abort());
  try {
    await page.goto(pathToFileURL(file).href+"?check=1");
    await page.waitForFunction(()=>document.body.dataset.check && (document.getElementById("v")?.readyState || document.getElementById("v")?.error));
    const rep = await page.evaluate(()=>{
      const v=document.getElementById("v"), p=window.PACK;
      const r=JSON.parse(document.body.dataset.check);
      if (v.localName!==(p.meta.mediaKind||"video")) r.errors.push("incorrect player for media type");
      r.media = v.error ? "media failed: "+v.error.code : v.duration;
      if (!Number.isFinite(v.duration) || Math.abs(v.duration-p.meta.duration)>1) r.errors.push("media unavailable or duration mismatch");
      const raw=document.querySelector("main").cloneNode(true);
      raw.querySelectorAll(".katex").forEach(k=>k.remove());
      if(raw.textContent.includes("\\(") || raw.textContent.includes("\\[")) r.errors.push("unrendered math delimiter");
      const anchors=[...document.querySelectorAll("[data-t]")];
      if(anchors.some(a=> !a.dataset.t.trim() || !(+a.dataset.t>=0 && +a.dataset.t<v.duration))) r.errors.push("invalid timestamp");
      const q=p.quiz.filter((x,i)=>x.t!=null && x.t===p.cards[i]?.t?.[0]).length;
      if(q>1) r.reusedQuizStarts=q;
      const buttons=[...document.querySelectorAll(".q [data-t],.step [data-t],.row [data-t],.quote [data-t],td [data-t],.signal [data-t]")];
      const candidates=[], times=new Set();
      for(const selector of [".q",".step",".quote",".signal",".row","td",null]){
        for(const b of buttons){
          if(selector && !b.closest(selector) || times.has(b.dataset.t)) continue;
          times.add(b.dataset.t); candidates.push(anchors.indexOf(b));
          if(selector || candidates.length>=5) break;
        }
        if(candidates.length>=5)break;
      }
      r.samples=candidates;
      return r;
    });
    errors.push(...rep.errors);
    if(rep.katexErrors || rep.brokenImages.length || rep.overflow.offenders.length || rep.overflow.scrollWidth>rep.overflow.innerWidth) errors.push("render failure");
    if(rep.reusedQuizStarts) warnings.push(rep.reusedQuizStarts+" quiz times equal corresponding card starts, review manually");
    if(shots){
      fs.mkdirSync(shots,{recursive:true});
      await page.evaluate(()=>{document.querySelectorAll("details").forEach(d=>d.open=false)});
      await page.screenshot({path:path.join(shots,"top_"+width+".png")});
      await page.evaluate(()=>{document.querySelectorAll("details").forEach(d=>d.open=true)});
    }
    if(await page.evaluate(()=>!!window.PACK.tree))await checkMap(page,await page.evaluate(()=>window.PACK.cards.map(c=>"topic-"+c.id)));
    if(!rep.samples.length) warnings.push("no playable content anchors sampled");
    if(!errors.length) for(const index of rep.samples){
      const [time,target]=await page.evaluate(i=>{
        const b=document.querySelectorAll("[data-t]")[i], v=document.getElementById("v");
        v.muted=true;

        return [Number(b.dataset.t), Number(b.dataset.seek ?? Math.max(0, Number(b.dataset.t)-2))];
      },index);
      await page.locator("[data-t]").nth(index).click();
      await page.waitForFunction(t=>{
        const v=document.getElementById("v");
        return !v.seeking && !v.paused && v.readyState>=2 && Math.abs(v.currentTime-t)<1.25;
      },target);
      await page.evaluate(()=>document.getElementById("v").pause());
      tested.push(time);
    }
    // Seek near the end of one real speech interval so a long clip doesn't slow every check.
    const interval=page.locator("button[data-end]:visible").first();
    let autoPause=null;
    if(!errors.length && await interval.count()){
      autoPause=await interval.evaluate(button=>{
        const v=document.getElementById("v");
        const end=Number(button.dataset.end);
        v.muted=true;button.click();
        v.currentTime=Math.max(Number(button.dataset.t),end-0.7);
        return end;
      });
      await page.waitForFunction(end=>{
        const v=document.getElementById("v");
        return !v.seeking && v.paused && Math.abs(v.currentTime-end)<0.4;
      },autoPause);
    }
    console.log(JSON.stringify({width,media:rep.media,counts:rep.counts,seek:tested,autoPause,warnings,errors,broken:rep.brokenImages,katexErrors:rep.katexErrors,overflow:rep.overflow}));
    if(errors.length)process.exitCode=1;
  } finally {await page.close()}
}
(async()=>{
  const browser=await chromium.launch({executablePath:chrome,headless:true,args:["--mute-audio"]});
  try {for(const width of [500,1400]) await check(browser,width)}
  finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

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
