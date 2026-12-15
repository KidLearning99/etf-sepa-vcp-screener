// ── ETF report (main strategy) ─ injected by build_dashboard.py ─────────────
var GC={'A+':'#00d084','A':'#00d084','A-':'#3fd98f','B+':'#8bc34a','B':'#a3c94a','B-':'#c9c84a','C+':'#ffb347','C':'#ff9f43','C-':'#ff8a43','D':'#ff6b5a','F':'#ff4757'};
function gcol(g){return GC[g]||'#5a7a9a';}
function gbadge(g,big){if(!g)return '<span style="color:#3d5a78">-</span>';var c=gcol(g);
  return '<span class="gb'+(big?' gbig':'')+'" style="color:'+c+';border-color:'+c+'88;background:'+c+'18">'+g+'</span>';}
var TMC={buy:['Buy zone','#00d084'],accumulate:['Accumulate','#8bc34a'],stretched:['Wait - stretched','#ff9f43'],caution:['Caution','#ffb347'],wait:['Wait','#ff9f43'],avoid:['Avoid','#ff4757'],'new':['Too new','#5a7a9a']};
function tmChip(code){var t=TMC[code]||['-','#5a7a9a'];return '<span class="tchip" style="color:'+t[1]+';border-color:'+t[1]+'66">'+t[0]+'</span>';}
var RKC={Low:'#00d084',Medium:'#ff9f43',High:'#ff4757'};
function bar(p,mx,c){var w=mx?Math.max(0,Math.min(100,p/mx*100)):0;c=c||(w>=75?'#00d084':w>=45?'#ff9f43':'#ff4757');return '<span class="pbar"><i style="width:'+w+'%;background:'+c+'"></i></span>';}
function sec(title,sub,body,open){return '<details class="rsec"'+(open?' open':'')+'><summary><span>'+title+'</span>'+(sub?'<em>'+sub+'</em>':'')+'</summary><div class="rbody">'+body+'</div></details>';}
function para(t){return '<p class="rp">'+t+'</p>';}
function kvg(items){return '<div class="kvg">'+items.filter(Boolean).map(function(x){return '<div><span>'+x[0]+'</span><b>'+x[1]+'</b></div>';}).join('')+'</div>';}
function pctf(v,d){return _num(v)?(v>=0?'+':'')+v.toFixed(d==null?1:d)+'%':'n/a';}

// Light summary used by the table (full objects arrive with the detail file)
function GS(r){return r.G||{};}

function whatItDoes(r){
  var e=_e(r),seg=e.segment||'',t=(r.ownGrade||{}).type||GS(r).t,nm=r.name||r.ticker,o='';
  if(e.description)o+=para(_esc(e.description));
  var auto=[];
  var hold={broad:'a broad basket of shares',strategy:'shares picked by a set rule or a manager',sector:'shares in one industry or theme',bond:'bonds (loans to governments or companies) that pay interest',cash:'very short-term deposits and bills - close to cash',commodity:'a commodity or its futures contracts rather than company shares',crypto:'cryptocurrency held by a custodian',multi:'a mix of shares, bonds and other assets',currency:'a currency position',options:'shares plus options that it sells for extra income',leveraged:'derivatives that multiply (or reverse) one day of an index move',lic:'a portfolio run by an investment manager inside a listed company or trust'}[t]||'a basket of investments';
  if(e.isLiv)auto.push(_esc(nm)+' is an ASX-listed <b>'+(e.structure==='LIT'?'listed investment trust (LIT)':'listed investment company (LIC)')+'</b>, not an ETF. It holds '+hold+' ('+_esc(e.category||'')+').'+(_num(e.ntaDisc)?' Its shares last traded <b>'+Math.abs(e.ntaDisc).toFixed(1)+'% '+(e.ntaDisc<0?'below':'above')+'</b> the value of its assets (NTA '+CUR+e.nta.toFixed(2)+(e.ntaDate?' on '+_esc(e.ntaDate):'')+').':''));
  else auto.push(_esc(nm)+' is a '+(MKTC==='AU'?'ASX':MKTC==='IN'?'NSE':'US')+'-listed fund in the <b>'+_esc(seg)+'</b> segment. It holds '+hold+'.');
  if(e.underlying||e.benchmark)auto.push('It tracks '+_esc(e.benchmark||e.underlying)+'.');
  else if(e.category&&e.category!==seg)auto.push((MKTC==='AU'?'ASX classes it as ':'Its category is ')+_esc(e.category)+'.');
  if(/hedged/i.test(nm))auto.push('It is <b>currency-hedged</b>: exchange-rate moves on the overseas holdings are largely removed, so you get the asset’s return in local currency.');
  if(e.feederNote)auto.push(e.feederNote);
  if(/synthetic|swap/i.test(nm))auto.push('It is <b>synthetic</b>: it uses a swap with a bank to deliver the return instead of owning everything directly.');
  if(e.structure==='Active')auto.push('It is <b>actively managed</b> - a manager decides what to hold, so it can beat or trail the market.');
  if(e.leveraged)auto.push('<b style="color:'+ER+'">It is leveraged or inverse</b> and resets every day.');
  var d=r.dist||{};
  if(_num(d.ttmYield)&&d.ttmYield>0)auto.push('It paid out '+d.ttmYield.toFixed(2)+'% of its price over the last 12 months, '+(d.freqLabel||'')+'.');
  else auto.push('It pays little or no income - returns come from the price.');
  o+=para(auto.join(' '));
  o+=kvg([['Issuer',_esc(e.issuer||'-')],['Listed on',MKTC==='AU'?'ASX':MKTC==='IN'?'NSE':'NYSE / Nasdaq / Cboe'],['Since',e.inception?_esc(e.inception):_num(e.ageYears)?e.ageYears+' yrs':'-'],
    [e.isLiv?'Market value':MKTC==='AU'?'FUM':'AUM',_money(e.aum)],e.isLiv&&_num(e.nta)?['NTA per share',CUR+e.nta.toFixed(2)]:null,e.isLiv&&_num(e.ntaDisc)?['Price vs NTA',pctf(e.ntaDisc)]:null,e.isLiv?['Performance fee',e.perfFee||'n/a']:null,[feeLbl(),_num(e.expense)?e.expense.toFixed(2)+'% a year':'n/a'],['Yield (12m)',_num(d.ttmYield)?d.ttmYield.toFixed(2)+'%':'-'],
    ['Pays',d.freqLabel||'-'],['ETF type',_esc((r.ownGrade||{}).typeLabel||'-')],e.isin?['ISIN',_esc(e.isin)]:null,e.report?['Fund data','ASX '+_esc(e.report)+' report']:null]);
  if(e.isLiv)o+=licGuide(r);
  return o;
}
function licGuide(r){
  var e=_e(r);
  return '<details class="ec-w" open><summary>How a LIC / LIT works - and how it differs from an ETF</summary>'+
    '<b>What it is.</b> A listed investment company (LIC) is an ordinary company whose only business is investing - in shares, or in loans for income-focused trusts (LITs). You buy its shares on the ASX like any other share. A professional manager picks the investments, usually actively.<br>'+
    '<b>The big difference from an ETF: a fixed number of shares.</b> An ETF creates and cancels units every day so its price stays at the value of its holdings. A LIC/LIT raises money once and then its share count stays fixed, so the share price is set only by buyers and sellers. It can trade well <b>below</b> the value of what it owns (a discount to NTA) or <b>above</b> it (a premium). '+(_num(e.ntaDisc)?'This one is at '+pctf(e.ntaDisc)+': '+(e.ntaDisc<-5?'you are buying '+CUR+'1 of assets for about '+CUR+(1+e.ntaDisc/100).toFixed(2)+'. That sounds like a bargain, but discounts often last for years and can widen further in a sell-off; they tend to close when performance improves, the company buys back shares, or it is taken over or wound up.':e.ntaDisc>5?'you are paying '+CUR+(1+e.ntaDisc/100).toFixed(2)+' for each '+CUR+'1 of assets. Premiums reflect popularity or a reputation for steady dividends, and can disappear quickly.':'close to the value of its assets.'):'')+'<br>'+
    '<b>NTA (net tangible assets)</b> is the value of everything the company owns, minus what it owes, per share. LICs publish it monthly. "Pre-tax NTA" ignores tax on unrealised gains; the post-tax figure is lower.<br>'+
    '<b>Dividends work differently.</b> A LIC is a company, so it pays tax on its profits and can pass that tax on to you as <b>franking credits</b>. It can also keep profits in a <b>profits reserve</b> and use it to keep dividends steady through bad years - which is why many LICs advertise smooth, fully franked dividends. The flip side: a payout above what the portfolio earns slowly drains the reserve. LITs (trusts) pass income straight through and usually are not franked.<br>'+
    '<b>Costs.</b> Management fees are often higher than an index ETF, and some LICs add a <b>performance fee</b> on returns above a benchmark'+(e.perfFee==='Yes'?' (this one does)':'')+'. A few are run without fees but donate part of their assets to charity each year - a real cost too.<br>'+
    '<b>Can it go broke?</b> The company owns real investments, so it does not vanish if the manager leaves; but poor results can leave it on a wide discount for years. Common endings are a merger with another LIC, a takeover bid near NTA, or shareholders voting to wind it up and receive the assets in cash.</details>';
}
function feeLbl(){return MKTC==='AU'?'MER':MKTC==='IN'?'TER':'Expense ratio';}

