// Paste the function into the Agent's browser REPL, not into the site.
// Pass only the rendered text of the expanded, unfiltered speech panel.
function lectureRows(text, duration) {
  const rows = [], clean = text.split(/\r?\n/).map(s=>s.trim()).filter(Boolean);
  let t=null;
  for(const s of clean) {
    if (/^\d+:\d\d(?::\d\d)?\s*\/\s*\d+:\d\d|^倍速$|^视频片段$|^课程目录$/.test(s)) break;
    if (/^\d+:[0-5]\d:[0-5]\d$/.test(s)) {
      t=s.split(':').reduce((a,b)=>60*a+Number(b),0);
      if (t>duration || (rows.length && t<rows[rows.length-1][0])) throw Error('检查课次、时间轴及过滤条件');
    } else if(t!==null && t<duration) {
      rows.push([t,s]);t=null;
    }
  }
  if(!rows.length) throw Error('没有可见时间句，请展开语音识别并清除筛选');
  return rows;
}
if(typeof module!=='undefined')module.exports=lectureRows;
