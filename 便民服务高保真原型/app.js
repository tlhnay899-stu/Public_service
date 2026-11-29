(() => {
'use strict';

const categories = civicCategories;
const services = civicServices;
const notices = civicNotices;
const initial = {
  users:[{id:'citizen', name:'林晓', email:'citizen@example.test', active:true, role:'citizen'},{id:'admin', name:'值班管理员', email:'admin@example.test', active:true, role:'admin'}],
  services, bookings:[{id:'YM-1001', user:'citizen', serviceId:'health', service:'社区健康咨询', date:'2026-11-30 09:00–09:30', status:'待确认'}],
  reviews:[{user:'citizen', serviceId:'bus', service:'公交出行查询', content:'换乘指引清楚，很容易找到需要的信息。', date:'2026-11-25'}],
  userId:null
};
const storageKey = 'civic-service-prototype-v1';
function load() {
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey));
    if (!Array.isArray(saved?.services) || !Array.isArray(saved?.users) ||
        !Array.isArray(saved?.bookings) || !Array.isArray(saved?.reviews)) return structuredClone(initial);
    const oldServices = new Map(saved.services.map(item=>[item.id,item]));
    saved.services = services.map(defaults=>({...defaults,...oldServices.get(defaults.id)}))
      .concat(saved.services.filter(item=>!services.some(defaults=>defaults.id===item.id)));
    return saved;
  }
  catch { return structuredClone(initial); }
}
let state=load();
for (const record of [...state.bookings, ...state.reviews]) {
  record.serviceId ??= state.services.find(item=>item.name===record.service)?.id
    ?? services.find(item=>item.name===record.service)?.id;
}
for (const item of state.bookings) if(item.status==='待处理') item.status='待确认';
state.utilityReceipts ??= {};
let committedState=structuredClone(state);
let toastTimer;
let appointmentDraft;
let openedBill;
const main=document.querySelector('main');
const header=document.querySelector('#header');
const esc=(value='')=>String(value).replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
const term=(value='')=>value.trim().toLowerCase();
const encode=encodeURIComponent;
const weekdayFormat=new Intl.DateTimeFormat('zh-CN',{weekday:'short'});
function save(form) {
  try {
    const payload=JSON.stringify(state);
    localStorage.setItem(storageKey,payload);
    committedState=payload;
    return true;
  } catch {
    state=typeof committedState==='string'?JSON.parse(committedState):structuredClone(committedState);
    const message='无法保存，请检查浏览器存储设置后重试。';
    if(form?.querySelector('.error')) error(form,message);
    else toast(message);
    return false;
  }
}
function person() { return state.users.find(user=>user.id===state.userId && user.active); }
function href(path, params) { return '#' + path + (params ? '?' + new URLSearchParams(params) : ''); }
function route() {
  const [path, query='']=(location.hash.slice(1)||'home').split('?');
  return {path, bits:path.split('/'), query:new URLSearchParams(query)};
}
function go(path) {
  const target=href(path);
  if(location.hash===target) render(false);
  else location.hash=target;
}
function toast(message) {
  clearTimeout(toastTimer);
  document.querySelector('#toast').textContent=message;
  toastTimer=setTimeout(()=>document.querySelector('#toast').textContent='',3500);
}
function empty(message, link='') { return '<div class="empty">'+esc(message)+link+'</div>'; }
function btn(path,label,kind='') { return '<a class="btn '+kind+'" href="'+esc(href(path))+'">'+esc(label)+'</a>'; }
function badge(label,tone='') { return '<span class="badge '+tone+'">'+esc(label)+'</span>'; }
function status(label) {
  const tone = {'已确认':'good','已完成':'good','待确认':'pending','未通过':'negative'};
  return badge(label,tone[label]||'');
}
function mark(name) {
  const item=categories.find(item=>item.name===name)||categories[0];
  return '<span aria-hidden="true" class="icon-block '+item.tone+'">'+item.mark+'</span>';
}
function page(title, intro, body, parent='') {
  return '<div class="wrap page"><div class="breadcrumb"><a href="#home">首页</a> / '+parent+esc(title)+'</div><div class="page-head"><h1>'+esc(title)+'</h1>'+(intro?'<p class="muted">'+esc(intro)+'</p>':'')+'</div>'+body+'</div>';
}
function list(items) {
  return '<ul class="rows">'+items.map(item=>'<li><a href="#notice/'+item.id+'">'+item.title+'</a><span class="date">'+item.date+'</span></li>').join('')+'</ul>';
}
function sideNav(label, title, items, selected) {
  return '<nav class="panel side" aria-label="'+esc(label)+'"><h3>'+esc(title)+'</h3>'+items.map(([path,text])=>'<a'+(path===selected?' class="current" aria-current="page"':'')+' href="'+esc(path)+'">'+esc(text)+'</a>').join('')+'</nav>';
}
function renderHeader(path) {
  const user=person();
  const section=path.split('/')[0];
  const current=({service:'services',book:'services',bill:'services',notice:'notices',receipt:'account'})[section]||section;
  const items=[['home','首页'],['services','服务大厅'],['notices','公告资讯']];
  const portal=user?.role==='admin'?btn('admin','管理后台','alt'):btn('account','个人中心','alt');
  header.innerHTML='<div class="utility-bar"><div class="wrap utility-inner"><span>市民便民服务</span><span>本地演示 · 使用示例信息</span></div></div>'+
    '<div class="wrap header-inner"><a class="brand" href="#home"><span aria-hidden="true" class="brand-mark">民</span>市民服务大厅</a><nav class="main-nav" aria-label="主导航">'+
    items.map(([id,label])=>'<a href="#'+id+'" '+(current===id?'aria-current="page"':'')+'>'+label+'</a>').join('')+
    '</nav><div class="header-actions">'+(user?portal+'<span class="identity">'+esc(user.name)+' · '+(user.role==='admin'?'管理员':'市民')+'</span><button class="btn ghost small" data-action="logout">退出</button>':btn('login','登录 / 注册','alt'))+'</div></div>';
}
function catalogLink(params,label,style='') {
  return btn('services?'+new URLSearchParams(params),label,style);
}
function home() {
  const featured=['health','check','window'].map(id=>state.services.find(item=>item.id===id&&!item.archived)).filter(Boolean);
  return '<div class="wrap home">'+
    '<section class="hero"><div class="hero-art" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><span></span></div>'+
    '<div class="hero-content"><h1>市民办事，一站直达</h1><p>查找便民服务、预约办理时段，随时查看办事进度。</p>'+
    '<form class="hero-search" data-form="search"><input name="q" aria-label="搜索便民服务" placeholder="试试搜索：体检、公交、水费"><button class="btn">搜索服务</button></form>'+
    '<div class="hero-links"><span>热门服务</span>'+featured.map(item=>'<a href="#service/'+encode(item.id)+'">'+esc(item.name)+'</a>').join('')+'</div></div></section>'+
    '<div class="quick-links">'+
    '<a class="quick-link" href="#services?method=book"><span class="icon-block" aria-hidden="true">约</span><span><strong>在线预约</strong><small>找服务并选择办理时段</small></span></a>'+
    '<a class="quick-link" href="#account"><span class="icon-block teal" aria-hidden="true">查</span><span><strong>我的预约</strong><small>查询状态与预约回执</small></span></a>'+
    '<a class="quick-link" href="'+esc(href('services',{category:'生活缴费'}))+'"><span class="icon-block gold" aria-hidden="true">缴</span><span><strong>生活缴费</strong><small>水费、电费、燃气费、暖气费</small></span></a></div>'+
    '<section class="section"><div class="section-head"><h2>按类别找服务</h2><a href="#services">全部服务</a></div><div class="categories">'+categories.map(item=>'<a class="category" href="'+esc(href('services',{category:item.name}))+'">'+mark(item.name)+'<span><strong>'+esc(item.name)+'</strong><small>'+esc(item.summary)+'</small></span></a>').join('')+'</div></section>'+
    '<section class="section home-lower"><div class="panel"><div class="rowhead"><h2>近期公告</h2><a href="#notices">查看全部</a></div>'+list(notices.slice(0,3))+'</div><div class="panel"><h2>我的办事</h2><p class="muted">查预约、维护个人资料，或提交服务评价。</p><div class="portal-links">'+btn('account','个人中心')+btn('account/reviews','服务评价','alt')+'</div></div></section></div>';
}
function catalog(query) {
  const selected=query.get('category')||'';
  const requestedMethod=query.get('method');
  const method=['book','guide'].includes(requestedMethod)?requestedMethod:'';
  const q=query.get('q')||'';
  const displayed=state.services.filter(item=>!item.archived && (!selected||item.category===selected) &&
    (!method||(method==='book'?item.bookable:!item.bookable)) &&
    term(item.name+' '+item.description+' '+item.category).includes(term(q)));
  const filter=(params)=>href('services',{q,category:selected,method,...params});
  const side=sideNav('服务分类','服务分类',['',...categories.map(item=>item.name)].map(label=>[filter({category:label}),label||'全部分类']),filter({category:selected}));
  const tabs=[['','全部方式'],['book','可在线预约'],['guide','查询 / 办理指南']].map(([key,label])=>'<a class="catalog-tab'+(method===key?' current':'')+'"'+(method===key?' aria-current="page"':'')+' href="'+esc(filter({method:key}))+'">'+label+'</a>').join('');
  const results=displayed.map(item=>'<article class="panel catalog-card"><div class="card-top">'+mark(item.category)+
    badge(item.bookable?'可预约':item.bill?'缴费服务':'办理指南',item.bookable?'good':'')+'</div><div class="card-body"><span class="muted">'+esc(item.category)+'</span><h3><a href="#service/'+encode(item.id)+'">'+esc(item.name)+'</a></h3><p>'+esc(item.description)+'</p></div><div class="card-actions">'+
    btn('service/'+encode(item.id),item.bookable?'服务详情':'查看指南','alt small')+(item.bookable?btn('book/'+encode(item.id),'去预约','small'):item.bill?btn('bill/'+encode(item.id),'查缴演示','small'):'')+'</div></article>').join('');
  return page('服务大厅','通过关键词、类别或办理方式查找服务。','<div class="panel"><form class="searchbar" data-form="search"><input type="hidden" name="category" value="'+esc(selected)+'"><input type="hidden" name="method" value="'+esc(method)+'"><input name="q" aria-label="服务关键词" value="'+esc(q)+'" placeholder="输入服务名称、类别或关键词"><button class="btn">搜索</button></form></div>'+
    '<div class="grid-list">'+side+'<section><nav class="catalog-tabs" aria-label="办理方式">'+tabs+'</nav><p class="results-head">共 '+displayed.length+' 项服务</p>'+
    (results?'<div class="catalog-results">'+results+'</div>':empty('没有找到匹配的服务。',' <a href="#services">清除筛选</a>'))+'</section></div>');
}
function activeService(id) {
  return state.services.find(item=>item.id===id&&!item.archived);
}
function meta(label,value) {
  return '<div class="meta-item"><dt>'+esc(label)+'</dt><dd>'+esc(value)+'</dd></div>';
}
function service(id) {
  const item=activeService(id);
  if(!item) return page('服务暂不可用','','<div class="panel">'+empty('该服务不存在或已下架。',' <a href="#services">返回服务大厅</a>')+'</div>');
  const requirements=item.requirements?.length?item.requirements:[item.bookable?'请准备联系人信息，并选择可用的办理时段。':'办理前请向对应服务机构核实适用条件。'];
  const steps=item.steps?.length?item.steps:item.bookable?['选择预约时段','填写申请信息','提交后在个人中心查看处理结果']:['阅读办理说明','前往对应服务渠道办理'];
  const guide=item.guide?.length?'<section class="subsection"><h2>查询与办理说明</h2>'+item.guide.map(entry=>'<div class="guide-entry"><h3>'+esc(entry.title)+'</h3><p>'+esc(entry.text)+'</p></div>').join('')+'</section>':'';
  return page(item.name,item.description,'<div class="content-grid"><article class="panel"><section class="subsection"><h2>办理条件与材料</h2><ul class="requirements-list">'+requirements.map(text=>'<li>'+esc(text)+'</li>').join('')+'</ul></section>'+
    guide+'<section class="subsection"><h2>办理流程</h2><ol class="steps-list">'+steps.map(text=>'<li>'+esc(text)+'</li>').join('')+'</ol></section></article>'+
    '<aside class="panel detail-aside"><h2>服务信息</h2><div class="tags">'+badge(item.category)+badge(item.bookable?'支持在线预约':item.bill?'生活缴费':'查询 / 办理指南',item.bookable?'good':'')+'</div><dl class="service-meta">'+
    (item.location?meta('办理地点',item.location):'')+(item.hours?meta('服务时间',item.hours):'')+(item.bookable?meta('预计用时',(item.duration||30)+' 分钟'):'')+'</dl>'+
    (item.bookable?'<p class="muted">提交后可在个人中心查看确认结果。</p>'+btn('book/'+encode(id),'开始预约'):item.bill?'<p class="muted">可用示例户号体验查询和缴费。</p>'+btn('bill/'+encode(id),'进入查缴演示'):catalogLink({category:item.category},'查看同类服务','alt'))+'</aside></div>','<a href="#services">服务大厅</a> / ');
}
function utilityBillKey(item) {
  return item.id+':'+item.bill.period;
}
function utilityAmount(item) {
  return '¥'+(item.bill.amountFen/100).toFixed(2);
}
function utilityPage(id) {
  const item=activeService(id);
  if(!item?.bill) return page('缴费服务暂不可用','','<div class="panel">'+catalogLink({category:'生活缴费'},'返回生活缴费','alt')+'</div>');
  const bill=item.bill;
  const receipt=state.utilityReceipts[utilityBillKey(item)];
  const lookup='<section class="panel"><h2>查询账单</h2><p class="muted">使用本页示例户号即可体验。</p><form class="form" data-form="utility-lookup"><label>缴费户号<input name="account" required maxlength="30" autocomplete="off" placeholder="请输入示例户号" value="'+(openedBill===id?esc(bill.account):'')+'"></label><p class="error" role="alert"></p><div class="form-actions"><button class="btn">查询账单</button><button type="button" class="btn alt" data-action="fill-utility-account" data-id="'+esc(id)+'">填入示例户号</button></div></form></section>';
  let result='';
  if(openedBill===id || receipt) {
    const title=receipt?'模拟缴费回执':'账单明细';
    result='<section class="panel section receipt-summary" tabindex="-1" id="utility-result"><div class="rowhead"><h2>'+title+'</h2>'+badge(receipt?'模拟已缴':'待缴费',receipt?'good':'pending')+'</div>'+
      '<dl class="service-meta">'+meta('收费单位',bill.provider)+meta('缴费户号',bill.account)+meta('服务地址',bill.address)+meta('账期',bill.period)+meta(receipt?'模拟缴费金额':'应缴金额',utilityAmount(item))+
      (receipt?meta('回执编号',receipt.id)+meta('处理时间',new Date(receipt.at).toLocaleString('zh-CN')):'')+'</dl>'+
      (receipt?'<p class="muted">此回执用于展示操作结果，仅保存在当前浏览器。</p>':'<div class="actions"><button class="btn" data-action="review-utility-payment" data-id="'+esc(id)+'">模拟缴费</button></div>')+'</section>';
  }
  return page(item.name.replace(/指引$/,''),'使用示例账单体验查询、确认和查看回执。','<div class="content-grid"><div>'+lookup+result+'</div>'+
    '<aside class="panel detail-aside"><h2>缴费须知</h2><p class="muted">此处不会扣款，请勿输入真实户号或支付信息。实际查询和缴费请通过所属服务单位公示的渠道办理。</p>'+btn('service/'+encode(id),'查看办理指引','alt')+'</aside></div>',
    '<a href="#services">服务大厅</a> / <a href="'+esc(href('services',{category:'生活缴费'}))+'">生活缴费</a> / ');
}
function focusUtilityResult() {
  render(false);
  document.querySelector('#utility-result')?.focus();
}
function news(query) {
  const value=query.get('q')||'';
  const results=notices.filter(item=>term(item.title+' '+item.summary).includes(term(value)));
  const cards=results.map(item=>'<article class="service-card"><div class="main"><div class="tags">'+badge(item.category)+' <span class="date">'+item.date+'</span></div><h3><a href="#notice/'+item.id+'">'+item.title+'</a></h3><p>'+item.summary+'</p></div>'+btn('notice/'+item.id,'阅读公告','alt small')+'</article>').join('');
  return page('公告资讯','查看便民窗口、社区服务及办事安排。','<form class="searchbar panel" data-form="news"><input name="q" aria-label="公告关键词" placeholder="搜索公告标题或关键词" value="'+esc(value)+'"><button class="btn">搜索</button></form><div class="section">'+(cards||empty('没有找到相关公告。',' <a href="#notices">查看全部</a>'))+'</div>');
}
function notice(id) {
  const item=notices.find(item=>item.id===id);
  if(!item) return page('公告暂不可用','','<a href="#notices">返回公告列表</a>');
  return page(item.title,'','<article class="panel article">'+badge(item.category)+'<p class="date">发布日期 '+item.date+'</p><p>'+item.body+'</p><div class="actions">'+btn('notices','返回公告列表','alt')+'</div></article>','<a href="#notices">公告资讯</a> / ');
}
function guarded(path, admin=false) {
  const user=person();
  if(!user) return login(new URLSearchParams({next:path}));
  if(!admin&&user.role==='admin') return page('请使用市民账号','','<div class="panel">预约、评价和个人资料属于市民业务。请退出后登录市民账号。</div>');
  if(admin&&user.role!=='admin') return page('需要管理员权限','','<div class="panel">当前账号为普通用户。请退出后使用管理员演示账号登录。 <a href="#account">返回个人中心</a></div>');
  return null;
}
function login(query, register=false) {
  const next=query.get('next')||'';
  return '<div class="wrap page"><section class="panel form-panel"><h1>'+(register?'注册市民账号':'登录市民服务大厅')+'</h1><p class="muted">'+(next?'登录后继续刚才的操作。':'管理预约、评价和个人资料。')+'</p><nav class="tabs"><a class="'+(register?'':'current')+'" href="'+esc(href('login',{next}))+'">登录</a><a class="'+(register?'current':'')+'" href="'+esc(href('register',{next}))+'">注册</a></nav>'+
  '<form class="form" data-form="'+(register?'register':'login')+'"><input type="hidden" name="next" value="'+esc(next)+'">'+
  (register?'<label>姓名<input name="name" required maxlength="24" placeholder="示例姓名"></label>':'')+
  '<label>示例邮箱<input type="email" name="email" required placeholder="citizen@example.test"></label><label>演示密码<input type="password" name="password" required placeholder="输入 Demo1234"></label><p class="error" role="alert"></p><button class="btn">'+(register?'注册并继续':'登录')+'</button></form>'+
  '<div class="hint">演示密码统一为 <strong>Demo1234</strong>。请使用示例信息。</div><div class="actions"><button class="btn alt" data-action="demo" data-role="citizen" data-next="'+esc(next)+'">体验市民账号</button><button class="btn alt" data-action="demo" data-role="admin" data-next="'+esc(next)+'">体验管理员</button></div></section></div>';
}
function account(tab,query) {
  const user=person();
  const tabs=[['account','我的预约'],['account/profile','个人资料'],['account/reviews','服务评价']];
  const target=tab?'account/'+tab:'account';
  const nav=sideNav('个人功能','个人中心',tabs.map(([id,label])=>[href(id),label]),href(target));
  let panel;
  if(tab==='profile') {
    panel='<form class="form" data-form="profile"><label>姓名<input name="name" required maxlength="24" value="'+esc(user.name)+'"></label><label>邮箱<input type="email" value="'+esc(user.email)+'" readonly></label><p class="error" role="alert"></p><button class="btn">保存修改</button></form>';
  } else if(tab==='reviews') {
    const past=state.reviews.filter(item=>item.user===user.id).reverse();
    panel='<h2>提交服务评价</h2><form class="form" data-form="review"><label>评价对象<select name="service" required><option value="">请选择服务</option>'+state.services.filter(item=>!item.archived).map(item=>'<option value="'+esc(item.id)+'">'+esc(item.name)+'</option>').join('')+'</select></label><label>评价内容<textarea name="content" maxlength="200" required placeholder="描述你的服务体验"></textarea></label><p class="error" role="alert"></p><button class="btn">提交评价</button></form><div class="section"><h2>历史评价</h2><div class="records">'+(past.length?past.map(item=>'<article class="record"><div class="rowhead"><strong>'+esc(item.service)+'</strong><span class="date">'+esc(item.date)+'</span></div><p>'+esc(item.content)+'</p></article>').join(''):empty('你还没有提交评价。'))+'</div></div>';
  } else {
    const selected=query.get('status')||'';
    const personal=state.bookings.filter(item=>item.user===user.id&&(!selected||item.status===selected)).reverse();
    const filters=['','待确认','已确认','已完成','未通过','已取消'].map(label=>'<a class="catalog-tab'+(selected===label?' current':'')+'"'+(selected===label?' aria-current="page"':'')+' href="'+esc(label?href('account',{status:label}):href('account'))+'">'+(label||'全部')+'</a>').join('');
    panel='<div class="rowhead"><p class="muted">共 '+personal.length+' 条记录</p>'+catalogLink({method:'book'},'查找可预约服务','alt small')+'</div>'+
      '<nav class="catalog-tabs status-toolbar" aria-label="预约状态">'+filters+'</nav><div class="records">'+
      (personal.length?personal.map(item=>'<article class="record"><div class="rowhead"><h2 class="record-title">'+esc(item.service)+'</h2>'+status(item.status)+'</div><p>'+esc(item.date)+' · '+esc(item.id)+'</p><div class="record-actions">'+
      btn('receipt/'+encode(item.id),'查看回执','alt small')+'</div></article>').join(''):empty(selected?'没有符合该状态的预约。':'你还没有预约记录。'))+'</div>';
  }
  return page(tab==='profile'?'个人资料':tab==='reviews'?'服务评价':'个人中心',user.name+'，你好。','<div class="grid-list">'+nav+'<section class="panel">'+panel+'</section></div>',tab?'<a href="#account">个人中心</a> / ':'');
}
function localDateKey(date) {
  return [date.getFullYear(),String(date.getMonth()+1).padStart(2,'0'),String(date.getDate()).padStart(2,'0')].join('-');
}
function appointmentDates(item) {
  const days=item.weekdays||[1,2,3,4,5];
  const today=new Date();
  return Array.from({length:14},(_,index)=>new Date(today.getFullYear(),today.getMonth(),today.getDate()+index+1))
    .filter(date=>days.includes(date.getDay()));
}
function appointmentTime(item,time) {
  const [hour,minute]=time.split(':').map(Number);
  const end=hour*60+minute+(item.duration||30);
  return time+'–'+String(Math.floor(end/60)).padStart(2,'0')+':'+String(end%60).padStart(2,'0');
}
function sameService(record,item) {
  return record.serviceId ? record.serviceId===item.id : record.service===item.name;
}
function slotsFor(item,date) {
  const userId=person()?.id;
  const taken=new Map();
  for(const record of state.bookings) {
    if(!sameService(record,item)||!record.date.startsWith(date+' ')||!['待确认','已确认'].includes(record.status)) continue;
    const time=record.date.slice(11,16);
    const slot=taken.get(time)||{count:0,mine:false};
    slot.count++;
    slot.mine ||= record.user===userId;
    taken.set(time,slot);
  }
  return (item.times||['09:00','10:00','14:00','15:00']).map(time=>{
    const slot=taken.get(time);
    return {time,label:appointmentTime(item,time),remaining:Math.max(0,(item.capacity||3)-(slot?.count||0)),mine:slot?.mine||false};
  });
}
function stepper(step) {
  return '<ol class="stepper" aria-label="预约步骤">'+['选择时段','填写信息','核对提交'].map((label,index)=>{
    const number=index+1;
    return '<li'+(number===step?' aria-current="step"':number<step?' class="done"':'')+'><span aria-hidden="true">'+number+'</span>'+label+'</li>';
  }).join('')+'</ol>';
}
function appointmentField(field,values) {
  const value=values?.[field.name]||'';
  const attr=' name="'+esc(field.name)+'"'+(field.required?' required':'');
  const label=esc(field.label)+(field.required?'':'（选填）');
  if(field.type==='select') return '<label>'+label+'<select'+attr+'><option value="">请选择</option>'+field.options.map(option=>'<option'+(value===option?' selected':'')+'>'+esc(option)+'</option>').join('')+'</select></label>';
  return '<label>'+label+'<input'+attr+' type="'+(field.type==='tel'?'tel':'text')+'" maxlength="80" value="'+esc(value)+'" placeholder="'+esc(field.placeholder||'')+'"></label>';
}
function booking(id) {
  const item=activeService(id);
  if(!item?.bookable) return page('该服务暂不可预约','','<a href="#services">返回服务大厅</a>');
  const dates=appointmentDates(item);
  if(!dates.length) return page('暂无开放时段','请稍后查看该服务的安排。','<div class="panel">'+btn('service/'+encode(id),'返回服务详情','alt')+'</div>');
  const user=person();
  if(appointmentDraft?.id!==id || appointmentDraft.user!==user.id) {
    appointmentDraft={id,user:user.id,step:1,date:localDateKey(dates[0]),time:'',values:{contact:user.name}};
  }
  const draft=appointmentDraft;
  if(!dates.some(date=>localDateKey(date)===draft.date)) {
    Object.assign(draft,{step:1,date:localDateKey(dates[0]),time:''});
  }
  let fields;
  if(draft.step===1) {
    fields='<h2 id="appointment-step" tabindex="-1">选择办理日期与时段</h2><p class="muted">显示未来 14 天内开放的日期。时段在提交后由工作人员确认。</p>'+
      '<div class="date-list" role="group" aria-label="选择办理日期">'+dates.map(date=>{
        const key=localDateKey(date);
        return '<button type="button" class="date-choice" aria-pressed="'+(key===draft.date)+'" data-action="booking-date" data-id="'+key+'"><strong>'+weekdayFormat.format(date)+'</strong><span>'+(date.getMonth()+1)+' 月 '+date.getDate()+' 日</span></button>';
      }).join('')+'</div><fieldset class="slot-fieldset"><legend>可选时段</legend><div class="slot-list">'+slotsFor(item,draft.date).map(slot=>{
        const disabled=slot.mine||!slot.remaining;
        return '<label class="slot-option'+(disabled?' unavailable':'')+'"><input type="radio" name="time" value="'+slot.time+'"'+(disabled?' disabled':draft.time===slot.time?' checked':'')+' required><span><strong>'+slot.label+'</strong><small>'+(slot.mine?'已预约':slot.remaining?'余 '+slot.remaining+' 个名额':'已约满')+'</small></span></label>';
      }).join('')+'</div></fieldset>';
  } else if(draft.step===2) {
    fields='<h2 id="appointment-step" tabindex="-1">填写申请信息</h2><p class="muted">请使用示例姓名和联系方式。带「选填」标记的内容可留空。</p><div class="form-grid">'+
      '<label>联系人<input name="contact" maxlength="24" required value="'+esc(draft.values.contact)+'"></label>'+
      '<label>联系手机<input name="phone" type="tel" inputmode="numeric" pattern="1[0-9]{10}" required maxlength="11" title="请输入 11 位示例手机号" placeholder="例如 13800000000" value="'+esc(draft.values.phone||'')+'"></label>'+
      (item.fields||[]).map(field=>appointmentField(field,draft.values)).join('')+'</div>'+
      '<label>补充说明（选填）<textarea name="notes" maxlength="120" placeholder="填写与预约有关的补充信息">'+esc(draft.values.notes||'')+'</textarea></label>';
  } else {
    fields='<h2 id="appointment-step" tabindex="-1">核对预约信息</h2><dl class="confirm-list">'+meta('服务事项',item.name)+
      meta('预约时段',draft.date+' '+appointmentTime(item,draft.time))+meta('办理地点',item.location||'以服务说明为准')+
      meta('联系人',draft.values.contact)+meta('联系手机',draft.values.phone)+(item.fields||[]).filter(field=>draft.values[field.name]).map(field=>meta(field.label,draft.values[field.name])).join('')+
      (draft.values.notes?meta('补充说明',draft.values.notes):'')+'</dl><p class="form-note">提交后请在「我的预约」查看处理结果。确认后再按所选时段到场。</p>';
  }
  return page('办理预约',item.name,'<div class="booking-layout"><section class="panel booking-panel">'+stepper(draft.step)+
    '<form class="form" data-form="booking">'+fields+'<p class="error" role="alert"></p><div class="form-actions">'+
    (draft.step>1?'<button type="button" class="btn alt" data-action="booking-back">上一步</button>':'')+
    '<button class="btn">'+(draft.step===1?'下一步，填写信息':draft.step===2?'下一步，核对信息':'提交预约申请')+'</button></div></form></section>'+
    '<aside class="panel booking-summary"><h2>办理须知</h2><div class="tags">'+badge(item.category)+badge('在线预约','good')+'</div><dl class="service-meta">'+
    meta('办理地点',item.location||'以服务说明为准')+meta('预计用时',(item.duration||30)+' 分钟')+(draft.time?meta('已选时段',draft.date+' '+appointmentTime(item,draft.time)):'')+
    '</dl>'+(item.requirements?.length?'<h3>请提前准备</h3><ul class="requirements-list">'+item.requirements.map(text=>'<li>'+esc(text)+'</li>').join('')+'</ul>':'')+'</aside></div>',
    '<a href="#services">服务大厅</a> / <a href="#service/'+encode(id)+'">'+esc(item.name)+'</a> / ');
}
function stillCancellable(item) {
  const start=Date.parse(item.date.slice(0,10)+'T'+item.date.slice(11,16));
  return ['待确认','已确认'].includes(item.status)&&start>Date.now();
}
function receipt(id) {
  const item=state.bookings.find(record=>record.id===id && record.user===person()?.id);
  if(!item) return page('找不到预约','','<a href="#account">查看我的预约</a>');
  const history=item.history?.length?item.history:[{status:item.status}];
  const messages={'待确认':'预约申请已提交，等待管理员处理。','已确认':'预约已确认，请按时到场。','已完成':'本次预约已办理完成。','未通过':'本次预约未通过，可查看处理说明后重新预约。','已取消':'本次预约已取消。'};
  return page('预约回执',messages[item.status]||'','<div class="content-grid"><section class="panel receipt-summary"><div class="rowhead"><h2>'+esc(item.service)+'</h2>'+status(item.status)+'</div>'+
    '<dl class="service-meta receipt-info">'+meta('预约编号',item.id)+meta('预约时段',item.date)+(item.location?meta('办理地点',item.location):'')+(item.contact?meta('联系人',item.contact):'')+'</dl>'+
    '<div class="actions">'+btn('account','返回我的预约','alt')+(stillCancellable(item)?'<button class="btn danger" data-action="cancel-booking" data-id="'+esc(id)+'">取消预约</button>':'')+'</div></section>'+
    '<aside class="panel"><h2>办理进度</h2><ol class="timeline">'+history.map(event=>'<li><strong>'+esc(event.status)+'</strong>'+(event.at?'<time>'+esc(new Date(event.at).toLocaleString('zh-CN'))+'</time>':'')+(event.note?'<p>'+esc(event.note)+'</p>':'')+'</li>').join('')+'</ol></aside></div>','<a href="#account">个人中心</a> / ');
}
function advanceBooking(form,data) {
  const draft=appointmentDraft;
  const item=draft&&activeService(draft.id);
  const user=person();
  if(!draft || !item?.bookable || user?.id!==draft.user) return error(form,'本次预约已失效，请重新进入服务详情。');
  if(draft.step===1) {
    const slot=slotsFor(item,draft.date).find(slot=>slot.time===data.time);
    if(!slot?.remaining||slot.mine) return error(form,'请选择仍可预约的时段。');
    draft.time=slot.time;
  } else if(draft.step===2) {
    draft.values=Object.fromEntries(Object.entries(data).map(([name,value])=>[name,value.trim()]));
    if(!draft.values.contact||!/^1[0-9]{10}$/.test(draft.values.phone)) return error(form,'请填写联系人和 11 位示例手机号。');
    const invalid=(item.fields||[]).find(field=>(field.required&&!draft.values[field.name])||
      (field.options&&draft.values[field.name]&&!field.options.includes(draft.values[field.name])));
    if(invalid) return error(form,'请填写有效的'+invalid.label+'。');
  } else {
    const slot=slotsFor(item,draft.date).find(slot=>slot.time===draft.time);
    if(!slot?.remaining||slot.mine||!appointmentDates(item).some(date=>localDateKey(date)===draft.date)) {
      return error(form,'该时段已不可用，请返回第一步重新选择。');
    }
    const id='YM-'+Date.now().toString(36).toUpperCase();
    const details=(item.fields||[]).filter(field=>draft.values[field.name])
      .map(field=>({label:field.label,value:draft.values[field.name]}));
    state.bookings.push({
      id,user:user.id,serviceId:item.id,service:item.name,date:draft.date+' '+slot.label,location:item.location,
      contact:draft.values.contact,phone:draft.values.phone,notes:draft.values.notes,details,
      status:'待确认',history:[{status:'待确认',at:new Date().toISOString()}]
    });
    if(!save(form)) return;
    appointmentDraft=undefined;
    go('receipt/'+id);
    return;
  }
  draft.step++;
  renderBookingStep();
}
function renderBookingStep() {
  render(false);
  document.querySelector('#appointment-step')?.focus();
}
function admin(tab, query) {
  const modes=[['bookings','预约管理'],['services','服务管理'],['users','用户管理']];
  const mode=modes.some(([id])=>id===tab)?tab:'bookings';
  const title=modes.find(([id])=>id===mode)[1];
  const q=query.get('q')||'';
  const bookingStatus=query.get('status')||'';
  const usersById=new Map(state.users.map(user=>[user.id,user]));
  const menu=sideNav('后台导航','后台业务',modes.map(([id,label])=>[href('admin/'+id),label]),href('admin/'+mode));
  let cols, results;
  if(mode==='services') {
    cols=['服务项目','分类','公开状态','操作'];
    results=state.services.filter(item=>term(item.name+' '+item.category).includes(term(q))).map(item=>[esc(item.name),esc(item.category),item.archived?badge('已下架'):badge('在架','good'),'<button class="btn alt small" data-action="edit-service" data-id="'+esc(item.id)+'">编辑</button> <button class="btn alt small" data-action="archive-service" data-id="'+esc(item.id)+'">'+(item.archived?'恢复上架':'下架')+'</button>']);
  } else if(mode==='users') {
    cols=['姓名','邮箱','状态','操作'];
    results=state.users.filter(item=>item.role==='citizen'&&term(item.name+' '+item.email).includes(term(q))).map(item=>[esc(item.name),esc(item.email),item.active?badge('启用','good'):badge('已停用'),'<button class="btn alt small" data-action="toggle-user" data-id="'+esc(item.id)+'">'+(item.active?'停用':'启用')+'</button>']);
  } else {
    cols=['预约编号','服务及时间','用户','状态','处理'];
    results=state.bookings.filter(item=>(!bookingStatus||item.status===bookingStatus)&&
      term(item.service+' '+item.id+' '+item.status+' '+(usersById.get(item.user)?.name||'')).includes(term(q))).reverse().map(item=>[esc(item.id),esc(item.service)+'<br><span class="date">'+esc(item.date)+'</span>',esc(usersById.get(item.user)?.name||'未知'),status(item.status),'<button class="btn alt small" data-action="edit-booking" data-id="'+esc(item.id)+'">查看并处理</button>']);
  }
  const table='<div class="table-wrap"><table><thead><tr>'+cols.map(label=>'<th scope="col">'+label+'</th>').join('')+'</tr></thead><tbody>'+results.map(row=>'<tr>'+row.map(cell=>'<td>'+cell+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
  const statusFilter=mode==='bookings'?'<select name="status" aria-label="预约状态"><option value="">全部状态</option>'+
    ['待确认','已确认','已完成','未通过','已取消'].map(label=>'<option'+(label===bookingStatus?' selected':'')+'>'+label+'</option>').join('')+'</select>':'';
  const panel='<section class="panel admin-panel"><div class="rowhead"><p class="muted">共 '+results.length+' 条记录</p>'+(mode==='services'?'<button class="btn small" data-action="edit-service">新增服务</button>':'')+'</div><form class="searchbar section" data-form="admin-search"><input type="hidden" name="mode" value="'+mode+'"><input name="q" aria-label="后台查询关键词" value="'+esc(q)+'" placeholder="输入名称、编号或状态">'+statusFilter+'<button class="btn alt">筛选</button></form>'+(results.length?table:empty('暂无匹配记录。'))+'</section>';
  return page(title,'','<div class="grid-list">'+menu+panel+'</div>','<a href="#admin">后台管理</a> / ');
}
function dialog(title, body) {
  document.querySelector('dialog')?.remove();
  const modal=document.createElement('dialog');
  modal.setAttribute('aria-labelledby','dialog-title');
  modal.innerHTML='<div class="rowhead"><h2 id="dialog-title">'+esc(title)+'</h2><button class="btn ghost" data-action="close-dialog" aria-label="关闭">关闭</button></div>'+body;
  document.body.append(modal);
  modal.addEventListener('close',()=>modal.remove());
  modal.showModal();
}
function editService(id) {
  const item=state.services.find(value=>value.id===id)||{};
  dialog(id?'编辑服务':'新增服务','<form class="form" data-form="edit-service"><input type="hidden" name="id" value="'+esc(id||'')+'"><label>服务名称<input name="name" required maxlength="45" value="'+esc(item.name||'')+'"></label><label>分类<select name="category">'+categories.map(c=>'<option '+(c.name===item.category?'selected':'')+'>'+c.name+'</option>').join('')+'</select></label><label>办理说明<textarea name="description" maxlength="180" required>'+esc(item.description||'')+'</textarea></label><label>办理地点（选填）<input name="location" maxlength="80" value="'+esc(item.location||'')+'"></label><label><input type="checkbox" name="bookable" '+(item.bookable?'checked':'')+'> 支持在线预约</label><p class="error" role="alert"></p><button class="btn">保存服务</button></form>');
}
const bookingTransitions={'待确认':['已确认','未通过'],'已确认':['已完成']};
function setBookingStatus(item,newStatus,note='') {
  item.history ??= [{status:item.status}];
  item.status=newStatus;
  item.history.push({status:newStatus,at:new Date().toISOString(),note});
}
function editBooking(id) {
  const item=state.bookings.find(value=>value.id===id);
  if(!item) return;
  const next=bookingTransitions[item.status]||[];
  const form=next.length?'<form class="form" data-form="booking-status"><input type="hidden" name="id" value="'+esc(id)+'"><label>处理结果<select name="status" required><option value="">请选择处理结果</option>'+next.map(value=>'<option>'+value+'</option>').join('')+'</select></label><label>处理说明（未通过时必填）<textarea name="note" maxlength="160"></textarea></label><p class="error" role="alert"></p><button class="btn">保存处理结果</button></form>':'';
  const details='<dl class="service-meta">'+meta('预约编号',item.id)+meta('办理时段',item.date)+
    meta('联系人',item.contact||state.users.find(u=>u.id===item.user)?.name||'未填写')+
    (item.phone?meta('联系手机',item.phone):'')+(item.details||[]).map(entry=>meta(entry.label,entry.value)).join('')+
    (item.notes?meta('补充说明',item.notes):'')+'</dl>';
  dialog('预约详情','<div class="record"><div class="rowhead"><strong>'+esc(item.service)+'</strong>'+status(item.status)+'</div>'+details+'</div>'+form);
}
function render(scroll=true) {
  const {path,bits:[kind,raw=''],query}=route();
  let id=raw;
  try { id=decodeURIComponent(raw); } catch {}
  const protectedPath=['account','book','receipt','admin'].includes(kind);
  renderHeader(path);
  const gated=protectedPath?guarded(path,kind==='admin'):null;
  const views={home:()=>home(),services:()=>catalog(query),service:()=>service(id),bill:()=>utilityPage(id),notices:()=>news(query),notice:()=>notice(id),login:()=>login(query),register:()=>login(query,true),account:()=>account(id,query),book:()=>booking(id),receipt:()=>receipt(id),admin:()=>admin(id,query)};
  main.innerHTML=gated||(Object.hasOwn(views,kind)?views[kind]():page('页面未找到','','<a href="#home">返回首页</a>'));
  document.title=(main.querySelector('h1')?.textContent||'首页')+' · 市民服务大厅';
  if(scroll) window.scrollTo(0,0);
}
function loginAs(user,next,form,message='登录成功') {
  state.userId=user.id;
  if(!save(form)) return;
  const valid=/^(account(?:\/profile|\/reviews)?|book\/[a-zA-Z0-9-]+|receipt\/[a-zA-Z0-9-]+)$/.test(next||'');
  const adminRoute=/^admin(?:\/(?:bookings|services|users))?$/.test(next||'');
  go(user.role==='admin'?(adminRoute?next:'admin'):valid?next:'account');
  toast(message);
}
function error(form,message) {
  const area=form.querySelector('.error');
  if(area) area.textContent=message;
}
document.addEventListener('submit',event=>{
  const form=event.target;
  if(!form.matches('[data-form]')) return;
  event.preventDefault();
  const data=Object.fromEntries(new FormData(form));
  const user=person();
  switch(form.dataset.form) {
    case 'search': go('services?'+new URLSearchParams({q:data.q.trim(),category:data.category||'',method:data.method||''})); break;
    case 'news': go('notices?'+new URLSearchParams({q:data.q.trim()})); break;
    case 'admin-search': go('admin/'+data.mode+'?'+new URLSearchParams({q:data.q.trim(),status:data.status||''})); break;
    case 'login': {
      const account=state.users.find(item=>item.email.toLowerCase()===term(data.email));
      if(!account||data.password!=='Demo1234') return error(form,'账号或演示密码不正确。');
      if(!account.active) return error(form,'该账号已停用。');
      loginAs(account,data.next,form);
      break;
    }
    case 'register': {
      if(!data.name.trim()) return error(form,'请填写姓名。');
      if(data.password!=='Demo1234') return error(form,'请使用统一演示密码 Demo1234。');
      if(state.users.some(item=>item.email.toLowerCase()===term(data.email))) return error(form,'该邮箱已注册，请登录。');
      const account={id:'user-'+Date.now(),name:data.name.trim(),email:term(data.email),role:'citizen',active:true};
      state.users.push(account);
      loginAs(account,data.next,form,'注册成功');
      break;
    }
    case 'profile':
      if(!user||!data.name.trim()) return error(form,'请填写姓名。');
      user.name=data.name.trim(); if(!save(form)) return; render(false); toast('个人资料已保存'); break;
    case 'review': {
      const service=state.services.find(item=>item.id===data.service&&!item.archived);
      if(!user||!service||!data.content.trim()) return error(form,'请选择有效服务并填写评价。');
      state.reviews.push({user:user.id,serviceId:service.id,service:service.name,content:data.content.trim(),date:new Date().toLocaleDateString('zh-CN')});
      if(!save(form)) return; render(false); toast('评价已提交'); break;
    }
    case 'booking': advanceBooking(form,data); break;
    case 'utility-lookup': {
      const item=activeService(route().bits[1]);
      if(!item?.bill||data.account.trim().toUpperCase()!==item.bill.account.toUpperCase()) {
        return error(form,'未查到示例账单，请点击「填入示例户号」后重试。');
      }
      openedBill=item.id;
      focusUtilityResult();
      break;
    }
    case 'utility-payment': {
      const item=activeService(data.service);
      if(!item?.bill||openedBill!==item.id) return error(form,'请重新查询账单。');
      const key=utilityBillKey(item);
      if(!state.utilityReceipts[key]) {
        state.utilityReceipts[key]={id:'JF-'+Date.now().toString(36).toUpperCase(),at:new Date().toISOString()};
        if(!save(form)) return;
      }
      form.closest('dialog')?.close();
      focusUtilityResult();
      break;
    }
    case 'edit-service': {
      if(user?.role!=='admin') return;
      if(!data.name.trim()||!data.description.trim()) return error(form,'请填写服务名称和办理说明。');
      const item=state.services.find(item=>item.id===data.id);
      const fields={name:data.name.trim(),description:data.description.trim(),category:data.category,location:data.location.trim(),bookable:data.bookable==='on'};
      if(item) Object.assign(item,fields);
      else state.services.push({...fields,id:'service-'+Date.now()});
      if(!save(form)) return; form.closest('dialog')?.close(); render(false); toast('服务已保存'); break;
    }
    case 'booking-status': {
      if(user?.role!=='admin') return;
      const item=state.bookings.find(item=>item.id===data.id);
      if(!item) return error(form,'找不到这条预约记录。');
      if(!bookingTransitions[item.status]?.includes(data.status)) return error(form,'该预约当前无法执行此操作。');
      const note=data.note.trim();
      if(data.status==='未通过'&&!note) return error(form,'请填写未通过的原因。');
      setBookingStatus(item,data.status,note);
      if(!save(form)) return; form.closest('dialog')?.close(); render(false); toast('预约状态已更新'); break;
    }
  }
});
document.addEventListener('click',event=>{
  const item=event.target.closest('[data-action]');
  if(!item) return;
  const {action,id}=item.dataset;
  if(action==='fill-utility-account') {
    const bill=activeService(id)?.bill;
    const input=item.closest('form').elements.account;
    if(bill) input.value=bill.account;
    input.focus();
    return;
  }
  if(action==='review-utility-payment') {
    const service=activeService(id);
    if(!service?.bill||openedBill!==id) return;
    dialog('确认模拟缴费','<dl class="service-meta">'+meta('缴费事项',service.name.replace(/指引$/,''))+meta('缴费户号',service.bill.account)+meta('模拟缴费金额',utilityAmount(service))+'</dl>'+
      '<form class="form" data-form="utility-payment"><input type="hidden" name="service" value="'+esc(id)+'"><p class="form-note">确认后会生成演示回执。</p><p class="error" role="alert"></p><button class="btn">确认模拟缴费</button></form>');
    return;
  }
  if(action==='booking-date'&&appointmentDraft?.step===1) {
    if(appointmentDraft.date===id) return;
    Object.assign(appointmentDraft,{date:id,time:''});
    render(false);
    document.querySelector('.date-choice[aria-pressed="true"]')?.focus();
    return;
  }
  if(action==='booking-back'&&appointmentDraft?.step>1) {
    if(appointmentDraft.step===2) appointmentDraft.values=Object.fromEntries(new FormData(item.closest('form')));
    appointmentDraft.step--;
    renderBookingStep();
    return;
  }
  if(action==='cancel-booking') {
    const record=state.bookings.find(record=>record.id===id&&record.user===person()?.id);
    if(!record||!stillCancellable(record)||!window.confirm('取消后将释放该时段。确定取消本次预约？')) return;
    setBookingStatus(record,'已取消');
    if(!save()) return;
    render(false);
    toast('预约已取消');
    return;
  }
  if(action==='close-dialog') {item.closest('dialog')?.close();return;}
  if(action==='demo') {
    const user=state.users.find(user=>user.id===item.dataset.role&&user.active);
    if(user) loginAs(user,item.dataset.next);
    else toast('此示例账号当前已被停用');
    return;
  }
  if(action==='logout') {state.userId=null;if(!save()) return;appointmentDraft=undefined;go('home');toast('已退出登录');return;}
  if(person()?.role!=='admin') return;
  if(action==='edit-service') editService(id);
  if(action==='edit-booking') editBooking(id);
  if(action==='archive-service') {
    const service=state.services.find(item=>item.id===id);
    if(service) {
      if(!service.archived&&!window.confirm('下架后市民将无法查找或新预约该服务。已有预约仍可处理。确定下架？')) return;
      service.archived=!service.archived;if(!save()) return;render(false);toast(service.archived?'服务已下架':'服务已恢复上架');}
  }
  if(action==='toggle-user') {
    const user=state.users.find(item=>item.id===id&&item.role==='citizen');
    if(user) {
      if(user.active&&!window.confirm('停用后该市民将无法登录，已有预约仍保留。确定停用？')) return;
      user.active=!user.active;if(!save()) return;render(false);toast(user.active?'账号已启用':'账号已停用');}
  }
});
document.querySelector('.skip').addEventListener('click',event=>{event.preventDefault();main.focus();});
window.addEventListener('hashchange',()=>render());
render();
})();
