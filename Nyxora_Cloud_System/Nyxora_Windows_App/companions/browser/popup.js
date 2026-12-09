'use strict';
let tabId=null,enabled=false;
const $=id=>document.getElementById(id);
async function send(message){const result=await chrome.runtime.sendMessage(message);if(result?.error)throw new Error(result.error);return result;}
async function refresh(){try{const [tab]=await chrome.tabs.query({active:true,currentWindow:true});tabId=tab.id;const result=await send({type:'state',tabId});enabled=result.enabled;$('status').textContent=result.agent;let host='This page is not supported';try{host=new URL(result.url).origin;}catch{}$('site').textContent=host;$('toggle').textContent=enabled?'Disable on this tab':'Enable on this tab';$('toggle').disabled=!result.paired;}catch{$('status').textContent='Unable to inspect this tab.';}}
$('pair').onclick=async()=>{try{await send({type:'pair',token:$('token').value});$('token').value='';$('result').textContent='Paired. Choose Enable on this tab to start.';await refresh();}catch(e){$('result').textContent=e.message;}};
$('toggle').onclick=async()=>{try{await send({type:enabled?'disable':'enable',tabId});$('result').textContent=enabled?'Tab monitoring disabled.':'Enabled. Type a fictional sample in a normal text field to test.';await refresh();}catch(e){$('result').textContent=e.message;}};
refresh();
