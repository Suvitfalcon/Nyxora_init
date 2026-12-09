'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const detector=require('../shared/detector');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');

test('shared engine detects provider tokens without duplicate generic findings',()=>{const result=detector.scan('API_KEY="ghp_'+'N9y8x7o6'.repeat(5)+'"');assert.equal(result.length,1);assert.equal(result[0].rule,'github');});
test('quoted JSON credentials and environment exclusions',()=>{assert.equal(detector.scan('{"api_key":"NyxoraSyntheticValue987654321"}').length,1);for(const text of ['API_KEY = process.env.API_KEY','password="${MY_PASSWORD}"','API_KEY = YOUR_API_KEY'])assert.equal(detector.scan(text).length,0);});
test('redaction never retains matched text and locations are correct',()=>{const text='\nAPI_KEY="NyxoraSyntheticValue987654321"';const match=detector.scan(text)[0];assert.equal(match.line,2);assert.equal(match.column,10);assert(!detector.sanitize(text).includes(match.value));});
test('scan limits enforced',()=>assert.throws(()=>detector.scan('x'.repeat(256001))));
test('companion rule copies match the canonical engine',()=>{for(const name of ['browser','vscode']){const root=path.join(__dirname,'../companions',name);assert.equal(fs.readFileSync(path.join(root,'detector.js'),'utf8'),fs.readFileSync(path.join(__dirname,'../shared/detector.js'),'utf8'));assert.deepEqual(JSON.parse(fs.readFileSync(path.join(root,'rules.json'),'utf8')),detector.rules);}});

function contentHarness(){const listeners={},messages=[],timers=[];let onMessage;
  class Element{constructor(type='text'){this.type=type;this.id='';this.value='API_KEY="NyxoraSyntheticValue987654321"';this.isConnected=true;this.disabled=false;this.readOnly=false;this.style={};this.attrs={};}closest(selector){if(selector==='form')return this.form||null;return this;}getAttribute(name){return this.attrs[name]||null;}attachShadow(){return{append(){}};}setAttribute(){}remove(){} }
  class Input extends Element{}class Textarea extends Element{}
  const document={body:{},documentElement:{append(){}},createElement:()=>new Element(),addEventListener:(type,fn)=>{listeners[type]=fn;}};
  const chrome={runtime:{onMessage:{addListener:fn=>{onMessage=fn;}},sendMessage:async payload=>{messages.push(payload);return payload.type==='canScan'?{ok:true,paused:false}:{ok:true,count:payload.matches.length};}}};
  const context={document,chrome,HTMLElement:Element,HTMLInputElement:Input,HTMLTextAreaElement:Textarea,NyxoraDetector:detector,setTimeout:fn=>{timers.push(fn);return timers.length;},clearTimeout(){}};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../companions/browser/content.js'),'utf8'),context);
  return{Input,Textarea,messages,chrome,activate:()=>onMessage({type:'activate',instance:'test'},null,()=>{}),deactivate:()=>onMessage({type:'deactivate'},null,()=>{}),input:el=>listeners.input({isTrusted:true,target:el}),flush:async()=>{for(const f of timers.splice(0))await f();}};
}
test('browser content is inert before explicit activation',async()=>{const h=contentHarness();h.input(new h.Input());await h.flush();assert.equal(h.messages.length,0);});
test('browser excludes password fields and login forms',async()=>{const h=contentHarness();h.activate();h.input(new h.Input('password'));const login=new h.Input();login.form={querySelector:()=>true};h.input(login);const username=new h.Input();username.attrs.autocomplete='username';h.input(username);await h.flush();assert.equal(h.messages.length,0);});
test('browser scans ordinary fields only while enabled',async()=>{const h=contentHarness();h.activate();h.input(new h.Textarea());await h.flush();assert.equal(h.messages.filter(m=>m.type==='scan').length,1);h.deactivate();h.input(new h.Textarea());await h.flush();assert.equal(h.messages.filter(m=>m.type==='scan').length,1);});
test('browser does not inspect text while dashboard is paused',async()=>{const h=contentHarness();h.activate();h.chrome.runtime.sendMessage=async()=>({ok:true,paused:true});const input=new h.Input();Object.defineProperty(input,'value',{get(){throw new Error('Paused input was read');}});h.input(input);await h.flush();});