function portfolioHTML(r){
  var e=_e(r),t=(r.ownGrade||{}).type,o='';
  if(e.holdingsNote)o+='<div class="rli" style="color:#7d93b2">&#9432; '+_esc(e.holdingsNote)+'</div>';
  if(!(e.holdings&&e.holdings.length)&&t!=='commodity'&&t!=='crypto')o+=para('<b>Top holdings:</b> not available in the free data for this fund. '+(e.isLiv?'LICs list their top holdings in the monthly NTA report on the ASX announcements page and the company website.':t==='bond'||t==='cash'?'Bond and cash funds hold hundreds of bonds, deposits or bills, so data providers often skip the list; the credit quality and rate sensitivity below (where shown) describe them, and the issuer&#39;s website has the full list.':MKTC==='IN'?'AMFI and NSE do not publish ETF holdings in a form this site can read; the fund&#39;s monthly portfolio disclosure on the AMC website lists them.':'The issuer publishes the full holdings list on its website, usually updated daily for ETFs.'));
  if(e.holdings&&e.holdings.length){
    o+='<div class="rh">Top holdings'+(_num(e.top10)?' &middot; top 10 = '+e.top10.toFixed(1)+'%':'')+'</div>'+e.holdings.map(function(h){return '<div class="eh"><span>'+_esc(h[1])+' <span style="color:#3d5a78">'+_esc(h[0])+'</span></span><span class="ehb"><i style="width:'+Math.min(100,h[2]/Math.max(e.holdings[0][2],1)*100)+'%"></i></span><b>'+h[2].toFixed(1)+'%</b></div>';}).join('');
    o+=para('<b>How to read this:</b> the bigger the top-10 share, the more a handful of companies decide your result. Under 20% is very diversified; over 50% behaves more like a small portfolio of stocks. If you own two ETFs, compare their top holdings (use Compare) - many popular funds overlap heavily.');
  }
  if(e.sectors&&e.sectors.length)o+='<div class="rh">Sectors</div>'+e.sectors.map(function(s){return '<div class="eh"><span>'+_esc(s[0])+'</span><span class="ehb"><i style="width:'+Math.min(100,s[1])+'%;background:#3b82f6"></i></span><b>'+s[1].toFixed(1)+'%</b></div>';}).join('');
  if(e.assetMix)o+='<div class="rh">Asset mix</div>'+para(Object.keys(e.assetMix).map(function(k){return (AMIX[k]||k)+' <b>'+e.assetMix[k]+'%</b>';}).join(' &middot; '));
  var v=e.valuation;
  if(v){
    o+='<div class="rh">Valuation of the holdings</div>'+kvg([_num(v.pe)?['P/E',v.pe.toFixed(1)]:null,_num(v.pe)?['Earnings yield',(100/v.pe).toFixed(1)+'%']:null,_num(v.pb)?['P/B',v.pb.toFixed(1)]:null,_num(v.ps)?['P/S',v.ps.toFixed(1)]:null,_num(v.pcf)?['P/Cash flow',v.pcf.toFixed(1)]:null]);
    o+=para('These are weighted averages of the companies the fund owns. <b>P/E</b> is the price paid for each dollar of yearly profit - '+(_num(v.pe)?'here about '+v.pe.toFixed(0)+' years of current earnings. ':'')+'Long-run averages for broad share markets sit roughly in the mid-teens; much higher means investors expect strong growth (and a bigger fall if it does not arrive). <b>Earnings yield</b> is the same figure turned upside down, handy for comparing with bond yields. <b>P/B</b> compares price with the accounting value of company assets.');
    o+=grahamFundHTML(v);
  }
  if(e.credit){
    var cr=e.credit,keys=Object.keys(cr).sort(function(a,b){return cr[b]-cr[a];});
    o+='<div class="rh">Credit quality of the bonds</div>'+keys.map(function(k){return '<div class="eh"><span>'+k.replace('_',' ').toUpperCase()+'</span><span class="ehb"><i style="width:'+Math.min(100,cr[k]*100)+'%;background:#a78bfa"></i></span><b>'+(cr[k]*100).toFixed(1)+'%</b></div>';}).join('');
    o+=para('Ratings agencies grade how likely a borrower is to pay back. AAA and government are the safest; BBB is the lowest "investment grade"; BB and below is "high yield" (junk) - higher interest because defaults are more likely.');
  }
  if(_num(e.rateSens)){
    o+='<div class="rh">Interest-rate sensitivity</div>'+para('Over the past year this fund moved about <b>'+e.rateSens.toFixed(1)+'%</b> for each 1% change in the US 10-year Treasury yield (estimated from its daily moves). So if long-term rates rose 1%, expect roughly a '+e.rateSens.toFixed(1)+'% price drop - offset over time by the higher interest it then earns. Short-term bond and cash funds sit near 0-2; long-term government bond funds can be 15+.');
  }
  if(t==='commodity')o+=commodityHTML(r);
  if(!o)o=para('No holdings data was published for this fund. '+(MKTC==='IN'?'AMFI and NSE do not publish ETF holdings in a form this site can read; the fund’s monthly factsheet on the issuer’s website lists them.':'Check the issuer’s fact sheet.'));
  return o;
}

function grahamFundHTML(v){
  var Y=(typeof VALUE_Y!=='undefined'&&VALUE_Y&&_num(VALUE_Y.y))?VALUE_Y.y:null,o='',G='#00d084',A='#ff9f43';
  if(!_num(v.pe)&&!_num(v.pb))return '';
  var pp=_num(v.pe)&&_num(v.pb)?v.pe*v.pb:null,ey=_num(v.pe)&&v.pe>0?100/v.pe:null;
  var tag=function(t,c){return ' <b style="color:'+c+'">'+t+'</b>';};
  o+='<div class="rh">Graham &amp; Buffett value check</div>'+kvg([
    _num(pp)?['P/E &times; P/B',pp.toFixed(1)+(pp<=22.5?tag('PASS',G):tag('OVER 22.5',A))]:null,
    _num(v.pe)?['P/E vs Graham limit 15',v.pe.toFixed(1)+(v.pe<=15?tag('PASS',G):tag('ABOVE',A))]:null,
    _num(v.pb)?['P/B vs Graham limit 1.5',v.pb.toFixed(1)+(v.pb<=1.5?tag('PASS',G):tag('ABOVE',A))]:null,
    (_num(ey)&&_num(Y))?['Earnings yield vs AAA bond',ey.toFixed(1)+'% vs '+Y.toFixed(2)+'%'+(ey>=Y?tag('BEATS BONDS',G):tag('BELOW BONDS',A))]:null]);
  o+=para('<b>Graham test:</b> Benjamin Graham would pay no more than 15 times earnings and 1.5 times book value, or a combination where P/E &times; P/B stays at or under 22.5 (15 &times; 1.5). For a fund this is applied to the average of the companies it holds, so it tells you whether the basket as a whole is priced like a value or a growth portfolio. '+
    '<b>Earnings yield vs bonds:</b> Buffett and Graham both compared what shares earn with what a top-quality (AAA) bond pays'+(_num(Y)?' - '+Y.toFixed(2)+'% today ('+(VALUE_Y.label||'')+')':'')+'. When shares earn less than bonds yield, investors are relying on growth to make up the difference. '+
    'Fund averages from Yahoo Finance can lag by a few months, and very few broad index funds pass the Graham test in most markets, so treat it as context rather than a rating.');
  return o;
}

function commodityHTML(r){
  var e=_e(r),nm=(e.name||r.name||''),seg=e.segment,phys=/physical|bullion|trust|bees|gold etf|silver etf|perth mint|pmgold|shares/i.test(nm)&&!/futures|strategy|miners/i.test(nm),fut=/futures|strategy|commodity index|bloomberg|oil|crude|gas|corn|wheat|agricultur/i.test(nm)&&!phys;
  var o='<div class="rh">How this commodity fund works</div>';
  o+=para(phys?'<b>Physically backed.</b> The fund owns real metal held in a vault by a custodian (often audited bars in London, New York, Zurich, Perth or Mumbai). Each unit is a claim on a slice of that metal, so the price tracks the spot price minus the fee. There is no income because metal pays none.':
    fut?'<b>Futures-based.</b> It cannot store barrels of oil or bushels of corn, so it holds futures contracts and has to sell expiring ones and buy later ones every month ("rolling"). When later contracts cost more than near ones (<b>contango</b>) each roll loses a little, so over long periods the fund can fall well behind the spot price - this is why many oil funds lost money even when oil recovered. When later contracts are cheaper (<b>backwardation</b>) rolling adds a little.':
    'Structure not stated in the name - check whether it holds the physical commodity or futures, because that changes long-term returns a lot.');
  o+=para('<b>What drives the price:</b> '+({'Gold':'real interest rates (gold tends to rise when inflation-adjusted rates fall), the US dollar, central-bank buying and fear. It often holds up when shares fall, which is why people own a slice of it.','Silver & precious metals':'partly the same forces as gold, partly industrial demand (solar panels, electronics). More volatile than gold - moves of 30-40% in a year are common.','Oil & energy commodities':'global supply decisions (OPEC+), economic growth and inventories. Very volatile and prone to sharp crashes.','Industrial metals':'factory and construction demand, especially China, plus mine supply.','Agriculture':'weather, harvests, and export policies.','Broad commodities':'a mix of energy, metals and farm goods - mostly driven by energy prices and global growth.'}[seg]||'supply and demand for the underlying commodity.'));
  var t=r.tech||{};
  if(_num(t.corr))o+=para('<b>Diversification:</b> correlation with '+BENCH_SHORT+' over the past year was <b>'+t.corr.toFixed(2)+'</b> ('+(t.corr<0.3?'moves largely independently of shares - a genuine diversifier':t.corr<0.6?'partly linked to shares':'moves closely with shares')+').');
  o+=para('<b>Currency:</b> '+(MKTC==='AU'?'ASX gold and silver funds are priced in Australian dollars unless hedged, so a falling AUD lifts them and a rising AUD drags them, on top of the metal’s own move.':MKTC==='IN'?'Indian gold and silver ETFs track the domestic price, which includes the rupee exchange rate and import duties, so they can differ from the international price.':'US commodity funds are priced in US dollars. For an Australian holder, AUD/USD moves add to (or subtract from) the return.')+
    (MKTC==='US'&&fut?' <b>Tax note:</b> some US futures-based commodity funds are partnerships that issue a K-1 tax form rather than a normal 1099 - check before buying.':''));
  return o;
}

