"""Pick reference entries by article type, evidence, id or text. No networking."""
import json,argparse,re,unicodedata
from pathlib import Path
from collections import Counter

def norm(s):
    return unicodedata.normalize("NFKC",s).strip().casefold()

def main():
    d=json.loads((Path(__file__).resolve().parent.parent/'references/samples.json').read_text(encoding='utf-8-sig'))
    p=argparse.ArgumentParser(description='查询南大研会排版笔记，默认仅显示含内页依据的样本。')
    p.add_argument("terms",nargs="*",help="关键词之间是且。多个条目编号是或。")
    p.add_argument("--cover",action="store_true",help="也允许仅有封面与标题的记录")
    p.add_argument("--category",help="整类筛选，例如 活动回顾")
    p.add_argument("--limit",type=int,default=5)
    p.add_argument("--source",help="W 近期，A 历史，C 校内转载，S 搜狐，E 校内及转载对照")
    p.add_argument("--list",action="store_true",help="列出全部来源和主题计数")
    a=p.parse_args()
    if a.list:
        for g in d["groups"]: print(g["id"],g["label"],g["count"],g["scope"])
        for k,n in Counter(s["category"] for s in d["samples"]).items():print(k,n)
        return
    ids=[norm(q) for q in a.terms if re.fullmatch(r'[awsce]\d{2,3}',norm(q))]
    keys=[norm(q) for q in a.terms if norm(q) not in ids]
    found=0
    for s in d["samples"]:
        if a.source and norm(s["source"])!=norm(a.source):continue
        if a.category and a.category!=s["category"]:continue
        if ids and norm(s["id"]) not in ids:continue
        if s["evidence"].startswith(("仅封面","仅题图")) and not (a.cover or ids):continue
        if not all(q in norm(' '.join(s[k] for k in ("title","category","observation","practice","date","evidence"))) for q in keys):continue
        print(s['id'],s['category'],s['date'],s["title"],"〔"+s['evidence']+"〕")
        print('  观察　'+s['observation']+'\n  排法　'+s['practice'])
        print('  来源　'+s['url'])
        found+=1
        if found>=max(1,a.limit):break
    if not found:print("未找到相符样本。可用 --list 查看现有类别，或用 --cover 查看封面。")

if __name__=="__main__":main()
