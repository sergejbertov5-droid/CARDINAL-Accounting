/* CARDINAL Accounting: local educational preflight. No external I/O. */
(() => {
'use strict';
const NS='urn:cardinal:training:preflight', MAX_BYTES=1024*1024, MAX_ROWS=500;
const FIELDS=['Kind','KBK','KVR','KFO','KOSGU','Amount'];
const RULES=Object.freeze({
  '1.0':Object.freeze({salary:['901','A','991'],service:['902','B','992']}),
  '1.1':Object.freeze({salary:['901','A','991'],service:['903','B','993']})
});
// All combinations are invented for the educational namespace. They are NOT legal budget codes.
const NAMES={Kind:'Вид операции',KBK:'КБК (учебный)',KVR:'КВР (учебный)',KFO:'КФО (условный)',KOSGU:'КОСГУ (учебный)',Amount:'Сумма'};
const AMOUNT=/^[0-9]{1,12}(?:\.[0-9]{1,2})?$/;
const CODE=/^[0-9]{3}$/, KBK=/^[0-9]{20}$/, ID=/^[A-Za-z0-9_-]{1,40}$/, KFO=/^[A-Z]$/, KIND=/^[a-z][a-z0-9_-]{0,31}$/;
const versionText=v=>`CARDINAL training profile ${v}`;
const getAmount=s=>AMOUNT.test(s)?BigInt(s.split('.')[0])*100n+BigInt((s.split('.')[1]||'').padEnd(2,'0')):null;
const amountText=n=>`${n/100n}.${String(n%100n).padStart(2,'0')}`;
const hasMixedText=n=>Array.from(n.childNodes).some(c=>c.nodeType===3||c.nodeType===4?c.nodeValue.trim()!=='':false);
const attrs=n=>Array.from(n.attributes).filter(a=>a.namespaceURI!=='http://www.w3.org/2000/xmlns/').map(a=>a.namespaceURI?'#foreign:'+a.name:a.localName);
const nameIs=(n,name)=>n&&n.localName===name&&n.namespaceURI===NS;
function preflight(text, selected){
  const issues=[]; let rows=0, computedTotal=null, declaredTotal=null, declaredVersion=null;
  const add=(level,path,code,message,expected='',actual='')=>issues.push({level,path,code,message,expected,actual,ruleSource:versionText(selected)});
  const finish=()=>({profile:selected,declaredVersion,rows,computedTotal,declaredTotal,issues,counts:{error:issues.filter(x=>x.level==='error').length,unknown:issues.filter(x=>x.level==='unknown').length},status:issues.some(x=>x.level==='error')?'invalid':issues.some(x=>x.level==='unknown')?'unconfirmed':'valid',disclaimer:'Только вымышленные форматы и коды: это не проверка действующих правил 1С, ЕБП, Парус или Федерального казначейства.'});
  if(!Object.prototype.hasOwnProperty.call(RULES,selected)){add('error','/','PROFILE','Выберите поддерживаемую учебную версию.','1.0 или 1.1');return finish();}
  if(typeof text!=='string'||new TextEncoder().encode(text).length>MAX_BYTES){add('error','/','SIZE','Файл превышает лимит или не является текстом.','До 1 МБ UTF-8');return finish();}
  if(/<!DOCTYPE|<!ENTITY/i.test(text)){add('error','/','UNSAFE_XML','DOCTYPE/ENTITY запрещены. Файл не разбирался.');return finish();}
  if(/<\?(?!xml(?:\s|\?))/i.test(text)){add('error','/','UNSAFE_PI','Инструкции обработки запрещены. Файл не разбирался.');return finish();}
  let doc;
  try{doc=new DOMParser().parseFromString(text,'application/xml');}catch(e){add('error','/','XML','Не удалось разобрать XML.');return finish();}
  if(doc.getElementsByTagNameNS('*','parsererror').length){add('error','/','XML','XML повреждён или имеет неподдерживаемый синтаксис.');return finish();}
  const root=doc.documentElement;
  if(!nameIs(root,'Batch')){add('error','/','FOREIGN_SCHEMA','Чужая структура/namespace. Этот пилот не проверяет неизвестные и реальные XML.','Batch, '+NS);return finish();}
  const rawVersion=root.getAttribute('version'),rawTotal=root.getAttribute('total');
  declaredVersion=Object.prototype.hasOwnProperty.call(RULES,rawVersion)?rawVersion:null;declaredTotal=getAmount(rawTotal||'')!==null?rawTotal:null;
  if(rawVersion!==selected){add('error','/Batch/@version','VERSION','Версия файла и выбранного профиля не совпадают.',selected,declaredVersion||'Неподдерживаемая версия');return finish();}
  const only=(node,list,path)=>{const a=attrs(node);if(a.length!==list.length||a.some(v=>!list.includes(v))||list.some(k=>!node.hasAttribute(k)))add('error',path,'ATTRIBUTES','Набор атрибутов не совпадает с форматом.',list.join(', ')||'Нет атрибутов');};
  only(root,['version','total'],'/Batch');
  if(hasMixedText(root))add('error','/Batch','MIXED','Неожиданный текст между записями.');
  const nodes=Array.from(root.children);rows=nodes.length;
  if(rows<1||rows>MAX_ROWS){add('error','/Batch','ROWS','Число строк выходит за допустимые границы.','1–500');return finish();}
  const ids=new Set();let sum=0n,amountsValid=true;
  for(const [i,row] of nodes.entries()){
    const path=`/Batch/Row[${i+1}]`;
    if(!nameIs(row,'Row')){add('error',path,'ELEMENT','Ожидался учебный элемент Row.');amountsValid=false;continue;}
    only(row,['id'],path);const id=row.getAttribute('id')||'';
    if(!ID.test(id)){add('error',path+'/@id','ID','Некорректный учебный идентификатор.','1–40 символов a-z/A-Z/0-9/_/-');}
    else if(ids.has(id))add('error',path+'/@id','DUPLICATE_ID','Повторяется идентификатор записи.');
    else ids.add(id);
    if(hasMixedText(row))add('error',path,'MIXED','Неожиданный текст между полями.');
    const children=Array.from(row.children);
    if(children.length!==FIELDS.length||children.some((e,j)=>!nameIs(e,FIELDS[j]))){add('error',path,'FIELDS','Поля, порядок или namespace не совпадают.',FIELDS.join(', '));amountsValid=false;continue;}
    const v={};let simple=true;
    for(const node of children){
      const p=path+'/'+node.localName;
      if(node.children.length||attrs(node).length){add('error',p,'COMPLEX_FIELD','Ожидается простое текстовое поле без атрибутов.');simple=false;}
      v[node.localName]=node.textContent;
    }
    if(!simple){amountsValid=false;continue;}
    const check=(field,re,exp)=>{if(!re.test(v[field])){add('error',path+'/'+field,'FORMAT',`${NAMES[field]} имеет неподдерживаемый формат.`,exp);return false;}return true;};
    const kindOk=check('Kind',KIND,'строчный учебный идентификатор'),kbkOk=check('KBK',KBK,'20 ASCII цифр'),kvrOk=check('KVR',CODE,'3 ASCII цифры'),kfoOk=check('KFO',KFO,'1 ASCII буква A–Z'),kosguOk=check('KOSGU',CODE,'3 ASCII цифры');
    const a=getAmount(v.Amount);if(a===null){add('error',path+'/Amount','AMOUNT','Некорректная сумма.','Неотрицательная десятичная сумма, до 12 цифр и 2 знаков после точки');amountsValid=false;}else sum+=a;
    if(kindOk&&kbkOk&&kvrOk&&kfoOk&&kosguOk){
      const rule=Object.prototype.hasOwnProperty.call(RULES[selected],v.Kind)?RULES[selected][v.Kind]:null;
      if(!rule)add('unknown',path+'/Kind','RULE_UNKNOWN','Для этого учебного вида операции отсутствует проверенное правило.','salary или service');
      else ['KVR','KFO','KOSGU'].forEach((f,j)=>{if(v[f]!==rule[j])add('error',path+'/'+f,'RULE_MISMATCH',`Учебный код ${f} не соответствует виду ${v.Kind}.`,rule[j]+' (учебное правило, не рекомендация к изменению)',v[f]);});
    }
  }
  const total=getAmount(rawTotal||'');if(total===null)add('error','/Batch/@total','TOTAL_FORMAT','Некорректный объявленный итог.','Десятичное число с точкой');
  if(amountsValid){computedTotal=amountText(sum);if(total!==null&&total!==sum)add('error','/Batch/@total','TOTAL_MISMATCH','Объявленный итог не совпадает с суммой строк.',computedTotal,declaredTotal); }
  return finish();
}
const sample=(v='1.0',variant='valid')=>`<?xml version="1.0" encoding="UTF-8"?>\n<Batch xmlns="${NS}" version="${v}" total="125.50">\n<Row id="T-001"><Kind>salary</Kind><KBK>00000000000000000001</KBK><KVR>${variant==='error'?'999':'901'}</KVR><KFO>A</KFO><KOSGU>991</KOSGU><Amount>100.00</Amount></Row>\n<Row id="T-002"><Kind>${variant==='unknown'?'unknown':'service'}</Kind><KBK>00000000000000000002</KBK><KVR>${v==='1.1'?'903':'902'}</KVR><KFO>B</KFO><KOSGU>${v==='1.1'?'993':'992'}</KOSGU><Amount>25.50</Amount></Row>\n</Batch>`;
window.CardinalPreflight=Object.freeze({preflight,sample});
const $=id=>document.getElementById(id);
let ticket=0,last=null; const clear=()=>{ticket++;last=null;$('pfResult').hidden=true;$('pfAlert').textContent='';$('pfDownload').disabled=true;};
function show(r, source){last=r;$('pfResult').hidden=false;$('pfDownload').disabled=false;$('pfTitle').textContent={valid:'Учебный контроль пройден',invalid:'Найдены ошибки — не подтверждено',unconfirmed:'Есть непроверенные правила'}[r.status];$('pfTitle').dataset.status=r.status;$('pfSummary').textContent=`${source} · профиль ${r.profile} · строк ${r.rows} · ошибок ${r.counts.error} · непроверенных правил ${r.counts.unknown} · итог ${r.computedTotal??'не вычислен'}`;const tb=$('pfIssues');tb.replaceChildren();if(!r.issues.length){const tr=tb.insertRow();tr.insertCell().textContent='Нет несоответствий в пределах учебного профиля.';return;}for(const x of r.issues){const tr=tb.insertRow();[x.level==='error'?'Ошибка':'Неизвестно',x.path,x.message,x.actual||'—',x.expected||'—',x.ruleSource].forEach((t,i)=>{const td=tr.insertCell();td.textContent=t;td.dataset.label=['Статус','Поле','Причина','Получено','Ожидание','Правило'][i];});}}
$('pfVersion').addEventListener('change',clear);
for(const v of ['valid','error','unknown'])$('pf'+v).onclick=()=>{clear();const p=$('pfVersion').value;show(preflight(sample(p,v),p),'Синтетический пример');};
$('pfFile').onchange=async e=>{const f=e.target.files[0];clear();e.target.value='';if(!f)return;const t=ticket,p=$('pfVersion').value;if(f.size>MAX_BYTES){$('pfAlert').textContent='Лимит 1 МБ. Файл не читался.';return;}try{const bytes=await f.arrayBuffer();if(t!==ticket)return;const s=new TextDecoder('utf-8',{fatal:true}).decode(bytes);show(preflight(s,p),'Локальный файл');}catch(e){if(t===ticket)$('pfAlert').textContent='Файл не является корректным UTF-8 или не может быть прочитан.';}};
$('pfDownload').onclick=()=>{if(!last)return;const blob=new Blob([JSON.stringify(last,null,2)],{type:'application/json'}),u=URL.createObjectURL(blob),a=document.createElement('a');a.href=u;a.download='CARDINAL-Preflight-Report.json';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),1000);};
$('pfReset').onclick=()=>{clear();$('pfFile').value='';};
})();