// ── What a holder actually received over the last 12 months ───────────────
function paidOutHTML(r){
  var d=r.dist||{},x=r.px;if(!x||!x.ago||!x.ago['1 year']||!(d.last&&d.last.length))return '';
  var y=x.ago['1 year'],d0=y[0],p0=y[1],inv=10000,brk=10,u=Math.floor((inv-brk)/p0),cost=u*p0+brk;
  var pays=d.last.filter(function(p){return p[0]>d0;});
  if(!pays.length)return '';
  var tot=0,rows=pays.map(function(p){var c=u*p[1];tot+=c;return '<tr><td>'+_dt(p[0])+'</td><td>'+CUR+p[1].toFixed(4)+'</td><td>'+CUR+c.toFixed(2)+'</td></tr>';}).join('');
  var val=u*x.last,pg=val-(u*p0),pre=val+tot-cost,tax=tot*0.32;
  var f=function(v){return (v<0?'-':'')+CUR+Math.abs(v).toLocaleString('en-AU',{minimumFractionDigits:2,maximumFractionDigits:2});};
  var o='<div class="rh">What it actually paid: '+CUR+'10,000 invested a year ago</div>';
  o+=para('Bought on '+_dt(d0)+' at '+_pfmt(p0)+': <b>'+u+' units</b> for '+f(cost)+' including '+CUR+brk+' brokerage. Every distribution with an ex-date since then:');
  o+='<div class="mapwrap"><table class="pxt"><tr><th>Ex-date</th><th>Per unit</th><th>You received ('+u+' units)</th></tr>'+rows+
     '<tr><td><b>Total ('+pays.length+' payments)</b></td><td><b>'+CUR+pays.reduce(function(a,p){return a+p[1];},0).toFixed(4)+'</b></td><td><b>'+f(tot)+'</b></td></tr></table></div>';
  o+=kvg([['Cash paid out',f(tot)],['Paid out as % of cost',(tot/cost*100).toFixed(2)+'%'],['Units worth now',f(val)+' at '+_pfmt(x.last)],['Price gain / loss',f(pg)+' ('+(pg/(u*p0)*100).toFixed(1)+'%)'],
           ['Profit before tax',f(pre)+' ('+(pre/cost*100).toFixed(1)+'%)'],['Tax on payouts at 32%','about '+f(tax)]]);
  o+=para('<b>How to read it:</b> you received '+f(tot)+' in cash, but the units '+(pg<0?'lost '+f(-pg):'gained '+f(pg))+' in value, so the real result before tax is '+f(pre)+'. '+
     (pg<0&&tot>0?'Each payout came out of the unit price on its ex-date; a high payout with a falling price means much of the income was offset. ':'')+
     'The payouts are taxed as income each year ('+(tax>0?'about '+f(tax)+' at a 32% rate, less any franking or foreign tax credits on the tax statement':'')+'); a price loss only counts for tax when you sell, and then only against capital gains. Ex-dates are shown; cash usually arrives 1-3 weeks later.');
  return o;
}

function incomeHTML(r){
  var d=r.dist||{},ig=r.incomeGrade||{},e=_e(r),t=(r.ownGrade||{}).type,o='';
  o+=paidOutHTML(r);
  if(!ig.grade){o+=para(ig.why||'No regular income.');}
  else{
    o+='<div class="rgrade">'+gbadge(ig.grade,true)+'<div><b>Income grade '+ig.grade+'</b> &middot; '+ig.score+'/100<br><span>'+(_num(d.ttmYield)?d.ttmYield.toFixed(2)+'% yield over 12 months':'')+(d.special?' &middot; includes a one-off payout; regular yield about '+d.regularYield+'%':'')+'</span></div></div>';
    o+=(ig.parts||[]).map(function(p){return '<div class="prow"><span>'+p.name+'</span>'+bar(p.pts,p.max)+'<b>'+Math.round(p.pts)+'/'+p.max+'</b><em>'+_esc(p.why)+'</em></div>';}).join('');
    (ig.flags||[]).forEach(function(f){o+='<div class="rli" style="color:#ff9f43">&#9888; '+_esc(f)+'</div>';});
  }
  if(_num(d.ttmYield)&&d.ttmYield>0){
    var frank=(e.isLiv&&e.structure==='LIC')||(MKTC==='AU'&&/Australian shares|Broad market - Australia|Dividend/.test(e.segment||'')&&/austral|asx/i.test((e.name||'')+(e.segment||'')));
    o+='<div class="rh">Three ways to measure the yield</div>'+kvg([frank?['Grossed-up if fully franked',(d.ttmYield/0.7).toFixed(2)+'%']:null,['Headline rate',_num(d.rate)?d.rate.toFixed(2)+'%':'-'],['Paid over 12 months',d.ttmYield.toFixed(2)+'%'],d.special?['Regular (no one-offs)',d.regularYield+'%']:null,_num(d.priceRet)?['Price change a year',pctf(d.priceRet)]:null,_num(d.totalRet)?['Total return a year',pctf(d.totalRet)]:null]);
    if(frank)o+=para('<b>Grossed-up yield</b> adds back the company tax already paid (the franking credit), assuming dividends are 100% franked at the 30% company rate: cash yield &divide; 0.7. That is the figure LICs often advertise. What a franking credit is worth to you depends on your tax rate - at 0% (e.g. a pension-phase super fund) you get it back as a refund; at a high rate it mostly offsets tax. Check the actual franking % on the dividend statement.');
    o+=para('<b>Headline (distribution) rate</b> = the latest payment &times; payments per year &divide; price. Issuers advertise this; it jumps around with each payment. <b>Paid over 12 months</b> = what holders actually received in the last year &divide; today’s price - the most honest backward-looking number. For US funds, the issuer also publishes a <b>30-day SEC yield</b>: the interest and dividends the holdings actually earned after fees, excluding option income and return of capital - check it on the issuer’s page when a yield looks high. <b>The real test:</b> if the price keeps falling while a big yield is paid, part of the payout is your own capital coming back (return of capital), and the fund shrinks.');
  }
  if(d.annual&&d.annual.length){
    var mx=Math.max.apply(null,d.annual.map(function(a){return a[1];}).concat([d.ttm||0]))||1;
    var sy=d.specialYears||[];
    o+='<div class="rh">Payouts per calendar year (per unit)</div><div class="dbars">'+d.annual.map(function(a){var sp=sy.indexOf(a[0])>=0;return '<div><i style="height:'+(a[1]/mx*60+2)+'px'+(sp?';background:#ffb347':'')+'"></i><b>'+CUR+a[1].toFixed(a[1]<1?3:2)+'</b><span>'+a[0]+(sp?' &#9733;':'')+'</span></div>';}).join('')+
      (d.ttm?'<div><i style="height:'+(d.ttm/mx*60+2)+'px;background:#3b82f6"></i><b>'+CUR+d.ttm.toFixed(d.ttm<1?3:2)+'</b><span>last 12m</span></div>':'')+'</div>'+(sy.length?'<div class="rli" style="color:#ffb347">&#9733; '+sy.join(', ')+': boosted by a one-off payout (usually realised capital gains), so it is left out of the cut, growth and stability checks.</div>':'');
  }
  if(d.last&&d.last.length)o+='<div class="rh">Recent payments (ex-date &middot; amount)</div><div class="plist">'+d.last.slice().reverse().map(function(p){return '<span>'+p[0]+' &middot; <b>'+CUR+p[1].toFixed(p[1]<1?4:3)+'</b></span>';}).join('')+'</div>';
  if(_num(d.cuts))o+=kvg([['Paid',d.freqLabel||'-'],['Full years of history',d.fullYears],['Years with a cut >15%',d.cuts],_num(d.worstDrop)?['Worst yearly drop',d.worstDrop.toFixed(0)+'%']:null,_num(d.growth)?['Payout growth',pctf(d.growth)+' a year']:null,_num(d.annualCv)?['Year-to-year swing',(d.annualCv*100).toFixed(0)+'%']:null]);
  if(d.sustainWhy)o+=para('<b>Is the income earned?</b> Over the period: '+_esc(d.sustainWhy));
  // where the yield comes from
  var src={broad:'company dividends. ',strategy:'company dividends (income-focused funds pick higher-paying companies). ',sector:'dividends from the companies in that industry. ',bond:'interest (coupons) on the bonds it holds. Bond fund payouts rise and fall with interest rates. ',cash:'interest on deposits and short-term bills - it follows the central bank’s cash rate almost directly. ',options:'premiums from the options it sells, plus dividends. Option income is high when markets are volatile and falls when they calm; in strong rallies the fund gives up much of the upside in exchange. ',commodity:'nothing - metal and commodities pay no income. Any payout is usually a capital gain or a currency-hedging gain, and it will not repeat reliably. ',crypto:'nothing - crypto pays no income. ',multi:'a mix of dividends and bond interest. ',leveraged:'interest on the cash it holds as collateral. ',lic:(e.structure==='LIT'?'interest and income from the loans or securities it holds, passed straight through (usually unfranked). ':'company profits - dividends from its holdings plus realised gains - paid as a company dividend, often fully franked and smoothed using a profits reserve. ')}[t]||'';
  o+='<div class="rh">Where the payout comes from</div>'+para('This fund’s payout comes mainly from '+src+
    (MKTC==='AU'&&(t==='broad'||t==='strategy'||t==='sector')&&/austral|asx|a200|vas/i.test((e.segment||'')+(e.name||'')+r.ticker)?'Australian-share ETFs usually pass on <b>franking credits</b> - tax already paid by the companies - which can be worth roughly a further 20-40% on top of the cash yield for many investors (more for low-tax-rate investors, who may get a refund). The issuer’s annual tax statement shows the exact franked amount.':'')+
    (MKTC==='AU'?' ASX ETFs may also pay out <b>realised capital gains</b>, usually in the June/July distribution, which makes that payment much bigger in some years - it is not a sign the regular income has grown.':''));
  o+='<details class="ec-w"><summary>How ETF distributions work, step by step</summary>'+
    '<b>1. The fund collects income</b> - dividends, interest or option premiums - from what it holds, and keeps it in cash until the next payout.<br>'+
    '<b>2. Ex-distribution date</b> - you must own units <i>before</i> this date to get the payment. On the ex-date the unit price drops by about the amount to be paid, because that cash is leaving the fund. That drop is not a loss.<br>'+
    '<b>3. Record and payment dates</b> - the issuer records who is owed, and pays a week or several weeks later, into your bank account or as new units if you join the distribution reinvestment plan (DRP).<br>'+
    '<b>4. Frequency</b> - monthly (most bond, cash and income funds), quarterly (most share funds), half-yearly or yearly (many global funds). Australian funds often add capital gains in the June payment; US funds often pay capital gains in December.<br>'+
    '<b>5. Accumulating funds</b> pay nothing and reinvest everything inside the fund - common in India and Europe.<br>'+
    '<b>Is it reliable?</b> A fund can only pay out what its holdings earn. Dividend funds cut when companies cut (2020 is the classic example); bond and cash funds pay more when rates rise and less when they fall. A yield far above similar funds usually means more risk, a one-off payment, or capital being handed back.</details>';
  return o;
}

