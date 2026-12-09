'use strict';
const ENDPOINT='http://127.0.0.1:8765';
let sequence=0;
chrome.storage.local.setAccessLevel({accessLevel:'TRUSTED_CONTEXTS'});
chrome.storage.session.setAccessLevel({accessLevel:'TRUSTED_CONTEXTS'});
async function request(path,body,tokenOverride){const {token}=await chrome.storage.local.get('token');if(!(tokenOverride||token))throw new Error('Pair the extension first.');const r=await fetch(ENDPOINT+'/api/'+path,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+(tokenOverride||token)},body:body===undefined?undefined:JSON.stringify(body),signal:AbortSignal.timeout(4000)});if(!r.ok)throw new Error(r.status===401?'Pairing token rejected. Generate a new token.':'Local agent did not accept the request.');return r.json();}
async function active(tabId){return (await chrome.storage.session.get('tab-'+tabId))['tab-'+tabId];}
async function disable(tabId){await chrome.storage.session.remove('tab-'+tabId);try{await chrome.tabs.sendMessage(tabId,{type:'deactivate'});}catch{}await chrome.action.setBadgeText({tabId,text:''});}
async function handle(message,sender){
  if(sender.id!==chrome.runtime.id)throw new Error('Invalid sender.');
  const trustedPopup=!sender.tab&&sender.url===chrome.runtime.getURL('popup.html');
  if(message.type==='state'&&trustedPopup){const {token}=await chrome.storage.local.get('token');const tab=await chrome.tabs.get(message.tabId);let agent='Not paired';if(token){try{const r=await request('ping');agent=r.paused?'Agent paused or source off':'Agent connected';}catch{agent='Agent disconnected';}}return {paired:!!token,enabled:!!(await active(message.tabId)),agent,url:tab.url||''};}
  if(message.type==='pair'&&trustedPopup){const token=String(message.token||'').trim();if(!/^[A-Za-z0-9_-]{40,80}$/.test(token))throw new Error('Paste a valid dashboard pairing token.');await request('ping',undefined,token);await chrome.storage.local.set({token});await chrome.alarms.create('heartbeat',{periodInMinutes:0.5});return {ok:true};}
  if(message.type==='disable'&&trustedPopup){await disable(message.tabId);return {ok:true};}
  if(message.type==='enable'&&trustedPopup){const tab=await chrome.tabs.get(message.tabId);const url=new URL(tab.url);if(!['http:','https:'].includes(url.protocol)||(['127.0.0.1','localhost'].includes(url.hostname)&&url.port==='8765'))throw new Error('Choose a normal website tab, outside the local dashboard.');const ping=await request('ping');if(ping.paused)throw new Error('Enable the browser source and resume Nyxora first.');const instance=crypto.randomUUID();await chrome.scripting.executeScript({target:{tabId:tab.id},files:['rules.js','detector.js','content.js']});await chrome.storage.session.set({['tab-'+tab.id]:{instance,origin:url.origin}});await chrome.tabs.sendMessage(tab.id,{type:'activate',instance});await chrome.action.setBadgeBackgroundColor({tabId:tab.id,color:'#5a7c36'});await chrome.action.setBadgeText({tabId:tab.id,text:'ON'});return {ok:true};}
  if(message.type==='canScan'&&sender.tab){const record=await active(sender.tab.id);if(!record||record.instance!==message.instance||sender.frameId!==0)return {disabled:true};return request('ping');}
  if(message.type==='scan'&&sender.tab){const stamp=sequence=Math.max(sequence+1,Date.now()*1000);const record=await active(sender.tab.id);if(!record||record.instance!==message.instance||sender.frameId!==0||new URL(sender.url).origin!==record.origin)return {ok:false,disabled:true};const {token}=await chrome.storage.local.get('token');if(!token)throw new Error('Pair first.');if(!Array.isArray(message.matches)||message.matches.length>200||!Number.isInteger(message.field)||message.field<1||message.field>10000)throw new Error('Invalid scan.');const key=await crypto.subtle.importKey('raw',new TextEncoder().encode(token),{name:'HMAC',hash:'SHA-256'},false,['sign']);const findings=[];for(const m of message.matches){if(typeof m.value!=='string'||m.value.length>10000)throw new Error('Invalid match.');const bytes=await crypto.subtle.sign('HMAC',key,new TextEncoder().encode(m.value));findings.push({rule:m.rule,line:m.line,column:m.column,fingerprint:Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('')});}
    return request('ingest',{context:record.instance+':'+message.field,resource:record.origin,findings,sequence:stamp});
  }
  throw new Error('Unsupported request.');
}
chrome.runtime.onMessage.addListener((message,sender,reply)=>{handle(message,sender).then(reply).catch(()=>reply({error:'Unable to complete this action. Check your pairing token, local agent, and source settings.'}));return true;});
chrome.tabs.onRemoved.addListener(tabId=>chrome.storage.session.remove('tab-'+tabId));
chrome.tabs.onUpdated.addListener((tabId,change)=>{if(change.status==='loading')disable(tabId).catch(()=>{});});
chrome.alarms.onAlarm.addListener(alarm=>{if(alarm.name==='heartbeat')request('ping').catch(()=>{});});
