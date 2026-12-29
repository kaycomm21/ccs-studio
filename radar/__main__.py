"""실행 진입점: python -m radar <명령> (실제 구현은 radar/services/)."""
from __future__ import annotations

import argparse
import json

from .services.content_svc import cmd_autopackage, cmd_bids, cmd_blog, cmd_gtrends, cmd_kids, cmd_package, cmd_proposals
from .services.daily_svc import (
    cmd_add_channel, cmd_daily, cmd_demo, cmd_enrich, cmd_export, cmd_localize, cmd_prune, cmd_search,
)
from .services.report_svc import cmd_alert, cmd_calibrate, cmd_quota_plan, cmd_weekly, quota_plan
from .services.verdict_svc import VALID, cmd_verdict, cmd_verdict_from_issue


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="radar")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("daily"); s.add_argument("--fixture", action="store_true"); s.add_argument("--date"); s.add_argument("--no-export", action="store_true"); s.set_defaults(f=cmd_daily)
    s = sub.add_parser("demo"); s.add_argument("--days", type=int, default=45); s.add_argument("--date"); s.set_defaults(f=cmd_demo)
    s = sub.add_parser("export"); s.add_argument("--date"); s.add_argument("--mode"); s.set_defaults(f=cmd_export)
    s = sub.add_parser("prune"); s.add_argument("--date"); s.add_argument("--vacuum", action="store_true"); s.set_defaults(f=cmd_prune)
    s = sub.add_parser("search"); s.add_argument("--q", required=True); s.add_argument("--fixture", action="store_true"); s.set_defaults(f=cmd_search)

    s = sub.add_parser("verdict")
    for k in ("id", "action"):
        s.add_argument("--" + k, required=True)
    for k in ("issue", "title", "channel", "group", "recipe", "note"):
        s.add_argument("--" + k, default=None)
    s.set_defaults(f=cmd_verdict)
    s = sub.add_parser("verdict-from-issue"); s.add_argument("--number", required=True); s.set_defaults(f=cmd_verdict_from_issue)

    s = sub.add_parser("quota-plan"); s.set_defaults(f=cmd_quota_plan)
    s = sub.add_parser("package"); s.add_argument("--date"); s.set_defaults(f=cmd_package)
    s = sub.add_parser("oauth-init"); s.add_argument("--name", required=True); s.set_defaults(f=lambda a: (__import__("radar.mychannel", fromlist=["x"]).oauth_init(a.name), 0)[1])
    s = sub.add_parser("mychannel"); s.add_argument("--days", type=int, default=28); s.set_defaults(f=lambda a: (print(json.dumps([{k: o[k] for k in ("channel", "views", "revenue", "rpm", "median_video_views")} for o in __import__("radar.mychannel", fromlist=["x"]).run(a.days)], ensure_ascii=False)), 0)[1])
    s = sub.add_parser("add-channel"); s.add_argument("--q", required=True); s.add_argument("--group"); s.add_argument("--out"); s.add_argument("--fixture", action="store_true"); s.add_argument("--no-export", action="store_true"); s.set_defaults(f=cmd_add_channel)
    s = sub.add_parser("gtrends"); s.add_argument("--date"); s.set_defaults(f=cmd_gtrends)
    s = sub.add_parser("blog"); s.add_argument("--number", default=""); s.set_defaults(f=cmd_blog)
    s = sub.add_parser("autopackage"); s.add_argument("--id"); s.add_argument("--max", type=int, default=3); s.set_defaults(f=cmd_autopackage)
    s = sub.add_parser("localize"); s.add_argument("--date"); s.add_argument("--no-export", action="store_true"); s.set_defaults(f=cmd_localize)
    s = sub.add_parser("bids"); s.add_argument("--date"); s.set_defaults(f=cmd_bids)
    s = sub.add_parser("proposals"); s.set_defaults(f=cmd_proposals)
    s = sub.add_parser("kids"); s.add_argument("--number", default=""); s.set_defaults(f=cmd_kids)
    s = sub.add_parser("calibrate"); s.add_argument("--date"); s.add_argument("--out", default=None); s.add_argument("--quiet", action="store_true"); s.set_defaults(f=cmd_calibrate)
    s = sub.add_parser("enrich"); s.add_argument("--date"); s.add_argument("--no-export", action="store_true"); s.set_defaults(f=cmd_enrich)
    s = sub.add_parser("weekly"); s.add_argument("--out", default="weekly.md"); s.set_defaults(f=cmd_weekly)
    s = sub.add_parser("alert"); s.add_argument("--out", default="alert.md"); s.set_defaults(f=cmd_alert)
    a = ap.parse_args(argv)
    return a.f(a)


__all__ = ["main", "quota_plan", "VALID"]

if __name__ == "__main__":
    raise SystemExit(main())
