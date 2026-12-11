// ── ETF panels (injected by build_dashboard.py) ────────────────────────────
var EG='#00d084',EA='#ff9f43',ER='#ff4757',EB='#3b82f6',EM='#5a7a9a';
function _e(r){return r.etf||{};}
function _esc(s){return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;');}
function _money(v){if(!_num(v))return 'n/a';if(CUR===String.fromCharCode(8377))return v>=1e7?CUR+(v/1e7).toLocaleString('en-IN',{maximumFractionDigits:0})+' Cr':CUR+(v/1e5).toFixed(1)+' lakh';var a=Math.abs(v),s=v<0?'-':'';return a>=1e12?s+CUR+(a/1e12).toFixed(2)+'T':a>=1e9?s+CUR+(a/1e9).toFixed(1)+'B':a>=1e6?s+CUR+(a/1e6).toFixed(1)+'M':s+CUR+(a/1e3).toFixed(0)+'K';}
function _tg(t,c){return '<span style="font-size:8.5px;font-weight:800;color:'+c+';border:1px solid '+c+'55;background:'+c+'14;border-radius:3px;padding:0 5px;margin-left:6px;white-space:nowrap">'+t+'</span>';}
function _stars(n){n=Math.round(n||0);var s='';for(var i=0;i<5;i++)s+='<span style="color:'+(i<n?'#ffd700':'#2a3a55')+'">&#9733;</span>';return s;}
function _ecard(title,val,tag,what,mine,wide){
  return '<div class="ecard'+(wide?' ewide':'')+'"><div class="ec-h"><span>'+title+'</span>'+(tag||'')+'</div>'+
    '<div class="ec-v">'+val+'</div>'+(mine?'<div class="ec-m">'+mine+'</div>':'')+
    (what?'<details class="ec-w"><summary>How this works</summary>'+what+'</details>':'')+'</div>';
}
var SEG_LBL={'US':'US','AU':'ASX','IN':'NSE'};
function _fr(l,v){return '<div class="fr"><span>'+l+'</span><b>'+v+'</b></div>';}
var AMIX={stock:'Shares',bond:'Bonds',cash:'Cash',other:'Other',preferred:'Preferred',convertible:'Convertibles'};

function qualityCell(r){
  var q=r.quality||{},s=q.score;if(!_num(s))return '<span style="color:#253550;font-size:10px">n/a</span>';
  var c=s>=75?EG:s>=55?'#8bc34a':s>=40?EA:ER;
  return '<div style="display:flex;align-items:center;gap:5px"><div style="width:34px;height:5px;border-radius:3px;background:#1a2540;overflow:hidden"><div style="width:'+s+'%;height:100%;background:'+c+'"></div></div><span style="font-size:10px;font-weight:700;color:'+c+'">'+s+(q.missing&&q.missing.length?'*':'')+'</span></div>';
}
function ratingCell(r){
  var t=r.rating||{};if(!_num(t.score))return '<span style="color:#253550;font-size:10px">unrated</span>';
  return '<span style="font-size:11px;letter-spacing:-1px">'+_stars(t.score)+'</span><span style="font-size:9px;color:var(--muted);margin-left:3px">'+t.score.toFixed(1)+'</span>';
}
function costCell(r){
  var e=_e(r),a=_num(e.expense)?e.expense.toFixed(2)+'%':'-',y=_num(e.yield)?e.yield.toFixed(1)+'%':'-';
  var c=!_num(e.expense)?EM:(_num(e.expensePeerMedian)?(e.expense<=e.expensePeerMedian?EG:EA):(e.expense<=0.3?EG:e.expense<=0.7?EA:ER));
  return '<span style="color:'+c+';font-weight:700;font-size:11px">'+a+'</span><span style="color:var(--muted);font-size:9.5px"> / '+y+'</span>';
}
function rsCell(r){var v=r.rsRating;if(!_num(v))return '<span style="color:#253550">-</span>';var c=v>=80?EG:v>=60?'#8bc34a':v>=40?EA:ER;return '<span style="font-weight:800;color:'+c+';font-family:JetBrains Mono">'+v+'</span>';}

// Fund facts column (replaces revenue / EPS)
function etfFacts(r){
  var e=_e(r),q=r.quality||{};
  var o='<div class="dh">Fund Facts'+(e.leveraged?_tg('LEVERAGED / INVERSE',ER):'')+'</div><div class="ffacts">'+
    _fr('Segment',_esc(e.segment||'-'))+
    (e.category&&e.category!==e.segment?_fr(MKTC==='AU'?'ASX category':MKTC==='IN'?'Index':'Category',_esc(e.category)):'')+
    (e.issuer?_fr('Issuer',_esc(e.issuer)):'')+
    _fr(MKTC==='AU'?'FUM':'AUM',_num(e.aum)?_money(e.aum):'n/a')+
    _fr(MKTC==='AU'?'MER':MKTC==='IN'?'TER':'Expense ratio',_num(e.expense)?e.expense.toFixed(2)+'%':'n/a')+
    _fr('Distribution yield',_num(e.yield)?e.yield.toFixed(2)+'%':'n/a')+
    _fr('Listed',e.inception?_esc(e.inception)+(_num(e.ageYears)?' ('+e.ageYears+'y)':''):(_num(e.ageYears)?e.ageYears+' years':'n/a'))+
    (e.structure?_fr('ASX type',_esc(e.structure)):'')+
    _fr('Quality score',qualityCell(r))+
    _fr('Rating',ratingCell(r))+
    _fr('RS rank (1-99)',rsCell(r))+
    '</div>';
  return o;
}

// Full-width ETF indicators panel with explanations
function etfPanel(r){
  var e=_e(r),m=r.metrics||{},q=r.quality||{},t=r.tech||{},cards=[];
  var px=r.price, seg=e.segment||'this segment', mk=SEG_LBL[MKTC]||'';
  var feeName=MKTC==='AU'?'Management fee (MER)':MKTC==='IN'?'Total expense ratio (TER)':'Expense ratio';
  // 1. Cost
  if(_num(e.expense)){
    var ex=e.expense,per10k=ex*100,drag=10000*(Math.pow(1.07,10)-Math.pow(1.07-ex/100,10));
    var tg=_num(e.expenseCheaperThan)?(e.expenseCheaperThan>=60?_tg('CHEAP',EG):e.expenseCheaperThan>=35?_tg('AVERAGE',EA):_tg('EXPENSIVE',ER)):(ex<=0.2?_tg('CHEAP',EG):ex<=0.6?_tg('AVERAGE',EA):_tg('EXPENSIVE',ER));
    cards.push(_ecard(feeName,ex.toFixed(2)+'% <span class="ec-s">a year</span>',tg,
      'The fee is taken out of the fund every day, so it never shows up as a bill - it just lowers the price you see. Index ETFs tracking the same thing are close substitutes, which makes fees the one cost you can control. Over long periods the cheapest fund in a segment usually wins.',
      'You pay about <b>'+CUR+per10k.toFixed(0)+'</b> a year per '+CUR+'10,000 invested. '+
      (_num(e.expensePeerMedian)?'Cheaper than <b>'+e.expenseCheaperThan+'%</b> of '+e.expensePeerN+' '+_esc(seg)+' ETFs on '+mk+' (median '+e.expensePeerMedian.toFixed(2)+'%). ':'')+
      (_num(e.catExpense)?'Morningstar category average: '+e.catExpense.toFixed(2)+'%. ':'')+
      'Over 10 years at a 7% gross return this fee costs roughly <b>'+CUR+drag.toFixed(0)+'</b> on '+CUR+'10,000.'));
  } else cards.push(_ecard(feeName,'n/a','', 'The yearly fee charged by the fund, taken from its assets.', 'No fee data came back for this fund - check the issuer’s fact sheet.'));
  // 2. Size
  if(_num(e.aum)){
    var big=MKTC==='US'?[1e10,1e9,1e8]:MKTC==='AU'?[1e9,2.5e8,5e7]:[5e10,1e10,1e9];
    var tg2=e.aum>=big[0]?_tg('LARGE',EG):e.aum>=big[1]?_tg('SOLID',EG):e.aum>=big[2]?_tg('SMALL',EA):_tg('TINY',ER);
    cards.push(_ecard(MKTC==='AU'?'Funds under management (FUM)':'Assets under management (AUM)',_money(e.aum),tg2,
      'How much money is in the fund. Bigger funds are cheaper to run, rarely close, and usually have tighter trading spreads. Small funds that fail to attract money get closed or merged - you get your money back, but at a time you did not choose and possibly with a tax bill.',
      (e.aum>=big[1]?'Large enough that closure risk is negligible.':e.aum>=big[2]?'Viable, but watch that it keeps growing.':'Small - the issuer may close it if it does not grow.')+
      (e.aumPeriod?' AMFI quarterly average, '+_esc(e.aumPeriod)+'.':MKTC==='AU'&&e.report?' From the ASX '+_esc(e.report)+' report.':'')));
  }
  // 3. Liquidity + spread
  var adv=m.adv;
  if(_num(adv)){
    var sp=e.spread,tg3=_num(sp)?(sp<=0.05?_tg('TIGHT',EG):sp<=0.2?_tg('OK',EA):_tg('WIDE',ER)):(adv>=LIQ_MIN*10?_tg('LIQUID',EG):adv>=LIQ_MIN?_tg('OK',EA):_tg('THIN',ER));
    cards.push(_ecard('Liquidity &amp; bid-ask spread',_money(adv)+' <span class="ec-s">a day</span>'+(_num(sp)?' &middot; '+sp.toFixed(2)+'% <span class="ec-s">spread</span>':''),tg3,
      'An ETF is as liquid as the shares it holds, not just its own volume: market makers create and redeem units to meet demand, so even a quiet ETF on a liquid index can be traded in size. What you actually pay is the bid-ask spread - half of it on the way in, half on the way out. Use limit orders, and avoid the first and last 15 minutes of the session when spreads are widest.',
      (_num(sp)?'A round trip costs about <b>'+sp.toFixed(2)+'%</b> in spread ('+CUR+(sp*100).toFixed(0)+' per '+CUR+'10,000). ':'')+
      (_num(e.flow1m)||_num(e.flow12m)?'':'')+'Average traded value over the last 20 sessions.'));
  }
  // 4. Premium / discount to NAV
  if(_num(e.pd)){
    var a=Math.abs(e.pd),tg4=e.pdTiming?_tg('TIMING',EM):a<=0.1?_tg('ON NAV',EG):a<=0.5?_tg('SMALL GAP',EA):_tg('WIDE GAP',ER);
    cards.push(_ecard('Premium / discount to NAV',(e.pd>=0?'+':'')+e.pd.toFixed(2)+'%',tg4,
      'NAV is the value of everything the fund owns, divided by units. The market price should sit very close to it because market makers profit from any gap (they buy the cheap side and create or redeem units). A persistent premium means you are paying more than the holdings are worth; a discount the reverse. Gaps widen in stressed markets and in funds whose holdings trade in another time zone.',
      e.pdTiming?'This fund holds overseas assets or gold, so its NAV is struck at a different time from the closing price. The gap mostly reflects that timing, not mispricing, and is not scored.':
      (e.pd>=0?'Last close was '+a.toFixed(2)+'% above NAV':'Last close was '+a.toFixed(2)+'% below NAV')+(_num(e.nav)?' (NAV '+CUR+e.nav+(e.navDate?' on '+_esc(e.navDate):'')+')':'')+'. '+(a<=0.25?'That is normal.':'Check the issuer’s live iNAV before trading.')));
  } else if(MKTC==='AU'){
    cards.push(_ecard('Premium / discount to NAV','see iNAV',_tg('INFO',EM),
      'ASX ETFs publish an indicative NAV (iNAV) every few seconds during trading, and market makers keep the price close to it.',
      'Yahoo’s NAV for ASX funds is struck at a different time (often after the overseas close), so it is not used here. Compare the price with the iNAV on the issuer’s website before you trade.'));
  }
  // 5. Tracking (India: AMFI)
  if(_num(e.te)||_num(e.td1y)){
    var tg5=(_num(e.te)&&e.te<=0.2)&&(!_num(e.td1y)||Math.abs(e.td1y)<=0.5)?_tg('CLOSE',EG):(_num(e.te)&&e.te>0.6)?_tg('LOOSE',ER):_tg('OK',EA);
    cards.push(_ecard('Index tracking',(_num(e.te)?e.te.toFixed(2)+'% <span class="ec-s">tracking error</span>':'')+(_num(e.td1y)?' &middot; '+(e.td1y>=0?'+':'')+e.td1y.toFixed(2)+'% <span class="ec-s">1Y difference</span>':''),tg5,
      'Tracking difference is how far the fund’s return ended up from its index (fees are the main reason it is usually negative). Tracking error is how much the daily gap wobbles - a high number means the fund follows the index loosely. For an index ETF you want both close to zero.',
      (e.benchmark?'Index: '+_esc(e.benchmark)+'. ':'')+(_num(e.td1y)?'Over the past year the fund '+(e.td1y<0?'lagged':'beat')+' its index by '+Math.abs(e.td1y).toFixed(2)+'%'+(_num(e.td3y)?' ('+Math.abs(e.td3y).toFixed(2)+'% a year over 3 years)':'')+'. ':'')+'Source: AMFI.'));
  }
  // 6. Distribution yield + flows
  if(_num(e.yield)){
    cards.push(_ecard('Distribution yield',e.yield.toFixed(2)+'%',e.yield>=4?_tg('HIGH',EB):e.yield>=1.5?_tg('MODERATE',EM):_tg('LOW',EM),
      'Income paid out over the past year as a % of the price. ETFs pass on the dividends or interest their holdings pay, usually quarterly or half-yearly. On the ex-distribution date the price drops by roughly the amount paid, which can look like a loss on the chart but is not.'+(MKTC==='IN'?' Most Indian ETFs reinvest rather than pay out.':''),
      e.yield>=4?'A high yield usually means bonds, banks, REITs or an income strategy - check whether it comes with lower growth.':e.yield<0.5?'Little or no income: returns come from price growth.':''));
  }
  if(_num(e.flow1m)||_num(e.flow12m)){
    var fl=e.flow12m,tg6=_num(fl)?(fl>0?_tg('INFLOWS',EG):_tg('OUTFLOWS',ER)):'';
    cards.push(_ecard('Fund flows',(_num(e.flow1m)?_money(e.flow1m)+' <span class="ec-s">last month</span>':'')+(_num(fl)?' &middot; '+_money(fl)+' <span class="ec-s">12 months</span>':''),tg6,
      'Net money investors put into (or took out of) the fund, from creations and redemptions of units. Steady inflows mean the fund is winning investors, which keeps it large and liquid. For a trend follower, inflows into a whole segment are the ETF version of institutional accumulation.',
      _num(fl)&&_num(e.aum)&&e.aum>0?'12-month flows equal <b>'+(fl/e.aum*100).toFixed(1)+'%</b> of the fund’s size. Source: ASX Investment Products report.':''));
  }
  // 7. Risk
  if(_num(m.vol)){
    var tg7=m.vol<8?_tg('LOW VOL',EG):m.vol<18?_tg('MARKET-LIKE',EA):_tg('HIGH VOL',ER);
    cards.push(_ecard('Volatility &amp; drawdown',m.vol.toFixed(1)+'% <span class="ec-s">a year</span>'+(_num(m.maxDD)?' &middot; '+m.maxDD.toFixed(1)+'% <span class="ec-s">max fall (1Y)</span>':''),tg7,
      'Volatility is how much the price swings (one standard deviation of yearly returns). Max drawdown is the worst peak-to-trough fall over the past year - the pain you would have had to sit through. The trend rules on this page are scaled to each fund’s own volatility, so a calm bond ETF is judged against calm, not against a growth stock.',
      'A typical year could see the price move about '+m.vol.toFixed(0)+'% either way. Trend-template limits used for this fund: within <b>'+(r.ttLimits?r.ttLimits[0]:25)+'%</b> of the 52-week high and at least <b>'+(r.ttLimits?r.ttLimits[1]:25)+'%</b> above the low (Minervini’s 25% is for growth stocks).'));
  }
  if(_num(m.sharpe1y)||_num(m.sharpe3y)){
    var sh=_num(m.sharpe3y)?m.sharpe3y:m.sharpe1y,tg8=sh>=1?_tg('STRONG',EG):sh>=0.5?_tg('FAIR',EA):_tg('WEAK',ER);
    cards.push(_ecard('Risk-adjusted return',(_num(m.sharpe1y)?m.sharpe1y.toFixed(2)+' <span class="ec-s">1Y</span>':'')+(_num(m.sharpe3y)?' &middot; '+m.sharpe3y.toFixed(2)+' <span class="ec-s">3Y</span>':'')+(_num(m.sortino1y)?' &middot; Sortino '+m.sortino1y.toFixed(2):''),tg8,
      'Return divided by volatility (a Sharpe-style ratio, without subtracting the cash rate). It answers: how much did you earn for each unit of risk? Above 1 is very good, 0.5-1 decent, below 0.5 poor. Sortino only counts downside swings, so it does not punish a fund for rising fast. This is what the screener’s star rating ranks.',
      ''));
  }
  if(_num(t.beta)||_num(e.beta3y)){
    var b=_num(t.beta)?t.beta:e.beta3y;
    cards.push(_ecard('Beta &amp; correlation to '+BENCH_SHORT,b.toFixed(2)+(_num(t.corr)?' &middot; corr '+t.corr.toFixed(2):''),b>1.3?_tg('AMPLIFIES',ER):b<0.5?_tg('DIVERSIFIER',EG):_tg('MARKET-LIKE',EA),
      'Beta is how much the fund moves for each 1% move in the home market index. Correlation (from -1 to 1) is how closely they move together. Low correlation is what makes an ETF a diversifier: gold, bonds and some overseas funds often zig when local shares zag.',
      'If '+BENCH_SHORT+' falls 10%, this fund has tended to move about '+(b*10).toFixed(0)+'%'+(b<0?' the other way':'')+'.'));
  }
  // 8. RS + returns
  var rets=[['1M',m.ret1m],['3M',m.ret3m],['6M',m.ret6m],['1Y',m.ret1y],['3Y p.a.',m.ret3y]].filter(function(x){return _num(x[1]);});
  if(_num(r.rsRating)||rets.length){
    cards.push(_ecard('Relative strength rank',_num(r.rsRating)?r.rsRating+' <span class="ec-s">/ 99</span>':'n/a',_num(r.rsRating)?(r.rsRating>=80?_tg('LEADER',EG):r.rsRating>=50?_tg('MIDDLE',EA):_tg('LAGGARD',ER)):'',
      'IBD-style RS rank: the last 12 months of price performance (with the latest quarter counted double), ranked against every ETF on '+mk+'. 99 means it beat 98% of them. For ETFs this is the rotation signal - SEPA buys the segments money is flowing into, and RS shows where that is.',
      rets.map(function(x){return '<span style="display:inline-block;margin-right:9px">'+x[0]+' '+_pc(x[1])+'</span>';}).join('')));
  }
  // 9. Concentration + holdings
  if(e.holdings&&e.holdings.length){
    var tw=e.top10||0,tg9=tw>=60?_tg('CONCENTRATED',ER):tw>=35?_tg('MODERATE',EA):_tg('DIVERSIFIED',EG);
    var hl=e.holdings.map(function(h){return '<div class="eh"><span>'+_esc(h[1])+' <span style="color:#3d5a78">'+_esc(h[0])+'</span></span><span class="ehb"><i style="width:'+Math.min(100,h[2]/Math.max(e.holdings[0][2],1)*100)+'%"></i></span><b>'+h[2].toFixed(1)+'%</b></div>';}).join('');
    cards.push(_ecard('Top holdings &amp; concentration','Top 10 = '+tw.toFixed(1)+'%',tg9,
      'The share of the fund in its ten biggest positions. A low number means the result depends on many companies; a high number means a few names drive everything - closer to owning those stocks directly. Many popular index ETFs are now concentrated because the biggest companies have grown so large.',
      hl,true));
  }
  if(e.sectors&&e.sectors.length){
    var sl=e.sectors.map(function(s){return '<div class="eh"><span>'+_esc(s[0])+'</span><span class="ehb"><i style="width:'+Math.min(100,s[1])+'%;background:#3b82f6"></i></span><b>'+s[1].toFixed(1)+'%</b></div>';}).join('');
    var am=e.assetMix?Object.keys(e.assetMix).map(function(k){return (AMIX[k]||k)+' '+e.assetMix[k]+'%';}).join(' &middot; '):'';
    cards.push(_ecard('Sector &amp; asset mix',am||'-','','What the fund actually owns by industry and by asset type. Two ETFs with different names can hold almost the same companies - check overlap before buying both.',sl,true));
  }
  // 10. Structure
  var stTxt=e.leveraged?'Leveraged / inverse':e.structure==='Active'?'Active ETF':e.structure==='Complex'?'Complex product':e.structure==='SP'?'Structured product':'Index ETF';
  cards.push(_ecard('Structure',stTxt,e.leveraged?_tg('DAILY RESET',ER):e.structure==='Active'?_tg('ACTIVE',EB):_tg('PLAIN',EG),
    'Index ETFs hold the shares in an index. Active ETFs let a manager pick holdings (higher fee, may beat or lag). Leveraged and inverse funds use derivatives to deliver 2x, 3x or -1x of the index <b>for one day</b>; because they reset every day, in a choppy market they lose value even if the index ends flat, so they are tools for days, not for holding a trend. Structured and complex products (ASX labels) carry extra counterparty or strategy risk.',
    e.leveraged?'<b style="color:'+ER+'">This fund resets daily.</b> The decision engine will not give it a BUY, and it is left out of the Top Rated list.':''));
  // Quality breakdown
  if(q.parts&&q.parts.length){
    var qp=q.parts.map(function(p){var c=p.pts>=p.max*0.75?EG:p.pts>=p.max*0.4?EA:ER;return '<tr><td class="mlb">'+p.name+'</td><td class="mgv" style="color:'+c+'">'+(+p.pts).toFixed(0)+'/'+p.max+'</td><td style="font-size:9.5px;color:var(--muted);padding-left:6px">'+_esc(p.text)+'</td></tr>';}).join('');
    var fl=(q.flags||[]).map(function(f){return '<div style="color:'+(f.hard?ER:EA)+'">&#9888; '+_esc(f.text)+'</div>';}).join('');
    cards.push(_ecard('Quality score',qualityCell(r),'','The fund-level checks an ETF analyst runs before looking at the chart: cost against peers, size, liquidity and spread, how closely the price follows NAV, index tracking (where published), track record and structure. Each part is scored and the total rescaled to 100 over the parts that have data. A leveraged structure, a tiny fund, a spread over 1% or a big NAV gap blocks a BUY.',
      '<table class="mat" style="width:100%">'+qp+'</table>'+fl+(q.missing&&q.missing.length?'<div style="color:'+EA+';margin-top:3px">* No '+q.missing.join(' or ').toLowerCase()+' data, so the score is based on fewer checks.</div>':''),true));
  }
  return '<div class="epanel" style="grid-column:1 / -1"><div class="ep-title">ETF PROFILE &amp; INDICATORS &middot; '+_esc(r.ticker)+'<span>tap &#8220;How this works&#8221; on any card for a plain-English explanation</span></div><div class="egrid">'+cards.join('')+'</div></div>';
}

// Ratings box (replaces "What analysts say")
function etfRatingsHTML(r,d,head){
  var t=r.rating||{},rows=[];
  var Z={1:['Strong Buy',EG],2:['Buy',EG],3:['Hold',EA],4:['Sell',ER],5:['Strong Sell',ER]};
  var cell2=function(l,v,s,c){return '<div style="flex:1;min-width:120px;background:var(--bg3);border:1px solid var(--border);border-radius:6px;padding:6px 8px"><div style="font-size:8.5px;color:var(--muted);font-weight:700;letter-spacing:.4px">'+l+'</div><div style="font-size:13px;font-weight:800;color:'+(c||'#e8f0fe')+'">'+v+'</div><div style="font-size:9px;color:var(--muted)">'+(s||'')+'</div></div>';};
  if(t.ms)rows.push(cell2('MORNINGSTAR',_stars(t.ms),'risk-adjusted return vs category'+(t.asOf?'':''),'#ffd700'));
  if(t.zacks){var z=Z[t.zacks]||['-',EM];rows.push(cell2('ZACKS ETF RANK',t.zacks+' &middot; '+z[0],'expected 6-month performance',z[1]));}
  if(t.screener){var s=t.screener;rows.push(cell2('SCREENER RATING',_stars(s.stars),s.basis+' return/risk beats '+s.pct+'% of '+s.peers+' peers','#ffd700'));}
  var sym=YSYM(r);
  var links='<div style="font-size:9.5px;margin-top:4px">Check other sources: <a href="https://finance.yahoo.com/quote/'+encodeURIComponent(sym)+'" target="_blank" rel="noopener" style="color:#3b82f6">Yahoo Finance</a>'+
    (MKTC==='US'?' &middot; <a href="https://www.morningstar.com/search?query='+encodeURIComponent(r.ticker)+'" target="_blank" rel="noopener" style="color:#3b82f6">Morningstar</a> &middot; <a href="https://www.zacks.com/funds/etf/'+encodeURIComponent(r.ticker)+'/profile" target="_blank" rel="noopener" style="color:#3b82f6">Zacks</a>':
     MKTC==='AU'?' &middot; <a href="https://www.morningstar.com.au/investments/security/ASX/'+encodeURIComponent(r.ticker)+'" target="_blank" rel="noopener" style="color:#3b82f6">Morningstar AU</a> &middot; <a href="https://www.asx.com.au/markets/trade-our-cash-market/overview/etfs-and-other-etps" target="_blank" rel="noopener" style="color:#3b82f6">ASX</a>':
     ' &middot; <a href="https://www.nseindia.com/get-quotes/equity?symbol='+encodeURIComponent(r.ticker)+'" target="_blank" rel="noopener" style="color:#3b82f6">NSE</a> &middot; <a href="https://www.amfiindia.com/otherdata/tracking-error" target="_blank" rel="noopener" style="color:#3b82f6">AMFI tracking data</a>')+'</div>';
  var body;
  if(!rows.length){
    body='<div style="font-size:10px;line-height:1.55;color:#c9d6e8">No rating yet. The screener’s own rating needs at least a year of prices and five comparable ETFs in the same segment'+(MKTC==='US'?', and Morningstar only rates funds with a 3-year record':'')+'. The chart rules above still apply.</div>';
  } else {
    var good=t.score>=3.5,bad=t.score<2.5,buy=d.action==='BUY'||d.action==='ALERT';
    body='<div style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:5px">'+rows.join('')+'</div>'+
      '<div style="font-size:10px;line-height:1.55;color:#c9d6e8">Combined rating <b>'+t.score.toFixed(1)+'/5</b> from '+t.n+' source'+(t.n>1?'s':'')+'. '+
      (buy&&good?'<span style="color:'+EG+'">&#10003; The ratings and the chart both look positive.</span>':buy&&bad?'<span style="color:'+ER+'">&#9888; The chart looks good, but the ratings are weak - the fund has done poorly for the risk it took. Be extra careful.</span>':
       buy?'The ratings are middling, so the case rests on the chart.':good?'<span style="color:'+EA+'">Well rated, but the chart says this is not the time to buy.</span>':'The chart says wait, so there is nothing to act on yet.')+'</div>';
  }
  return head('ETF RATINGS &middot; THIS FUND')+body+
    '<details class="ec-w" style="margin-top:4px"><summary>How these ratings work</summary>'+
    '<b>Morningstar Rating (1-5 stars)</b> ranks a fund’s past 3, 5 and 10-year returns after fees, penalised for volatility, against funds in the same Morningstar category: top 10% get 5 stars, next 22.5% 4, middle 35% 3, next 22.5% 2, bottom 10% 1. It looks backwards only. US-listed ETFs, refreshed weekly.<br>'+
    '<b>Zacks ETF Rank (1-5)</b> is forward-looking: 1 Strong Buy to 5 Strong Sell, based on Zacks’ view of the industries and holdings over the next 6 months, plus expense ratio and spreads. US-listed ETFs, refreshed weekly.<br>'+
    '<b>Screener Rating (1-5 stars)</b> uses Morningstar’s bell curve on return divided by volatility (3 years where available, otherwise 1 year), against ETFs in the same segment on the same exchange. It covers every market, including ASX and NSE where no free third-party ratings exist. Leveraged and inverse funds are not rated.<br>'+
    'The combined rating is the average of whichever of the three exist. Ratings describe the fund; the chart rules decide <i>when</i>.</details>'+links;
}

// Distribution / rotation notes (replaces "upcoming events")
function etfEvents(r){
  var e=_e(r),o=[];
  if(r.nextExDiv)o.push('<div class="ev-div">&#x1F4B0; Ex-distribution: '+_esc(r.nextExDiv)+'</div>');
  if(_num(e.flow1m))o.push('<div class="'+(e.flow1m>=0?'ev-soon':'ev-hot')+'">'+(e.flow1m>=0?'&#9650; Inflows ':'&#9660; Outflows ')+_money(e.flow1m)+' last month</div>');
  if(_num(r.rsRating)&&r.rsRating>=90)o.push('<div class="ev-soon">RS rank '+r.rsRating+' - a market leader</div>');
  return o.length?o.join(''):'<div class="ev-none">ETFs have no earnings dates. What moves a fund is money rotating into its segment - watch RS rank and flows.</div>';
}
