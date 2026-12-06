from pathlib import Path
import csv, re, hashlib, json, sys
from datetime import date
from collections import defaultdict
import pymupdf as fitz

BASE = Path(__file__).resolve().parent
OUT = BASE / 'combined_bookmarked_documents'
OUT.mkdir(exist_ok=True)
TEMP = OUT / '_converted_sources'
TEMP.mkdir(exist_ok=True)
months = {m:i+1 for i,m in enumerate('january february march april may june july august september october november december'.split())}
months.update({'jan':1,'feb':2,'mar':3,'apr':4,'jun':6,'jul':7,'aug':8,'sep':9,'sept':9,'oct':10,'nov':11,'dec':12})

def csvread(path):
    with path.open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for data in iter(lambda:f.read(1024*1024),b''): h.update(data)
    return h.hexdigest()

def pdf_text(path):
    with fitz.open(path) as d:
        return ' '.join(d[0].get_text().split())

def calendar_date(text):
    names='|'.join(sorted(months,key=len,reverse=True))
    m=re.search(r'\b('+names+r')\.?\s+(\d{1,2})\s*,?\s*(20\d{2})\b',text,re.I)
    return date(int(m.group(3)),months[m.group(1).lower()],int(m.group(2))) if m else None

def month_year(text):
    names='|'.join(sorted(months,key=len,reverse=True))
    m=re.search(r'\b('+names+r')\.?\s+(20\d{2})\b',text,re.I)
    return date(int(m.group(2)),months[m.group(1).lower()],1) if m else None

def hba_date(row):
    s=row['title']+' '+row['file']
    vol=re.search(r'\bvol(?:ume)?\.?\s*[,]?\s*(\d+)\s*[,\-]?\s*issue\s*(\d+)\b',s,re.I)
    if vol: return date(2017+int(vol.group(1)),int(vol.group(2)),1),'volume/issue'
    s=re.sub(r'\bMagazine\s+(20\d{2})',r'\1',s,flags=re.I)
    parsed=month_year(s)
    if parsed: return parsed,'title'
    parsed=month_year(pdf_text(HBA/row['file']))
    if parsed: return parsed,'cover'
    raise ValueError('Cannot determine publication date: '+row['file'])

HBA=BASE/'hba_publications'
MEET=BASE/'meeting minutes'
manifest=csvread(MEET/'requested_meeting_documents.csv')
manifest_dates={Path(row['file']).name:date.fromisoformat(row['date']) for row in manifest if row['file']}

def convert_nonpdf(path):
    target=TEMP/(path.stem+'.pdf')
    if path.suffix.lower()=='.docx':
        import subprocess
        from playwright.sync_api import sync_playwright
        clean=TEMP/(path.stem+'_print.html')
        subprocess.run(['pandoc',str(path),'--standalone','--embed-resources','-o',str(clean)],check=True)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='msedge',headless=True)
            page=browser.new_page();page.goto(clean.resolve().as_uri(),wait_until='load',timeout=60000)
            page.pdf(path=str(target),format='Letter',print_background=True,margin={'top':'0.4in','right':'0.4in','bottom':'0.4in','left':'0.4in'})
            browser.close()
    elif path.suffix.lower()=='.html':
        from bs4 import BeautifulSoup
        from playwright.sync_api import sync_playwright
        soup=BeautifulSoup(path.read_text(encoding='utf-8',errors='replace'),'html.parser')
        for e in soup(['script','iframe']): e.decompose()
        clean=TEMP/(path.stem+'_print.html');clean.write_text(str(soup),encoding='utf-8')
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='msedge',headless=True)
            page=browser.new_page(); page.goto(clean.resolve().as_uri(),wait_until='load',timeout=60000)
            page.pdf(path=str(target),format='Letter',print_background=True,margin={'top':'0.4in','right':'0.4in','bottom':'0.4in','left':'0.4in'})
            browser.close()
    else: raise ValueError(path)
    with fitz.open(target) as d:
        if len(d)==0: raise ValueError('Converted document has no pages: '+str(path))
    return target

