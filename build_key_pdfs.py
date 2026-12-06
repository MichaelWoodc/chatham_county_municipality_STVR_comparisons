from pathlib import Path
import pymupdf as fitz, json
root=Path.cwd(); dest=root/'key_pdfs';dest.mkdir(exist_ok=True)
P=root/'meeting minutes'/'search_packets'/'highlighted_pdfs'; M=root/'meeting minutes'/'search_minutes'/'highlighted_pdfs'; H=root/'hba_publications'/'search_index'/'highlighted_pdfs'
items=[
('00_HBA_followup_quiet_work_with_county_staff.pdf',H/'September Magazine 2026_dbbefffae0_highlighted.pdf',[(8,'After vote: 500-foot rule removed and 5 percent cap',1),(9,'HBA says it worked quietly with County Staff',1)]),
('01_HBA_2026_issue_8_STVR_behind_the_scenes.pdf',H/'Savannah HomeBuilder - Volume 9, Issue 8_0e298f2755_highlighted.pdf',[(10,'HBA: behind the scenes with a member; 500-foot concern',1)]),
('02_2026-06-12_packet_STVR_emails_and_500ft.pdf',P/'Meetings529Packet_20261203022503189 (1)_highlighted.pdf',[(50,'Proposed 500-foot separation between rentals',1),(58,'Emma Smith email opposing amendments',1),(61,'Cortney McGuirk email opposing amendments',1),(64,'Chelsea Phillips email opposing amendments',1),(67,'Debbie Hughes email asking for stronger rules',1),(68,'Manuel Ramirez email attachment (image; review visually)',1)]),
('03_2026-09-25_packet_5_percent_and_Elwood_email.pdf',P/'Meetings540Packet_20261203023854332_highlighted.pdf',[(223,'County ordinance proposal and background',0),(224,'Proposed 5 percent cap by district',1),(400,'Ken Elwood email opposing ordinance and cap',1),(401,'Elwood discusses 5 percent cap',1)]),
('04_2026-06-26_packet_repeated_STVR_emails.pdf',P/'Meetings532Packet_20261203022532851_highlighted.pdf',[(36,'Proposed 500-foot separation',1),(44,'Emma Smith email',1),(47,'Cortney McGuirk email',1),(50,'Chelsea Phillips email',1),(53,'Debbie Hughes email',1),(54,'Manuel Ramirez attachment (image; review visually)',1)]),
('05_2026-07-10_packet_repeated_STVR_emails.pdf',P/'Meetings533Packet_2026120302260305_highlighted.pdf',[(31,'Proposed 500-foot separation',1),(39,'Emma Smith email',1),(42,'Cortney McGuirk email',1),(45,'Chelsea Phillips email',1),(48,'Debbie Hughes email',1),(49,'Manuel Ramirez attachment (image; review visually)',1)]),
('06_2019-11-08_packet_county_STVR_staff_email.pdf',P/'Meetings209Packet_20260127075818798_highlighted.pdf',[(17,'Linda Cramer email: developing ordinance and $21,000 request',1),(102,'Host Compliance monitoring contract agenda item',0)]),
('07_2026-09-11_minutes_STVR_separation_and_districts.pdf',M/'Meetings539Minutes_20261203022953263_highlighted.pdf',[(36,'First reading: proposed STVR rules',0),(37,'Staff discussion of distance and neighborhood districts',1),(38,'Enforcement and district discussion',0),(39,'Commissioner questions',0),(40,'Citizen email group and continuing discussion',0)]),
('08_2026-09-25_minutes_STVR_hearing_and_vote.pdf',M/'Meetings540Minutes_20261203025735321_highlighted.pdf',[(68,'Ordinance motion and commissioner discussion',1),(75,'HOA restrictions and county enforcement',0),(77,'Board action and vote',1)]),
('09_2026-07-10_minutes_STVR_moratorium.pdf',M/'Meetings533Minutes_20261203022622894_highlighted.pdf',[(6,'Moratorium motion and discussion',0),(8,'120-day application moratorium text',1),(9,'Discussion and vote',1)]),
]
manifest=[]
for name,src,entries in items:
 if not src.is_file(): raise FileNotFoundError(src)
 doc=fitz.open(src);offset=0
 for pg in doc:
  if 'RESULTS INDEX' in pg.get_text()[:300]: offset+=1
  else: break
 if name.startswith('00_HBA_'):
  for phrase in ('We were able to work in a very quiet manner with County Staff on this issue.', 'Critical was the removal of the proposed 500'):
   for page in doc:
    for rect in page.search_for(phrase):
     ann=page.add_highlight_annot(rect); ann.set_opacity(.5); ann.update()
 index=doc.new_page(pno=0,width=612,height=792)
 index.insert_text((40,42),'KEY INFORMATION INDEX',fontname='hebo',fontsize=19,color=(.1,.2,.35))
 index.insert_text((40,61),'Click an entry to jump to the original document page.',fontsize=10)
 index.insert_text((40,76),'Yellow = especially important to the STVR investigation.',fontsize=9)
 for i,(num,label,important) in enumerate(entries):
  y=105+i*27; entry=f'Original page {num}: {label}'
  index.insert_text((42,y),entry,fontsize=10)
  if important:
   rect=fitz.Rect(40,y-11,min(570,47+fitz.get_text_length(entry,fontsize=10)),y+3)
   ann=index.add_highlight_annot(rect);ann.set_opacity(.45);ann.update()
  index.insert_link({'kind':fitz.LINK_GOTO,'from':fitz.Rect(39,y-12,575,y+5),'page':1+offset+num-1})
 out=dest/name;doc.save(out,garbage=3,deflate=True);doc.close()
 manifest.append({'file':name,'source':str(src.relative_to(root)),'existing_index_pages':offset,'entries':[{'original_page':p,'description':s,'important':bool(i)} for p,s,i in entries]})
 print(name,'prior indexes',offset,flush=True)
(dest/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
lines=['# Key STVR PDFs','','These copies retain their existing highlights and add a first-page index. Yellow entries identify especially important evidence. Page numbers below refer to the original document, before added index pages.','','The 2026-06-12, 2026-06-26, and 2026-07-10 packets repeat the same May correspondence; they are not three separate sets of emails. The Ramirez attachment is image-based and must be read visually.','', 'The earlier HBA article describes work behind the scenes with an unnamed member; the follow-up says the HBA worked quietly with County Staff. Neither identifies who made the county decision.','']
for x in manifest:
 lines += [f"## [{x['file']}]({x['file'].replace(' ', '%20')})"]
 lines += [f"- Original page {e['original_page']}: {e['description']}"+(' **[important]**' if e['important'] else '') for e in x['entries']]
 lines += ['']
(dest/'README.md').write_text('\n'.join(lines),encoding='utf-8')
