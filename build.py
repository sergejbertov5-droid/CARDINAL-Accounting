from pathlib import Path
here=Path(__file__).parent
p=here/'source'/'CARDINAL-Accounting-0.9.html'
s=p.read_text(encoding='utf-8')
assert s.count('</main><script>')==1
s=s.replace('0.9 · Локально','0.9 + XML Preflight · Учебная копия',1)
s=s.replace('<button id=single>Остатки за день</button></nav>','<button id=single>Остатки за день</button><button id=pfNav>Проверка XML</button></nav>',1)
s=s.replace('</main><script>',(here/'preflight-panel.html').read_text()+'</main><script>',1)
# Preserve original functionality. Routing hides the new panel before using any original mode.
routing="""
(function(){const originalMode=mode;const showOld=(k)=>{document.getElementById('preflight').hidden=true;document.getElementById('pfNav').setAttribute('aria-pressed','false');originalMode(k);};for(const k of ['learn','single','work'])document.getElementById(k).onclick=()=>showOld(k);document.getElementById('pfNav').onclick=()=>{clearBatch();++epoch;document.getElementById('day').hidden=true;document.getElementById('batch').hidden=true;for(const k of ['learn','single','work'])document.getElementById(k).setAttribute('aria-pressed','false');document.getElementById('pfNav').setAttribute('aria-pressed','true');document.getElementById('preflight').hidden=false;};})();
"""
s=s.replace('</script></html>',routing+'</script><script>'+ (here/'preflight.js').read_text()+'</script></html>')
assert 'CardinalPreflight=' in s and 'id="preflight"' in s and 'id=pfNav' in s
(here/'CARDINAL-Accounting-0.9-preflight.html').write_text(s,encoding='utf-8')
