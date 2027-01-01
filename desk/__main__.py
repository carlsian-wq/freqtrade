"""Command line entry point for the desk brain: python -m desk <command>."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from .agent_health import AgentHealth, apply_profile
from .agent_runner import AgentRunner
from .backtest import BacktestError, apply_variant, run_backtest
from .config import DeskConfig
from .ft_api import FreqtradeAPI
from .journal import DecisionJournal, JournalError, new_cycle_id
from .orchestrator import CYCLE_LOCK_STALE_SEC, Orchestrator
from .report import format_brief, latest_cycle
from .schedule import match_scan, upcoming_events
from .watchlist import DEFAULT_WATCHLIST, load_watchlist

DEFAULT_PAIRS = ["BTC/USDC:USDC", "ETH/USDC:USDC", "SOL/USDC:USDC"]
CYCLE_RETRY_SEC = 60
# The task ticks at :55; wait for the hourly close instead of scanning early.
PRE_CLOSE_WAIT_SEC = 450


def _api(config: DeskConfig) -> FreqtradeAPI:
    return FreqtradeAPI(config.ft_api_url, config.ft_api_user, config.ft_api_password)


def _orchestrator(config: DeskConfig) -> Orchestrator:
    return Orchestrator(
        config=config,
        journal=DecisionJournal(config.journal_path),
        runner=AgentRunner(
            config.opencode_bin,
            timeout=config.agent_timeout_sec,
            archive_sessions=config.archive_agent_sessions,
        ),
        api=_api(config),
    )


def _cycle_locked(config: DeskConfig) -> bool:
    """True when a live cycle holds the lock (a stale lock does not count)."""
    lock = Path(config.journal_path).parent / "cycle.lock"
    try:
        return lock.exists() and (time.time() - lock.stat().st_mtime) < CYCLE_LOCK_STALE_SEC
    except OSError:
        return False


def _wait_for_lock(config: DeskConfig, sleep=time.sleep) -> bool:
    """Wait while a live cycle holds the lock and the scan window stays open.

    A long previous cycle can overlap the first minutes of the next window;
    waiting here is what keeps the window from being silently lost.
    Returns True when the cycle can proceed, False when the window closed.
    """
    while _cycle_locked(config):
        if match_scan(datetime.now(timezone.utc)) is None:
            return False
        sleep(CYCLE_RETRY_SEC)
    return True


def _seconds_until_hourly(now: datetime) -> float | None:
    """Seconds to the next hourly close when the tick is a few minutes early."""
    upcoming = next(
        (e for e in upcoming_events(now, days=0, hourly=True) if e.label == "hourly"),
        None,
    )
    if upcoming is None:
        return None
    delta = (upcoming.when_utc - now).total_seconds()
    return delta if 0 < delta <= PRE_CLOSE_WAIT_SEC else None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="desk", description="AI perpetuals desk brain")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("ping", help="check the Freqtrade REST API")

    scan = sub.add_parser("scan", help="run the scout over the whitelist")
    scan.add_argument("--pairs", nargs="+", default=None)
    scan.add_argument("--watchlist", action="store_true", help="scan every pair in the watchlist file")
    scan.add_argument(
        "--watchlist-file",
        default=None,
        help=f"watchlist JSON or TXT (default: {DEFAULT_WATCHLIST})",
    )

    cycle = sub.add_parser("cycle", help="scan, review and optionally submit in one run")
    cycle.add_argument("--pairs", nargs="+", default=None)
    cycle.add_argument("--watchlist", action="store_true")
    cycle.add_argument("--watchlist-file", default=None)
    cycle.add_argument("--refresh", action="store_true", help="refresh candles first")
    cycle.add_argument("--submit", action="store_true", help="submit agreed setups")
    cycle.add_argument("--max-candidates", type=int, default=6)
    cycle.add_argument("--json", action="store_true", help="raw JSON instead of briefs")

    review = sub.add_parser("review", help="technician, backtester, sentiment and committee")
    review.add_argument("--pair", required=True)
    review.add_argument("--side", choices=["long", "short"], required=True)

    bt = sub.add_parser("backtest", help="backtest a technician setup deterministically")
    bt.add_argument("--setup", default=None, help="technician setup JSON file")
    bt.add_argument("--pair", default=None)
    bt.add_argument("--side", choices=["long", "short"], default=None)
    bt.add_argument("--stop", type=float, default=None, help="stop distance as a fraction")
    bt.add_argument("--entry-low", type=float, default=None)
    bt.add_argument("--entry-high", type=float, default=None)
    bt.add_argument("--target", type=float, default=None)
    bt.add_argument("--timeframe", default="auto", help="5m, 15m, 1h, or auto (escalates for thin archives)")
    bt.add_argument("--fee", type=float, default=0.00045)
    bt.add_argument("--wallet", type=float, default=10000.0)
    bt.add_argument("--timerange", default=None)
    bt.add_argument(
        "--basket",
        type=int,
        default=None,
        help="watchlist pairs pooled into one backtest (1 = setup pair only; default 6)",
    )
    bt.add_argument(
        "--target-r",
        type=float,
        default=None,
        help="experimental: exit at N x stop distance from the zone mid",
    )
    bt.add_argument(
        "--fade",
        action="store_true",
        help="experimental: invert the setup side and mirror the target",
    )
    bt.add_argument("--funding-rate", type=float, default=None, help="constant hourly funding override")

    submit = sub.add_parser("submit", help="risk-check and submit an approved order")
    submit.add_argument("--pair", required=True)
    submit.add_argument("--side", choices=["long", "short"], required=True)
    submit.add_argument("--stop", type=float, required=True, help="stop distance as a fraction, e.g. 0.02")
    submit.add_argument("--leverage", type=float, default=5.0)
    submit.add_argument("--margin", type=float, default=None)
    submit.add_argument("--dry-run", action="store_true", help="size and journal, but do not submit")

    journal = sub.add_parser(
        "journal",
        help="print recent journal entries, list archives, check or rotate",
    )
    journal.add_argument("--limit", type=int, default=20, help="entries to print (0 = all)")
    journal.add_argument(
        "--include-archive",
        action="store_true",
        help="include archived rows in the chronological history",
    )
    journal_sub = journal.add_subparsers(dest="journal_command")
    j_archives = journal_sub.add_parser("archives", help="list archived journal files")
    j_archives.add_argument("--json", action="store_true")
    j_check = journal_sub.add_parser("check", help="validate the active journal and archives")
    j_check.add_argument(
        "--include-archive",
        action="store_true",
        default=argparse.SUPPRESS,
        help="also validate archived files, sequence and date continuity",
    )
    j_check.add_argument("--json", action="store_true")
    j_rotate = journal_sub.add_parser(
        "rotate",
        help="archive completed Pacific days or rows from older rules versions",
    )
    j_rotate.add_argument("--dry-run", action="store_true", help="show the plan without writing")
    j_rotate.add_argument(
        "--reason",
        choices=["threshold", "rules"],
        default="threshold",
        help="threshold (2,500-line day rotation) or rules (older rules versions)",
    )
    j_rotate.add_argument(
        "--force",
        action="store_true",
        help="rotate even when the normal threshold/rules trigger is not met",
    )
    j_rotate.add_argument("--json", action="store_true")

    report = sub.add_parser("report", help="plain-English brief for a review")
    report.add_argument("--file", default=None, help="saved review JSON")
    report.add_argument("--pair", default=None)
    report.add_argument("--side", choices=["long", "short"], default=None)
    report.add_argument(
        "--include-archive",
        action="store_true",
        help="search archived journal rows for the latest cycle too",
    )

    schedule = sub.add_parser("schedule", help="market-anchored scan schedule")
    schedule.add_argument("--check", action="store_true", help="exit 0 when now is a scan window")
    schedule.add_argument("--list", action="store_true", help="show upcoming windows in Pacific time")
    schedule.add_argument("--run", action="store_true", help="run a cycle when now is a scan window")
    schedule.add_argument(
        "--hourly",
        action="store_true",
        help="also treat the hourly candle close (:01) as a window (more-runs experiment)",
    )
    schedule.add_argument("--days", type=int, default=7)
    schedule.add_argument("--submit", action="store_true")
    schedule.add_argument("--refresh", action="store_true")
    schedule.add_argument(
        "--ensure-agents",
        action="store_true",
        help="health-check agent models and swap offline ones before the cycle",
    )

    health = sub.add_parser("agent-check", help="probe desk agent models and swap offline ones")
    health.add_argument("--apply", action="store_true", help="rewrite agent files (default: check only)")
    health.add_argument("--json", action="store_true", help="raw JSON output")
    health.add_argument("--timeout", type=int, default=120, help="per-probe timeout in seconds")
    profiles = health.add_mutually_exclusive_group()
    profiles.add_argument(
        "--subscribed", action="store_true", help="assign every desk agent a Grok Build model"
    )
    profiles.add_argument(
        "--openfree",
        action="store_true",
        help="assign every desk agent an OpenCode free model (pool resets ~00:00 UTC / 16:00 Pacific)",
    )
    profiles.add_argument(
        "--mixmodel",
        action="store_true",
        help="restore each agent's first roster preference (mixed providers)",
    )
    profiles.add_argument(
        "--nvidia",
        action="store_true",
        help="assign every desk agent an NVIDIA NIM free model",
    )
    profiles.add_argument(
        "--google",
        action="store_true",
        help="assign every desk agent a Google free-tier model",
    )

    trig = sub.add_parser(
        "trigger",
        help="deterministic 60s setup trigger -> hotlist (disabled unless DESK_TRIGGER_ENABLED=1)",
    )
    trig.add_argument("--once", action="store_true", help="one pass, then exit")
    trig.add_argument("--interval", type=int, default=60, help="seconds between passes")
    trig.add_argument("--pairs", nargs="+")
    trig.add_argument("--watchlist", action="store_true", help="watch every pair in watchlist.json")

    archive_watch = sub.add_parser(
        "archive-watch",
        help="refresh the 1m archive when a desk trade closes, and again after the forward horizon",
    )
    archive_watch.add_argument("--once", action="store_true", help="one pass, then exit")
    archive_watch.add_argument("--interval", type=int, default=60, help="seconds between passes")
    archive_watch.add_argument(
        "--horizon",
        type=float,
        default=None,
        help="minutes after the close for the forward-path refresh (default 30)",
    )
    archive_watch.add_argument(
        "--settle",
        type=float,
        default=None,
        help="seconds to wait past the close so the exit minute is final (default 75)",
    )
    archive_watch.add_argument(
        "--limit",
        type=int,
        default=100,
        help="most recently closed trades to read from the bot",
    )

    sub.add_parser("status", help="print balance and open trades")
    return parser


def main(argv: list[str] | None = None) -> int:
    # Agent text can contain characters the Windows console codepage cannot
    # encode (e.g. a non-breaking hyphen); never crash on printing.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    config = DeskConfig.from_env()

    if args.command == "ping":
        print(json.dumps(_api(config).ping(), indent=2))
        return 0
    if args.command == "journal":
        journal = DecisionJournal(config.journal_path)
        subcommand = getattr(args, "journal_command", None)
        if subcommand == "archives":
            metas = journal.archives()
            if args.json:
                print(json.dumps(metas, indent=2))
            elif not metas:
                print("No journal archives yet.")
            else:
                for item in metas:
                    print(
                        f"{item['name']}  v{item['version']}  "
                        f"{item['start_date']}..{item['end_date']}  "
                        f"{item['lines']} lines  {item['bytes']} bytes"
                    )
            return 0
        if subcommand == "check":
            result = journal.check(include_archive=bool(args.include_archive))
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                print("Journal check: OK" if result["ok"] else "Journal check: FAILED")
                active_info = result.get("active") or {}
                print(
                    f"Active: {active_info.get('lines', 0)} lines, "
                    f"{active_info.get('bytes', 0)} bytes, "
                    f"versions {active_info.get('versions') or {}} "
                    f"({active_info.get('path')})"
                )
                if args.include_archive:
                    for item in result.get("archives") or []:
                        print(
                            f"Archive {item['name']}: {item['lines']} lines, "
                            f"{item['bytes']} bytes, versions {item.get('versions') or {}}"
                        )
                    if not result.get("archives"):
                        print("Archives: none")
                    totals = result.get("totals") or {}
                    print(
                        f"Total: {totals.get('lines', 0)} lines, "
                        f"versions {totals.get('versions') or {}}"
                    )
                for warning in result.get("warnings") or []:
                    print(f"WARNING: {warning}")
                for error in result.get("errors") or []:
                    print(f"ERROR: {error}", file=sys.stderr)
            return 0 if result["ok"] else 1
        if subcommand == "rotate":
            try:
                result = journal.rotate(
                    dry_run=bool(args.dry_run),
                    reason=args.reason,
                    force=bool(args.force),
                )
            except JournalError as exc:
                print(f"Journal rotation refused: {exc}", file=sys.stderr)
                return 1
            if args.json:
                print(json.dumps(result, indent=2))
            elif result["status"] == "noop":
                print(f"No rotation: {result['message']}")
            else:
                verb = "Would archive" if result["dry_run"] else "Archived"
                for item in result["archives"]:
                    print(
                        f"{verb} {item['name']}: {item['lines']} lines, "
                        f"v{item['version']}, {item['start_date']}..{item['end_date']}"
                    )
                active_info = result["active"]
                print(
                    f"Active journal: {active_info['lines']} lines, "
                    f"{active_info['bytes']} bytes"
                )
                if result.get("rotated"):
                    print(f"Pre-rotation backup: {result['backup']}")
            return 0
        for entry in journal.read(
            limit=args.limit, include_archive=bool(args.include_archive)
        ):
            print(json.dumps(entry, ensure_ascii=True))
        return 0
    if args.command == "status":
        api = _api(config)
        print(json.dumps({"balance": api.balance(), "open_trades": api.open_trades()}, indent=2))
        return 0
    if args.command == "report":
        if args.file:
            review = json.loads(Path(args.file).read_text(encoding="utf-8"))
        elif args.pair and args.side:
            review = _orchestrator(config).review(args.pair, args.side)
            saved = Path(config.journal_path).parent / "last_review.json"
            saved.parent.mkdir(parents=True, exist_ok=True)
            saved.write_text(json.dumps(review, indent=2), encoding="utf-8")
        elif args.pair or args.side:
            print("report needs both --pair and --side, or --file", file=sys.stderr)
            return 2
        else:
            # Default recent reads already span archives. --include-archive
            # searches the full history when the latest review is older.
            review = latest_cycle(
                DecisionJournal(config.journal_path).read(
                    limit=None if args.include_archive else 200,
                    include_archive=bool(args.include_archive),
                )
            )
        if not review:
            print("no review found", file=sys.stderr)
            return 1
        print(format_brief(review))
        return 0
    if args.command == "agent-check":
        profile = (
            "subscribed" if args.subscribed
            else "openfree" if args.openfree
            else "nvidia" if args.nvidia
            else "google" if args.google
            else "mixmodel" if args.mixmodel
            else None
        )
        if profile:
            results = apply_profile(profile, apply=args.apply)
            changed = [item for item in results if item["changed"]]
            if args.apply:
                DecisionJournal(config.journal_path).append(
                    cycle_id=new_cycle_id(),
                    stage="agent_health",
                    status="ok",
                    payload={
                        "profile": profile,
                        "checked": len(results),
                        "applied": True,
                        "swapped": [item["agent"] for item in changed],
                        "offline": [],
                        "agents": [
                            {
                                **item,
                                "action": "swap" if item["changed"] else "keep",
                                "reason": f"profile {profile}",
                            }
                            for item in results
                        ],
                        "probes": {},
                    },
                )
            if args.json:
                print(json.dumps(
                    {"profile": profile, "applied": args.apply, "agents": results},
                    indent=2,
                ))
            else:
                for item in results:
                    mark = (
                        "keep" if not item["changed"]
                        else ("set" if args.apply else "would set")
                    )
                    print(
                        f"{item['agent']}: {mark} "
                        f"({item['current']} -> {item['target'] or 'none'})"
                    )
                suffix = "" if args.apply else " (dry run - add --apply to write)"
                print(f"profile {profile}: {len(changed)} changed{suffix}")
            return 0
        result = AgentHealth(timeout=args.timeout).check(apply=args.apply)
        if args.apply:
            DecisionJournal(config.journal_path).append(
                cycle_id=new_cycle_id(),
                stage="agent_health",
                status="ok" if not result["offline"] else "warning",
                payload=result,
            )
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            for item in result["agents"]:
                suffix = (
                    f" - {str(item['reason'])[:160]}"
                    if item["action"] != "keep"
                    else ""
                )
                print(
                    f"{item['agent']}: {item['action']} "
                    f"({item['current']} -> {item['target'] or 'none'}){suffix}"
                )
            print(
                f"{result['checked']} checked, {len(result['swapped'])} swapped, "
                f"{len(result['offline'])} offline"
            )
        return 0 if not result["offline"] else 1
    if args.command == "schedule":
        now = datetime.now(timezone.utc)
        if args.list or not (args.check or args.run):
            for event in upcoming_events(now, days=args.days, hourly=args.hourly):
                print(f"{event.when_pacific:%Y-%m-%d %H:%M %Z}  {event.description}")
            return 0
        event = match_scan(now, hourly=args.hourly)
        if event is None and args.hourly:
            wait_sec = _seconds_until_hourly(now)
            if wait_sec is not None:
                # The tick landed a few minutes before the hourly close: wait
                # so the scout reads the finished candle, not a forming one.
                print(f"waiting {wait_sec:.0f}s for the hourly candle close")
                time.sleep(wait_sec + 2)
                now = datetime.now(timezone.utc)
                event = match_scan(now, hourly=True)
        if event is None:
            return 1 if args.check else 0
        print(f"scan window: {event.description} at {event.when_pacific:%Y-%m-%d %H:%M %Z}")
        # Journaled in cycle/start so a run is attributable to its window.
        os.environ["DESK_RUN_WINDOW"] = event.label
        if args.check:
            return 0
        if args.ensure_agents:
            # Do not probe agents for a cycle that would immediately be
            # skipped while the previous one still holds the lock.
            if not _wait_for_lock(config):
                print("Scan window closed while another desk cycle was running.")
                return 1
            health = AgentHealth().check(apply=True)
            DecisionJournal(config.journal_path).append(
                cycle_id=new_cycle_id(),
                stage="agent_health",
                status="ok" if not health["offline"] else "warning",
                payload=health,
            )
            print(
                f"Agent check: swapped {health['swapped'] or 'none'}; "
                f"offline {health['offline'] or 'none'}"
            )
        result = _orchestrator(config).cycle(
            load_watchlist(DEFAULT_WATCHLIST),
            submit=args.submit,
            refresh=args.refresh,
        )
        # A skipped cycle is not a finished run: keep retrying while the
        # window is still open (the lock holder may finish within it).
        while (
            result.get("skipped")
            and _wait_for_lock(config)
            and match_scan(datetime.now(timezone.utc)) is not None
        ):
            result = _orchestrator(config).cycle(
                load_watchlist(DEFAULT_WATCHLIST),
                submit=args.submit,
                refresh=args.refresh,
            )
        if result.get("skipped"):
            print(f"Cycle skipped: {result['skipped']}")
            return 1
        print(
            f"Scanned {result['scanned']} pairs. Candidates {result['candidates']}, "
            f"reviewed {result['reviewed']}, agreed {result['agreed']}, "
            f"submitted {result['submitted']}."
        )
        return 0

    if args.command == "backtest":
        setup = json.loads(Path(args.setup).read_text(encoding="utf-8")) if args.setup else {}
        pair = args.pair or setup.get("pair")
        side = args.side or setup.get("side")
        stop = args.stop if args.stop is not None else setup.get("stop_distance")
        if not pair or not side or stop is None:
            print("backtest needs --pair, --side and --stop (or --setup)", file=sys.stderr)
            return 2
        zone = setup.get("entry_zone") or [0.0, 0.0]
        targets = setup.get("targets") or [0.0]
        merged = {
            "pair": pair,
            "side": side,
            "stop_distance": float(stop),
            "entry_zone": [
                args.entry_low if args.entry_low is not None else float(zone[0]),
                args.entry_high if args.entry_high is not None else float(zone[1]),
            ],
            "targets": [args.target if args.target is not None else float(targets[0])],
        }
        merged = apply_variant(merged, target_r=args.target_r, fade=args.fade)
        try:
            result = run_backtest(
                merged,
                timeframe=args.timeframe,
                fee=args.fee,
                wallet=args.wallet,
                timerange=args.timerange,
                funding_rate=args.funding_rate,
                basket=args.basket,
            )
        except BacktestError as exc:
            # A machine-readable failure so the backtester agent can pass the
            # reason through instead of inventing zeroed metrics.
            print(json.dumps({"error": str(exc)}))
            return 1
        print(json.dumps(result, indent=2))
        return 0

    if args.command == "submit" and args.dry_run:
        config = replace(config, submit_orders=False)

    desk = _orchestrator(config)
    if args.command == "scan":
        if args.watchlist:
            path = Path(args.watchlist_file) if args.watchlist_file else DEFAULT_WATCHLIST
            pairs = load_watchlist(path)
        else:
            pairs = args.pairs or DEFAULT_PAIRS
        print(json.dumps(desk.scan(pairs), indent=2))
        return 0
    if args.command == "trigger":
        from .trigger import watch

        pairs = (
            load_watchlist(DEFAULT_WATCHLIST)
            if args.watchlist
            else (args.pairs or DEFAULT_PAIRS)
        )
        fired = watch(_api(config), pairs, interval=args.interval, once=args.once)
        if args.once:
            print(json.dumps(fired, indent=2))
        return 0
    if args.command == "archive-watch":
        from .archive_watch import watch as archive_watch

        archive_watch(
            _api(config),
            interval=args.interval,
            once=args.once,
            settle_sec=args.settle,
            horizon_min=args.horizon,
            limit=args.limit,
        )
        return 0
    if args.command == "cycle":
        if args.watchlist:
            path = Path(args.watchlist_file) if args.watchlist_file else DEFAULT_WATCHLIST
            pairs = load_watchlist(path)
        else:
            pairs = args.pairs or DEFAULT_PAIRS
        result = desk.cycle(
            pairs,
            submit=args.submit,
            refresh=args.refresh,
            max_candidates=args.max_candidates,
        )
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            for index, item in enumerate(result["results"], 1):
                print(f"--- setup {index} of {len(result['results'])} ---")
                print(format_brief(item["review"]))
                action = item.get("action")
                if action:
                    line = f"Order: submitted={action.get('submitted')}"
                    if action.get("reason"):
                        line += f" ({action['reason']})"
                    print(line)
                print()
            print(
                f"Scanned {result['scanned']} pairs. Candidates {result['candidates']}, "
                f"reviewed {result['reviewed']}, agreed {result['agreed']}, "
                f"submitted {result['submitted']}."
            )
            if not result["results"]:
                print("No candidates this run - the scout found nothing worth forcing.")
        return 0
    if args.command == "review":
        print(json.dumps(desk.review(args.pair, args.side), indent=2))
        return 0
    if args.command == "submit":
        print(json.dumps(
            desk.execute(args.pair, args.side, args.stop, args.leverage, args.margin),
            indent=2,
        ))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