function timingHTML(r){
  var tm=r.timing||{},m=r.metrics||{},t=r.tech||{},o='';
  o+='<div class="rgrade">'+tmChip(tm.code)+'<div><b>'+_esc(tm.signal||'')+'</b></div></div>'+para(_esc(tm.why||''));
  o+=kvg([['200-day average',_num(r.ma200)?CUR+r.ma200.toFixed(2):'-'],['Price vs 200-day',_num(r.ma200)?pctf((r.price/r.ma200-1)*100):'-'],['200-day direction',_num(r.ma200prev)?(r.ma200>r.ma200prev?'rising':'falling'):'-'],
    ['12-1 month momentum',pctf(m.mom12_1)],['RSI (14)',_num(t.rsi)?t.rsi.toFixed(0):'-'],['Below 52-week high',_num(r.pctFromHigh)?r.pctFromHigh.toFixed(1)+'%':'-'],
    ['Normal yearly swing',_num(m.vol)?m.vol.toFixed(0)+'%':'-'],['Recent swing (20 days)',_num(m.vol20)?m.vol20.toFixed(0)+'%'+(_num(m.vol)?(m.vol20>m.vol*1.4?' - stressed':m.vol20<m.vol*0.7?' - calm':' - normal'):''):'-']]);
  o+='<details class="ec-w"><summary>Why these ETF indicators (and not Minervini)</summary>'+
    '<b>200-day moving average</b> - the average closing price of the last 200 trading days (about 10 months). Studies of index funds going back a century found that holding only while the price is above its 10-month average avoided most of the big crashes while giving up little return. Rising average = long-term uptrend.<br>'+
    '<b>12-1 month momentum</b> - the return over the last year, skipping the most recent month. It is the standard "time-series momentum" measure; when it turns negative, assets have tended to keep falling for a while. "Dual momentum" also asks whether it beat the home index.<br>'+
    '<b>Pullback size vs normal swing</b> - a 5% dip means nothing for a crypto fund but is large for a bond fund, so dips are judged against each fund’s own volatility. A dip of about a third of its yearly swing, inside an uptrend, is flagged as a buy zone.<br>'+
    '<b>RSI</b> - compares recent up days with down days on a 0-100 scale. Above about 70 = overbought (often pauses); below 30 = oversold.<br>'+
    '<b>Volatility regime</b> - when the last 20 days swing much more than usual, markets are stressed and spreads widen; patient buyers often stage purchases.<br>'+
    'Minervini’s SEPA/VCP method looks for explosive breakouts in fast-growing companies. Index funds rarely behave like that, so it is kept as a minor view at the bottom.</details>';
  return o;
}

function rotationHTML(r){
  var ro=r.rotation||{},o='';
  if(!ro.grade)return para('Not enough data.');
  o+='<div class="rgrade">'+gbadge(ro.grade,true)+'<div><b>Rotation grade '+ro.grade+'</b> &middot; '+ro.score+'/100<br><span>For traders who switch between ETFs every few weeks or months</span></div></div>';
  o+=(ro.parts||[]).map(function(p){return '<div class="prow"><span>'+p.name+'</span>'+bar(p.pts,p.max)+'<b>'+Math.round(p.pts)+'/'+p.max+'</b><em>'+_esc(p.why)+'</em></div>';}).join('');
  o+=para('Rotation strategies buy what is leading and switch when it stops leading. The RS rank compares the last 12 months (latest quarter counted double) with every ETF on this exchange; dual momentum asks whether it is rising <i>and</i> beating the index; segment strength checks that the whole group is strong, not just one fund. This grade can change quickly - it is about now, not about whether the fund is good to own.');
  return o;
}

function riskHTML(r){
  var k=r.risk||{},o='';
  var c=RKC[k.level]||'#5a7a9a';
  o+='<div class="rgrade"><span class="tchip" style="color:'+c+';border-color:'+c+'66">'+(k.level||'-')+' risk</span><div><b>Could this ETF fail or close?</b></div></div>';
  var li=function(arr,title){if(!arr||!arr.length)return '';return '<div class="rh">'+title+'</div>'+arr.map(function(x){return '<div class="rli"><span style="color:'+RKC[x[0]==='high'?'High':x[0]==='medium'?'Medium':'Low']+'">&#9679;</span> '+_esc(x[1])+'</div>';}).join('');};
  var ow=r.own||{};if(ow.code)o+='<div class="rh">If the fund company goes bust</div><div class="rli">'+ownBadge(ow.code)+' '+_esc(ow.why||'')+'</div>'+para('<b>How your units stay valid:</b> '+_esc(ow.after||''))+para('<b>What this does not protect against:</b> the assets themselves falling in value, fraud, or a forced wind-up selling at a bad time (which also triggers a capital gain or loss for tax). Separately, if your <i>broker</i> fails, units held in your own name (CHESS-sponsored on the ASX, demat in India) are still yours; units held in a broker&#39;s pooled custody depend on that broker&#39;s records.');
  o+=li(k.closure,'Closure risk')+li(k.structural,'Structural risks')+li(k.loss,'Price-fall risk');
  if(!(k.closure||[]).length&&!(k.structural||[]).length)o+=para('No closure or structural warning signs: the fund is large enough, trades normally and uses a plain structure.');
  o+='<details class="ec-w"><summary>How an ETF can &ldquo;go broke&rdquo; - and what happens to your money</summary>'+
    '<b>The issuer goes bust.</b> A normal ETF’s assets are held by an independent custodian in a separate trust, not on the issuer’s books. If Vanguard, iShares or Betashares failed, the shares or bonds in the fund still belong to unitholders; another manager takes over or the fund is wound up and the assets returned. This is the key difference from an <b>ETN</b>, which is an unsecured loan to a bank - if the bank fails, ETN holders can lose most of their money.<br>'+
    '<b>The fund is closed.</b> The most common "failure". Small funds that do not attract money cost the issuer more than they earn, so they are shut. You get notice (usually 1-3 months), can sell on the exchange until the last trading day, and anyone left receives the final NAV in cash. You do not lose the value - but you may trigger a capital-gains tax bill and have to reinvest. Warning signs: small size, outflows, little trading, a niche theme past its fashion.<br>'+
    '<b>The investments collapse.</b> The fund keeps working, but what it holds falls. A broad index fund has never gone to zero; a sector, single-country or crypto fund can fall 70-90% (see the price-fall risk above).<br>'+
    '<b>Leveraged and inverse funds</b> can lose nearly everything in one bad day (a 33% index move against a 3x fund) and bleed value in sideways markets. Some have been closed or reverse-split after collapses.<br>'+
    '<b>Synthetic funds</b> depend on the bank on the other side of the swap; rules require collateral, which limits but does not remove that risk.<br>'+
    '<b>Liquidity stress.</b> In panics, funds holding hard-to-trade bonds can trade below NAV for days (March 2020). The fund does not fail, but selling then locks in the discount.</details>';
  return o;
}

