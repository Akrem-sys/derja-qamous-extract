import sys,os,json,gzip,time,http.client,concurrent.futures
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from parse_entry import parse_entry
part=int(sys.argv[1]); size=int(sys.argv[2]) if len(sys.argv)>2 else 150
slugs=[x.strip() for x in open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'slugs.txt')) if x.strip()]
chunk=slugs[part*size:(part+1)*size]
out=[]
def fetch(slug):
    for attempt in range(4):
        try:
            conn=http.client.HTTPSConnection('derja.tn',timeout=30)
            conn.request('GET','/fr/qamous/'+slug,headers={'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36','Accept-Encoding':'gzip','Accept':'text/html','Connection':'close'})
            r=conn.getresponse(); data=r.read(); st=r.status
            conn.close()
            if st==429:
                time.sleep(5+attempt*10); continue
            if st!=200: return {'slug':slug,'error':'HTTP %s'%st}
            if r.getheader('Content-Encoding')=='gzip': data=gzip.decompress(data)
            rec=parse_entry(data.decode('utf-8','replace'),slug=slug,url='https://derja.tn/fr/qamous/'+slug)
            if rec:
                rec['fetched_at']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
                return rec
            return {'slug':slug,'error':'no article'}
        except Exception as e:
            time.sleep(1+attempt*2)
    return {'slug':slug,'error':'failed'}
with concurrent.futures.ThreadPoolExecutor(4) as ex:
    for rec in ex.map(fetch,chunk):
        out.append(rec)
with open('part_%02d.jsonl'%part,'w',encoding='utf-8') as f:
    for r in out: f.write(json.dumps(r,ensure_ascii=False)+'\n')
print('part',part,'wrote',len(out))
