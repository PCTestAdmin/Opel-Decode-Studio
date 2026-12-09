import argparse
import json
from pathlib import Path
from . import binary, canlog, diagnostics

def read(path, limit, text=False):
    with open(path,"rb") as f:
        data=f.read(limit+1)
    if len(data)>limit:
        raise ValueError(f"{path}: input too large")
    return data.decode("utf-8-sig") if text else data

def main():
    p=argparse.ArgumentParser(description="Opel Decode Studio: offline read-only analysis")
    sub=p.add_subparsers(dest="command",required=True)
    b=sub.add_parser("binary");b.add_argument("file");b.add_argument("--block",type=int,default=4096)
    d=sub.add_parser("diff");d.add_argument("a");d.add_argument("b")
    c=sub.add_parser("can");c.add_argument("log");c.add_argument("--dbc")
    s=sub.add_parser("diag");s.add_argument("log")
    h=sub.add_parser("payload");h.add_argument("hex")
    args=p.parse_args()
    try:
        if args.command=="binary":
            data=read(args.file,binary.LIMIT)
            result=binary.analyze(data,args.block)
            result["strings"]=binary.strings(data)
        elif args.command=="diff":
            result=binary.compare(read(args.a,binary.LIMIT),read(args.b,binary.LIMIT))
        elif args.command=="can":
            frames,errors,total=canlog.parse(read(args.log,canlog.MAX_LOG,True))
            result={**canlog.statistics(frames),"parse_errors":errors,"parse_error_count":total}
            if args.dbc:
                db=canlog.load_dbc(read(args.dbc,2*1024*1024,True))
                result["decoded"]=canlog.decode(frames,db)
        elif args.command=="diag":
            result=diagnostics.analyze_log(read(args.log,canlog.MAX_LOG,True))
        else:
            result=diagnostics.decode(args.hex)
        print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
        return 0
    except Exception as exc:
        p.exit(2,f"Error: {exc}\n")

if __name__=="__main__":
    raise SystemExit(main())