function taxHTML(r){
  var t=(r.ownGrade||{}).type,o='';
  o+=para('<b>General information for an Australian resident, not tax advice.</b> Rules change - check the ATO, the issuer’s tax statements, or a registered tax adviser.');
  if(MKTC==='US')o+=para('<b>US-listed ETFs:</b> lodge a <b>W-8BEN</b> with your broker so US tax withheld on distributions is 15% (the treaty rate) instead of 30%; you can usually claim it back as a foreign income tax offset in Australia. No franking credits. Distributions and gains are assessable in Australia in AUD. US estate tax can apply to US-listed assets held directly by non-US residents above a threshold - large holders often prefer an ASX-listed version of the same fund.'+(t==='commodity'?' Some US commodity funds issue K-1 partnership forms.':''));
  else if(MKTC==='AU'&&_e(r).isLiv)o+=para('<b>ASX-listed '+(_e(r).structure==='LIT'?'trust (LIT)':'company (LIC)')+':</b> '+(_e(r).structure==='LIT'?'you receive an annual tax statement like an ETF; income is usually unfranked.':'dividends come with franking credits, which reduce your tax (refundable if your rate is low). Some LIC dividends include a "LIC capital gain" amount that can give you a partial deduction. Shares held over 12 months usually get the 50% CGT discount when sold.'));
  else if(MKTC==='AU')o+=para('<b>ASX-listed ETFs:</b> you receive an annual AMIT tax statement showing income, foreign tax paid, franking credits and capital-gains components - use it, not the cash received, for your tax return. Franking credits from Australian shares reduce your tax (refundable if your rate is low). Holding units for over 12 months usually gives the 50% CGT discount when you sell. Many ASX ETFs that hold US shares are Australian-domiciled; a few (such as some iShares US funds) are US-domiciled cross-listings, in which case a W-8BEN is still needed.');
  else o+=para('<b>NSE-listed ETFs:</b> generally available to Indian residents (and NRIs through specific accounts) - Australian residents usually cannot buy them directly. For Indian residents, equity ETFs, gold/silver ETFs and debt ETFs are taxed under different rules that have changed several times recently; check current Income Tax Department guidance.');
  return o;
}

function reportCard(r){
  var g=r.ownGrade||{},o='';
  var chips=[['Own',gbadge(g.grade)],['Income',gbadge((r.incomeGrade||{}).grade)],['Buy timing',tmChip((r.timing||{}).code)],['Rotation',gbadge((r.rotation||{}).grade)],['Risk','<span class="tchip" style="color:'+(RKC[(r.risk||{}).level]||'#5a7a9a')+'">'+((r.risk||{}).level||'-')+'</span>'],['If issuer fails',ownBadge((r.own||{}).code||GS(r).ow)],['Minervini (minor)',r.decision&&r.decision.action?'<span class="tchip">'+r.decision.action+'</span>':'-']];
  o+='<div class="rcard"><div class="rc-left">'+gbadge(g.grade,true)+'<div class="rc-sc">'+(g.score!=null?g.score:'-')+'<span>/100</span></div></div><div class="rc-right">'+
    '<div class="rc-t">'+_esc(r.ticker)+' &middot; '+_esc(r.name)+'</div><div class="rc-s">'+_esc(g.typeLabel||'')+' rules &middot; '+_esc(_e(r).segment||'')+(g.provisional?' &middot; <b style="color:#ff9f43">provisional</b>':'')+'</div>'+
    '<div class="rc-chips">'+chips.map(function(c){return '<div><span>'+c[0]+'</span>'+c[1]+'</div>';}).join('')+'</div></div></div>';
  o+=keyPoints(r)+'<div class="rh">Why this grade</div>';
  o+=(g.parts||[]).map(function(p){return '<div class="prow"><span>'+p.name+'</span>'+bar(p.pts,p.max)+'<b>'+Math.round(p.pts)+'/'+p.max+'</b><em>'+_esc(p.why)+(p.how?' <details class="ec-w inl"><summary>rule</summary>'+_esc(p.how)+'</details>':'')+'</em></div>';}).join('');
  (g.caps||[]).forEach(function(c){o+='<div class="rli" style="color:#ff9f43">&#9888; '+_esc(c)+'</div>';});
  (g.notes||[]).forEach(function(c){o+='<div class="rli" style="color:#7d93b2">&#9432; '+_esc(c)+'</div>';});
  o+='<details class="ec-w"><summary>How the absolute grade works</summary>Every ETF is scored against fixed rules for its type (broad equity, sector, bonds, cash, gold and commodities, income, crypto...), never ranked against other funds - so a B here means the same as a B in any market. Up to eight pillars are scored: cost, size and survival, tradability, tracking, portfolio quality, long-term results, downside risk and (for income funds) income sustainability. Pillars without data are left out and the score is rescaled. 92+ = A+, 88 A, 84 A-, 80 B+, 75 B, 70 B-, 65 C+, 60 C, 55 C-, 45 D, below 45 F. Caps apply to leveraged funds (F), ETNs (C), funds under a year old (B) and funds under US$10M (C-). The full rule tables are on the Map page.</details>';
  var ext=r.rating||{};
  if(ext.ms||ext.zacks)o+=para('<b>Independent ratings:</b> '+(ext.ms?'Morningstar '+_stars(ext.ms)+' ':'')+(ext.zacks?' &middot; Zacks ETF Rank '+ext.zacks+' ('+({1:'Strong Buy',2:'Buy',3:'Hold',4:'Sell',5:'Strong Sell'}[ext.zacks])+')':''));
  return o;
}


// ── Price now and over the year (actual traded prices, not dividend-adjusted) ──
function _pfmt(v){if(!_num(v))return '-';return CUR+(v<10?v.toFixed(3):v.toFixed(2));}
function _pct(v){if(!_num(v))return '-';return '<span style="color:'+(v>=0?'#00d084':'#ff4757')+'">'+(v>=0?'+':'')+v.toFixed(2)+'%</span>';}
function _dt(s){try{var d=new Date(s+'T00:00:00');return d.toLocaleDateString('en-AU',{day:'numeric',month:'short',year:'numeric'});}catch(e){return s;}}
function priceSpark(w,hi,lo){
  if(!w||w.length<3)return '';
  var W=600,H=150,p=6,n=w.length,mn=Infinity,mx=-Infinity;w.forEach(function(x){mn=Math.min(mn,x[1]);mx=Math.max(mx,x[1]);});
  var rg=(mx-mn)||1,X=function(i){return p+i*(W-2*p)/(n-1);},Y=function(v){return H-p-(v-mn)/rg*(H-2*p);};
  var d=w.map(function(x,i){return (i?'L':'M')+X(i).toFixed(1)+' '+Y(x[1]).toFixed(1);}).join(' ');
  var up=w[n-1][1]>=w[0][1],c=up?'#00d084':'#ff4757';
  var ih=0,il=0;w.forEach(function(x,i){if(x[1]>w[ih][1])ih=i;if(x[1]<w[il][1])il=i;});
  return '<svg class="pxs" viewBox="0 0 '+W+' '+(H+18)+'" preserveAspectRatio="none"><path d="'+d+' L'+X(n-1)+' '+(H-p)+' L'+X(0)+' '+(H-p)+' Z" fill="'+c+'18"/><path d="'+d+'" fill="none" stroke="'+c+'" stroke-width="2" vector-effect="non-scaling-stroke"/>'+
    '<circle cx="'+X(ih)+'" cy="'+Y(w[ih][1])+'" r="3.5" fill="#00d084"/><circle cx="'+X(il)+'" cy="'+Y(w[il][1])+'" r="3.5" fill="#ff4757"/>'+
    '<text x="'+p+'" y="'+(H+15)+'" fill="#7d93b2" font-size="11">'+_dt(w[0][0])+'</text><text x="'+(W-p)+'" y="'+(H+15)+'" fill="#7d93b2" font-size="11" text-anchor="end">'+_dt(w[n-1][0])+'</text></svg>';
}
function priceHTML(r){
  var x=r.px;
  if(!x)return para('Price history is not available for this fund yet.');
  var o='<div class="pxh"><div><span>Last price</span><b>'+_pfmt(x.last)+'</b><em>'+_dt(x.lastDate)+' close</em></div>'+
    '<div><span>Day change</span><b>'+_pct(x.chg)+'</b><em>previous close '+_pfmt(x.prev)+'</em></div>'+
    '<div><span>52-week high</span><b>'+_pfmt(x.hi52)+'</b><em>'+_dt(x.hi52d)+'</em></div>'+
    '<div><span>52-week low</span><b>'+_pfmt(x.lo52)+'</b><em>'+_dt(x.lo52d)+'</em></div></div>';
  var pos=x.hi52>x.lo52?(x.last-x.lo52)/(x.hi52-x.lo52)*100:50;
  o+='<div class="pxr"><span>'+_pfmt(x.lo52)+'</span><div><i style="left:'+Math.max(0,Math.min(100,pos))+'%"></i></div><span>'+_pfmt(x.hi52)+'</span></div>'+
     '<div class="rli" style="color:#7d93b2;text-align:center">Now '+Math.round(pos)+'% of the way from the 52-week low to the high &middot; '+((x.last/x.hi52-1)*100).toFixed(1)+'% below the high &middot; '+((x.last/x.lo52-1)*100).toFixed(1)+'% above the low</div>';
  o+=priceSpark(x.w,x.hi52,x.lo52);
  var rows=[];
  ['1 week','1 month','3 months','6 months'].forEach(function(k){if(x.ago[k])rows.push([k+' ago',x.ago[k]]);});
  if(x.ytd)rows.push(['Start of '+x.lastDate.slice(0,4)+' (YTD)',x.ytd]);
  ['1 year','3 years'].forEach(function(k){if(x.ago[k])rows.push([k+' ago',x.ago[k]]);});
  o+='<table class="pxt"><tr><th>Compared with</th><th>Date</th><th>Price then</th><th>Change to now</th></tr>'+rows.map(function(a){return '<tr><td>'+a[0]+'</td><td>'+_dt(a[1][0])+'</td><td>'+_pfmt(a[1][1])+'</td><td>'+_pct(a[1][2])+'</td></tr>';}).join('')+'</table>';
  var m=r.metrics||{},y1=x.ago['1 year'];
  if(y1&&_num(m.ret1y)){
    var dy=y1[1]?x.div1y/y1[1]*100:0;
    o+=para('<b>Price change vs total return (1 year):</b> the price moved '+_pct(y1[2])+', but '+(x.div1y>0?'the fund also paid <b>'+CUR+x.div1y.toFixed(x.div1y<1?3:2)+'</b> a unit in distributions (about '+dy.toFixed(1)+'% of the price a year ago), so the <b>total return</b> was ':'with no distributions the total return was ')+_pct(m.ret1y)+'. '+
      (x.div1y>0&&y1[2]<0&&m.ret1y>y1[2]?'For an income fund a falling price can be normal: each payout comes out of the unit price on the ex-date. What matters is whether price + payouts together came out ahead.':'Distributions are the gap between the two numbers.'));
  }
  o+='<details class="ec-w"><summary>How to read these prices</summary>These are the actual prices the fund traded at (the screener table&#39;s returns, charts and grades use total-return figures that add distributions back in). The 52-week range shows where today&#39;s price sits in the last year. A fund near its high is in an uptrend; near its low it is weak or has just paid a big distribution. On the ex-date of a distribution the price drops by roughly the payout, so compare prices across ex-dates with that in mind.'+(MKTC==='AU'?' ASX prices are delayed closing prices; check your broker for the live bid and ask.':'')+'</details>';
  return o;
}

