const $ = s => document.querySelector(s);
const state = {token:null,user:null,chats:[],activeChat:null,adminToken:null,wheelNext:0};
const products = [
  ["plus","بسته پلاس","۱ هفته پلاس + ۱۵ نوبی","۵۰٬۰۰۰ تومان"],
  ["normal","بسته عادی","۱۰ نوبی","۱۰٬۰۰۰ تومان"],
  ["special","بسته خاص","۳۰ نوبی","۲۸٬۰۰۰ تومان"],
  ["rare","بسته کمیاب","۶۰ نوبی","۵۵٬۰۰۰ تومان"],
  ["legendary","بسته افسانه‌ای","۱۰۰ نوبی + ۲۴ ساعت پلاس","۹۰٬۰۰۰ تومان"]
];
const themes = [
 ["default","پیش‌فرض","سفید و قرمز",["#fff","#d92f3b"],"رایگان"],
 ["blue","آبی","آبی روشن",["#8fc0f5","#1769c2"],"رایگان"],
 ["purple","بنفش و آبی","بنفش و آبی پررنگ",["#5534c8","#1674d1"],"رایگان"],
 ["blackred","مشکی و قرمز","مشکی و قرمز",["#171717","#d92f3b"],"۲ نوبی"],
 ["yellowred","زرد و قرمز","زرد و قرمز",["#f0c928","#d92f3b"],"۱ نوبی"]
];
function toast(msg){const t=$("#toast");t.textContent=msg;t.classList.add("show");setTimeout(()=>t.classList.remove("show"),2600)}
async function api(path,opts={}) {
 const headers={"Content-Type":"application/json",...(opts.headers||{})};
 if(state.token) headers["X-Device-Token"]=state.token;
 if(state.adminToken) headers["X-Admin-Token"]=state.adminToken;
 const res=await fetch(path,{...opts,headers});
 const data=await res.json().catch(()=>({}));
 if(!res.ok) throw new Error(data.detail||"خطایی رخ داد.");
 return data;
}
async function boot(){
 const savedToken=localStorage.getItem("naji_device_token");
 state.token=savedToken||null;
 try{
  if(state.token){
   const d=await api("/api/bootstrap");
   applyBootstrap(d);
   return;
  }
 }catch(e){
  if(String(e.message||"").includes("مسدود")) throw e;
  // A stale token can remain after the server database is reset or replaced.
  state.token=null;
  localStorage.removeItem("naji_device_token");
 }
 const response=await fetch("/api/device",{method:"POST"});
 const d=await response.json().catch(()=>({}));
 if(!response.ok||!d.token) throw new Error(d.detail||"ساخت شناسه دستگاه ناموفق بود. صفحه را دوباره بارگذاری کن.");
 state.token=d.token;
 localStorage.setItem("naji_device_token",d.token);
 const fresh=await api("/api/bootstrap");
 applyBootstrap(fresh);
}
function applyBootstrap(d){
 state.user=d.user;state.chats=d.chats;state.wheelNext=d.wheel_next||0;
 $("#userId").textContent=state.user.id;$("#nameEdit").innerHTML=`${esc(state.user.name)} <span>✎</span>`;
 $("#avatarText").textContent=state.user.avatar? "":(state.user.name||"ن").slice(0,1);
 if(state.user.avatar) $("#avatarText").innerHTML=`<img src="${esc(state.user.avatar)}" style="width:100%;height:100%;object-fit:cover;border-radius:50%">`;
 $("#balance").textContent=state.user.nobi.toLocaleString("fa-IR");
 $("#plusTag").classList.toggle("hidden",!state.user.plus);
 document.body.className=`theme-${state.user.theme||"default"}`;
 renderChats();updateWheelTimer();
}
function esc(s){return String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
function renderChats(){
 const q=$("#chatSearch").value.trim().toLowerCase();
 const list=state.chats.filter(c=>(c.title||"").toLowerCase().includes(q));
 $("#chatList").innerHTML=list.length?list.map(c=>`<div class="chat-item ${state.activeChat===c.id?"selected":""} ${c.kind==="global"?"global-chat-item":""}" data-id="${c.id}">
 <div class="chat-avatar">${c.avatar?`<img src="${esc(c.avatar)}">`:esc((c.title||"؟").slice(0,1))}</div>
 <div class="chat-meta"><b>${esc(c.title)} ${c.kind==="global"?'<span class="pinned-label">ثابت</span>':""}</b><small>${c.kind==="group"||c.kind==="global"?`${Number(c.member_count||0).toLocaleString("fa-IR")} عضو`:(c.kind==="support"?"پیام‌های سفارش":(c.last_message?esc(c.last_message):"گفتگوی خصوصی"))}</small></div>
 <span class="chat-status">${c.kind==="global"?"جهانی":c.kind==="group"?"گروه":"●"}</span></div>`).join(""):`<div class="empty-state">گفتگویی پیدا نشد.</div>`;
 document.querySelectorAll(".chat-item").forEach(el=>el.onclick=()=>openChat(Number(el.dataset.id)));
}
function updateWheelTimer(){
 const tick=()=>{const remain=state.wheelNext-Date.now()/1000;if(remain<=0){$("#wheelTimer").textContent="آماده استفاده";return}
 const h=Math.floor(remain/3600),m=Math.floor(remain%3600/60),s=Math.floor(remain%60);
 $("#wheelTimer").textContent=`${h} ساعت و ${m} دقیقه دیگر`;};
 tick();setInterval(tick,30000);
}
function showModal(html){$("#modalContent").innerHTML=html;$("#modalBackdrop").classList.remove("hidden")}
function closeModal(){$("#modalBackdrop").classList.add("hidden")}
function openStore(){
 showModal(`<h2>فروشگاه ناجی</h2><p>درگاه مایکت در دسترس نیست.</p><div class="product-list">${products.map(p=>`<button class="product" data-product="${p[0]}"><span><b>${p[1]}</b><small>${p[2]}</small></span><span class="price">${p[3]}</span></button>`).join("")}</div>`);
 document.querySelectorAll("[data-product]").forEach(b=>b.onclick=()=>createOrder(b.dataset.product));
}
function createOrder(key){toast("درگاه مایکت در دسترس نیست.")}
function openThemes(){
 showModal(`<h2>انتخاب تم</h2><p>تم دلخواهت رو انتخاب کن. تم‌های خریداری‌شده برای همین حساب فعال می‌مونن.</p><div class="theme-list">${themes.map(t=>`<button class="theme-option" data-theme="${t[0]}"><span><b>${t[1]}</b><small>${t[2]} · ${t[4]}</small></span><span class="swatches"><i style="background:${t[3][0]};border:1px solid #ddd"></i><i style="background:${t[3][1]}"></i></span></button>`).join("")}</div>`);
 document.querySelectorAll("[data-theme]").forEach(b=>b.onclick=()=>setTheme(b.dataset.theme));
}
async function setTheme(theme){
 const cost=theme==="blackred"?2:theme==="yellowred"?1:0;
 if(cost>state.user.nobi){toast("نوبی کافی نیست.");return}
 try{if(cost){ // debit atomically through a dedicated server endpoint
   await api("/api/themes/purchase",{method:"POST",body:JSON.stringify({theme})});
  }else{await api("/api/profile",{method:"POST",body:JSON.stringify({name:state.user.name,avatar:state.user.avatar,theme})})}
  closeModal();await refresh();toast("تم فعال شد.");
 }catch(e){toast(e.message)}
}
async function refresh(){const d=await api("/api/bootstrap");applyBootstrap(d)}
async function openChat(id){
 state.activeChat=id;
 const layout=document.querySelector(".chat-layout");layout.classList.add("chat-open");
 const data=await api(`/api/chats/${id}`);
 const c=data.chat;
 $("#conversation").innerHTML=`<div class="conversation-head"><div class="chat-avatar">${c.avatar?`<img src="${esc(c.avatar)}">`:esc((c.title||"؟").slice(0,1))}</div><div><b>${esc(c.title)} ${c.kind==="global"?'<span class="pinned-label">گفتگوی ثابت</span>':""}</b><small>${c.kind==="group"||c.kind==="global"?`${Number(data.member_count||0).toLocaleString("fa-IR")} عضو`:c.kind==="support"?"پیام‌های سفارش":"گفتگوی خصوصی"}</small></div>
 <div class="conversation-tools">${c.kind==="dm"?'<button class="mini-btn" id="giftBtn">ارسال نوبی</button>':""}${c.kind==="group"&&(data.is_owner||state.user.admin)?'<button class="mini-btn" id="groupEditBtn">مدیریت گروه</button>':""}${c.kind==="group"&&data.is_owner?'<button class="mini-btn" id="deleteGroupBtn">حذف گروه</button>':""}<button class="mini-btn" id="backChats">بازگشت</button></div></div>
 <div class="messages" id="messages"></div><form class="composer" id="sendForm"><input id="messageInput" autocomplete="off" placeholder="پیامت رو بنویس..."><div class="composer-tools"><button type="button" class="attach-btn" id="attachMedia" title="ارسال عکس، ویدیو یا صدا">＋</button><input id="mediaFile" type="file" accept="image/*,video/mp4,video/webm,audio/*" hidden></div><button class="send-btn">➤</button></form>`;
 $("#messages").innerHTML=data.messages.map(m=>{
  const senderPlus=Number(m.plus_until||0)>(Date.now()/1000);
  const cls=`bubble ${m.sender_id===state.user.id?"mine":""} ${m.sender_is_admin?"admin-bubble":senderPlus?"plus-bubble":""} ${m.message_type==="gift"?"gift":m.message_type==="system"?"system":""}`;
  let content=esc(m.body);
  if(m.message_type==="image") content=`<div class="media-message"><img src="${esc(m.body)}" alt="تصویر ارسالی" loading="lazy"></div>`;
  if(m.message_type==="video") content=`<div class="media-message"><video src="${esc(m.body)}" controls playsinline preload="metadata"></video></div>`;
  if(m.message_type==="audio") content=`<div class="media-message"><button class="mini-btn play-audio" data-audio="${esc(m.body)}">▶ پخش صدا</button></div>`;
   return `<div class="${cls}"><button class="message-sender" data-profile="${esc(m.sender_id)}"><span class="sender-avatar">${m.avatar?`<img src="${esc(m.avatar)}">`:esc((m.name||"؟").slice(0,1))}</span><b>${esc(m.name||"کاربر ناجی")}</b></button><div>${content}</div></div>`;
 }).join("");
 document.querySelectorAll(".play-audio").forEach(b=>b.onclick=()=>playAudio(b.dataset.audio,"پیام صوتی"));
  document.querySelectorAll(".message-sender").forEach(b=>b.onclick=()=>openUserProfile(b.dataset.profile));
 $("#messages").scrollTop=$("#messages").scrollHeight;
 $("#sendForm").onsubmit=async e=>{e.preventDefault();const input=$("#messageInput"),body=input.value.trim();if(!body)return;try{await api(`/api/chats/${id}/messages`,{method:"POST",body:JSON.stringify({body})});input.value="";await openChat(id);await refresh()}catch(err){toast(err.message)}};
 $("#backChats").onclick=()=>layout.classList.remove("chat-open");
 $("#attachMedia").onclick=()=>$("#mediaFile").click();
 $("#mediaFile").onchange=async()=>{
   const file=$("#mediaFile").files[0]; if(!file)return;
   try{
     const form=new FormData();form.append("file",file);
     const headers={};if(state.token)headers["X-Device-Token"]=state.token;
     const up=await fetch("/api/upload",{method:"POST",headers,body:form});
     const result=await up.json();if(!up.ok)throw new Error(result.detail||"آپلود انجام نشد.");
     await api(`/api/chats/${id}/messages`,{method:"POST",body:JSON.stringify({body:result.url,message_type:result.kind})});
     await openChat(id);toast("رسانه ارسال شد.");
   }catch(err){toast(err.message)}finally{$("#mediaFile").value=""}
 };
 if($("#giftBtn"))$("#giftBtn").onclick=openGift;
  if($("#groupEditBtn"))$("#groupEditBtn").onclick=()=>openGroupManagement(c,data);
  if($("#deleteGroupBtn"))$("#deleteGroupBtn").onclick=async()=>{if(!confirm("گروه و پیام‌های آن برای همه حذف شود؟"))return;try{await api(`/api/groups/${id}`,{method:"DELETE"});state.activeChat=null;await refresh();layout.classList.remove("chat-open");toast("گروه حذف شد.")}catch(e){toast(e.message)}};
 renderChats();
}
async function openUserProfile(uid){
 try{
  const p=await api(`/api/users/${encodeURIComponent(uid)}/profile`);
  showModal(`<div class="profile-view"><div class="profile-avatar">${p.avatar?`<img src="${esc(p.avatar)}">`:esc((p.name||"؟").slice(0,1))}</div><h2>${esc(p.name)}</h2><p>شناسه: ${esc(p.id)}</p>${p.plus?'<span class="plus-tag">PLUS</span>':""}${state.user.admin && uid!==state.user.id?`<div class="field"><label>مدت مسدودسازی به ساعت</label><input id="banHours" type="number" min="0" max="87600" placeholder="مثلاً 24"><small>۲۴ = یک روز · ۱۲۰ = پنج روز · ۷۲۰ = یک ماه · ۰ = دائم</small></div><button class="modal-action danger" id="banUserBtn">بن کاربر</button>`:""}</div>`);
  if($("#banUserBtn"))$("#banUserBtn").onclick=async()=>{const rawHours=$("#banHours").value.trim();if(!rawHours){toast("مدت بن را وارد کن.");return}const hours=Number(rawHours);if(!Number.isInteger(hours)||hours<0||hours>87600){toast("مدت را به ساعت وارد کن؛ صفر یعنی دائم.");return}if(!confirm("کاربر مسدود و پیام‌های ارسالی او حذف شوند؟"))return;try{await api(`/api/admin/users/${encodeURIComponent(uid)}/ban`,{method:"POST",body:JSON.stringify({hours})});closeModal();toast("کاربر مسدود شد.")}catch(e){toast(e.message)}};
 }catch(e){toast(e.message)}
}
async function openGroupManagement(chat,chatData){
 if(state.user.admin){
  try{
   const groups=await api("/api/admin/groups");
   showModal(`<h2>مدیریت گروه‌ها</h2><p>مدیریت سراسری گروه‌ها فقط برای ادمین‌هاست.</p><div class="product-list">${groups.map(g=>`<div class="product"><span><b>${esc(g.title)}</b><small>شناسه ${g.id} · ${g.member_count} عضو</small></span><button class="mini-btn" data-group-ban="${g.id}">بن گروه</button></div>`).join("")||"<p>گروهی وجود ندارد.</p>"}</div>`);
   document.querySelectorAll("[data-group-ban]").forEach(b=>b.onclick=()=>banGroup(Number(b.dataset.groupBan)));
  }catch(e){toast(e.message)}
 }else if(chatData.is_owner){
  showModal(`<h2>مدیریت گروه</h2><p>مالک گروه می‌تواند گروه را حذف کند.</p><button class="modal-action danger" id="ownerDeleteGroup">حذف گروه</button>`);
  $("#ownerDeleteGroup").onclick=async()=>{if(!confirm("از حذف کامل گروه مطمئنی؟"))return;try{await api(`/api/groups/${chat.id}`,{method:"DELETE"});closeModal();state.activeChat=null;await refresh();document.querySelector(".chat-layout").classList.remove("chat-open");toast("گروه حذف شد.")}catch(e){toast(e.message)}};
 }
}
async function banGroup(id){
 showModal(`<h2>مسدودسازی گروه</h2><div class="field"><label>مدت به ساعت</label><input id="groupBanHours" type="number" min="0" max="87600" placeholder="مثلاً 24"><small>۲۴ = یک روز · ۱۲۰ = پنج روز · ۷۲۰ = یک ماه · ۰ = دائم</small></div><button class="modal-action danger" id="confirmGroupBan">بن گروه</button>`);
 $("#confirmGroupBan").onclick=async()=>{const rawHours=$("#groupBanHours").value.trim();if(!rawHours){toast("مدت بن را وارد کن.");return}const hours=Number(rawHours);if(!Number.isInteger(hours)||hours<0||hours>87600){toast("مدت نامعتبر است.");return}try{await api(`/api/admin/groups/${id}/ban`,{method:"POST",body:JSON.stringify({hours})});closeModal();toast("گروه مسدود شد.")}catch(e){toast(e.message)}};
}
function openGift(){
 showModal(`<h2>ارسال نوبی</h2><p>مقدار نوبی را وارد کن. انتقال پس از تأیید مستقیم انجام می‌شود.</p><div class="field"><label>مقدار نوبی</label><input id="giftAmount" type="number" min="1" max="${state.user.nobi}" placeholder="مثلاً 5"></div><button class="modal-action" id="giftConfirm">ارسال نوبی</button>`);
 $("#giftConfirm").onclick=async()=>{const amount=Number($("#giftAmount").value);try{await api(`/api/chats/${state.activeChat}/transfer`,{method:"POST",body:JSON.stringify({amount})});closeModal();await refresh();await openChat(state.activeChat);toast("نوبی با موفقیت ارسال شد.")}catch(e){toast(e.message)}};
}
function newChatModal(){
 showModal(`<h2>گفتگوی جدید</h2><p>یکی از روش‌های زیر رو انتخاب کن.</p>
 <div class="product-list"><button class="product" id="dmChoice"><span><b>گفتگو با فرد</b><small>با شناسه عددی ۱۰ رقمی</small></span><b>←</b></button>
 <button class="product" id="groupChoice"><span><b>ساخت گروه</b><small>۲۰ نوبی · کاربران پلاس ۵ نوبی</small></span><b>←</b></button>
 <button class="product" id="findGroupChoice"><span><b>پیدا کردن گروه</b><small>جستجو و عضویت در گروه‌ها</small></span><b>⌕</b></button></div>`);
 $("#dmChoice").onclick=()=>showModal(`<h2>گفتگو با فرد</h2><div class="field"><label>شناسه ۱۰ رقمی کاربر</label><input id="targetId" maxlength="10" inputmode="numeric" placeholder="مثلاً 1234567890"></div><button class="modal-action" id="dmCreate">شروع گفتگو</button>`);
 $("#groupChoice").onclick=()=>{
   showModal(`<h2>ساخت گروه</h2><div class="field"><label>نام گروه</label><input id="groupName" maxlength="40" placeholder="نام گروه"></div><div class="field"><label>تصویر گروه</label><button class="product" type="button" id="chooseGroupAvatar">انتخاب عکس از گالری یا پوشه‌ها</button><small id="groupAvatarName">هنوز عکسی انتخاب نشده</small><img id="groupAvatarPreview" class="hidden" style="width:86px;height:86px;object-fit:cover;border-radius:18px;margin-top:8px"></div><button class="modal-action" id="groupCreate">ساخت گروه</button>`);
   let groupAvatar="";
   $("#chooseGroupAvatar").onclick=()=>$("#groupAvatarFile").click();
   $("#groupAvatarFile").onchange=async()=>{const file=$("#groupAvatarFile").files[0];if(!file)return;if(!file.type.startsWith("image/")){toast("فقط فایل تصویر انتخاب کن.");return}try{const form=new FormData();form.append("file",file);const headers={};if(state.token)headers["X-Device-Token"]=state.token;const up=await fetch("/api/upload",{method:"POST",headers,body:form});const d=await up.json();if(!up.ok)throw new Error(d.detail||"آپلود عکس گروه ناموفق بود.");groupAvatar=d.url;$("#groupAvatarPreview").src=groupAvatar;$("#groupAvatarPreview").classList.remove("hidden");$("#groupAvatarName").textContent=file.name}catch(e){toast(e.message)}};
   $("#groupCreate").onclick=async()=>{try{const d=await api("/api/groups",{method:"POST",body:JSON.stringify({name:$("#groupName").value,avatar:groupAvatar})});closeModal();await refresh();await openChat(d.chat_id);toast(`گروه ساخته شد؛ ${d.cost} نوبی کسر شد.`)}catch(e){toast(e.message)}};
 };
 $("#findGroupChoice").onclick=()=>{showModal(`<h2>جستجوی گروه‌ها</h2><div class="field"><label>نام گروه</label><input id="groupQuery" placeholder="نام گروه..."></div><button class="modal-action" id="groupSearchBtn">جستجو</button><div id="groupResults"><div class="empty-state">در حال دریافت گروه‌های پیشنهادی...</div></div>`);loadGroupDiscovery("")};
 $("#dmCreate").onclick=async()=>{try{const d=await api("/api/dm",{method:"POST",body:JSON.stringify({target_id:$("#targetId").value})});closeModal();await refresh();await openChat(d.chat_id)}catch(e){toast(e.message)}};
 $("#groupCreate").onclick=async()=>{try{const d=await api("/api/groups",{method:"POST",body:JSON.stringify({name:$("#groupName").value,avatar:$("#groupAvatar").value})});closeModal();await refresh();await openChat(d.chat_id);toast(`گروه ساخته شد؛ ${d.cost} نوبی کسر شد.`)}catch(e){toast(e.message)}};
 $("#groupSearchBtn").onclick=()=>loadGroupDiscovery($("#groupQuery").value);

}
async function loadGroupDiscovery(query=""){
 try{
  const data=await api(`/api/groups/search?q=${encodeURIComponent(query)}`);
  const card=g=>`<div class="discover-group"><div class="chat-avatar">${g.avatar?`<img src="${esc(g.avatar)}">`:esc((g.title||"؟").slice(0,1))}</div><div class="discover-meta"><b>${esc(g.title)}</b><small>${Number(g.member_count||0).toLocaleString("fa-IR")} عضو${g.recent_messages?` · ${g.recent_messages} پیام در هفته اخیر`:""}</small></div><button class="mini-btn" data-join="${g.id}">عضویت</button></div>`;
  if(Array.isArray(data)){$("#groupResults").innerHTML=data.length?data.map(card).join(""):'<p class="empty-state">گروهی پیدا نشد.</p>'}
  else{$("#groupResults").innerHTML=[['بیشترین عضو',data.top||[]],['در حال رشد',data.growing||[]],['تازه‌تأسیس',data.new||[]]].map(([title,rows])=>`<section class="discover-section"><h3>${title}</h3>${rows.length?rows.map(card).join(""):'<p class="empty-state">فعلاً گروهی وجود ندارد.</p>'}</section>`).join("")}
  document.querySelectorAll("[data-join]").forEach(b=>b.onclick=async()=>{try{await api(`/api/groups/${b.dataset.join}/join`,{method:"POST"});closeModal();await refresh();await openChat(Number(b.dataset.join))}catch(e){toast(e.message)}})
 }catch(e){toast(e.message)}
}
function editProfile(){
 showModal(`<h2>ویرایش پروفایل</h2><div class="field"><label>نام نمایشی</label><input id="editName" maxlength="32" value="${esc(state.user.name)}"></div><div class="field"><label>تصویر پروفایل</label><button class="product" id="chooseAvatar">انتخاب عکس از گالری یا پوشه‌ها</button><small id="avatarFileName">فایلی انتخاب نشده</small><img id="avatarPreview" src="${esc(state.user.avatar||"")}" class="${state.user.avatar?"":"hidden"}" style="width:86px;height:86px;object-fit:cover;border-radius:50%;margin-top:8px"></div><button class="modal-action" id="saveProfile">ذخیره تغییرات</button>`);
 let avatarUrl=state.user.avatar||"";
 $("#chooseAvatar").onclick=()=>$("#profileFile").click();
 $("#profileFile").onchange=async()=>{
   const file=$("#profileFile").files[0];if(!file)return;
   if(!file.type.startsWith("image/")){toast("فقط فایل تصویر انتخاب کن.");return}
   try{
     const form=new FormData();form.append("file",file);
     const headers={};if(state.token)headers["X-Device-Token"]=state.token;
     const res=await fetch("/api/upload",{method:"POST",headers,body:form});const d=await res.json();
     if(!res.ok)throw new Error(d.detail||"آپلود تصویر ناموفق بود.");
     avatarUrl=d.url;$("#avatarPreview").src=avatarUrl;$("#avatarPreview").classList.remove("hidden");$("#avatarFileName").textContent=file.name;
   }catch(e){toast(e.message)}
 };
 $("#saveProfile").onclick=async()=>{try{await api("/api/profile",{method:"POST",body:JSON.stringify({name:$("#editName").value,avatar:avatarUrl,theme:state.user.theme})});closeModal();await refresh();toast("پروفایل به‌روزرسانی شد.")}catch(e){toast(e.message)}};
}
function playAudio(src,label){
 const dock=$("#audioDock"),audio=$("#globalAudio");
 audio.src=src;audio.muted=false;$("#audioMute").textContent="بی‌صدا";$("#audioLabel").textContent=label||"در حال پخش";
 dock.classList.remove("hidden");audio.play().catch(()=>toast("برای پخش صدا دوباره دکمه پخش را بزن."));
}
$("#audioMute").onclick=()=>{const a=$("#globalAudio");a.muted=!a.muted;$("#audioMute").textContent=a.muted?"با صدا":"بی‌صدا"};
$("#audioClose").onclick=()=>{const a=$("#globalAudio");a.pause();a.removeAttribute("src");$("#audioDock").classList.add("hidden")};
async function wheel(){
 try{const d=await api("/api/wheel",{method:"POST"});state.wheelNext=d.next_at;await refresh();showModal(`<div style="text-align:center;padding:12px"><div class="welcome-symbol">✳</div><h2>نتیجه گردونه</h2><p style="font-size:20px;color:var(--primary);font-weight:800">${d.prize?d.prize+" نوبی":"این بار پوچ!"}</p><p>برای استفاده دوباره باید ۲۴ ساعت صبر کنی.</p><button class="modal-action" id="wheelOk">باشه</button></div>`);$("#wheelOk").onclick=closeModal}catch(e){toast(e.message)}
}
function adminPanel(){
 showModal(`<h2>ورود به پنل مدیریت</h2><p>رمز مدیریت را وارد کن. رمز فقط به سرور ارسال می‌شود.</p><div class="field"><label>رمز مدیریت</label><input id="adminPassword" type="password" autocomplete="current-password"></div><button class="modal-action" id="adminLogin">ورود</button>`);
 $("#adminLogin").onclick=async()=>{try{const d=await api("/api/admin/login",{method:"POST",body:JSON.stringify({password:$("#adminPassword").value})});state.adminToken=d.admin_token;closeModal();await refresh();toast("ورود مدیریت انجام شد.");showAdminOrders()}catch(e){toast(e.message)}};
}
async function showAdminOrders(){
 try{
  const rows=await api("/api/admin/orders");
  showModal(`<h2>سفارش‌های کاربران</h2><p>این بخش فقط جهت مشاهده سفارش‌هاست.</p><button class="mini-btn" id="adminGroupsOpen">مدیریت همه گروه‌ها</button><div class="product-list">${rows.map(o=>`<div class="product"><span><b>${esc(o.name)} · ${o.buyer_id}</b><small>${esc(o.product_name)} · ${o.price.toLocaleString("fa-IR")} تومان · وضعیت: ${esc(o.status)}</small></span></div>`).join("")||"<p>سفارشی ثبت نشده.</p>"}</div>`);
   $("#adminGroupsOpen").onclick=()=>openGroupManagement(null,{});
 }catch(e){toast(e.message)}
}
document.querySelectorAll(".tab[data-page]").forEach(b=>b.onclick=()=>{if(b.classList.contains("disabled"))return;document.querySelectorAll(".tab").forEach(x=>x.classList.remove("active"));b.classList.add("active");document.querySelectorAll(".page").forEach(x=>x.classList.remove("active"));$("#"+b.dataset.page+"Page").classList.add("active")});
$("#storeOpen").onclick=openStore;$("#themeOpen").onclick=openThemes;$("#wheelButton").onclick=wheel;$("#nameEdit").onclick=editProfile;$("#avatarEdit").onclick=editProfile;
$("#newChatBtn").onclick=newChatModal;$("#newChatFab").onclick=newChatModal;$("#welcomeNewChat").onclick=newChatModal;$("#chatSearch").oninput=renderChats;$("#refreshBtn").onclick=()=>refresh().then(()=>toast("به‌روزرسانی شد."));
$("#modalClose").onclick=closeModal;$("#modalBackdrop").onclick=e=>{if(e.target.id==="modalBackdrop")closeModal()};
$("#userId").onclick=adminPanel;
boot().catch(e=>toast(e.message));

// Admin activation is intentionally memory-only: leaving/reloading the site requires reactivation.
window.addEventListener("pagehide",()=>{state.adminToken=null;if(state.user)state.user.admin=false;});
