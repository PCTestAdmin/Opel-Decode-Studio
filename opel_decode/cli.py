import argparse
import json
from pathlib import Path
from . import binary, canlog, diagnostics, cluster, coding_database, multibrand
from .api import OpelIPC, models, API_VERSION, analyze_can, analyze_diagnostics
from . import __version__

def read(path, limit, text=False):
    with open(path,"rb") as f:
        data=f.read(limit+1)
    if len(data)>limit:
        raise ValueError(f"{path}: input too large")
    return data.decode("utf-8-sig") if text else data

def main():
    p=argparse.ArgumentParser(description="Opel Decode Studio: offline read-only analysis")
    p.add_argument("--version",action="version",version=__version__+" (SDK "+API_VERSION+")")
    sub=p.add_subparsers(dest="command",required=True)
    b=sub.add_parser("binary");b.add_argument("file");b.add_argument("--block",type=int,default=4096)
    d=sub.add_parser("diff");d.add_argument("a");d.add_argument("b")
    c=sub.add_parser("can");c.add_argument("log");c.add_argument("--dbc")
    s=sub.add_parser("diag");s.add_argument("log")
    h=sub.add_parser("payload");h.add_argument("hex")
    cl=sub.add_parser("cluster-id");cl.add_argument("hex")
    cap=sub.add_parser("cluster-log");cap.add_argument("log");cap.add_argument("--response-id",required=True);cap.add_argument("--interface")
    dump=sub.add_parser("cluster-dump");dump.add_argument("file")
    sub.add_parser("models",help="List Opel model profiles")
    for command in ("ipc-catalog","ipc-xml","ipc-assess"):
        cmd=sub.add_parser(command)
        cmd.add_argument("--profile",choices=coding_database.PROFILES,default="Insignia A UDD")
        if command!="ipc-catalog":
            cmd.add_argument("xml")
        if command=="ipc-assess":
            cmd.add_argument("--identity")
            cmd.add_argument("--rpos")
            cmd.add_argument("--rpos-complete",action="store_true")
            cmd.add_argument("--xml-id",default="")
    args=p.parse_args()
    try:
        if args.command=="models":
            result={"models":models()}
        elif args.command=="ipc-catalog":
            result=OpelIPC(args.profile).catalog()
        elif args.command=="ipc-xml":
            result=OpelIPC(args.profile).inspect_xml(read(args.xml,coding_database.LIMIT))
        elif args.command=="ipc-assess":
            identity=multibrand.loads(read(args.identity,1024*1024)) if args.identity else None
            rpos=read(args.rpos,1024*1024) if args.rpos else None
            result=OpelIPC(args.profile).assess(read(args.xml,coding_database.LIMIT),identity=identity,rpos=rpos,rpos_complete=args.rpos_complete,xml_id=args.xml_id)
        elif args.command=="binary":
            data=read(args.file,binary.LIMIT)
            result=binary.analyze(data,args.block)
            result["strings"]=binary.strings(data)
        elif args.command=="diff":
            result=binary.compare(read(args.a,binary.LIMIT),read(args.b,binary.LIMIT))
        elif args.command=="can":
            result=analyze_can(read(args.log,canlog.MAX_LOG,True),dbc=read(args.dbc,2*1024*1024,True) if args.dbc else None)
        elif args.command=="diag":
            result=analyze_diagnostics(read(args.log,canlog.MAX_LOG,True))
        elif args.command=="cluster-id":
            result=cluster.identity(args.hex)
        elif args.command=="cluster-log":
            result=cluster.capture_identity(read(args.log,canlog.MAX_LOG,True),args.response_id,args.interface)
        elif args.command=="cluster-dump":
            result=cluster.dump_report(read(args.file,binary.LIMIT))
        else:
            result=diagnostics.decode(args.hex)
        print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
        return 0
    except Exception as exc:
        p.exit(2,f"Error: {exc}\n")

if __name__=="__main__":
    raise SystemExit(main())