var OWNL={ring:['Ring-fenced','#00d084','Your share of the assets is held for you, separate from the issuer'],ring_cp:['Ring-fenced + counterparty','#7bd88f','Assets held for you, but some return relies on swap/futures counterparties'],lic:['Company-owned','#7bd88f','You own shares in the company that owns the portfolio'],backed:['Issuer-backed claim','#ff9f43','A claim on the issuer, backed by assets or a guarantee'],iou:['Unsecured IOU','#ff4757','A debt promise from the issuer - lost if it fails']};
function ownBadge(code){var o=OWNL[code];if(!o)return '-';return '<span class="ownb" style="color:'+o[1]+';border-color:'+o[1]+'66">&#x1F6E1; '+o[0]+'</span>';}
function keyPoints(r){
  var g=r.ownGrade||{},G=GS(r),ow=r.own||{},d=r.dist||{},tm=r.timing||{},k=r.risk||{},x=r.px,o=[];
  var oc=ow.code||G.ow,ol=OWNL[oc];
  if(ol)o.push('<b>If the issuer goes bust:</b> '+ownBadge(oc)+' '+ol[2]+'. '+(ow.why?_esc(ow.why):'')+
    (ow.after?' <details class="ec-w inl"><summary>how your units stay valid</summary>'+_esc(ow.after)+'</details>':''));
  var lt=(r.etf||{}).lookThrough;if(lt)o.push('<b>What you actually own:</b> this fund invests '+(lt.weight?'about '+Math.round(lt.weight)+'%':'substantially all of its money')+' in <b>'+_esc(lt.ticker)+'</b> ('+_esc(lt.name)+'), a '+(lt.market==='US'?'US':'ASX')+'-listed fund. Its holdings are shown under Holdings &amp; financials.');
  if(g.grade)o.push('<b>Grade '+g.grade+'</b> ('+g.score+'/100) under the '+_esc(g.typeLabel||'')+' rules'+(g.provisional?', provisional':'')+'.');
  if(_num(d.ttmYield))o.push('<b>Income:</b> paid '+d.ttmYield.toFixed(2)+'% over the last 12 months'+((r.incomeGrade||{}).grade?', reliability '+r.incomeGrade.grade:'')+'.');
  var cs=combinedSignal(tm,r.tech2);if(cs)o.push('<b>Overall signal: <span style="color:'+cs[1]+'">'+cs[0]+'</span></b> - '+cs[2]);
  if(r.analyst)o.push('<b>Analysts on its holdings:</b> '+_esc(r.analyst.label)+' ('+r.analyst.rec.toFixed(2)+' on a 1-5 scale'+(_num(r.analyst.upside)?', average target '+(r.analyst.upside>=0?'+':'')+r.analyst.upside.toFixed(1)+'%':'')+').');
  if(k.level)o.push('<b>Closure / failure risk:</b> '+k.level+'.');
  if(x)o.push('<b>Price:</b> '+_pfmt(x.last)+' ('+_pct(x.chg)+' on the day), 52-week range '+_pfmt(x.lo52)+' &ndash; '+_pfmt(x.hi52)+'.');
  return o.length?'<div class="kp"><h4>&#x1F4CC; Key points</h4><ul>'+o.map(function(t){return '<li>'+t+'</li>';}).join('')+'</ul></div>':'';
}

// ── Technical scorecard (ETF-specific indicators) ──────────────────────────
var TCL={sb:['Strong buy','#00d084'],b:['Buy','#7bd88f'],h:['Hold - wait for dip to end','#ffd166'],n:['Neutral - wait','#9fb3cc'],s:['Avoid - bounce in downtrend','#ff9f43'],ss:['Sell / avoid','#ff4757']};
function techHTML(r){
  var t=r.tech2;if(!t)return para('Not enough price history for the technical scorecard yet.');
  var c=TCL[t.code]||['-','#9fb3cc'];
  var o='<div class="rgrade"><span class="tchip" style="color:'+c[1]+';border-color:'+c[1]+'66">'+c[0]+'</span><div><b>Technical verdict</b>'+(_num(t.score)?' &middot; score '+(t.score>0?'+':'')+t.score+' (-100 to +100)':'')+'</div></div>';
  if(t.verdict)o+='<div class="kp" style="margin-top:6px"><b>What it means:</b> '+_esc(t.verdict)+'</div>';
  if(t.layers){o+='<div class="rh">How the 11 indicators combine</div>'+t.layers.map(function(l){var col=l.name==='Risk'?(l.score<0?'#ff4757':'#9fb3cc'):(l.score>=50?'#00d084':l.score<=-50?'#ff4757':'#ffd166');
    return '<div class="prow"><span>'+_esc(l.name)+'</span><span class="tchip" style="color:'+col+';border-color:'+col+'55">'+_esc(l.word)+'</span><b>'+(l.name==='Risk'?'':(l.score>0?'+':'')+l.score)+'</b><em>'+_esc(l.what)+'</em></div>';}).join('');
    o+=para('<b>The rule:</b> the long-term trend decides <i>whether</i> to own it (it counts for 60% of the score); short-term momentum decides <i>when</i> to buy (40%); risk decides <i>how much</i>. Trend up + momentum up = Buy. Trend up + momentum down = Hold, and buy when the dip ends. Trend down + momentum up = a bounce to avoid. Both down = Sell / avoid. Trend rules disagreeing = Neutral, wait.');}
  if(t.triggers&&t.triggers.length)o+='<div class="rh">What would change the verdict</div><ul class="les">'+t.triggers.map(function(x){return '<li>'+_esc(x)+'</li>';}).join('')+'</ul>';
  o+='<div class="rh">The 11 indicators ('+t.bull+' bullish &middot; '+t.neutral+' neutral &middot; '+t.bear+' bearish)</div>';
  o+=t.items.map(function(i){var col=i.signal>0?'#00d084':i.signal<0?'#ff4757':'#9fb3cc',lab=i.signal>0?'Bullish':i.signal<0?'Bearish':'Neutral';
    return '<div class="prow"><span>'+_esc(i.name)+'</span><span class="tchip" style="color:'+col+';border-color:'+col+'55">'+lab+'</span><b>'+_esc(i.value)+'</b><em>'+_esc(i.text)+' <details class="ec-w inl"><summary>how it works</summary>'+_esc(i.how)+'</details></em></div>';}).join('');
  o+=para('No single indicator is reliable on its own, which is why the verdict above combines them. It describes the current trend - it is not a forecast.');
  return o;
}

// ── Analyst ratings (holdings-weighted) ───────────────────────────────────
function analystHTML(r){
  var a=r.analyst,ext=r.rating||{},o='';
  if(a){
    var col=a.rec<=2.5?'#00d084':a.rec<=3.5?'#ff9f43':'#ff4757';
    o+='<div class="rgrade"><span class="tchip" style="color:'+col+';border-color:'+col+'66">'+_esc(a.label)+' ('+a.rec.toFixed(2)+')</span><div><b>Wall Street view of what this fund holds</b></div></div>';
    o+=kvg([['Consensus (1 = strong buy, 5 = sell)',a.rec.toFixed(2)],['Analyst ratings counted',String(a.analysts)],['Fund weight covered',a.cover.toFixed(0)+'%'],_num(a.upside)?['Avg price-target upside',(a.upside>=0?'+':'')+a.upside.toFixed(1)+'%']:null,['Updated',a.asOf||'-']]);
    o+=para('<b>How this works:</b> analysts rate companies, not ETFs, so this is the average rating on the fund&#39;s top holdings, weighted by how much of the fund each one is. It covers '+a.cover.toFixed(0)+'% of the fund. Analysts lean optimistic - "Hold" is often their polite "sell", and average price targets have historically been too high - so use it to compare funds rather than as a forecast.');
  }else{var e=_e(r),ty=(r.ownGrade||{}).type,why;
    if(['bond','cash'].indexOf(ty)>=0)why='it holds bonds, deposits or cash, and analysts rate company shares, not bonds.';
    else if(ty==='commodity'||ty==='crypto')why='it holds '+(ty==='crypto'?'crypto':'metal or commodity contracts')+', which analysts do not rate the way they rate companies.';
    else if(e.isLiv)why='it is a listed investment company and its holdings are not in the free data (they are listed in its monthly NTA report).';
    else if(!(e.holdings&&e.holdings.length))why='its holdings are not published in a form this site can read, so there is nothing to look up.';
    else why='fewer than 15% of the fund is in stocks with analyst coverage in the data (often the case for small-company, Asian and some international funds).';
    o+=para('No analyst consensus for this fund: '+why);}
  if(ext.zacks)o+=para('<b>Zacks ETF Rank:</b> '+ext.zacks+' ('+({1:'Strong Buy',2:'Buy',3:'Hold',4:'Sell',5:'Strong Sell'}[ext.zacks])+') - Zacks rates the fund itself on expected performance over the next year, based on its holdings&#39; earnings estimate revisions, momentum and costs.');
  if(ext.ms)o+=para('<b>Morningstar:</b> '+_stars(ext.ms)+' - a backward-looking star rating of risk-adjusted returns against similar funds.');
  return o;
}

