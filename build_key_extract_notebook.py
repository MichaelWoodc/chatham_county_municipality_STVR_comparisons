import nbformat as n

nb=n.v4.new_notebook(cells=[
 n.v4.new_markdown_cell('''# Create smaller STVR keyword excerpts from key PDFs

This notebook preserves all originals in `KEY_PDFS`. It creates separate excerpts in `KEY_PDFS/STVR_excerpts`, retaining pages with STVR-related text plus one neighboring page on each side for context. A CSV index records the original page numbers and matched terms. Search is text based: scanned or poorly extracted pages can be missed, and surrounding pages may still contain unrelated material. Check originals before relying on an excerpt as a complete record. Files above 75 MB are split into independently readable PDF parts.'''),
 n.v4.new_code_cell('''from pathlib import Path
import csv, re, pymupdf

ROOT=Path.cwd()
SOURCE=ROOT / "KEY_PDFS"
DEST=SOURCE / "STVR_excerpts"
DEST.mkdir(exist_ok=True)
TERMS=re.compile(r"\\b(?:stvr|stvrs|str|strs|short[ -]?term(?: vacation)? rentals?|short[ -]?term vacation rental|vacation rentals?)\\b",re.I)
CONTEXT=1
MAX_BYTES=75_000_000
sources=sorted(SOURCE.glob("*.pdf"))
print(f"Scanning {len(sources)} original key PDFs")
'''),
 n.v4.new_code_cell('''index=[]
for src in sources:
    try:
        doc=pymupdf.open(src)
        found={}
        for i,page in enumerate(doc):
            matches=sorted(set(m.group(0).lower() for m in TERMS.finditer(page.get_text())))
            if matches: found[i]=matches
        keep=sorted({p for i in found for p in range(max(0,i-CONTEXT),min(len(doc),i+CONTEXT+1))})
        if not keep:
            index.append([src.name,"", "", "no text matches", ""])
            print(src.name, "no searchable matches; original retained")
            continue
        # Build and save page by page so each part is independently readable.
        groups=[]
        current=[]
        for p in keep:
            current.append(p)
            if len(current)>=25:
                groups.append(current);current=[]
        if current:groups.append(current)
        for number,pages in enumerate(groups,1):
            out=pymupdf.open()
            for p in pages: out.insert_pdf(doc,from_page=p,to_page=p,annots=True)
            name=f"{src.stem}_STVR_part{number:03d}.pdf"
            path=DEST/name
            out.save(path,garbage=4,deflate=True)
            out.close()
            if path.stat().st_size > MAX_BYTES:
                print("Large part requires further splitting:",path.name,path.stat().st_size)
            for p in pages:
                index.append([src.name,p+1,name,"match" if p in found else "context", "; ".join(found.get(p,[]))])
        print(src.name, f"{len(found)} matching pages; {len(keep)} pages retained in {len(groups)} parts")
    except Exception as exc:
        print("ERROR",src.name,type(exc).__name__,str(exc))
        index.append([src.name,"","","error",str(exc)])
with (DEST / "page_index.csv").open("w",newline="",encoding="utf-8-sig") as f:
    w=csv.writer(f);w.writerow(["source_pdf","source_page_1based","excerpt_pdf","reason","matched_terms_or_error"]);w.writerows(index)
print("Index:",DEST / "page_index.csv")
''')],metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python'}})
n.write(nb,'Extract_Key_STVR_PDF_Pages.ipynb')
