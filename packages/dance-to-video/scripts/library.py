"""Choreography library of the dance-to-video package. $0, standard library (downloads only after a per-item approval).

  python3 -I $S/library.py add --id <slug> --type stock|wikimedia|self-filmed --platform mixkit|pexels|pixabay|wikimedia|self-filmed \
      (--file-url <file link> | --file <local video>) --url <video page> --license "<license name>" \
      --license-url <license page you read> --license-quote "<quote from the license>" [--credit "…"] \
      --choreo stock-released|folk|own-choreo|licensed --author "…" --duration 22.5 --dancers 1 --styles hiphop,street --energy 1-5 --difficulty 1-5 [--yes]
  python3 -I $S/library.py find [text] [--bpm 128 --tolerance-pct 4] [--styles hiphop] [--dancers 1] \
      [--energy 3-5] [--max-difficulty 3] [--min-length 15] [--max-risk low] [--include-unfinished] [--json]
  python3 -I $S/library.py show <id>
  python3 -I $S/library.py set-tempo <id> --bpm 112 [--start 0.8]   # set the BPM by ear (overrides the estimate from motion)
  python3 -I $S/library.py download <id>              # print source + license + estimated size, make an approval code, exit 3
  python3 -I $S/library.py download <id> --code <code>  # ONLY after the user approves this id — downloads exactly one original video
  then: $PY $S/ingest-library.py <id>               # depth + pose + tempo + preview image, then DELETES the original video

Where things live: metadata + preview images in packages/dance-to-video/library/ (in git); depth/pose videos in
mv/_dance-library/ (gitignored). --library DIR: a test library (meta = DIR, files = DIR/files). Free-license sources
only (the schema blocks TikTok, Instagram, YouTube…). Exit: 0 done · 1 usage / data error · 3 waiting for download
approval.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _paths  # noqa: E402
import _choreo_filter as L  # noqa: E402
import _approved_download as T  # noqa: E402
import _library as lib  # noqa: E402


def _csv(s):
    return [x.strip().lower() for x in (s or "").split(",") if x.strip()]


def _range(s):
    a, _, b = s.partition("-")
    return int(a), int(b or a)


def cmd_add(o, meta, files):
    source = {"kind": o.kind, "platform": o.platform, "url": o.url, "file_url": o.file_url,
             "file": os.path.abspath(o.file) if o.file else None, "license": o.license,
             "license_url": o.license_url, "license_quote": o.license_quote, "credit": o.credit,
             "retrieved": o.retrieved or time.strftime("%Y-%m-%d"), "bytes": o.byte, "choreo": o.choreo,
             "dancer_consent": True if o.consent else None}
    if o.file and not os.path.isfile(o.file):
        raise ValueError(f"file not found: {o.file}")
    entry = lib.make_entry(o.id, source, o.author, o.duration, o.dancers, _csv(o.styles), o.energy, o.difficulty,
                     name=o.name, risk=o.risk, note=o.note or "")
    lib.add(meta, entry)
    print(f"added {entry['id']} ({entry['status']}) · risk {entry['risk'].upper()} ({entry['risk_reason']})")
    return 0


def cmd_find(o, meta, files):
    found = L.find(lib.read(meta), text=o.text, bpm=o.bpm, tolerance_pct=o.tolerance_pct, styles=_csv(o.styles),
               dancers=o.dancers, max_risk=o.max_risk,
               energy=_range(o.energy) if o.energy else None, max_difficulty=o.max_difficulty,
               min_length=o.min_length, include_unfinished=o.include_unfinished)
    if o.json:
        print(json.dumps([{**m, "match_bpm": k} for m, k in found], ensure_ascii=False, indent=1))
        return 0
    if not found:
        print("no matching entries")
        return 0
    for m, k in found:
        tempo = f"{m['bpm'] or 0:g}" + (f" ×{k['factor']:g}→{k['bpm_converted']:g} off {k['offset_pct']:g}% speed "
                                        f"{k['speed']:g}" if k else "")
        ec = m.get("eight_count") or {}
        print(f"{m['id']:28} {tempo:36} {m['duration_s']:5.1f}s {ec.get('n_phrases', '-')}×8 {m['dancers']}p "
              f"E{m['energy']} D{m['difficulty']} {','.join(m['styles']):22} {m['source']['license'][:22]:22} "
              f"{m['risk']}{'' if m.get('status') == 'ready' else '  [' + m.get('status', '') + ']'}")
    return 0


def find_entry(meta, id):
    for m in lib.read(meta):
        if m["id"] == id:
            return m
    raise ValueError(f"no id '{id}'")


def cmd_show(o, meta, files):
    print(json.dumps(find_entry(meta, o.id), ensure_ascii=False, indent=1))
    return 0


def cmd_set_tempo(o, meta, files):
    """A person listening / counting by ear sets the BPM (and the first '1') — overrides the estimate from motion."""
    entry = find_entry(meta, o.id)
    start = o.start if o.start is not None else (entry.get("eight_count") or {}).get("start_s", 0.0)
    previous = {"bpm": entry.get("bpm"), "bpm_source": entry.get("bpm_source")}
    entry.update({"bpm": round(o.bpm, 2), "bpm_source": "manual",
                "eight_count": {**(entry.get("eight_count") or {}), "start_s": start, "source": "manual",
                          "n_phrases": lib.eight_count_from_bpm(o.bpm, entry["duration_s"], start), "before_edit": previous}})
    errors = lib.check(entry)
    if errors:
        raise ValueError("; ".join(errors))
    lib.update(meta, entry)
    print(f"{entry['id']}: BPM {previous['bpm']} ({previous['bpm_source']}) → {entry['bpm']} (manual) · {entry['eight_count']['n_phrases']} eight-counts from {start} s")
    return 0


def cmd_download(o, meta, files):
    entry = find_entry(meta, o.id)
    if entry.get("status") == "ready":
        print(f"{entry['id']}: depth/pose already done (original video deleted per the rules) — not downloading again")
        return 0
    errors = lib.check(entry)
    if errors:
        raise ValueError("invalid entry, not downloading: " + "; ".join(errors))
    if not o.code:
        d = T.request_approval(files, entry)
        n = entry["source"]
        print(f"DOWNLOAD APPROVAL NEEDED — one original video, id {entry['id']}\n"
              f"  page      : {n.get('url') or n.get('file')}\n"
              f"  file      : {n.get('file_url') or n.get('file')}\n"
              f"  license   : {n.get('license')} — read {n.get('license_url')} on {n.get('retrieved')}\n"
              f"  author    : {entry['author']}{' · credit: ' + n['credit'] if n.get('credit') else ''}\n"
              f"  risk      : {entry['risk'].upper()} — {entry.get('risk_reason', '')}\n"
              f"  size      : ~{d['bytes'] / 1e6:.1f} MB ({d['estimate_method']}); stop cap {d['byte_cap'] / 1e6:.0f} MB\n"
              f"  target    : {T.dest_path(files, entry)} (temporary — deleted once depth/pose exist)\n"
              f"  code      : {d['code']} (single use, expires {time.strftime('%H:%M', time.localtime(d['expires']))})")
        if sys.stdin.isatty():
            if input("Type the code to download now (Enter = cancel): ").strip() != d["code"]:
                print("cancelled — nothing downloaded.")
                return 3
            o.code = d["code"]
        else:
            print(f"WAITING FOR APPROVAL: once the user approves this id ⇒ run again with --code {d['code']}")
            return 3
    T.use_code(files, entry, o.code)
    method = T.download_method(entry["source"])
    dest = T.dest_path(files, entry)
    n = T.download(entry, dest, method, T.byte_cap(T.estimate_size(entry)[0]))
    entry["status"] = "pending-processing"
    entry["original"] = {"downloaded_at": time.strftime("%Y-%m-%dT%H:%M"), "bytes": n, "sha256": T.sha256_file(dest),
                  "approved_by": o.approved_by or "user (one-time approval code)"}
    lib.update(meta, entry)
    print(f"downloaded {entry['id']}: {n / 1e6:.1f} MB → {dest}. Next: $PY {os.path.dirname(__file__)}/ingest-library.py "
          f"{entry['id']}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--library", help="test library: meta = DIR, files = DIR/files")
    sub = parser.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("--id", required=True); a.add_argument("--name")
    a.add_argument("--type", dest="kind", required=True, choices=lib.SOURCE_KINDS)
    a.add_argument("--platform", required=True, choices=["mixkit", "pexels", "pixabay", "wikimedia", "self-filmed"])
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument("--file-url"); g.add_argument("--file")
    a.add_argument("--url"); a.add_argument("--license", required=True); a.add_argument("--license-url")
    a.add_argument("--license-quote", help="quote from the license page you read"); a.add_argument("--credit")
    a.add_argument("--retrieved"); a.add_argument("--bytes", dest="byte", type=int)
    a.add_argument("--choreo", required=True, choices=sorted({x for v in lib.CHOREO_RIGHTS.values() for x in v}),
                   help="rights to the dance: stock-released · folk (Commons) · own-choreo / licensed (self-filmed)")
    a.add_argument("--author", required=True); a.add_argument("--styles", required=True)
    a.add_argument("--energy", type=int, required=True); a.add_argument("--difficulty", type=int, required=True)
    a.add_argument("--dancers", type=int, default=1); a.add_argument("--duration", type=float, required=True)
    a.add_argument("--yes", dest="consent", action="store_true", help="self-filmed: the dancer gave WRITTEN consent")
    a.add_argument("--note"); a.add_argument("--risk", choices=lib.RISK_LEVELS, help="can only be raised, never lowered")
    t = sub.add_parser("find")
    t.add_argument("text", nargs="?"); t.add_argument("--bpm", type=float)
    t.add_argument("--tolerance-pct", type=float, default=4.0, help="BPM tolerance in %% (default 4)")
    t.add_argument("--styles"); t.add_argument("--dancers", type=int)
    t.add_argument("--max-risk", choices=lib.RISK_LEVELS); t.add_argument("--energy", help="e.g. 3-5")
    t.add_argument("--max-difficulty", type=int); t.add_argument("--min-length", type=float)
    t.add_argument("--include-unfinished", action="store_true"); t.add_argument("--json", action="store_true")
    x = sub.add_parser("show"); x.add_argument("id")
    sp = sub.add_parser("set-tempo", help="set the BPM by ear (overrides the estimate from motion)")
    sp.add_argument("id"); sp.add_argument("--bpm", type=float, required=True); sp.add_argument("--start", type=float)
    d = sub.add_parser("download", help="one id at a time; there is no batch mode")
    d.add_argument("id"); d.add_argument("--code", help="approval code printed by the run without --code")
    d.add_argument("--approved-by", help="record who approved (e.g. 'reviewer, 2026-11-30')")
    o = parser.parse_args(argv)
    meta, files = _paths.library(o.library)
    try:
        return {"add": cmd_add, "find": cmd_find, "show": cmd_show, "download": cmd_download,
                "set-tempo": cmd_set_tempo}[o.cmd](o, meta, files)
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