def build(label,items,index_path,highlight_dir,destination):
    mentions=defaultdict(list)
    for row in csvread(index_path): mentions[row['filename']].append(row)
    combined=fitz.open(); toc=[]; destinations={}; report=[]; total_hits=0; unresolved=[]
    for number,item in enumerate(sorted(items,key=lambda x:(x['date'],x['path'].name)),1):
        path=item['path']; records=mentions.get(path.name,[])
        highlighted=highlight_dir/(path.stem+'_highlighted.pdf')
        source=highlighted if path.suffix.lower()=='.pdf' and highlighted.exists() else path
        if path.suffix.lower() in ('.docx','.html'):
            nonpdf_highlighted=highlight_dir/(path.stem+'_highlighted'+path.suffix)
            source=convert_nonpdf(nonpdf_highlighted if nonpdf_highlighted.exists() else path)
        nonpdf_locations={}
        with fitz.open(source) as doc:
            offset=len(combined); count=len(doc)
            if path.suffix.lower() in ('.docx','.html'):
                seen_nonpdf=defaultdict(int)
                for hit in records:
                    term=hit['matched_text'].strip()
                    candidates=[]
                    for page_index,page in enumerate(doc):
                        words=page.get_text('words')
                        for rect in page.search_for(term):
                            if hit['category']=='Tanya or Milton' and not any(fitz.Rect(w[:4]).intersects(rect) and re.search(r'\b(?:tanya|milton|miltion)\b',w[4],re.I) for w in words): continue
                            candidates.append((page_index+1,rect))
                    ordinal=seen_nonpdf[term.lower()];seen_nonpdf[term.lower()]+=1
                    if ordinal<len(candidates):
                        page_num,rect=candidates[ordinal];nonpdf_locations[id(hit)]=page_num
                        doc[page_num-1].add_highlight_annot(rect)
            combined.insert_pdf(doc,annots=True,links=True)
        display_date=item['date'].strftime('%Y-%m' if label=='hba_publications' else '%Y-%m-%d')
        title=display_date+' | '+item.get('title',path.stem)
        toc.append([1,title,offset+1])
        matched_occurrences=defaultdict(int)
        for hit in records:
            try: page=int(hit['page'])
            except (ValueError,TypeError):
                page=nonpdf_locations.get(id(hit))
                if page is None:
                    unresolved.append({'filename':path.name,'term':hit['matched_text'],'reason':'Could not locate text in converted PDF'})
                    continue
            if not 1<=page<=count:
                unresolved.append({'filename':path.name,'term':hit['matched_text'],'reason':'Page outside source PDF'})
                continue
            desc=re.sub(r'\s+',' ',hit['context']).strip()
            if len(desc)>105: desc=desc[:102]+'...'
            toc.append([2,f"p. {page}: {hit['matched_text'].strip()} | {desc}",offset+page]);total_hits+=1
            # Point the bookmark near the occurrence when the PDF has a text layer.
            key=(page,hit['matched_text'].strip().lower())
            locations=combined[offset+page-1].search_for(hit['matched_text'].strip())
            if hit['category'] in ('500 or five hundred','Tanya or Milton','Separation or distance') and ('500' in hit['matched_text'] or hit['category']!='500 or five hundred'):
                check=(r'(?<![\d,])500(?!\d)' if hit['category']=='500 or five hundred' else r'\b(?:tanya|milton|miltion)\b' if hit['category']=='Tanya or Milton' else r'\b(?:separations?|distances?|spacings?|radius|radii)\b')
                words=combined[offset+page-1].get_text('words')
                locations=[rect for rect in locations if any(fitz.Rect(w[:4]).intersects(rect) and re.search(check,w[4],re.I) for w in words)]
                if hit['category']=='500 or five hundred':
                    def currency(rect):
                        touched=[w for w in words if fitz.Rect(w[:4]).intersects(rect)]
                        if any('$' in w[4] or re.search(r'\bdollars?\b',w[4],re.I) for w in touched): return True
                        return any(abs(w[1]-rect.y0)<4 and ((0<=rect.x0-w[2]<=8 and w[4]=='$') or (0<=w[0]-rect.x1<=12 and re.match(r'dollars?\b',w[4],re.I))) for w in words)
                    locations=[rect for rect in locations if not currency(rect)]
            occurrence=matched_occurrences[key];matched_occurrences[key]+=1
            if occurrence < len(locations):
                rect=locations[occurrence]
                destinations[len(toc)-1]=fitz.Point(max(0,rect.x0-20),max(0,rect.y0-60))
        report.append({'date':display_date,'date_source':item.get('date_source','meeting document'),'filename':path.name,'combined_start_page':offset+1,'page_count':count,'indexed_mentions':len(records),'source_type':path.suffix,'using_highlighted_copy':str(source==highlighted)})
        print(f'{label}: {number}/{len(items)}: {title}; {count} pages; {len(records)} indexed mentions',flush=True)
    combined.set_toc(toc)
    for index,point in destinations.items():
        combined.set_toc_item(index,kind=fitz.LINK_GOTO,pno=toc[index][2],to=point)
    tmp=destination.with_suffix('.tmp.pdf')
    combined.save(tmp,garbage=1,deflate=True)
    combined.close();tmp.replace(destination)
    with fitz.open(destination) as verify:
        if len(verify)!=sum(r['page_count'] for r in report) or len(verify.get_toc())!=len(toc): raise RuntimeError('Combined PDF verification failed')
        print(f'{label}: VERIFIED {len(verify)} pages, {len(toc)} bookmarks ({total_hits} mention bookmarks)',flush=True)
    with (OUT/(label+'_contents.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(report[0]));w.writeheader();w.writerows(report)
    return unresolved

hba=[]
for row in csvread(HBA/'downloads.csv'):
    if row['status']!='downloaded': continue
    day,source=hba_date(row)
    hba.append({'path':HBA/row['file'],'date':day,'date_source':source,'title':row['title']})

minutes=[]
for path in MEET.glob('*Minutes*.pdf'):
    day=manifest_dates.get(path.name) or calendar_date(pdf_text(path))
    if not day: raise ValueError('No date: '+str(path))
    minutes.append({'path':path,'date':day})

packets=[]; seen={}
for path in sorted((MEET/'packets').iterdir()):
    if not path.is_file() or path.suffix.lower() not in ('.pdf','.docx','.html') or 'packet' not in path.name.lower(): continue
    sha=digest(path)
    if sha in seen:
        print('Omitting duplicate copy:',path.name,'same as',seen[sha],flush=True);continue
    seen[sha]=path.name
    day=manifest_dates.get(path.name)
    if not day and path.suffix.lower()=='.pdf': day=calendar_date(pdf_text(path))
    if not day: raise ValueError('No date: '+str(path))
    packets.append({'path':path,'date':day})

issues=[]
issues+=build('meeting_minutes',minutes,MEET/'search_minutes/rental_mentions.csv',MEET/'search_minutes/highlighted_pdfs',OUT/'Chatham_meeting_minutes_combined.pdf')
issues+=build('meeting_packets',packets,MEET/'search_packets/rental_mentions.csv',MEET/'search_packets/highlighted_pdfs',OUT/'Chatham_meeting_packets_combined.pdf')
issues+=build('hba_publications',hba,HBA/'search_index/rental_mentions.csv',HBA/'search_index/highlighted_pdfs',OUT/'HBA_publications_combined.pdf')
(OUT/'unresolved_bookmarks.json').write_text(json.dumps(issues,indent=2),encoding='utf-8')
print('Unresolved mention bookmarks:',len(issues),flush=True)

# Consolidate same-page leads and cross-reference their location in each master PDF.
all_leads=[]
for label,source in [('meeting_minutes',MEET/'search_minutes'),('meeting_packets',MEET/'search_packets'),('hba_publications',HBA/'search_index')]:
    starts={r['filename']:r for r in csvread(OUT/(label+'_contents.csv'))}
    for row in csvread(source/'tanya_milton_cooccurrences.csv'):
        content=starts.get(row['filename']); source_page=row['page']
        combined_page=int(content['combined_start_page'])+int(source_page)-1 if content and source_page.isdigit() else ''
        context=row['other_context']
        distance_500=bool(re.search(r'(?i)(?:500|five[\s-]+hundred)(?:\s*[-\u2010-\u2014]?\s*(?:feet\b|foot\b|ft\b|[\u2019\u2032\x27])|.{0,35}\b(?:radius|distance|separation)\b)',context))
        rental=any(x in row['other_categories'] for x in ('Short-term rental','STR/STVR','Airbnb','Vrbo','Vacation rental'))
        lead={'collection':label,'meeting_or_issue_date':content['date'] if content else '',
              'source_pdf_page':source_page,'combined_pdf_page':combined_page,
              'review_priority':'500-distance context' if distance_500 else 'rental term' if rental else 'other term',**row}
        all_leads.append(lead)
all_leads.sort(key=lambda r:({'500-distance context':0,'rental term':1,'other term':2}[r['review_priority']],r['meeting_or_issue_date'],r['filename'],int(r['source_pdf_page'] or 0)))
if all_leads:
    with (OUT/'Tanya_Milton_same_page_leads.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(all_leads[0]));w.writeheader();w.writerows(all_leads)
print('Same-page/document leads:',len(all_leads),flush=True)
