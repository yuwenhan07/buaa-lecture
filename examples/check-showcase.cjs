// Usage: node examples/check-showcase.cjs PATH_TO_GENERATED_FOLDER [SCREENSHOT_DIR]
const assert=require("node:assert/strict"),path=require("path"),fs=require("fs");
const {pathToFileURL}=require("url");
const bundled=path.join(require("os").homedir(),".cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules");
const {chromium}=require(require.resolve("playwright",{paths:[__dirname,process.cwd(),bundled]}));
const [folder,shots]=process.argv.slice(2);
const url=file=>pathToFileURL(path.resolve(folder,file)).href;
const cases=[["routes",7,"video"],["rooms",6,"audio"],["matrix",3,null]];
async function test(browser,width){
  const context=await browser.newContext({offline:true,viewport:{width,height:width<600?844:840},reducedMotion:"reduce"});
  const page=await context.newPage(),errors=[];
  page.on("pageerror",error=>errors.push(error.message));
  page.on("request",request=>{if(/^https?:/.test(request.url()))errors.push("Unexpected external request")});
  page.setDefaultTimeout(6500);
  async function check(name){
    await page.evaluate(()=>document.fonts.ready);
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+" overflow at "+width);
    assert.equal(await page.locator(".katex-error,[data-math-error]").count(),0);
    if(shots){
      fs.mkdirSync(shots,{recursive:true});
      await page.screenshot({path:path.join(shots,name+"-"+width+".png")});
    }
  }
  async function ready(){
    await page.waitForFunction(()=>{const v=document.getElementById("v");return v.readyState>=2&&!v.seeking});
  }
  try {
    for(const [i,[name,count,type]] of cases.entries()){
      await page.goto(url("index.html"));
      if(!i)await check("gallery");
      await page.locator("section>a").nth(i).click();
      await page.waitForURL(url(name+"/index.html"));
      if(type)await ready();
      else{
        assert.equal(await page.locator("a.play,form.jump,audio,video").count(),0);
        assert.equal(await page.locator(".sample-time").count(),9);
      }
      await check(name);
      if(!await page.locator(".mm-leaf:visible").count())await page.locator(".mm-all").click();
      const links=await page.locator(".mm-leaf").evaluateAll(list=>list.sort((a,b)=>a.dataset.n-b.dataset.n).map(a=>a.hash));
      assert.equal(links.length,count);
      await page.locator(".mm-start").click();
      for(const [j,hash] of links.entries()){
        await page.locator(hash+".mm-active").waitFor({state:"visible"});
        assert.equal(await page.locator("article:visible").count(),1);
        assert.equal(await page.locator(".mm-count").textContent(),(j+1)+" / "+count);
        assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
        if(type){
          await ready();
          const [start,end]=await page.evaluate(j=>{
            const e=PACK.evidence[PACK.cards[j].primary];
            return [e.t,e.end];
          },j);
          const player=page.locator("#v");
          assert.equal(await player.evaluate(v=>v.localName),type);
          assert(await player.evaluate((v,t)=>v.paused&&Math.abs(v.currentTime-t)<0.15,start));
          if(hash==="#topic-mix"||hash==="#topic-bus")await check("read-"+name);
          if(width>600){
            await player.evaluate(v=>{v.muted=true;v.playbackRate=4});
            await page.locator(".play-primary").click();
            await page.waitForFunction(t=>{const v=document.getElementById("v");return !v.paused&&!v.seeking&&v.currentTime>=t},start);
            await page.waitForFunction(()=>document.getElementById("v").paused);
            const actual=await player.evaluate(v=>v.currentTime);
            assert(Math.abs(actual-end)<0.45,name+" "+hash+" ended at "+actual+" instead of "+end);
          }else if(type==="video"&&j===0){
            await page.locator(".fold-video").click();
            assert(!await player.isVisible());
            await page.locator(".fold-video").click();
            assert(await player.isVisible());
          }
        }
        if(j+1<count)await page.locator(".mm-next").click();
      }
      await page.keyboard.press("Escape");
      await page.locator(".mm-leaf[aria-current]").waitFor({state:"visible"});
      assert.equal(await page.locator(".mm-leaf[aria-current]").getAttribute("href"),links.at(-1));
      if(name==="rooms"){
        await page.locator(".mm-search").fill("铅笔");
        await page.locator(".mm-search").press("Enter");
        await page.locator("#topic-count.mm-active").waitFor({state:"visible"});
        await page.locator(".mm-home").click();
        await page.locator(".mm-search").waitFor({state:"visible"});
        assert.equal(await page.locator(".mm-search").inputValue(),"铅笔");
      }
    }
    await page.goto(url("search.html"));
    assert.equal(await page.locator("a.hit").count(),16);
    await page.locator("input").fill("公交");
    await page.locator(".hit:visible").first().click();
    await page.locator("#topic-bus.mm-active").waitFor({state:"visible"});
    await page.locator(".mm-quiz").click();
    await page.locator("#quiz-1 summary").click();
    await page.locator("#quiz-1 a").click();
    await page.locator("#topic-bus.mm-active").waitFor({state:"visible"});
    assert.deepEqual(errors,[]);
    console.log({width,nodes:16,mediaCues:13,playedToEnd:width>600?13:0,errors});
  } finally {await context.close()}
}
(async()=>{
 const b=await chromium.launch({channel:"chrome",headless:true,args:["--mute-audio"]});
 try{for(const width of [390,1366])await test(b,width)}finally{await b.close()}
})().catch(error=>{console.error(error);process.exitCode=1});