// One plain signal from the two timing views: the price-zone check (Buy timing) and the
// 11-indicator technical verdict.
function combinedSignal(tm,t){
  if(!tm.code&&!t)return null;
  var a=tm.code||'',v=(t||{}).code||'',L=(t?TCL[v][0]:'-'),T=tm.signal||'-',tail=' (Buy timing: '+_esc(T)+'; technicals: '+_esc(L)+')';
  if(a==='avoid'||v==='ss')return ['Sell / avoid','#ff4757','the trend is down on '+(a==='avoid'&&v==='ss'?'both checks':'at least one check')+'. Wait for the trend rules to turn up before buying.'+tail];
  if(v==='s')return ['Avoid for now','#ff9f43','the recent rise looks like a bounce inside a downtrend.'+tail];
  if((v==='sb'||v==='b')&&(a==='buy'||a==='accumulate'))return ['Buy','#00d084','the trend is up and momentum agrees - both checks say this is a reasonable time to buy or add.'+tail];
  if(v==='h'&&a==='buy')return ['Buy in parts','#7bd88f','the price has pulled back to a typical entry level inside an uptrend, but short-term momentum is still falling. Buy a portion now and the rest when the MACD/RSI turn up (see the technical scorecard), or wait for the turn.'+tail];
  if(v==='sb'||v==='b')return ['Buy / hold','#7bd88f','the indicators are positive; the price is not at an ideal entry level, so buying in parts avoids chasing.'+tail];
  if(v==='h')return ['Hold - wait for the dip to end','#ffd166','holders can keep holding; new buyers wait for momentum to turn up.'+tail];
  return ['Neutral - wait','#9fb3cc','the signals disagree; there is no clear edge either way right now.'+tail];
}

function etfReport(r){
  return '<div class="report">'+reportCard(r)+
    sec('&#128178; Price now and over the year','52-week range, past prices, price vs total return',priceHTML(r),true)+
    sec('&#128203; What it does &amp; fund facts','',whatItDoes(r),false)+
    sec('&#128188; Holdings &amp; financials','valuation, credit, rates, structure',portfolioHTML(r),false)+
    sec('&#128176; Income &amp; distributions','yield, payment history, reliability',incomeHTML(r),false)+
    sec('&#9201; Good time to buy?','ETF trend and pullback indicators',timingHTML(r),false)+
    sec('&#128208; Technical scorecard','11 indicators chosen for ETFs',techHTML(r),false)+
    sec('&#127891; Analyst ratings','Wall Street consensus on the holdings, Zacks, Morningstar',analystHTML(r),false)+
    sec('&#128260; Rotation','for traders',rotationHTML(r),false)+
    sec('&#9888; Risks - could it fail?','closure, structure, price falls',riskHTML(r),false)+
    sec('&#129534; Tax notes','',taxHTML(r),false)+
    sec('&#128202; All indicators','each with a plain-English explanation',etfPanel(r).replace('style="grid-column:1 / -1"',''),false)+
    '</div>';
}

// ── Table, filters, sorting (replace the stock screener versions) ──────────
var ETF_F='all';
function setEF(f,el){ETF_F=f;document.querySelectorAll('.efb').forEach(function(b){b.classList.toggle('on',b===el);});render();}
// Search help: say when a filter hides matches, and point to the same fund on another market page.
function searchNote(q,d){
  var box=document.getElementById('qnote');
  if(!box){box=document.createElement('div');box.id='qnote';var sr=document.getElementById('srch');sr.parentNode.insertBefore(box,sr.nextSibling);}
  if(!q){box.innerHTML='';return;}
  var all=D.filter(function(r){return r.ticker.toLowerCase().includes(q)||(r.name||'').toLowerCase().includes(q);}).length,h='';
  if(all>d.length)h+='<div class="qn">'+(all-d.length)+' more fund'+(all-d.length>1?'s match':' matches')+' your search but '+(all-d.length>1?'are':'is')+' hidden by the filters. <button class="fbtn" onclick="clearFilters()">Show all matches</button></div>';
  box.innerHTML=h;
  var put=function(){var X=window._XT;if(!X)return;var here={US:'us',AU:'au',IN:'in'},me=MKTC,hits=[];
    Object.keys(X).forEach(function(m){if(m===me)return;Object.keys(X[m]).forEach(function(t){var n=X[m][t]||'';if(t.toLowerCase()===q||(q.length>=3&&(t.toLowerCase().indexOf(q)===0||n.toLowerCase().indexOf(q)>=0)))hits.push([m,t,n]);});});
    hits.sort(function(a,b){return (b[1].toLowerCase()===q)-(a[1].toLowerCase()===q);});
    if(hits.length&&document.getElementById('srch').value.toLowerCase()===q)box.innerHTML=h+'<div class="qn">On other markets: '+hits.slice(0,6).map(function(x){return '<a href="'+here[x[0]]+'.html#t='+encodeURIComponent(x[1])+'"><b>'+_esc(x[1])+'</b> ('+({US:'US',AU:'ASX',IN:'India'}[x[0]])+') '+_esc(x[2].slice(0,34))+'</a>';}).join(' &middot; ')+(hits.length>6?' &middot; +'+(hits.length-6)+' more':'')+'</div>';};
  if(window._XT)put();else if(!window._XTL){window._XTL=1;fetch('tickers.json').then(function(r){return r.json();}).then(function(j){window._XT=j;put();}).catch(function(){});}
}
function clearFilters(){ETF_F='all';document.querySelectorAll('.efb').forEach(function(b,i){b.classList.toggle('on',i===0);});var lv=document.getElementById('lev');if(lv)lv.checked=true;['sec','typ'].forEach(function(id){var e=document.getElementById(id);if(e)e.value='';});render();}

