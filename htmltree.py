from html.parser import HTMLParser

VOID={'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}

class Node:
    __slots__=('tag','attrs','children','parent')
    def __init__(self,tag,attrs=None,parent=None):
        self.tag=tag; self.attrs=dict(attrs or []); self.children=[]; self.parent=parent
    def text(self):
        out=[]
        def rec(n):
            for c in n.children:
                if isinstance(c,str): out.append(c)
                elif c.tag not in ('script','style'): rec(c)
        rec(self); return ' '.join(''.join(out).split())
    def findall(self,pred):
        res=[]
        def rec(n):
            for c in n.children:
                if isinstance(c,Node):
                    if pred(c): res.append(c)
                    rec(c)
        rec(self); return res
    def find(self,pred):
        r=self.findall(pred)
        return r[0] if r else None
    def cls(self):
        return self.attrs.get('class','')

class Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root=Node('root'); self.cur=self.root
    def handle_starttag(self,tag,attrs):
        n=Node(tag,attrs,self.cur); self.cur.children.append(n)
        if tag not in VOID: self.cur=n
    def handle_startendtag(self,tag,attrs):
        n=Node(tag,attrs,self.cur); self.cur.children.append(n)
    def handle_endtag(self,tag):
        n=self.cur
        while n is not self.root and n.tag!=tag: n=n.parent
        if n is not self.root: self.cur=n.parent
    def handle_data(self,data):
        self.cur.children.append(data)

def parse(html):
    p=Parser(); p.feed(html); return p.root
