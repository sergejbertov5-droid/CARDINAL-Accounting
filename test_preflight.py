"""Synthetic tests only, actual local HTML UI + independent lxml XSD structural tests."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from lxml import etree
import hashlib,json,time,statistics,os
P=Path(__file__).resolve().parent
APP=P/'CARDINAL-Accounting-0.9-preflight.html'
# No DTD resolution, no external content, no network.
parser=etree.XMLParser(resolve_entities=False,no_network=True,load_dtd=False,recover=False,huge_tree=False)
schemes={v:etree.XMLSchema(etree.parse(str(P/f'cardinal-training-{v}.xsd'),parser)) for v in ['1.0','1.1']}
rows=[];ui=[]; errors=[]; request_urls=[]
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'),headless=True)
    ctx=browser.new_context(accept_downloads=True, viewport={'width':1160,'height':820})
    page=ctx.new_page();page.on('pageerror',lambda e: errors.append(str(e)));page.on('request',lambda r:request_urls.append(r.url))
    page.goto(APP.as_uri());page.wait_for_function('typeof window.CardinalPreflight !== "undefined"')
    base=page.evaluate('CardinalPreflight.sample("1.0")'); b11=page.evaluate('CardinalPreflight.sample("1.1")')
    tests=[
      ('valid v1.0',base,'1.0','valid',True,None),('valid v1.1',b11,'1.1','valid',True,None),
      ('mismatched version',b11,'1.0','invalid',False,'VERSION'),('unknown version',base.replace('version="1.0" total','version="9" total'),'1.0','invalid',False,'VERSION'),
      ('wrong kvr',base.replace('<KVR>901</KVR>','<KVR>999</KVR>'),'1.0','invalid',True,'RULE_MISMATCH'),
      ('old profile rule in new',b11.replace('<KVR>903</KVR>','<KVR>902</KVR>'),'1.1','invalid',True,'RULE_MISMATCH'),
      ('unknown kind',base.replace('<Kind>salary</Kind>','<Kind>other</Kind>'),'1.0','unconfirmed',True,'RULE_UNKNOWN'),
      ('bad KBK lexical',base.replace('00000000000000000001','001'),'1.0','invalid',False,'FORMAT'),
      ('bad KFO lexical',base.replace('<KFO>A</KFO>','<KFO>AA</KFO>'),'1.0','invalid',False,'FORMAT'),
      ('bad KOSGU lexical',base.replace('<KOSGU>991</KOSGU>','<KOSGU>xyz</KOSGU>'),'1.0','invalid',False,'FORMAT'),
      ('duplicate id',base.replace('T-002','T-001'),'1.0','invalid',False,'DUPLICATE_ID'),
      ('wrong total',base.replace('total="125.50"','total="125.51"'),'1.0','invalid',True,'TOTAL_MISMATCH'),
      ('wrong total lexical',base.replace('total="125.50"','total="125,50"'),'1.0','invalid',False,'TOTAL_FORMAT'),
      ('negative amount',base.replace('100.00','-100.00'),'1.0','invalid',False,'AMOUNT'),
      ('precision amount',base.replace('100.00','100.001'),'1.0','invalid',False,'AMOUNT'),
      ('unexpected element',base.replace('<KVR>901</KVR>','<NotKVR>901</NotKVR>'),'1.0','invalid',False,'FIELDS'),
      ('duplicate element',base.replace('<KVR>901</KVR>','<KVR>901</KVR><KVR>901</KVR>'),'1.0','invalid',False,'FIELDS'),
      ('wrong field order',base.replace('<KVR>901</KVR><KFO>A</KFO>','<KFO>A</KFO><KVR>901</KVR>'),'1.0','invalid',False,'FIELDS'),
      ('missing attribute',base.replace(' id="T-001"',''),'1.0','invalid',False,'ATTRIBUTES'),
      ('extra attribute',base.replace('id="T-001"','id="T-001" flag="1"'),'1.0','invalid',False,'ATTRIBUTES'),
      ('mixed text',base.replace('<Row id="T-001">','<Row id="T-001">stray'),'1.0','invalid',False,'MIXED'),
      ('nested field',base.replace('<KVR>901</KVR>','<KVR><x>901</x></KVR>'),'1.0','invalid',False,'COMPLEX_FIELD'),
      ('foreign namespace',base.replace('urn:cardinal:training:preflight','urn:foreign'),'1.0','invalid',False,'FOREIGN_SCHEMA'),
      ('malformed',base[:-8],'1.0','invalid',False,'XML'),
      ('DOCTYPE XXE','<!DOCTYPE x [<!ENTITY leak SYSTEM "file:///nonexistent-demo">]>'+base[base.index('<Batch'):],'1.0','invalid',None,'UNSAFE_XML'),
      ('external PI','<?xml-stylesheet type="text/xsl" href="https://example.invalid/a.xsl"?>'+base[base.index('<Batch'):],'1.0','invalid',None,'UNSAFE_PI'),
      ('too large','x'*(1024*1024+1),'1.0','invalid',None,'SIZE')]
    for name,s,v,status,xsd,code in tests:
        got=page.evaluate('([s,v])=>CardinalPreflight.preflight(s,v)',[s,v]); assert got['status']==status,(name,got)
        if code:assert any(i['code']==code for i in got['issues']),(name,got)
        if name=='wrong kvr':assert got['issues'][0]['actual']=='999'
        if name=='unknown version':assert got['declaredVersion'] is None
        if name=='wrong total lexical':assert got['declaredTotal'] is None
        valid=None
        if xsd is not None:
            try:valid=schemes[v].validate(etree.fromstring(s.encode(),parser))
            except etree.XMLSyntaxError:valid=False
            assert valid==xsd,(name,valid,xsd)
        rows.append({'test':name,'browser_status':got['status'],'independent_xsd_valid':valid,'ok':True})
    # 500 rows exact sum, local timing. Cloud measurements are not Mac measurements.
    startrow=base[base.index('<Row'):base.index('</Row>')+6]; many='\n'.join(startrow.replace('T-001',f'T-{i:03d}') for i in range(500)); batch=base[:base.index('<Row')].replace('125.50','50000.00')+many+'\n</Batch>'
    perf=page.evaluate('s=>Array.from({length:10},()=>{let t=performance.now();let r=CardinalPreflight.preflight(s,"1.0");return {ms:performance.now()-t,status:r.status,rows:r.rows,total:r.computedTotal}})',batch)
    assert all(x['status']=='valid' and x['rows']==500 and x['total']=='50000.00' for x in perf)
    assert max(x['ms'] for x in perf)<2000
    rows.append({'test':'500-row max','ok':True,'times_ms':[x['ms'] for x in perf],'max_ms':max(x['ms'] for x in perf)})
    # Real user entry point: legacy modes, new tab + samples + download + file input + privacy.
    page.locator('#go').click(); assert 'Проверка пройдена' in page.locator('#answer').inner_text(); ui.append('original 22 days + 18 accruals pass')
    page.locator('#single').click(); page.locator('#demo').click();page.locator('#run').click();assert page.locator('#result').is_visible();ui.append('original day demo pass')
    page.locator('#pfNav').click();assert page.locator('#preflight').is_visible() and not page.locator('#day').is_visible();ui.append('new tab shows, previous hidden')
    page.locator('#pfvalid').click();assert page.locator('#pfTitle').get_attribute('data-status')=='valid';ui.append('valid sample visibly works')
    page.locator('#pferror').click();assert page.locator('#pfTitle').get_attribute('data-status')=='invalid' and 'KVR' in page.locator('#pfIssues').inner_text();ui.append('error sample visibly points to field')
    page.locator('#pfunknown').click();assert page.locator('#pfTitle').get_attribute('data-status')=='unconfirmed';ui.append('unknown sample not falsely passed')
    with page.expect_download() as di:page.locator('#pfDownload').click()
    report=json.loads(Path(di.value.path()).read_text()); assert report['status']=='unconfirmed' and report['issues'][0]['code']=='RULE_UNKNOWN';ui.append('export JSON verifies')
    path=P/'fixture-original.xml';path.write_text(base)
    original=hashlib.sha256(path.read_bytes()).hexdigest()
    page.locator('#pfFile').set_input_files(str(path));page.wait_for_function('document.querySelector("#pfTitle").dataset.status==="valid"');assert original==hashlib.sha256(path.read_bytes()).hexdigest();ui.append('file upload, SHA unchanged')
    page.locator('#pfVersion').select_option('1.1');assert not page.locator('#pfResult').is_visible() and page.locator('#pfDownload').is_disabled();ui.append('changing version clears prior result')
    page.locator('#pfFile').set_input_files(str(path));page.wait_for_function('document.querySelector("#pfTitle").dataset.status==="invalid"');assert 'Версия' in page.locator('#pfIssues').inner_text();ui.append('mismatch shown in file input')
    page.locator('#pfReset').click();assert not page.locator('#pfResult').is_visible();ui.append('reset hides result')
    page.locator('#work').click();assert page.locator('#upload').is_visible() and not page.locator('#preflight').is_visible();ui.append('original work mode preserved')
    page.locator('#learn').click();assert page.locator('#go').is_visible();ui.append('original learning mode accessible')
    page.locator('#pfNav').click();page.locator('#pferror').click();
    page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1');ui.append('mobile no document horizontal overflow')
    page.screenshot(path=str(P/'preflight-ui.png'),full_page=True)
    external=[u for u in request_urls if u.startswith(('http://','https://'))];assert not external,external
    assert not errors,errors;ui.append('no external requests or JS errors')
    browser.close();path.unlink()
R={'functional_cases':rows,'ui_checks':ui,'functional_passed':len(rows),'ui_passed':len(ui),'independent_xsd_cases':sum(x.get('independent_xsd_valid') is not None for x in rows),'external_requests':external,'js_errors':errors,'environment':'Cloud Chromium, local HTML; not Mac hardware; synthetic only'}
(P/'TEST-RESULTS.json').write_text(json.dumps(R,indent=2,ensure_ascii=False));print(json.dumps({k:v for k,v in R.items() if k not in ('functional_cases','ui_checks')},ensure_ascii=False)); print('500 rows ms:', rows[-1]['times_ms'])
