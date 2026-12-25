import re, json, sys
from htmltree import parse
from urllib.parse import unquote

def clean(s):
    return ' '.join((s or '').split())

def is_badge(n):
    return n.tag=='span' and 'rounded-full' in n.cls() and 'text-xs' in n.cls()

def sec_by_id(art, hid):
    return art.find(lambda n: n.tag=='section' and n.attrs.get('aria-labelledby')==hid)

def status_of(node):
    for b in node.findall(is_badge):
        t=clean(b.text())
        if 'validation' in t or 'validé' in t.lower() or 'rejet' in t.lower() or 'cours' in t.lower():
            return t
    return None

def parse_entry(html, slug=None, url=None):
    root=parse(html)
    art=root.find(lambda n:n.tag=='article' and n.attrs.get('data-listen-only'))
    if art is None:
        return None
    e={'slug':slug,'url':url}

    # JSON-LD
    ld=art.find(lambda n:n.tag=='script' and n.attrs.get('type')=='application/ld+json')
    if ld:
        try:
            import json as _j
            e['jsonld']=_j.loads(ld.children[0] if isinstance(ld.children[0],str) else ld.text())
        except Exception: pass

    hdr=art.find(lambda n:n.tag=='header')
    if hdr:
        h1=hdr.find(lambda n:n.tag=='h1')
        if h1:
            ar=h1.find(lambda n:n.attrs.get('lang')=='aeb-Arab')
            lat=h1.find(lambda n:n.attrs.get('lang')=='aeb-Latn')
            e['headword_ar']=clean(ar.text()) if ar else None
            e['headword_lat']=clean(lat.text()) if lat else None
        # status badge in header
        badges=[clean(b.text()) for b in hdr.findall(is_badge)]
        e['status_badges']=badges
        # meta line nature · genre
        meta=[]
        for d in hdr.findall(lambda n:n.tag in ('span','div')):
            if 'text-[14px]' in d.cls() and 'text-gris' in d.cls():
                t=clean(d.text())
                if t: meta.append(t)
        e['meta']=meta[0] if meta else None
        # header dl fields (plural, feminine)
        dls={}
        for dl in hdr.findall(lambda n:n.tag=='dl'):
            for div in dl.findall(lambda n:n.tag=='div'):
                dt=div.find(lambda n:n.tag=='dt'); dd=div.find(lambda n:n.tag=='dd')
                if dt and dd:
                    spans=[clean(sp.text()) for sp in dd.findall(lambda n:n.tag=='span') if clean(sp.text())]
                    dls[clean(dt.text())]=spans if spans else clean(dd.text())
        e['header_dl']=dls
        # recording note
        p=hdr.find(lambda n:n.tag=='p' and 'text-gris' in n.cls())
        e['recording_note']=clean(p.text()) if p else None
        # all other text in header that's not h1/dl/badges -> notes? store raw
        e['header_extra']=[clean(x) for x in hdr.findall(lambda n:n.tag=='p' and 'text-gris' not in n.cls())]
        e['header_extra']=[x for x in e['header_extra'] if x]

    # definitions
    sec=sec_by_id(art,'h-def')
    defs=[]
    if sec:
        # each definition block = div containing p[lang=aeb-Arab] + p[lang=aeb-Latn]
        blocks=sec.findall(lambda n:n.tag=='div' and n.find(lambda c:c.tag=='p' and c.attrs.get('lang')=='aeb-Arab') is not None)
        for b in blocks:
            ar=b.find(lambda c:c.tag=='p' and c.attrs.get('lang')=='aeb-Arab')
            lat=b.find(lambda c:c.tag=='p' and c.attrs.get('lang')=='aeb-Latn')
            defs.append({'ar':clean(ar.text()) if ar else None,'lat':clean(lat.text()) if lat else None})
        # notes/lang fr in section not inside blocks?
        notes=[clean(p.text()) for p in sec.findall(lambda n:n.tag=='p' and n.attrs.get('lang') not in ('aeb-Arab','aeb-Latn')) if clean(p.text())]
        e['definition_status']=status_of(sec)
        if notes: e['definition_notes']=notes
    e['definitions']=defs

    # translations
    sec=sec_by_id(art,'h-tr')
    tr={}
    tr_status={}
    if sec:
        for box in sec.findall(lambda n:n.tag=='div' and n.attrs.get('data-langue')):
            lang=box.attrs.get('data-langue')
            items=[]
            for li in box.findall(lambda n:n.tag=='li'):
                spans=[s for s in li.findall(lambda n:n.tag=='span') if clean(s.text())]
                if not spans:
                    t=clean(li.text())
                    if t: items.append(t)
                else:
                    # join primary text and pinyin
                    parts=[]
                    for sp in spans:
                        t=clean(sp.text())
                        if t: parts.append(t)
                    if len(parts)>1:
                        items.append('%s (%s)'%(parts[0],' '.join(parts[1:])))
                    else:
                        items.append(parts[0])
            if items:
                tr.setdefault(lang,[]).extend(items)
            st=status_of(box)
            if st: tr_status.setdefault(lang,set()).add(st)
        e['translation_status']=status_of(sec)
    e['translations']=tr
    if tr_status: e['translations_status']={k:sorted(v) for k,v in tr_status.items()}

    # examples
    sec=sec_by_id(art,'h-ex')
    exs=[]
    if sec:
        # blocks are divs having p lang=aeb-Arab
        for b in sec.findall(lambda n:n.tag=='div' and n.find(lambda c:c.tag=='p' and c.attrs.get('lang')=='aeb-Arab') is not None):
            ps=b.findall(lambda c:c.tag=='p')
            item={}
            for p in ps:
                lang=p.attrs.get('lang','')
                t=clean(p.text())
                if not t: continue
                if lang=='aeb-Arab': item['ar']=t
                elif lang=='aeb-Latn': item['lat']=t
                elif lang=='fr': item['fr']=t
                else: item[lang or 'tr']=t
            st=status_of(b)
            if st: item['status']=st
            exs.append(item)
        e['examples_status']=status_of(sec)
    e['examples']=exs

    # etymology
    sec=sec_by_id(art,'h-ety')
    ety={}
    if sec:
        for div in sec.findall(lambda n:n.tag=='div' and n.find(lambda c:c.tag=='dt') is not None and n.find(lambda c:c.tag=='dd') is not None):
            dt=div.find(lambda n:n.tag=='dt'); dd=div.find(lambda n:n.tag=='dd')
            k=clean(dt.text()); v=clean(dd.text())
            v=v.replace('Voir la famille de mots','').strip()
            if k:
                if k in ety:
                    if isinstance(ety[k],list): ety[k].append(v)
                    else: ety[k]=[ety[k],v]
                else: ety[k]=v
        # note maybe in div with dt Note dd
        st=status_of(sec)
        if st: ety['_status']=st
        # links in section (root family link)
        links=[a.attrs.get('href') for a in sec.findall(lambda n:n.tag=='a' and n.attrs.get('href'))]
        if links: ety['_links']=links
    e['etymology']=ety

    # regional variants section
    sec=sec_by_id(art,'h-var')
    if sec:
        ps=[clean(p.text()) for p in sec.findall(lambda n:n.tag=='p') if clean(p.text())]
        e['regional_variants']={'text':' '.join(ps),'status':status_of(sec)}

    # sector
    sec_p=art.find(lambda n:n.tag=='p' and ('Secteur' in n.text()))
    if sec_p:
        a=sec_p.find(lambda n:n.tag=='a' and 'secteur' in n.attrs.get('href',''))
        e['sector']=clean(a.text()) if a else None
        if a: e['sector_url']=a.attrs.get('href')

    # source
    for p in art.findall(lambda n:n.tag=='p'):
        t=clean(p.text())
        if t.startswith('Source'):
            e['source']=t[len('Source'):].lstrip(' :').strip()
            break

    # map governorate labels
    gov={}
    for g in art.findall(lambda n:n.tag=='g' and n.attrs.get('data-iso')):
        iso=g.attrs.get('data-iso'); label=g.attrs.get('aria-label','')
        label=clean(label)
        # extract governorate name and info
        m=re.match(r'^([^:]+)\s*:\s*(.*)$',label)
        if m:
            name=m.group(1).strip(); rest=m.group(2)
            if 'pas encore d’information' not in rest and "pas encore d'information" not in rest:
                gov[name]=rest
    if gov: e['map_forms']=gov

    # contributors / other sections not captured
    # footer raw extra text? keep html lang? 
    return e

if __name__=='__main__':
    import glob
    for f in sys.argv[1:]:
        e=parse_entry(open(f,encoding='utf-8').read(), slug=f)
        print(json.dumps(e,ensure_ascii=False,indent=1)[:4000])
        print('---')
