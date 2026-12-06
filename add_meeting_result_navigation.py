from pathlib import Path
import re, os, math
import pymupdf as fitz
from bs4 import BeautifulSoup

BASE=Path(__file__).resolve().parent / 'meeting minutes'
RENTAL=re.compile(r'\b(?:stvr|strs?|airbnb|vrbo|short[ -]+term|vacation rental)\b',re.I)
DIST=re.compile(r'\b(?:500|five[ -]+hundred|separation|distance|spacing|radius|radii)\b',re.I)

def process_pdf(path):
    doc=fitz.open(path)
    if doc.page_count and 'MEETING RESULTS INDEX' in doc[0].get_text():
        doc.close(); return 'already indexed'
    hits=[]; page_info={}
    for pno in range(doc.page_count):
        page=doc[pno]
        annots=list(page.annots() or [])
        for ann in annots:
            if ann.type[0] in (4,8):
                r=ann.rect & page.rect
                if not r.is_empty: hits.append((pno,fitz.Rect(r)))
        if annots:
            text=page.get_text(); page_info[pno]=(bool(RENTAL.search(text)),bool(DIST.search(text)))
    if not hits:
        doc.close(); return 'no annotations'
    hits.sort(key=lambda h:(h[0],round(h[1].y0/5),h[1].x0))
    grouped={}
    for pno,rect in hits: grouped.setdefault(pno,[]).append(rect)
    order=sorted(grouped,key=lambda n:(-sum(page_info.get(n,(False,False))),n))
    per_page=27; count=math.ceil(len(order)/per_page)
    for j in range(count): doc.new_page(pno=j,width=612,height=792)
    for j in range(count):
        page=doc[j]
        page.insert_text((40,42),'MEETING RESULTS INDEX',fontsize=20,fontname='hebo',color=(0.1,0.2,0.35))
        page.insert_text((40,61),'Click a page below. Click each highlight to advance to the next result.',fontsize=9)
        page.insert_text((40,75),'Original document page numbers; the last result returns to the first.',fontsize=9)
        for k,pno in enumerate(order[j*per_page:(j+1)*per_page]):
            rental,distance=page_info.get(pno,(False,False))
            tag='STVR / RENTAL + DISTANCE' if rental and distance else 'STVR / RENTAL' if rental else 'KEYWORD'
            label=f'Page {pno+1}   |   {tag}   |   {len(grouped[pno])} highlighted result(s)'
            y=100+k*24
            page.insert_text((42,y),label,fontsize=10,color=(0.7,0.16,0) if rental and distance else (0,0,0))
            page.insert_link({'kind':fitz.LINK_GOTO,'from':fitz.Rect(38,y-12,565,y+6),'page':count+pno,'to':grouped[pno][0].tl})
    for i,(pno,rect) in enumerate(hits):
        next_page,next_rect=hits[(i+1)%len(hits)]
        page=doc[count+pno]
        page.insert_link({'kind':fitz.LINK_GOTO,'from':rect,'page':count+next_page,'to':next_rect.tl})
    tmp=path.with_suffix('.navigation.tmp.pdf')
    doc.save(tmp,garbage=3,deflate=True); doc.close(); os.replace(tmp,path)
    return f'{len(hits)} results, {count} index pages'

def process_html(path):
    soup=BeautifulSoup(path.read_text(encoding='utf-8',errors='replace'),'html.parser')
    if soup.find(id='meeting-results-index'): return 'already indexed'
    marks=soup.find_all('mark')
    if not marks: return 'no highlights'
    for i,mark in enumerate(marks):
        mark['id']=f'meeting-result-{i+1}'
        a=soup.new_tag('a',href=f'#meeting-result-{(i+1)%len(marks)+1}',title='Go to next result')
        mark.wrap(a)
    section=soup.new_tag('section',id='meeting-results-index',style='padding:1em;background:#eef3fa;border:2px solid #314d72;margin:1em;')
    heading=soup.new_tag('h1');heading.string='Meeting results index';section.append(heading)
    note=soup.new_tag('p');note.string='Click a result below, then click each highlight to move to the next result.';section.append(note)
    listing=soup.new_tag('ol')
    for i,mark in enumerate(marks):
        li=soup.new_tag('li');a=soup.new_tag('a',href=f'#meeting-result-{i+1}');a.string=mark.get_text(' ',strip=True)[:150];li.append(a);listing.append(li)
    section.append(listing)
    (soup.body or soup).insert(0,section)
    path.write_text(str(soup),encoding='utf-8')
    return f'{len(marks)} results'

def main():
    for group in ('minutes','packets'):
        folder=BASE/f'search_{group}'/'highlighted_pdfs'
        for path in sorted(folder.iterdir()):
            if path.suffix.lower()=='.pdf': result=process_pdf(path)
            elif path.suffix.lower()=='.html': result=process_html(path)
            else: continue
            print(group,path.name,result,flush=True)

if __name__=='__main__': main()
