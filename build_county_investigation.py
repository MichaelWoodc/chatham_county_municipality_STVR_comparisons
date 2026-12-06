"""Build chronological county PDFs with front-page, multi-term search indexes."""
from pathlib import Path
from collections import defaultdict, Counter
import csv, json, os, re, sys, time, traceback
import pymupdf as fitz

BASE=Path(__file__).resolve().parent
OUT=BASE/'combined_bookmarked_documents'
STATUS=OUT/'county_investigation_status.json'
LOG=OUT/'county_investigation.log'
OUT.mkdir(exist_ok=True)

def status(state,phase,detail=''):
    tmp=STATUS.with_suffix('.tmp')
    tmp.write_text(json.dumps({'state':state,'phase':phase,'detail':detail,'pid':os.getpid(),'updated_local':time.strftime('%Y-%m-%d %H:%M:%S')},indent=2),encoding='utf-8')
    os.replace(tmp,STATUS)

def readcsv(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

# These are search leads, not an assessment of any person's conduct.
patterns={
    'Milton / Tanya': re.compile(r'\b(?:milton|miltion|tanya)\b',re.I),
    'Hodge / Malinda': re.compile(r'\b(?:hodge|malinda)\b',re.I),
    'Ellis / Chester': re.compile(r'\b(?:ellis|chester)\b',re.I),
    'Five-percent cap': re.compile(r'(?<![\d.])(?:5(?:\.0+)?|five)\s*[-\u2010-\u2014]?\s*(?:%|percent\b|per\s+cent\b)',re.I),
    'Motion / vote': re.compile(r'\b(?:motions?|moved|votes?|voted|voting|seconded|abstain(?:ed|s|ing)?)\b',re.I),
    'Disclosure / recusal': re.compile(r'\b(?:disclos(?:e|ed|es|ing|ure|ures)|recus(?:e|ed|es|al|als|ing)|conflicts?\s+of\s+interest|conflicted)\b',re.I),
}
names={'Milton / Tanya','Hodge / Malinda','Ellis / Chester'}
rental={'STR/STVR','Short-term rental','Vacation rental','Airbnb','Vrbo','Home sharing'}
other={'500 or five hundred','Separation or distance'}

def pretty(text,maxlen=155):
    text=re.sub(r'\s+',' ',text).strip()
    return (text[:maxlen-3]+'...') if len(text)>maxlen else text

def safe_pdf_text(s):
    return s.encode('latin-1','replace').decode('latin-1')

def get_context(text,match):
    return text[max(0,match.start()-130):min(len(text),match.end()+130)]

def run_collection(group,log):
    label='minutes' if group=='meeting_minutes' else 'packets'
    source=OUT/('Chatham_meeting_minutes_combined.pdf' if label=='minutes' else 'Chatham_meeting_packets_combined.pdf')
    dest=OUT/('Chatham_minutes_investigation_indexed.pdf' if label=='minutes' else 'Chatham_packets_investigation_indexed.pdf')
    index_path=BASE/'meeting minutes'/('search_'+label)/'rental_mentions.csv'
    contents=readcsv(OUT/(group+'_contents.csv'))
    source_by_name={x['filename']:x for x in contents}
    previous=defaultdict(list)
    for row in readcsv(index_path):
        info=source_by_name.get(row['filename'])
        if info and row['page'].isdigit():
            pg=int(info['combined_start_page'])+int(row['page'])-1
            previous[pg].append({'category':row['category'],'matched_text':row['matched_text'],'context':row['context'],'method':row['method']})
    source_doc=fitz.open(source)
    old_toc=source_doc.get_toc(False)
    page_info={}
    for r in contents:
        for p in range(int(r['combined_start_page']),int(r['combined_start_page'])+int(r['page_count'])):page_info[p]=r
    page_records=[]; match_rows=[]; highlight_specs=defaultdict(list)
    start=time.time()
    for index,page in enumerate(source_doc):
        p=index+1; info=page_info[p]; text=re.sub(r'\s+',' ',page.get_text('text',sort=True)).strip()
        hits=list(previous[p])
        for category,pattern in patterns.items():
            for match in pattern.finditer(text):
                word=match.group();hits.append({'category':category,'matched_text':word,'context':get_context(text,match),'method':'PDF text'})
                highlight_specs[p].append((category,word))
        if not hits:continue
        families=set()
        for hit in hits:
            cat=hit['category']
            if cat in rental:families.add('STVR / rental')
            elif cat in other:families.add('500 / separation')
            elif cat=='Tanya or Milton':families.add('Milton / Tanya')
            else:families.add(cat)
        people=families & names
        relevant=bool(families & {'STVR / rental','500 / separation','Five-percent cap'})
        flag='Person + STVR/cap/distance' if people and relevant else 'Other multiple terms' if len(families)>=2 else 'Single term'
        terms=list(dict.fromkeys(f"{x['category']}: {x['matched_text']}" for x in hits))
        row={'source_date':info['date'],'filename':info['filename'],'source_page':p-int(info['combined_start_page'])+1,'combined_page':p,
             'family_count':len(families),'priority':flag,'families':'; '.join(sorted(families)),'terms':'; '.join(terms),'match_count':len(hits)}
        page_records.append(row)
        for hit in hits:
            match_rows.append({**row,'category':hit['category'],'matched_text':hit['matched_text'],'context':pretty(hit['context'],350),'method':hit['method']})
        if p%200==0:print(label,'scanned',p,'/',len(source_doc),'pages;',len(page_records),'matching pages;',round(time.time()-start),'seconds',flush=True)
    rank=lambda r:(-int(r['family_count']),0 if r['priority']=='Person + STVR/cap/distance' else 1,r['source_date'],r['filename'],int(r['source_page']))
    page_records.sort(key=rank)
    # Each index entry represents one page and lists its terms; all hits on that page are highlighted.
    per_page=29
    number_of_indexes=max(1,(len(page_records)+per_page-1)//per_page)
    result=fitz.open();index_pages=[]
    for index in range(number_of_indexes):
        page=result.new_page(width=612,height=792);index_pages.append(page.number)
        page.insert_text((36,34),safe_pdf_text('CHATHAM COUNTY '+label.upper()+' - INVESTIGATION INDEX'),fontsize=13)
        page.insert_text((36,49),safe_pdf_text(f'Index {index+1} of {number_of_indexes}. Click a row to open its matching page.'),fontsize=8)
        page.insert_text((36,62),safe_pdf_text('Multiple distinct term groups first. Same-page presence does not establish a relationship or conflict.'),fontsize=7)
    result.insert_pdf(source_doc,annots=True,links=True)
    links=0
    for i,row in enumerate(page_records):
        page=result[index_pages[i//per_page]];y=80+(i%per_page)*24
        description=f"{row['source_date']} | source p.{row['source_page']} | {row['family_count']} groups | {row['priority']}"
        keywords=pretty(row['terms'],110)
        page.insert_text((38,y),safe_pdf_text(description),fontsize=8,color=(0,0.15,0.65))
        page.insert_text((48,y+9),safe_pdf_text(keywords),fontsize=6.6)
        page.insert_link({'kind':fitz.LINK_GOTO,'from':fitz.Rect(35,y-9,575,y+13),'page':number_of_indexes+int(row['combined_page'])-1,'to':fitz.Point(0,0)})
        row['indexed_pdf_page']=number_of_indexes+int(row['combined_page']);links+=1
    # Add highlights for the additional people, 5% and governance terms. Existing highlights are preserved.
    added=0
    for p,specs in highlight_specs.items():
        page=result[number_of_indexes+p-1];seen=set()
        for category,term in dict.fromkeys(specs):
            for rect in page.search_for(term):
                key=tuple(round(x,1) for x in rect)
                if key in seen:continue
                # search_for is substring based; require an exact word or percentage match.
                words=[w[4] for w in page.get_text('words',clip=rect+(-3,-2,3,2)) if fitz.Rect(w[:4]).intersects(rect)]
                if category in names and not any(patterns[category].search(w) for w in words):continue
                if category in ('Motion / vote','Disclosure / recusal') and not any(patterns[category].search(w) for w in words) and ' ' not in term:continue
                seen.add(key);ann=page.add_highlight_annot(rect);ann.set_colors(stroke=(0.35,0.8,1) if category in names else (1,0.7,0.2));ann.update();added+=1
        if p%300==0:print(label,'highlighted through page',p,'/',len(source_doc),flush=True)
    # Retain existing document and mention bookmarks; shift them after the front index.
    toc=[[1,'Clickable investigation index',1]]
    for level,title,pno,details in old_toc:
        toc.append([level,title,pno+number_of_indexes if pno>0 else 1])
    result.set_toc(toc)
    tmp=dest.with_suffix('.tmp.pdf');result.save(tmp,garbage=1,deflate=True);result.close();source_doc.close();os.replace(tmp,dest)
    with fitz.open(dest) as verify:
        if len(verify)!=number_of_indexes+len(page_info):raise RuntimeError('Incorrect output page count')
        actual_links=sum(len(verify[i].get_links()) for i in range(number_of_indexes))
        if actual_links!=links:raise RuntimeError(f'Index link verification failed: {actual_links}/{links}')
        print(label,'VERIFIED',len(verify),'pages',links,'clickable index entries',added,'new highlights',flush=True)
    def write(path,rows):
        if not rows:return
        with path.open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    page_lookup={(r['filename'],r['source_page']):r['indexed_pdf_page'] for r in page_records}
    for r in match_rows:r['indexed_pdf_page']=page_lookup[(r['filename'],r['source_page'])]
    write(OUT/(label+'_investigation_page_index.csv'),page_records)
    write(OUT/(label+'_investigation_all_matches.csv'),match_rows)
    return {'documents':len(contents),'source_pages':len(page_info),'index_pages':number_of_indexes,'matching_pages':len(page_records),'matches':len(match_rows),'output':dest.name}

with LOG.open('a',encoding='utf-8',buffering=1) as log:
    sys.stdout=log;sys.stderr=log
    try:
        results={}
        for group in ('meeting_minutes','meeting_packets'):
            status('running','building '+group)
            results[group]=run_collection(group,log)
        status('complete','finished',json.dumps(results))
        print('COUNTY INVESTIGATION COMPLETE',flush=True)
    except Exception:
        traceback.print_exc(file=log);status('failed','error',traceback.format_exc()[-4000:])
        print('COUNTY INVESTIGATION FAILED',flush=True)
