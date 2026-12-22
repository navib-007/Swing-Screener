// The component controls the view. All quotes, rankings, and exit decisions come from Python.
const icons = {
  grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  scan:'M3 8V5a2 2 0 0 1 2-2h3m8 0h3a2 2 0 0 1 2 2v3M3 16v3a2 2 0 0 0 2 2h3m8 0h3a2 2 0 0 0 2-2v-3M2 12h20M7 8h2m6 8h2',
  spark:'M10 4q1 8 8 9-7 1-8 9-1-8-8-9 7-1 8-9ZM19 2v6m-3-3h6',
  calc:'M6 2h12a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2ZM8 6h8v3H8zM8 13h.1m3.9 0h.1m3.9 0h.1M8 17h.1m3.9 0h.1m3.9 0h.1',
  settings:'M9 4 10 2h4l1 2 2 .9 2-.1 2 3.5-1 2v3.4l1 2-2 3.5-2-.1-2 .9-1 2h-4l-1-2-2-.9-2 .1-2-3.5 1-2v-3.4l-1-2 2-3.5 2 .1ZM15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0',
  sliders:'M3 7h4m5 0h9M3 17h9m5 0h4M12 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M17 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0',
  help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 0 1 6 0c0 3-3 2-3 5m0 3h.01',
  moon:'M20.7 13.4A9 9 0 0 1 10.6 3.3a9 9 0 1 0 10.1 10.1Z',
  sun:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.4 1.4m11.2 11.2L19 19M5 19l1.4-1.4M17.6 6.4 19 5',
  menu:'M3 6h18M3 12h18M3 18h18', x:'m6 6 12 12M6 18 18 6',
  flask:'M9 3h6m-5 0v7l-6 9q-1 2 1 2h14q2 0 1-2l-6-9V3M7.5 14h9',
  refresh:'M20 11a8.3 8.3 0 0 0-14-5L3 9m0-6v6h6m-5 4a8.3 8.3 0 0 0 14 5l3-3m0 6v-6h-6',
  date:'M5 5h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2ZM7 3v4m10-4v4M3 11h18',
  clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2',
  rise:'M5 19 19 5M5 5h14v14', fall:'M5 5l14 14M5 19h14V5', next:'m9 5 7 7-7 7',
  down:'m6 9 6 6 6-6', sort:'M8 20V4L4 8m12-4v16l4-4',
  download:'M12 3v12m-5-5 5 5 5-5M4 15v4q0 2 2 2h12q2 0 2-2v-4',
  info:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 16v-5m0-3h.01',
  chart:'M3 18 10 11l4 4 7-9m-6 0h6v6',
  filter:'M3 6h18M6 12h12M9 18h6',
  trophy:'M6 3h12v6a6 6 0 1 1-12 0zM6 5H2q0 7 5 7M18 5h4q0 7-5 7m-5 3v5m-4 1h8',
  brief:'M9 7V5q0-2 2-2h2q2 0 2 2v2M5 7h14q2 0 2 2v9q0 2-2 2H5q-2 0-2-2V9q0-2 2-2ZM3 12q9 3 18 0m-9 0v3',
  layers:'M2 8l10-5 10 5-10 5zM2 12l10 5 10-5M2 16l10 5 10-5',
  history:'M3 12a9 9 0 1 0 2-6L3 9m0-5v5h5m4-2v5l3 2',
  book:'M12 5q-5-3-10-1v15q5-2 10 1 5-3 10-1V4q-5-2-10 1Zm0 0v15',
  check:'M4 12l5 5L20 6',
};
const icon = (name, size=18) => `<svg class="icon i-${name}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[name]}"/></svg>`;
const esc = value => String(value??'').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const format = new Intl.NumberFormat('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2});
const whole = new Intl.NumberFormat('en-IN',{maximumFractionDigits:0});
const money = n => n==null ? '—' : '₹'+format.format(n/100);
const price = n => n==null ? '—' : '₹'+whole.format(n/100);
const sign = n => n>0 ? '+' : n<0 ? '−' : '';
const tone = n => n>0 ? 'green' : n<0 ? 'red' : '';
const profit = n => n==null ? '—' : sign(n)+money(Math.abs(n));
const percent = n => n==null ? '—' : sign(n)+Math.abs(n).toFixed(2)+'%';
const date = (s,year=false) => s ? new Date(s+'T00:00:00Z').toLocaleDateString('en-GB',
  {day:'numeric',month:'short',year:year?'numeric':undefined,timeZone:'UTC'}) : '—';
const week = s => {
  const d=new Date(s+'T00:00:00Z');
  d.setUTCDate(d.getUTCDate()-(d.getUTCDay()+6)%7);
  return d.toISOString().slice(0,10);
};
const chip = n => n==null ? '—' : `<span class="gain ${tone(n)}">${n ? icon(n>0?'rise':'fall',14) : ''}${percent(n)}</span>`;
const pages = [['weekly','grid','Weekly picks'],['classic','scan','Classic screen'],['ai','spark','AI research'],['size','calc','Position size']];
function nav(page,dark) {
  const links=pages.map(([id,i,name]) => `<a href="?view=${id}" ${page===id?'aria-current="page"':''}>${icon(i)}${name}</a>`).join('');
  return `<header><div class="wrap top">
    <a href="?view=weekly" class="brand" aria-label="Screeni-py home">
    <svg viewBox="0 0 36 36" width="36" height="36" aria-hidden="true"><rect width="36" height="36" rx="10" fill="#2f5ef4"/>
    <path d="M9 25v-4m6 4v-8m6 8v-5m6 5V14" stroke="#ffffff" stroke-width="3" stroke-linecap="round"/>
    <path d="m8 16 7-6 5 3 7-6" stroke="#b2e7ff" stroke-width="2.2" stroke-linecap="round" fill="none" stroke-linejoin="round"/></svg>Screeni-py</a>
    <nav>${links}</nav><div class="tools">
    ${page==='weekly'?`<button data-act="theme" class="plain" aria-label="Switch to ${dark?'light':'dark'} mode" title="Switch theme">${icon(dark?'sun':'moon',20)}</button><i></i>`:''}
    <a class="plain" href="?view=config" aria-label="Configuration" title="Configuration">${icon('settings',21)}</a>
    <a class="plain about" href="?view=about" aria-label="About Screeni-py" title="About Screeni-py">${icon('help',20)}</a>
    <button class="plain hamburger" data-act="menu" aria-label="Menu">${icon('menu',23)}</button></div></div></header>`;
}

function sparkline(points,id,big=false) {
  if(!points || points.length<2) return '—';
  const prices=points.map(p=>p[1]), lo=Math.min(...prices), hi=Math.max(...prices);
  const W=big?540:108, H=big?132:36, margin=4;
  const xy=prices.map((n,i)=>[margin+(W-margin*2)*i/(points.length-1),margin+(H-margin*2)*(hi===lo?0.5:(hi-n)/(hi-lo))]);
  const d=xy.map(([x,y],i)=>`${i?'L':'M'}${x.toFixed(1)} ${y.toFixed(1)}`).join(' ');
  const [x,y]=xy.at(-1), label=`${points.length} closing prices, ${date(points[0][0])} to ${date(points.at(-1)[0])}, ${price(prices[0])} to ${price(prices.at(-1))}`;
  return `<svg class="spark ${prices.at(-1)>=prices[0]?'green':'red'}" viewBox="0 0 ${W} ${H}" role="img" aria-label="${label}" preserveAspectRatio="none">
  <title>${label}</title><defs><linearGradient id="g-${id}" x1="0" x2="0" y1="0" y2="1">
  <stop stop-color="currentColor" stop-opacity=".21"/><stop offset="100%" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs>
  <path d="${d} V${H} H${margin}Z" fill="url(#g-${id})"/>
  <path d="${d}" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round" stroke-width="${big?2.4:1.9}" vector-effect="non-scaling-stroke"/>
  <circle cx="${x}" cy="${y}" r="${big?3.8:2.5}" fill="currentColor"/></svg>`;
}

function metrics(data) {
  const priced=data.active.filter(p=>p.change!=null), a=data.account;
  const winners=priced.filter(p=>p.change>0).length, losers=priced.filter(p=>p.change<0).length;
  const best=[...priced].sort((a,b)=>b.change-a.change)[0];
  const count=data.active.length;
  const waves=Array.from({length:21},(_,i)=>`<path d="M-10 ${76+i*3} C75 ${10+i*3} 91 ${170-i*2} 165 ${77+i*1.5} S258 ${55+i*3} 312 ${5+i*3}" />`).join('');
  return `<div class="metrics">
    <section class="avg cash-card">
      <svg viewBox="0 0 300 133" preserveAspectRatio="none" fill="none" stroke="#fff" stroke-width=".8" aria-hidden="true">${waves}</svg>
      <h3>Overall P/L <button class="metric-link" aria-label="View profit and loss breakdown" data-act="account">${icon('info',16)}</button></h3>
      <strong>${profit(a.total)}</strong>
      <small>${a.total==null?'Awaiting verified prices':percent(a.return_pct)+' on ₹'+(a.corpus/100).toLocaleString('en-IN')}</small>
    </section>
    <section class="cash-card capital">
      <h3>Portfolio value <button class="metric-link" data-act="account" aria-label="View portfolio allocation">${icon('next',17)}</button></h3>
      <strong>${money(a.value)}</strong><small>${money(a.cash)} in cash</small>
    </section>
    <section class="split"><h3>Gainers &amp; losers</h3>
      <strong><b class="green">${icon('rise',21)}${winners}</b><i></i><b class="red">${icon('fall',21)}${losers}</b></strong>
      <div class="splitbar" aria-label="${winners} gainers and ${losers} losers"><i style="flex:${winners}"></i><i style="flex:${count-winners-losers}"></i><i style="flex:${losers}"></i></div>
    </section>
    <section class="best"><h3>Top performer</h3><strong>${esc(best?.symbol||'—')}</strong>
      <small class="${tone(best?.change)}">${percent(best?.change)} <span>since entry</span></small>
      <span class="award">${icon('trophy',24)}</span>
    </section>
  </div>`;
}

function identity(p){
  return `<span class="stock"><span class="avatar a${p.slot}" aria-hidden="true">${esc(p.symbol[0])}</span>
    <span><b>${esc(p.symbol)}</b><small>${esc(p.setup.name)}</small></span></span>`;
}

function levels(p) {
  const pct=n=>Math.min(100,Math.max(0,100*(n-p.stop)/(p.target-p.stop)));
  return `<span class="levels" title="Entry tick and latest close dot. Risk to reward 1:${p.multiple}">
    <span><b class="red">${price(p.stop)}</b><b class="green">${price(p.target)}</b></span>
    <span class="track" style="--entry:${pct(p.entry??p.reference)}%">${p.last==null?'':`<i style="left:${pct(p.last)}%"></i>`}</span></span>`;
}

function row(p,prices){
  const state=p.pending_exit?'Exit queued':p.status==='Open'?(p.sessions?`Day ${p.sessions}`:'At close'):esc(p.status);
  return `<button class="position cols" data-act="stock" data-slot="${p.slot}">
    ${identity(p)}
    <span class="trend" data-label="20-session trend">${sparkline(prices[p.symbol],p.slot)}</span>
    <span class="entry" data-label="${p.entry?'Entry':'Reference'}">${price(p.entry??p.reference)}<small>${p.entry?p.quantity+(p.quantity===1?' share':' shares'):'Reference'}</small></span>
    <span class="latest" data-label="Latest">${price(p.last)}</span>
    <span class="pl ${tone(p.total)}" data-label="Profit / loss">${profit(p.total)}<small>${p.pnl==null?"":profit(p.pnl)+" /sh"}</small></span>
    <span class="ret">${chip(p.change)}</span>
    <span class="band" data-label="Stop loss / Target">${levels(p)}</span>
    <span class="score" data-label="Score"><b>${p.score.toFixed(1)}</b></span>
    <span class="due" data-label="Exit by">${date(p.deadline)}<small>${state}</small></span>${icon('next',17)}
  </button>`;
}

function positions(data,state) {
  const list=data.active.filter(p=>state.filter==='all'||(state.filter==='up'?p.change>0:p.change<0));
  const key=state.sort;
  if(key) list.sort((a,b)=>a[key]==null&&b[key]==null?0:a[key]==null?1:b[key]==null?-1:state.dir*(typeof a[key]==='string'?a[key].localeCompare(b[key]):a[key]-b[key]));
  const col=(id,label,hint='')=>`<button data-act="sort" data-key="${id}" title="${esc(hint||'Sort by '+label)}" class="${key===id?'sorted':''}">${label}${key===id?(state.dir===1?' ↑':' ↓'):icon('sort',13)}</button>`;
  return `<div class="cols heads">${col('symbol','Stock')}<span>20D trend</span>${col('entry','Entry')}
    ${col('last','Latest','Latest NSE close')}${col('total','P/L','Profit or loss for all shares since entry')}
    ${col('change','Return','Percentage since entry')}<span class="rangehead">Stop loss <span>Target</span></span>
    ${col('score','Score','Selection score out of 100')}${col('deadline','Exit by')}</div>
    ${list.map(p=>row(p,data.prices)).join('')||`<p class="empty">${data.active.length?'No matches. Try All picks.':'Waiting for qualifying stocks.'}</p>`}
    <footer class="totals">
      <span>Open P/L <b class="${tone(data.account.unrealized)}">${profit(data.account.unrealized)}</b></span>
      <span>Realized P/L <b class="${tone(data.account.realized)}">${profit(data.account.realized)}</b></span>
      <button class="allocation" data-act="account">Portfolio breakdown ${icon('next',14)}</button>
      <span class="legend"><i></i> Entry <b></b> Latest</span>
    </footer>`;
}

function allocation(data) {
  const a=data.account;
  const line=(label,n,isPL=false)=>`<div><span>${label}</span><b class="${isPL?tone(n):''}">${isPL?profit(n):money(n)}</b></div>`;
  return `<h2>Portfolio breakdown</h2><p>Paper trading · ${date(data.day,true)} · Gross returns before costs and taxes</p>
    <div class="account-lines">
      ${line('Contributed capital',a.corpus)}${line('Realized P/L',a.realized,true)}${line('Open P/L',a.unrealized,true)}
      ${line('Overall P/L',a.total,true)}${line('Portfolio value',a.value)}
    </div>
    <h2>Capital by slot</h2>
    <div class="scroll"><table><thead><tr><th>Stock</th><th>Shares</th><th>Cost</th><th>Cash</th></tr></thead>
      <tbody>${data.balances.map((balance,i)=>{
        const p=data.active.find(v=>v.slot===i+1), cost=p?.cost??0;
        return `<tr><td>${i+1} · ${p?esc(p.symbol):balance==null?'Unpriced':'Vacant'}${p&&!p.entry?'<small>Pending</small>':''}</td>
          <td>${p?.quantity??0}</td><td>${money(cost)}</td><td>${money(balance==null?null:balance-cost)}</td></tr>`;
      }).join('')}${a.reserve?'<tr><td>Cash held for unpriced slots</td><td></td><td></td><td>'+money(a.reserve)+'</td></tr>':''}<tr><td><b>Total</b></td><td></td><td><b>${money(a.invested)}</b></td><td><b>${money(a.cash)}</b></td></tr></tbody></table></div>
    <p>Contributed capital per slot is ₹${(a.corpus/100/data.slots).toLocaleString('en-IN')}. A replacement uses the exit proceeds and leftover cash in its slot to buy whole shares. Cash includes amounts awaiting entry.</p>
    <button class="btn" data-act="account-csv">${icon('download',16)} Export daily totals</button>`;
}

function distanceFromHigh(distance) {
  return distance===0?'at the previous 20-session high':
    `${Math.abs(distance).toFixed(2)}% ${distance>0?'above':'below'} the previous 20-session high`;
}

function holdReview(p,data,points) {
  if(!p.quantity) return '';
  if(p.last==null||p.note) return `<section class="hold-review"><h3>Hold review</h3>
    <p>Review the price data first. There is no verified closing price for this position.</p></section>`;
  const distance = level => percent(100*(level-p.last)/p.last);
  const remaining = Math.max(0,data.maxSessions-p.sessions);
  let heading='Trend needs review';
  let reason='A full set of 20 verified session closes is needed to check the trend.';
  if(points.length===20&&points.at(-1)[0]===data.day&&points.at(-1)[1]===p.last){
    const average=points.reduce((sum,[,close])=>sum+close,0)/points.length;
    const change5=100*(p.last/points.at(-6)[1]-1);
    const relation=p.last>average?'above':p.last<average?'below':'at';
    const trendSupportsHold=p.last>average&&change5>0;
    const roomToTarget=p.target-p.last;
    const roomToStop=p.last-p.stop;
    heading=trendSupportsHold?'Trend supports holding':'Recent trend gives a reason to review';
    reason=`The close is ${relation} its 20-session average of ${price(average)}. The five-session move is ${percent(change5)}.`;
    if(trendSupportsHold&&roomToTarget<=roomToStop){
      heading='Uptrend, with limited room to target';
      reason+=' The target is no farther away than the stop.';
    }
  }
  return `<section class="hold-review">
    <h3>${heading}</h3><p>${reason}</p>
    <small>As of ${date(data.day,true)} · To target ${distance(p.target)} · To stop ${distance(p.stop)}
      · Up to ${remaining} more sessions, or ${date(p.deadline)} if sooner</small>
  </section>`;
}

function manualExit(p) {
  if(!p.quantity) return '';
  return `<section class="manual-exit">
    ${p.pending_exit?`<p>Paper exit queued for the first verified NSE close from <b>${date(p.pending_exit,true)}</b>.</p>
      <button class="btn" data-act="cancel-exit" data-key="${esc(p.key)}">Cancel pending exit</button>`:
      `<p>Queue a sale at a future NSE close. Requests from 3:30 PM IST onward start the next trading day.
        Update prices processes eligible exits after 6 PM IST.</p>
      <button class="btn exit-btn" data-act="queue-exit" data-key="${esc(p.key)}">Queue paper sell</button>`}
  </section>`;
}

function detail(p,data) {
  const s=p.setup, points=data.prices[p.symbol]||[], basis=p.entry??p.reference;
  const kv=(label,value)=>`<span><small>${label}</small><b>${value}</b></span>`;
  const trend=s.sma50>s.sma200?'above':s.sma50<s.sma200?'below':'equal to';
  return `<div class="stockhead">${identity(p)}${chip(p.change)}</div>
    <p class="sub">${esc(s.industry)} · Ranked ${date(p.ranked,true)} · Score ${p.score.toFixed(2)}/100</p>
    <p>${p.entry?`${p.quantity} shares · ${money(p.cost)} invested · ${date(p.opened,true)} at the ${p.fill.toLowerCase()}`:'Awaiting the next open'} · Slot ${p.slot} · ${money(p.capital)} allocated</p>
    ${p.note?`<p class="notice">${esc(p.note)}</p>`:''}
    <div class="kv">${kv(p.entry?'Entry':'Reference',price(basis))}${kv('Latest',price(p.last))}
    ${kv('Position P/L',`<span class="${tone(p.total)}">${profit(p.total)}</span>`)}
    ${kv('P/L per share',`<span class="${tone(p.pnl)}">${profit(p.pnl)}</span>`)}${kv('Exit by',date(p.deadline,true))}</div>
    ${holdReview(p,data,points)}${manualExit(p)}
    ${points.length>1?`<section class="plot"><div><b>NSE closing prices</b><small>${points.length} sessions</small></div>
    ${sparkline(points,'detail',true)}<div><small>${date(points[0][0])} · ${price(points[0][1])}</small><small>${date(points.at(-1)[0])} · ${price(points.at(-1)[1])}</small></div></section>`:''}
    <h2>Why this stock?</h2>
    <div class="facts">
    <p><b>Momentum</b> The stock gained ${s.momentum.toFixed(2)}% over 20 sessions. RSI was ${s.rsi.toFixed(1)}. Its 50-day average was ${trend} its 200-day average.</p>
    <p><b>Breakout potential</b> The close was ${distanceFromHigh(s.distance_high)}. The prior 10-session range was ${s.base_range.toFixed(2)}%.</p>
    <p><b>Trading activity</b> Volume was ${s.volume_ratio.toFixed(2)}× its usual 20-session level. Average turnover was ₹${s.turnover_cr} crore per day.</p></div>
    <h2>Trade plan · 1:${p.multiple}</h2>
    <div class="rangehead"><span>Stop loss</span><span>Target</span></div>${levels(p)}
    <p>Planned risk is <b>${price(s.risk)} per share</b>. The five-session low was ₹${whole.format(s.swing_low)} and the 14-session average true range was ₹${whole.format(s.atr)}. The target needs a ${(100*p.multiple*s.risk/basis).toFixed(1)}% rise from ${p.entry?'entry':'the reference price'}.</p>
    <div class="kv">${data.multiples.map(m=>kv(`1:${m}${p.multiple===m?' · selected':''}`,price(basis+s.risk*m))).join('')}</div>
    <p class="sub">${p.entry?'Only the selected target applies to this pick.':'Reference levels are provisional until the next market open.'} Scores measure fit to the rules. They cannot predict returns.</p>`;
}

const scoreWeights = [
  ['20-session momentum',35],['Relative volume',25],['Distance from previous high',20],
  ['50-day average above 200-day',10],['Tight 10-session range',10]
];
const stockFilters = `We require 201 consistent sessions, a price of at least ₹100 and 20-session average turnover of at least ₹10 crore.
  The close must be above the 50-day average and a rising 20-day average. The stock must have gained over 20 sessions,
  have RSI of 50–65 and close between 5% below and 3% above the previous 20-session high.
  The planned stop can be at most 7% below the reference close.`;

function scanPick(s,rank,held) {
  return `<article class="scan-pick">
    <div class="scan-pick-head"><div><h3>${rank}. ${esc(s.symbol)}</h3><small>${esc(s.name)} · ${esc(s.industry)}
      ${held?' · In active picks':''}</small></div><span class="scan-score"><b>${s.score.toFixed(2)}</b> / 100</span></div>
    <dl class="scan-levels">
      <div><dt>Entry reference</dt><dd>${price(s.reference)}</dd></div>
      <div><dt>Stop-loss</dt><dd class="red">${price(s.stop)}</dd></div>
      <div><dt>Target</dt><dd class="green">${price(s.target)}</dd></div>
    </dl>
    ${s.deadline?`<small class="scan-deadline">Exit by <b>${date(s.deadline,true)}</b> · Risk ${price(s.risk)} per share</small>`:''}
    <p><b>Why it qualified</b> It gained ${s.momentum.toFixed(2)}% over 20 sessions and closed ${distanceFromHigh(s.distance_high)}.</p>
    <small>RSI ${s.rsi.toFixed(1)} · Volume ${s.volume_ratio.toFixed(2)}× its prior 20-session average
      · ₹${s.turnover_cr} crore average daily turnover · ${s.base_range.toFixed(2)}% prior 10-session range
      ${s.sma50>s.sma200?' · 50-day average above 200-day average':''}</small>
  </article>`;
}

function scanResults(data) {
  const {count,day,rows,members,multiple}=data.scan;
  const held=new Set(data.active.map(p=>p.symbol));
  return `<h2>Weekly scan results</h2>
    <p class="scan-meta">${date(day,true)} close · ${rows.length} shortlisted · ${count} qualified from ${members} index members</p>
    <section class="scan-strategy">
      <h3>Momentum near a recent high</h3>
      <p>The scan looks for liquid stocks in an uptrend that are trading near their previous 20-session high.</p>
      <details><summary>How stocks qualify and rank</summary>
        <p>${stockFilters}</p>
        <ul>${scoreWeights.map(([label,points])=>`<li>${label} <b>${points} points</b></li>`).join('')}</ul>
        <p>Momentum and volume are ranked against other liquid stocks. The two-stock limit per industry can move a lower-scoring stock into the shortlist. The score measures fit to the rules.</p>
        <p>The stop is one risk amount below the entry reference. The target is the selected multiple of that risk above it. Risk uses the five-session low and 14-session average true range.</p>
      </details>
    </section>
    ${rows.length?`
      ${multiple==null?`<p class="notice">This saved scan has reference prices only. Run a new weekly scan for stops and targets.</p>`:
        `<p class="scan-meta"><b>Risk to reward 1:${multiple}</b> · Prices shown in whole rupees<br>
        Entry reference is the scan-day close. If selected as a new signal, the pick uses the next open and recalculates its stop and target from the fill.
        Existing positions keep their own levels.</p>`}
      <div class="scan-picks">${rows.map((s,i)=>scanPick(s,i+1,held.has(s.symbol))).join('')}</div>
      <button data-act="shortlist" class="btn">${icon('download',16)} Export shortlist</button>`:
      '<p>No qualifying setups at this close.</p>'}`;
}

function riskSettings(data) {
  return `<h2>Risk settings</h2><p>Choose risk to reward for <b>future picks</b>. Current entries, stops and targets stay fixed.</p>
    <fieldset><legend>Target for ₹10 risk per share</legend>
    ${data.multiples.map(m=>`<label><input type="radio" name="multiple" value="${m}" ${m===data.multiple?'checked':''}>
      <b>1:${m}</b><span>₹${m*10} potential gain</span></label>`).join('')}</fieldset>
    <p>Higher targets require larger moves within the same three-week window. A gap through a stop can lead to a larger loss.</p>
    <button class="btn primary" data-act="reward">Apply to future picks</button>`;
}

function strategy(data) {
  const study=data.study;
  return `<div class="method">
    <div class="explain"><article><h2>How stocks qualify</h2>
    <p>At the latest close, ${data.qualified} stocks passed the screen. We matched ${data.quoted} regular equity quotes across ${data.members} members of the Nifty Total Market index.</p>
    <p>${stockFilters}</p></article>
    <article><h2>Selection score</h2>
    ${scoreWeights.map(([name,n])=>`<div class="weight"><span>${name}</span><i><b style="width:${n/35*100}%"></b></i><b>${n}</b></div>`).join('')}
    <p>Momentum and volume use percentiles among liquid stocks. The score measures fit out of 100. It does not predict the odds of a profit. Each industry can fill up to two slots.</p></article></div>
    <details open><summary>Entry, stop loss and target</summary>
    <p>New signals enter at the next trading session’s open. Replacements can enter at the exit day’s close using the previous session’s rankings. Risk per share is the larger of 1.5 times the 14-session average true range (ATR) and the distance from the reference close to the five-session low plus 0.1 ATR.</p>
    <p>Subtract this risk from entry for the stop. Add the risk multiplied by the selected reward for the target. Once entered, both levels stay fixed.</p></details>
    <details><summary>Daily checks and replacements</summary>
    <p>The 6 PM IST weekday update uses NSE daily highs and lows. A gap beyond a level fills at the opening price. When a bar touches both levels after opening between them, the stop counts first.</p>
    <p>Positions expire after 15 sessions or 21 calendar days from selection, whichever comes first. Surviving positions carry into the next week. Exited stocks cannot re-enter on the same day.</p>
    <p>Contributed capital is ₹${(data.account.corpus/100/data.slots).toLocaleString('en-IN')} per slot. After a stop, target or time exit, the tracker uses the proceeds and spare cash in that slot to buy whole shares of the highest-ranked eligible standby stock from the previous session.</p>
    <p>The simulation assumes immediate access to proceeds and a fill at the NSE close. This also applies to time exits at the close. The replacement’s first stop and target checks are on the next session. Actual closing fills are not guaranteed.</p>
    <p>If no standby qualifies, the latest eligible signal waits for the next open. Without a valid signal, cash remains available for the next check. An unpriced sale blocks reinvestment in that slot until reviewed.</p></details>
    ${study?`<details><summary>Historical test · ${study.sessions} sessions</summary>
      <p>${date(study.start,true)} – ${date(study.end,true)}. Each ratio started with five empty slots. These simulated results use the constituent list from ${date(study.universe_date,true)}, so survivorship bias may affect the results.</p>
      <div class="scroll"><table><thead><tr>${Object.keys(study.summary[0]).map(k=>`<th>${esc(k)}</th>`).join('')}</tr></thead>
      <tbody>${study.summary.map(item=>`<tr>${Object.values(item).map(v=>`<td>${esc(v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
      <p>Mean return covers priced exits only. Unpriced expiries lock their slot for the rest of the test. Open positions, fees, slippage and taxes are excluded.</p>
      <button class="btn" data-act="replay">${icon('download')} Export historical trades</button></details>`:''}
    </div>`;
}

function select(key, name, options, current) {
  return `<label class="select">${key==='filter'?icon('filter',16):''}<select data-field="${key}" aria-label="${name}">
    ${options.map(([id,label])=>`<option value="${esc(id)}" ${current===id?'selected':''}>${esc(label)}</option>`).join('')}
    </select>${icon('down',15)}</label>`;
}

function historyRows(data,state) {
  const weeks=[...new Set(Object.keys(data.accounts).sort().reverse().map(week))];
  if(!weeks.includes(state.week)) state.week=weeks[0];
  const rows=data.log.filter(p=>week(p.day)===state.week);
  const symbols=[...new Set(rows.map(p=>p.symbol))].sort();
  if(!symbols.includes(state.stock)) state.stock='';
  return {weeks,symbols,rows:rows.filter(p=>!state.stock||p.symbol===state.stock)};
}

function historyView(data,state) {
  const {weeks,symbols,rows}=historyRows(data,state);
  const priced=rows.filter(p=>p.change!=null);
  const days=[...new Set(priced.map(p=>p.day))].sort();
  const plans=[...new Set(priced.map(p=>p.symbol+' '+p.picked))];
  const lo=Math.min(0,...priced.map(p=>p.change)),hi=Math.max(0,...priced.map(p=>p.change));
  const y=v=>125-115*(v-lo)/(hi-lo||1);
  const x=i=>20+660*i/(days.length-1);
  const colors=['#3569fc','#0aaf8a','#df8b12','#db568f','#8959ef','#18a3c4'];
  const graph=days.length<2?'':`<div class="performance"><b>Return since entry</b>
    <svg viewBox="0 0 706 156" role="img" aria-label="Weekly return by stock. Daily values follow in the table.">
    <path d="M20 ${y(0)}H680" stroke="var(--faint)" stroke-dasharray="5 5"/>
    ${days.map((d,i)=>`<text x="${x(i)}" y="149" fill="var(--sub)" font-size="11" text-anchor="middle">${date(d)}</text>`).join('')}
    ${plans.map((plan,j)=>{
      const series=priced.filter(p=>p.symbol+' '+p.picked===plan).reverse();
      const points=series.map(p=>[x(days.indexOf(p.day)),y(p.change)]);
      return `<g fill="${colors[j%colors.length]}"><polyline stroke="currentColor" style="color:${colors[j%colors.length]}" fill="none" stroke-width="2" points="${points.join(' ')}"/>
        ${points.map(([cx,cy],i)=>`<circle cx="${cx}" cy="${cy}" r="3.5"><title>${esc(series[i].symbol)} · ${date(series[i].day)} · ${percent(series[i].change)}</title></circle>`).join('')}</g>`;
    }).join('')}</svg><div>${plans.map((p,i)=>`<span><i style="background:${colors[i%colors.length]}"></i>${esc(p.split(' ')[0])} · ${date(p.split(' ')[1])}</span>`).join('')}</div></div>`;
  return `<div class="history-controls">${select('week','Week starting',weeks.map(w=>[w,'Week of '+date(w,true)]),state.week)}
    ${select('stock','Stock',[['','All stocks'],...symbols.map(s=>[s,s])],state.stock)}</div>
    <div class="daily-values"><b>Overall P/L</b>${Object.entries(data.accounts).filter(([day])=>week(day)===state.week).sort(([a],[b])=>a.localeCompare(b)).map(([day,a])=>
      `<span>${date(day)} <b class="${tone(a.total)}">${profit(a.total)}</b></span>`).join('')}
      <button class="allocation" data-act="account-csv">${icon('download',15)} Daily totals</button></div>${graph}
    <div class="scroll"><table><thead><tr>${['Date','Stock','Status','Shares','Entry','Last / exit','P/L','P/L per share','Return','Stop loss','Target','R:R'].map(label=>`<th>${label}</th>`).join('')}</tr></thead>
    <tbody>${rows.map(p=>`<tr><td>${date(p.day)}</td><td><b>${esc(p.symbol)}</b></td><td>${esc(p.status)}${p.note?`<small>${esc(p.note)}</small>`:''}</td>
      <td>${p.quantity||'—'}</td><td>${price(p.entry)}<small>${esc(p.fill)}</small></td><td>${price(p.last)}</td><td class="${tone(p.total)}">${profit(p.total)}</td><td class="${tone(p.pnl)}">${profit(p.pnl)}</td><td>${chip(p.change)}</td><td>${price(p.stop)}</td><td>${price(p.target)}</td><td>1:${p.multiple}</td></tr>`).join('')}</tbody></table></div>
    <footer>End-of-day values or simulated exit prices. Blank returns indicate pending entries or unavailable prices.</footer>`;
}

function exportCSV(rows, filename) {
  if(!rows.length) return;
  const quote = value => {
    const text = typeof value==='string' && /^[=+\-@]/.test(value) ? "'"+value : String(value??'');
    return '"'+text.replaceAll('"','""')+'"';
  };
  const lines=[Object.keys(rows[0]),...rows.map(p=>Object.values(p))];
  const link=document.createElement('a');
  link.href=URL.createObjectURL(new Blob(['\uFEFF'+lines.map(line=>line.map(quote).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8;'}));
  link.download=filename+'.csv';
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
}
const rupees=n=>n==null?null:n/100;
function exportAccounts(data) {
  exportCSV(Object.entries(data.accounts).sort(([a],[b])=>a.localeCompare(b)).map(([day,a])=>({
    Date:day,'Contributed capital ₹':rupees(a.corpus),'Cost ₹':rupees(a.invested),'Cash ₹':rupees(a.cash),
    'Realized P/L ₹':rupees(a.realized),'Open P/L ₹':rupees(a.unrealized),'Overall P/L ₹':rupees(a.total),
    'Portfolio value ₹':rupees(a.value),'Return %':a.return_pct==null?null:+a.return_pct.toFixed(4),
    'Unpriced slots':a.blocked.join(', ')
  })),'portfolio-'+data.day);
}
function exportPositions(rows,filename){
  exportCSV(rows.map(p=>({
    Date:p.day, Stock:p.symbol, Status:p.status, 'Entry ₹':rupees(p.entry),'Last / exit ₹':rupees(p.last),
    Shares:p.quantity,'Cost ₹':rupees(p.cost),'P/L ₹':rupees(p.total),Ranked:p.ranked,Fill:p.fill,
    'P/L per share ₹':rupees(p.pnl),'Return %':p.change==null?null:Math.round(p.change*100)/100,
    'Stop ₹':rupees(p.stop),'Target ₹':rupees(p.target),'R:R':'1:'+p.multiple,Selected:p.picked,
    'Entry date':p.opened,Score:p.score,Slot:p.slot,'Reference ₹':rupees(p.reference),'Exit by':p.deadline,Note:p.note
  })),filename);
}

function exportShortlist(scan) {
  const roundedPrice=n=>n==null?null:Math.round(rupees(n));
  exportCSV(scan.rows.map((s,i)=>({
    Rank:i+1, Stock:s.symbol, Company:s.name, Industry:s.industry, Score:s.score, 'Scan date':scan.day,
    'Entry reference ₹':roundedPrice(s.reference), 'Stop-loss ₹':roundedPrice(s.stop),
    'Target ₹':roundedPrice(s.target), 'Risk per share ₹':roundedPrice(s.risk),
    'Risk to reward':scan.multiple==null?null:'1:'+scan.multiple, 'Exit by':s.deadline,
    '20-session return %':s.momentum, 'Distance from prior 20-session high %':s.distance_high,
    'Relative volume':s.volume_ratio, RSI:s.rsi, 'Average daily turnover ₹ crore':s.turnover_cr,
    'Prior 10-session range %':s.base_range
  })), 'shortlist-'+scan.day);
}

function workspace(data,state) {
  const tabs=[['active','Active picks','brief'],['log','Daily history','history'],['strategy','Strategy','book']];
  const log=state.tab==='log', active=state.tab==='active';
  const busy=state.busy;
  const action=(kind,label,working,svg)=>`<button data-act="${kind}" class="btn ${kind==='scan'?'primary':''} ${busy===kind?'spin':''}" ${busy?'disabled':''}>${icon(busy===kind?'refresh':svg)}${busy===kind?working:label}</button>`;
  const header=`<div class="heading"><div><h1>Weekly swing picks <span class="paper">${icon('flask',14)} Paper trading</span></h1>
    <div class="meta">Nifty Total Market ${data.day?`<i></i>${icon('date',15)} ${date(data.day,true)} <i></i> Updated ${esc(data.updated)} IST`:''}</div></div>
    <div class="actions">${action('prices','Update prices','Checking…','refresh')}${action('scan','Run weekly scan','Scanning…','scan')}</div></div>
    <div class="feedback" role="status">${busy?`<div class="notice">${busy==='scan'?'Ranking eligible stocks from the latest completed session. Open picks stay in place.':busy==='prices'?'Checking NSE closing data. The latest eligible session is available after 6 PM IST.':'Saving your change…'}</div>`:''}
    ${state.message?`<div class="notice ${state.error?'problem':'success'}">${icon(state.error?'info':'check')}${esc(state.message)}<button class="plain" data-act="dismiss" aria-label="Dismiss">${icon('x')}</button></div>`:''}
    ${data.warning?`<div class="notice problem">${esc(data.warning)}</div>`:''}</div>`;
  if(!data.day) return header+'<p class="empty">Waiting for the first NSE price history. The initial scan may take several minutes.</p>';
  const events=data.exits.map(p=>{
    const next=data.active.find(n=>n.slot===p.slot);
    const fillLabel=p.status==='Manual exit'?' at the close':'';
    return `<div class="notice">${esc(p.symbol)} · ${esc(p.status)} ${p.last?price(p.last):''}${fillLabel} · ${profit(p.total)} (${percent(p.change)}).
      ${next?esc(next.symbol)+(next.entry?` · ${next.quantity} shares at ${price(next.entry)} on the close.`:' queued for the next open.'):data.balances[p.slot-1]==null?'Awaiting price review.':'Waiting for a new setup.'}</div>`;
  }).join('');
  return `${header}${metrics(data)}${events}
    ${data.account.total==null?'<div class="notice problem">Overall P/L is unavailable while prices need review. Unverified proceeds cannot be reinvested.</div>':''}
    ${data.active.length+data.account.blocked.length<data.slots?'<div class="notice">Unfilled slots are checked for eligible picks every trading day.</div>':''}
    ${data.active.some(p=>!p.entry)?'<div class="notice">Pending picks use the selection close as a reference. The next open sets the entry, stop and target.</div>':''}
    <section class="board"><div class="bar">
      <div class="tabs">${tabs.map(([id,label,svg])=>`<button data-act="tab" data-id="${id}" aria-pressed="${state.tab===id}">${icon(svg,17)}${label}${id==='active'?`<span>${data.active.length}/${data.slots}</span>`:''}</button>`).join('')}</div>
      <div class="bar-actions">
      ${active?select('filter','Filter picks',[['all','All picks'],['up','Gainers'],['down','Losers']],state.filter):''}
      ${state.tab==='strategy'?`<button class="btn" data-act="risk">${icon('sliders',16)} Risk settings</button>`:
        `<button class="btn" data-act="export">${icon('download',16)} ${log?'Export week':'Export CSV'}</button>`}</div></div>
      ${active?positions(data,state):log?historyView(data,state):strategy(data)}
    </section>
    <div class="schedule"><span>${icon('clock',16)} Updates Mon–Fri at 6 PM IST</span>
      <span>${data.qualified} qualified from ${data.quoted} NSE quotes</span>
      ${data.scan?`<button data-act="last-scan">${icon('scan',16)} Last scan · ${date(data.scan.day)}</button>`:''}
      <button data-act="risk">${icon('sliders',16)} Risk settings · 1:${data.multiple}</button>
    </div>
    <p class="disclaimer">Paper trades only. Prices are shown in whole rupees. Returns exclude fees, taxes and slippage.</p>`;
}

export default function({data, parentElement, setTriggerValue}) {
  const root=parentElement.querySelector('#screenipy');
  const weekly=data.page==='weekly';
  let dark=false;
  try { dark=localStorage.getItem('screenipy.theme')==='dark'; } catch {}
  const state=root.viewState??={tab:'active',filter:'all',sort:null,dir:-1,dark};
  const show = (kind,slot) => {
    const dialog=root.querySelector('dialog');
    const pick=data.active?.find(p=>p.slot===slot);
    if(kind==='stock'&&!pick) return;
    state.modal={kind,slot};
    const content=kind==='account'?allocation(data):kind==='stock'?detail(pick,data):kind==='scan'?scanResults(data):kind==='risk'?riskSettings(data):
     `<h2>Menu</h2><div class="mobilelinks">${[...pages,['config','settings','Configuration'],['about','help','About']].map(([key,i,title])=>`<a href="?view=${key}">${icon(i)}${title}</a>`).join('')}</div>`;
    dialog.classList.toggle('scan-dialog',kind==='scan');
    dialog.innerHTML=`<div class="dialogbody"><button data-act="close" class="plain close" aria-label="Close">${icon('x',22)}</button>${content}</div>`;
    dialog.setAttribute('aria-label',pick?pick.symbol:kind==='account'?'Portfolio breakdown':kind==='scan'?'Weekly scan results':kind==='risk'?'Risk settings':'Menu');
    dialog.onclose=()=>{state.modal=null};
    dialog.showModal();
    dialog.scrollTop=0;
  };
  function paint() {
    root.classList.toggle('dark',weekly&&state.dark);
    root.classList.toggle('toolpage',!weekly);
    root.innerHTML=nav(data.page,state.dark)+(weekly?`<main class="wrap">${workspace(data,state)}</main>`:'')+'<dialog></dialog>';
  }
  function act(type,value) {
    if(state.busy) return;
    state.busy=type;
    state.message='';
    state.modal=null;
    paint();
    setTriggerValue('action',{type,value,id:Date.now()});
  }
  const reply=data.feedback?.id===state.replyId?null:data.feedback;
  // Keep focused controls and open detail panels intact on the minute refresh.
  const version=JSON.stringify([data.day,data.updated,data.multiple,data.warning,data.study?.end,
    data.scan?.day,data.scan?.scanned_at,data.active?.map(p=>p.pending_exit)]);
  if(!state.rendered||version!==state.version||reply){
    state.rendered=true;
    state.version=version;
    if(reply){
      state.replyId=reply.id;
      state.busy='';
      state.error=!!reply.error;
      state.message=reply.error||reply.message;
      if(reply.type==='scan'&&!reply.error&&data.scan) state.modal={kind:'scan'};
    }
    paint();
    if(state.modal) show(state.modal.kind,state.modal.slot);
  }
  root.onchange=e=>{
    if(e.target.dataset.field) {
      const field=e.target.dataset.field;
      state[field]=e.target.value;
      if(field==='week') state.stock='';
      paint();
      root.querySelector(`select[data-field="${field}"]`)?.focus({preventScroll:true});
    }
  };
  root.onclick=e=>{
    if(e.target.tagName==='DIALOG') return e.target.close();
    const b=e.target.closest('button[data-act]');
    if(!b) return;
    const a=b.dataset.act;
    switch(a){
      case 'close': root.querySelector('dialog').close();return;
      case 'stock': return show('stock',Number(b.dataset.slot));
      case 'menu': case 'risk': case 'account': return show(a);
      case 'account-csv': return exportAccounts(data);
      case 'prices': case 'scan': return act(a);
      case 'queue-exit': case 'cancel-exit': return act(a,b.dataset.key);
      case 'reward': return act(a,Number(root.querySelector('input[name=multiple]:checked').value));
      case 'dismiss': state.message='';break;
      case 'theme':
        state.dark=!state.dark;
        try {localStorage.setItem('screenipy.theme',state.dark?'dark':'light');} catch {}
        break;
      case 'tab': state.tab=b.dataset.id;break;
      case 'sort':
        state.dir=state.sort===b.dataset.key?-state.dir:['symbol','deadline'].includes(b.dataset.key)?1:-1;
        state.sort=b.dataset.key;break;
      case 'export':
        if(state.tab==='log') return exportPositions(historyRows(data,state).rows, 'swing-'+state.week);
        return exportPositions([...root.querySelectorAll('.position')].map(row=>data.active.find(p=>p.slot===+row.dataset.slot)),'picks-'+data.day);
      case 'shortlist': return exportShortlist(data.scan);
      case 'last-scan': return show('scan');
      case 'replay': return exportCSV(data.study.trades, 'replay-'+data.study.end);
    }
    paint();
    if(e.detail===0) root.querySelector(`[data-act="${a}"]${b.dataset.id?'[data-id="'+b.dataset.id+'"]':b.dataset.key?'[data-key="'+b.dataset.key+'"]':''}`)?.focus({preventScroll:true});
  };
}
