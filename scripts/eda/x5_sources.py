import argparse
import hashlib
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

from coupon import ROOT, require, sha
from prototype_build import load
from x5_pinout import ARCHIVE, ORIGINALS


def provision(platform, target, recover):
    path=platform/"device/module.json"
    require(sha(path)==load(platform/"manifest.json")["files"]["device/module.json"],"profile changed")
    refs=load(path)["sources"]
    require(set(refs)==set(ORIGINALS.values()),"source list changed")
    status={}
    for local,remote in ORIGINALS.items():
        file=target/local
        row=refs[remote]
        url=ARCHIVE+quote(remote)
        require(row["url"]==url and file.parent.resolve()==target.resolve() and not file.is_symlink(),
                ("untrusted source",local))
        if file.exists():
            require(sha(file)==row["sha256"], ("local source differs",local))
            status[local]="matching"
            continue
        require(recover,("missing input",local))
        req=Request(url,headers={"User-Agent":"BeniCAD/1.0 source-check"})
        with urlopen(req,timeout=180) as stream:
            payload=stream.read()
        require(hashlib.sha256(payload).hexdigest()==row["sha256"], ("upstream revision changed",remote))
        target.mkdir(exist_ok=True,parents=True)
        with file.open("xb") as f:
            f.write(payload)
        require(sha(file)==row["sha256"],("restore failed",local))
        status[local]="recovered"
    return status


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("platform",type=Path)
    parser.add_argument("--destination",type=Path,default=ROOT/"reference/official")
    parser.add_argument("--recover",action="store_true")
    a=parser.parse_args()
    result=provision(a.platform,a.destination,a.recover)
    print("RDK inputs",len(result),sum(r=="recovered" for r in result.values()),"restored")