function render(){
  var srt=document.getElementById('srt').value,q=document.getElementById('srch').value.toLowerCase(),sec=document.getElementById('sec').value,typ=document.getElementById('typ').value,lev=document.getElementById('lev').checked;
  var d=D.filter(function(r){var G=GS(r);
    if(q&&!r.ticker.toLowerCase().includes(q)&&!(r.name||'').toLowerCase().includes(q))return false;
    if(sec&&r.sector!==sec)return false;
    if(typ&&G.t!==typ)return false;
    if(!lev&&!sec&&!q&&G.t==='leveraged')return false;
    var g=(G.g||'').charAt(0);
    switch(ETF_F){case 'A':case 'B':case 'C':if(g!==ETF_F)return false;break;case 'DF':if(g!=='D'&&g!=='F')return false;break;
      case 'buy':if(G.tm!=='buy'&&G.tm!=='accumulate')return false;break;case 'avoid':if(G.tm!=='avoid')return false;break;case 'tbuy':if(G.tc!=='sb'&&G.tc!=='b')return false;break;case 'abuy':if(!(G.an&&G.an<=2.5))return false;break;case 'safe':if(['ring','ring_cp','lic'].indexOf(G.ow)<0)return false;break;case 'iou':if(G.ow!=='iou'&&G.ow!=='backed')return false;break;
      case 'income':if(!G.ig||'AB'.indexOf(G.ig.charAt(0))<0||!(G.y>=3))return false;break;case 'cmdty':if(G.t!=='commodity')return false;break;case 'lic':if(G.t!=='lic')return false;break;
      case 'mv':if(!r.decision||(r.decision.action!=='BUY'&&r.decision.action!=='ALERT'))return false;break;}
    return true;});
  var num=function(v,dflt){return _num(v)?v:dflt;};
  var TO={buy:5,accumulate:4,caution:3,stretched:2,wait:1,'new':0,avoid:-1};
  d.sort(function(a,b){var A=GS(a),B=GS(b);
    switch(srt){case 'grade':return num(B.s,-1)-num(A.s,-1);case 'income':return num(B.is,-1)-num(A.is,-1);case 'yield':return num(B.y,-1)-num(A.y,-1);
      case 'fee':return num((a.etf||{}).expense,99)-num((b.etf||{}).expense,99);case 'timing':return (TO[B.tm]||0)-(TO[A.tm]||0)||num(B.s,0)-num(A.s,0);
      case 'rot':return num(B.rs2,-1)-num(A.rs2,-1);case 'rs':return num(b.rsRating,0)-num(a.rsRating,0);case 'p1y':return num((b.metrics||{}).ret1y,-999)-num((a.metrics||{}).ret1y,-999);
      case 'aum':return (b.mktcap||0)-(a.mktcap||0);case 'sepa':return (b.sepaScore*10+b.vcpScore)-(a.sepaScore*10+a.vcpScore);}return 0;});
  if(q){d.sort(function(a,b){return (b.ticker.toLowerCase()===q)-(a.ticker.toLowerCase()===q);});}
  window._RW=d;
  document.getElementById('cnt').textContent=d.length+' shown';
  searchNote(q,d);
  var max=window._SHOWN||300;
  var html=d.slice(0,max).map(function(r,i){return row(r,i);}).join('');
  if(d.length>max)html+='<tr><td colspan="17"><div class="empty"><button class="fbtn" onclick="window._SHOWN=(window._SHOWN||300)+300;render()">Show 300 more ('+(d.length-max)+' left)</button></div></td></tr>';
  document.getElementById('tbody').innerHTML=d.length?html:'<tr><td colspan="17"><div class="empty">No ETFs match these filters</div></td></tr>';
}
function row(r,i){
  var G=GS(r),e=r.etf||{},m=r.metrics||{},cc=r.change>0?'gn':r.change<0?'rd':'gy';
  var cmp=CMP.indexOf(r.ticker)>=0;
  return '<tr class="main-row" onclick="tog('+i+')" id="mr'+i+'">'+
    '<td style="color:#253550;font-size:10px">'+(i+1)+'</td>'+
    '<td><div class="tkr">'+r.ticker+'<span class="cmpb'+(cmp?' on':'')+'" title="Add to compare" onclick="event.stopPropagation();toggleCmp(\''+r.ticker+'\',this)">'+(cmp?'&#10003;':'+')+'</span></div><div class="co" title="'+_esc(r.name)+'">'+_esc(r.name)+'</div><div class="tpx">'+(_num(r.price)?CUR+(r.price<10?r.price.toFixed(3):r.price.toFixed(2)):'')+(_num(r.change)?' <span class="'+cc+'">'+(r.change>0?'+':'')+r.change.toFixed(2)+'%</span>':'')+'</div></td>'+
    '<td>'+gbadge(G.g)+'</td>'+
    '<td><span style="font-family:JetBrains Mono;font-weight:800;color:'+gcol(G.g)+'">'+(G.s!=null?G.s:'-')+'</span></td>'+
    '<td style="font-size:10px;color:var(--muted);white-space:nowrap">'+_esc(G.tl||'')+'</td>'+
    '<td>'+gbadge(G.ig)+'</td>'+
    '<td><span style="font-family:JetBrains Mono">'+(_num(G.y)?G.y.toFixed(1)+'%':'-')+'</span></td>'+
    '<td>'+costCell(r).split(' / ')[0]+'</span></td>'+
    '<td>'+tmChip(G.tm)+'</td>'+
    '<td>'+gbadge(G.rot)+'</td>'+
    '<td><span style="color:'+(RKC[G.rk]||'#5a7a9a')+';font-size:10px;font-weight:700">'+(G.rk||'-')+'</span></td>'+
    '<td><span class="pv">'+CUR+r.price+'</span></td>'+
    '<td><span class="'+cc+'">'+(r.change>0?'+':'')+r.change+'%</span></td>'+
    '<td>'+(_num(m.ret1y)?'<span class="'+(m.ret1y>=0?'gn':'rd')+'">'+pctf(m.ret1y)+'</span>':'-')+'</td>'+
    '<td class="mc">'+(r.mktcapFmt||'-')+'</td>'+
    '<td class="sec" title="'+_esc(r.sector)+'">'+_esc(r.sector)+'</td>'+
    '<td style="font-size:10px;color:#5a7a9a">'+r.sepaScore+'/7'+(r.decision&&r.decision.action&&r.decision.action!=='WATCH'?' &middot; '+r.decision.action:'')+'</td>'+
    '</tr><tr class="drow" id="d'+i+'" style="display:none"><td colspan="17"></td></tr>';
}
function detETF(r){
  return etfReport(r)+'<details class="minor" ontoggle="if(this.open){var dp=this.querySelector(\'.dpanel\');if(dp&&!dp.dataset.b){dp.dataset.b=1;balancePanel(dp);fillGaps(dp,dp.querySelector(\'.xpool\'));}}"><summary>&#128200; Minor strategy: Minervini SEPA + VCP momentum timing &middot; <span>'+(r.decision&&r.decision.action?r.decision.action:'-')+' &middot; SEPA '+r.sepaScore+'/7 &middot; VCP '+r.vcpScore+'/4</span></summary>'+
    '<div class="rp" style="padding:0 12px">Kept from the stock screeners as a secondary view: it looks for breakouts from tight bases with rising volume. It suits momentum trades in fast-moving funds (sectors, themes, commodities) better than broad index or bond funds.</div>'+det(r)+'</details>';
}

// ── Compare & overlap ─────────────────────────────────────────────────────
var CMP=[];
try{CMP=JSON.parse(localStorage.getItem('cmp_'+MKTC)||'[]');}catch(e){CMP=[];}
function saveCmp(){try{localStorage.setItem('cmp_'+MKTC,JSON.stringify(CMP));}catch(e){}}
function toggleCmp(t,el){var i=CMP.indexOf(t);if(i>=0)CMP.splice(i,1);else{if(CMP.length>=4){alertBar('Compare holds up to 4 ETFs');return;}CMP.push(t);}
  saveCmp();if(el){el.classList.toggle('on',CMP.indexOf(t)>=0);el.innerHTML=CMP.indexOf(t)>=0?'&#10003;':'+';}drawCmpBar();}
function alertBar(msg){var b=document.getElementById('cmpbar');b.querySelector('.cmsg').textContent=msg;setTimeout(drawCmpBar,1600);}
function drawCmpBar(){var b=document.getElementById('cmpbar');if(!b)return;b.style.display=CMP.length?'flex':'none';
  b.querySelector('.cmsg').innerHTML=CMP.map(function(t){return '<span class="cmt">'+t+' <i onclick="toggleCmp(\''+t+'\')">&times;</i></span>';}).join('');}
function openCmp(){
  if(CMP.length<2){alertBar('Pick at least 2 ETFs (tap + next to a ticker)');return;}
  var rs=CMP.map(function(t){return D.filter(function(r){return r.ticker===t;})[0];}).filter(Boolean);
  var need=rs.filter(function(r){return !r._full;});
  if(need.length){alertBar('Loading '+need.length+' fund report'+(need.length>1?'s':'')+'...');var left=need.length;need.forEach(function(r){loadDet(r,function(){if(--left===0)openCmp();});});return;}
  var rowsDef=[['Grade',function(r){return gbadge((r.ownGrade||{}).grade)+' '+((r.ownGrade||{}).score||'');}],['Type',function(r){return _esc((r.ownGrade||{}).typeLabel||'');}],['Segment',function(r){return _esc(r.etf.segment);}],
    [feeLbl(),function(r){return _num(r.etf.expense)?r.etf.expense.toFixed(2)+'%':'-';}],['Size',function(r){return _money(r.etf.aum);}],['Yield (12m)',function(r){return _num((r.dist||{}).ttmYield)?r.dist.ttmYield.toFixed(2)+'%':'-';}],
    ['Income grade',function(r){return gbadge((r.incomeGrade||{}).grade);}],['Pays',function(r){return (r.dist||{}).freqLabel||'-';}],['Dividend cuts',function(r){return _num((r.dist||{}).cuts)?r.dist.cuts+' in '+r.dist.fullYears+' yrs':'-';}],
    ['Buy timing',function(r){return tmChip((r.timing||{}).code);}],['Rotation',function(r){return gbadge((r.rotation||{}).grade);}],['Risk',function(r){return (r.risk||{}).level||'-';}],
    ['1 year',function(r){return pctf((r.metrics||{}).ret1y);}],['3 years p.a.',function(r){return pctf((r.metrics||{}).ret3y);}],['5 years p.a.',function(r){return pctf((r.metrics||{}).ret5y);}],
    ['Volatility',function(r){return _num((r.metrics||{}).vol)?r.metrics.vol.toFixed(0)+'%':'-';}],['Worst fall (5y)',function(r){var m=r.metrics||{};return _num(m.maxDD5y)?m.maxDD5y.toFixed(0)+'%':_num(m.maxDD)?m.maxDD.toFixed(0)+'% (1y)':'-';}],
    ['P/E',function(r){return (r.etf.valuation||{}).pe||'-';}],['Top 10',function(r){return _num(r.etf.top10)?r.etf.top10.toFixed(0)+'%':'-';}],['Tracking error',function(r){return _num(r.etf.te)?r.etf.te.toFixed(2)+'%':'-';}]];
  var h='<table class="cmpt"><tr><th></th>'+rs.map(function(r){return '<th>'+r.ticker+'<div>'+_esc((r.name||'').slice(0,38))+'</div></th>';}).join('')+'</tr>'+
    rowsDef.map(function(d){return '<tr><td>'+d[0]+'</td>'+rs.map(function(r){var v='';try{v=d[1](r);}catch(e){v='-';}return '<td>'+v+'</td>';}).join('')+'</tr>';}).join('')+'</table>';
  // overlap of top-10 holdings
  var ov='';
  for(var i=0;i<rs.length;i++)for(var j=i+1;j<rs.length;j++){
    var a=rs[i].etf.holdings||[],b=rs[j].etf.holdings||[];
    if(!a.length||!b.length){ov+='<div class="rli">'+rs[i].ticker+' / '+rs[j].ticker+': holdings not published for one of them.</div>';continue;}
    var key=function(h){return String(h[1]).toLowerCase().replace(/[^a-z0-9]/g,'').slice(0,12);};
    var mb={};b.forEach(function(h){mb[key(h)]=h;});
    var common=a.filter(function(h){return mb[key(h)];});var w=common.reduce(function(s,h){return s+Math.min(h[2],mb[key(h)][2]);},0);
    ov+='<div class="rli"><b>'+rs[i].ticker+' &amp; '+rs[j].ticker+'</b>: '+common.length+' of their top 10 holdings are the same, overlapping by at least <b>'+w.toFixed(1)+'%</b> of each fund'+(common.length?' ('+common.map(function(h){return _esc(h[1]);}).slice(0,6).join(', ')+')':'')+'.</div>';
  }
  h+='<div class="rh" style="margin-top:12px">Overlap of top-10 holdings</div>'+ov+para('Overlap uses only the top 10 holdings each fund publishes, so the true overlap is at least this much. Two funds with heavy overlap give you less diversification than it looks - owning both mostly doubles up on the same companies.');
  var m=document.getElementById('cmpmodal');m.querySelector('.cmbody').innerHTML=h;m.style.display='flex';
}
document.addEventListener('DOMContentLoaded',drawCmpBar);
