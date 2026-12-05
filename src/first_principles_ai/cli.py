import argparse, json
from pathlib import Path
from .chunking import chunk_document, recursive_split

def main():
    p=argparse.ArgumentParser(prog='fpai')
    s=p.add_subparsers(dest='command',required=True)
    c=s.add_parser('chunk'); c.add_argument('path',type=Path)
    c.add_argument('--max-chars',type=int,default=900)
    c.add_argument('--overlap-units',type=int,default=1)
    c.add_argument('--min-chars',type=int,default=120)
    c.add_argument('--baseline',action='store_true')
    c.add_argument('--normalize-arabic',action='store_true',
                   help='Apply conservative Unicode normalization before chunking')
    a=p.parse_args(); raw=a.path.read_text(encoding='utf-8')
    if a.baseline: out=[{'index':i,'text':x} for i,x in enumerate(recursive_split(raw,max_chars=a.max_chars))]
    else: out=[x.to_dict() for x in chunk_document(raw,document_id=a.path.name,max_chars=a.max_chars,overlap_units=a.overlap_units,min_chars=a.min_chars,normalize_arabic=a.normalize_arabic)]
    print(json.dumps(out,ensure_ascii=False,indent=2))

if __name__=='__main__': main()
