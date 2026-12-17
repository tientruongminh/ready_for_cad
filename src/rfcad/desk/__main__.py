"""python -m rfcad.desk sample|build|eval|serve"""
import argparse


def main():
    p = argparse.ArgumentParser(prog="python -m rfcad.desk")
    s = p.add_subparsers(dest="do", required=True)
    s.add_parser("sample", help="write the sample data room to out/desk/sample")
    s.add_parser("build", help="read the sample and write out/desk/site")
    s.add_parser("eval", help="ask the test questions for real and keep the answers")
    v = s.add_parser("serve")
    v.add_argument("--host", default="127.0.0.1")
    v.add_argument("--port", type=int, default=8770)
    a = p.parse_args()
    if a.do == "sample":
        from .sample import make
        make("out/desk/sample")
    elif a.do == "build":
        from .room import build, findings
        for pid, r in build("out/desk/sample", "out/desk/site").items():
            found, checks = findings(r)
            print(pid, f"{len(r['docs'])} documents, {checks} checks, {len(found)} findings")
    elif a.do == "eval":
        from .evaluate import run
        print({k: v for k, v in run("out/desk/site").items() if k != "rows"})
    else:
        import uvicorn
        uvicorn.run("rfcad.desk.app:app", host=a.host, port=a.port, proxy_headers=False)


main()
