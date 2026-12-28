// ClipForge Telegram webhook: button turant chale. Secrets: TELEGRAM_BOT_TOKEN, GH_DISPATCH_TOKEN
const PAGES=[
 [["\u{1F680} Make Short Now","+ Add Video Link"],["\u{1F3AF} Focus: AUTO","\u270F\uFE0F Custom Focus"],["\u{1F4CA} Cloud & YT Status","\u{1FA7A} Self-Repair Now"],["\u23ED Next \u25B6"]],
 [["\u23F8 Pause Schedule","\u25B6 Resume Schedule"],["\u{1F4AC} Auto Comment: ON","\u{1F501} Auto Reply: ON"],["\u{1F3AC} Last Video","\u{1F4C8} Views Report"],["\u25C0 Back","\u23ED Next \u25B6"]],
 [["\u2699 Settings","\u{1F4F1} Mini App"],["\u{1F5D1} Delete Last","\u274C Cancel"],["\u25C0 Back"]]];
const ACTIONS={"Make Short Now":"make_short","Self-Repair Now":"self_repair","Pause Schedule":"pause","Resume Schedule":"resume"};
export default { async fetch(req,env){
  if(req.method!=="POST") return new Response("ClipForge bot alive");
  if(env.WEBHOOK_SECRET && req.headers.get("X-Telegram-Bot-Api-Secret-Token")!==env.WEBHOOK_SECRET) return new Response("forbidden",{status:403}); const u=await req.json().catch(()=>({})); const msg=u.message||{}; const text=msg.text||""; const chat=msg.chat&&msg.chat.id;
  if(!chat) return new Response("ok"); if(env.TELEGRAM_CHAT_ID && String(chat)!==String(env.TELEGRAM_CHAT_ID)) return new Response("forbidden",{status:403}); let page=0; const pm=text.match(/\[(\d)\]/); if(pm) page=+pm[1];
  if(text.includes("Next")) page=Math.min(page+1,PAGES.length-1);
  else if(text.includes("Back")) page=Math.max(page-1,0);
  let reply="Menu ready hai, button dabao.";
  for(const k in ACTIONS){ if(text.includes(k)){ reply="Chalu kar diya: "+k;
    if(env.GH_DISPATCH_TOKEN){ await fetch("https://api.github.com/repos/shayanroyxyz/clipforge-shorts/dispatches",{method:"POST",headers:{Authorization:"Bearer "+env.GH_DISPATCH_TOKEN,Accept:"application/vnd.github+json","User-Agent":"clipforge"},body:JSON.stringify({event_type:ACTIONS[k]})}).catch(()=>{}); }
    else reply=k+" note kar liya, dispatch token lagte hi chalega."; } }
  await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({chat_id:chat,text:reply,reply_markup:{keyboard:PAGES[page].map(r=>r.map(t=>({text:(t.includes("Next")||t.includes("Back"))?t+" ["+page+"]":t}))),resize_keyboard:true,is_persistent:false,input_field_placeholder:"Button dabao ya likho..."}})});
  return new Response("ok");
}};