"""Background refresh of the saved meeting/HBA indexes and combined PDFs."""
import ast, json, os, subprocess, sys, time, traceback
from pathlib import Path
import nbformat
import psutil

BASE=Path(__file__).resolve().parent
os.chdir(BASE)
OUT=BASE/'combined_bookmarked_documents'
OUT.mkdir(exist_ok=True)
STATUS=OUT/'background_refresh_status.json'
LOG=OUT/'background_refresh.log'

def status(state, phase, detail=''):
    data={'state':state,'phase':phase,'detail':detail,'updated_local':time.strftime('%Y-%m-%d %H:%M:%S'),'pid':os.getpid()}
    temp=STATUS.with_suffix('.tmp');temp.write_text(json.dumps(data,indent=2),encoding='utf-8');os.replace(temp,STATUS)

with LOG.open('a',encoding='utf-8',buffering=1) as log:
    sys.stdout=log;sys.stderr=log
    try:
        status('running','waiting for earlier refresh')
        if len(sys.argv)>1:
            try:
                old=psutil.Process(int(sys.argv[1]));old.wait(timeout=600)
            except (psutil.NoSuchProcess,psutil.TimeoutExpired): pass
        status('running','refresh HBA index and highlights')
        print('\nStarting background refresh',time.strftime('%Y-%m-%d %H:%M:%S'),flush=True)
        h=nbformat.read(BASE/'Search_HBA_Publications.ipynb',4)
        env={}
        for i in (1,2):exec(compile(h.cells[i].source,f'hba cell {i}','exec'),env)
        rows,_=env['export_results'](include_ocr=True);print('HBA matches',len(rows),flush=True)
        exec(compile(h.cells[7].source,'hba highlights','exec'),env);env['con'].close()
        m=nbformat.read(BASE/'Search_Chatham_Meeting_Documents.ipynb',4)
        def sources(i):
            return [x.args[0].value for x in ast.walk(ast.parse(m.cells[i].source)) if isinstance(x,ast.Call) and isinstance(x.func,ast.Name) and x.func.id=='exec' and x.args and isinstance(x.args[0],ast.Constant)]
        setup,rules,_=sources(2);_,_,highlight,nonpdf=sources(3)
        for group in ('minutes','packets'):
            status('running','refresh '+group+' index and highlights')
            env={'GROUP':group};exec(setup,env);exec(rules,env)
            rows,_=env['export_results'](include_ocr=True);print(group,'matches',len(rows),flush=True)
            exec(highlight,env);exec(nonpdf,env);env['con'].close()
        status('running','rebuild combined bookmarked PDFs')
        result=subprocess.run([sys.executable,'-u',str(BASE/'build_bookmarked_collections.py')],cwd=BASE,stdout=log,stderr=subprocess.STDOUT)
        if result.returncode: raise RuntimeError('Combined document builder exited with code '+str(result.returncode))
        status('complete','finished','Indexes, highlights, combined PDFs and same-page leads refreshed.')
        print('BACKGROUND REFRESH COMPLETE',flush=True)
    except Exception:
        traceback.print_exc(file=log);status('failed','error',traceback.format_exc()[-3000:])
        print('BACKGROUND REFRESH FAILED',flush=True)
