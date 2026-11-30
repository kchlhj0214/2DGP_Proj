"""Generate an offline Git activity report in the repository root."""

import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path
import subprocess
import webbrowser


KST = timezone(timedelta(hours=9))


def run_git(folder, *arguments):
    result = subprocess.run(
        ["git", *arguments], cwd=folder, capture_output=True,
        text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode:
        raise ValueError(result.stderr.strip() or "Git 명령 실행 실패")
    return result.stdout.strip()


def activity(root, revision, as_of):
    rows = run_git(root, "log", "--format=%aI %cI", revision, "--").splitlines()
    counts = Counter()
    time_flags = 0
    for row in rows:
        authored, committed = (datetime.fromisoformat(value).astimezone(KST) for value in row.split())
        if authored.date() > as_of or committed.date() > as_of or abs(committed - authored) >= timedelta(days=1):
            time_flags += 1
        if authored.date() <= as_of:
            counts[authored.date()] += 1

    if not counts:
        raise ValueError("보고서 기준일까지 작성된 커밋이 없습니다.")
    first = min(counts)
    days = []
    for offset in range((as_of - first).days + 1):
        day = first + timedelta(days=offset)
        days.append((day, counts[day]))

    peak_day, peak_count = max(days, key=lambda entry: entry[1])
    active = len(counts)
    total = sum(counts.values())
    return {
        "first": first, "as_of": as_of, "days": days, "total": total,
        "peak_day": peak_day, "peak_count": peak_count, "active": active,
        "active_percent": 100 * active / len(days), "time_flags": time_flags,
        "daily_average": total / len(days), "active_average": total / active,
    }


def display_day(day):
    return f"{day.year}. {day.month}. {day.day}."


def render_report(repository, ref, revision, stats, note):
    days = stats["days"]
    tick = max(1, (stats["peak_count"] + 3) // 4)
    ticks = "".join(f"<li>{tick * index}</li>" for index in range(4, -1, -1))
    bars = []
    label_step = max(1, (len(days) - 1) // 6)
    for index, (day, count) in enumerate(days):
        label = ""
        if index == len(days) - 1 or (index % label_step == 0 and index < len(days) - label_step // 2):
            label = f'<time datetime="{day}">{day:%m-%d}</time>'
        bars.append(
            f'<li class="day" data-date="{day}" data-count="{count}">'
            f'<span class="bar" style="--height:{100 * count / (4 * tick):.4f}%" '
            f'title="{day} · {count}회"><span class="sr-only">{day} {count}회</span></span>{label}</li>'
        )
    note_html = f"<p>{escape(note)}</p>" if note else ""
    flags_class = "clear" if not stats["time_flags"] else "flagged"

    return f"""<!doctype html>
<html lang="ko">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Git 개발 활동 보고서 · {escape(repository)}</title>
<style>
  :root {{ color-scheme: light; color: #141d30; background: #eef2fc; font: 16px/1.5 system-ui, 'Malgun Gothic', sans-serif; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: linear-gradient(125deg, #eaf0ff, #f7f8fc 65%); }}
  main {{ max-width: 74rem; margin: 0 auto; padding: clamp(1rem, 4vw, 3rem); }}
  header {{ display: flex; align-items: end; justify-content: space-between; flex-wrap: wrap; gap: .8rem; margin-bottom: 1.35rem; }}
  h1 {{ font-size: clamp(1.75rem, 4vw, 2.7rem); line-height: 1.18; margin: .3rem 0 .55rem; letter-spacing: -.035em; }}
  h2 {{ font-size: 1.03rem; margin: 0 0 1rem; }}
  .eyebrow {{ margin: 0; color: #284bac; font-size: .72rem; font-weight: 800; letter-spacing: .13em; }}
  .context, footer {{ color: #52637c; font-size: .9rem; }}
  .context {{ margin: 0; }}
  button {{ border: 0; border-radius: .55rem; padding: .65rem 1rem; background: #e7eeff; color: #2449a7; font: inherit; font-weight: 700; cursor: pointer; }}
  dl {{ margin: 0; }}
  .metrics {{ display: grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap: .85rem; margin-bottom: .85rem; }}
  .metrics > div, .panel {{ background: #fff; border: 1px solid #e2e8f2; border-radius: 1rem; box-shadow: 0 .25rem .85rem #2340790a; }}
  .metrics > div {{ padding: 1.05rem 1.15rem; }}
  dt {{ color: #52637c; font-size: .77rem; font-weight: 650; }}
  dd {{ margin: .2rem 0 0; font-weight: 790; }}
  .metrics dd {{ font-size: clamp(1.08rem, 2.5vw, 1.65rem); }}
  .metrics dd small {{ color: #52637c; font-size: .77rem; margin-left: .15rem; }}
  .panels {{ display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 1fr); gap: .85rem; }}
  .panel {{ min-width: 0; padding: 1.15rem; }}
  .heading {{ display: flex; justify-content: space-between; gap: .65rem; align-items: baseline; }}
  .heading small {{ color: #52637c; font-size: .75rem; }}
  .scroll {{ overflow-x: auto; padding-top: .65rem; }}
  .chart {{ display: flex; position: relative; padding-right: .55rem; min-width: max(100%, calc(2.55rem + {len(days)} * .95rem)); }}
  .ticks, .bars {{ margin: 0; padding: 0; list-style: none; }}
  .ticks {{ flex: 0 0 2rem; height: 18rem; display: flex; flex-direction: column; justify-content: space-between; color: #52637c; font-size: .7rem; }}
  .ticks li {{ line-height: 0; }}
  .ticks li::after {{ content: ''; position: absolute; left: 2rem; right: .55rem; height: 1px; background: #e5eaf3; }}
  .bars {{ display: flex; flex: 1; padding-bottom: 2rem; }}
  .day {{ height: 18rem; width: 0; flex: 1; position: relative; display: flex; align-items: end; justify-content: center; }}
  .bar {{ background: linear-gradient(#3058c7, #2097a6); width: 56%; height: var(--height); border-radius: .12rem .12rem 0 0; }}
  .day[data-count="0"] .bar {{ height: 1px; background: #b1c9d7; }}
  time {{ position: absolute; top: calc(100% + .6rem); left: 50%; transform: translateX(-50%); color: #52637c; font-size: .7rem; white-space: nowrap; }}
  .activity > div {{ background: #f6f8fb; border: 1px solid #e6eaf1; border-radius: .65rem; padding: .7rem .8rem; margin-bottom: .52rem; }}
  .activity > div:last-child {{ margin-bottom: 0; }}
  .activity small {{ display: block; margin-top: .15rem; font-size: .72rem; color: #52637c; }}
  .clear {{ color: #11714f; }}
  .flagged {{ color: #9c4418; }}
  footer p {{ margin: .55rem 0; }}
  .sr-only {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }}
  @media (max-width: 760px) {{ .panels {{ grid-template-columns: 1fr; }} .metrics {{ grid-template-columns: repeat(2, minmax(0,1fr)); }} }}
  @media print {{ body, :root {{ background: white; }} main {{ padding: 0; }} button {{ display: none; }} .panel {{ break-inside: avoid; }} .bar {{ print-color-adjust: exact; -webkit-print-color-adjust: exact; }} }}
</style>
<main>
  <header>
    <div>
      <p class="eyebrow">GIT REPOSITORY AUDIT</p>
      <h1>Git 개발 활동 보고서</h1>
      <p class="context">{escape(repository)} · {escape(ref)} · <code>{revision[:7]}</code></p>
    </div>
    <button type="button" onclick="window.print()">PDF / 인쇄</button>
  </header>
  <dl class="metrics">
    <div><dt>첫 커밋</dt><dd>{display_day(stats['first'])}</dd></div>
    <div><dt>보고서 기준일</dt><dd>{display_day(stats['as_of'])}</dd></div>
    <div><dt>관찰 기간</dt><dd>{len(days)}<small>일</small></dd></div>
    <div><dt>전체 커밋</dt><dd>{stats['total']:,}<small>회</small></dd></div>
  </dl>
  <div class="panels">
    <section class="panel">
      <div class="heading"><h2>일별 커밋 추이</h2><small>0회 날짜 포함</small></div>
      <div class="scroll" tabindex="0" aria-label="일별 커밋 그래프">
        <div class="chart">
          <ol class="ticks" aria-hidden="true">{ticks}</ol>
          <ol class="bars">{''.join(bars)}</ol>
        </div>
      </div>
    </section>
    <section class="panel">
      <h2>활동 요약</h2>
      <dl class="activity">
        <div><dt>가장 활발한 날</dt><dd>{stats['peak_day']} · {stats['peak_count']}회</dd></div>
        <div><dt>활동일</dt><dd>{stats['active']}일 ({stats['active_percent']:.1f}%)</dd><small>전체 관찰 기간 대비</small></div>
        <div><dt>하루 / 활동일 평균</dt><dd>{stats['daily_average']:.2f} / {stats['active_average']:.2f}회</dd></div>
        <div><dt>시각 이상 신호</dt><dd class="{flags_class}">{stats['time_flags']}건</dd><small>기준일 이후 작성·반영 또는 두 시각이 24시간 이상 차이 나는 커밋</small></div>
      </dl>
    </section>
  </div>
  <footer>
    <p>한국시간 기준 작성일로 집계했습니다. 병합 커밋과 관찰 기간의 양 끝 날짜를 포함합니다.</p>
    {note_html}
  </footer>
</main>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", default="main", help="집계할 브랜치, 태그 또는 커밋")
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(KST).date(), help="보고서 기준일 (YYYY-MM-DD)")
    parser.add_argument("--note", default="", help="보고서에 표시할 집계 관련 메모")
    parser.add_argument("--no-open", action="store_true", help="브라우저를 열지 않고 보고서만 생성")
    args = parser.parse_args()

    try:
        root = Path(run_git(Path.cwd(), "rev-parse", "--show-toplevel"))
        revision = run_git(root, "rev-parse", "--verify", "--end-of-options", f"{args.ref}^{{commit}}")
        stats = activity(root, revision, args.as_of)
        report = root / "git-audit-report.html"
        report.write_text(render_report(root.name, args.ref, revision, stats, args.note), encoding="utf-8")
    except (ValueError, OSError) as error:
        parser.exit(1, f"보고서를 만들 수 없습니다. PowerShell에서 Git 저장소 폴더와 브랜치를 확인하세요.\n{error}\n")

    print(report)
    if not args.no_open and not webbrowser.open(report.as_uri()):
        print("위 경로의 HTML 파일을 브라우저에서 여세요.")


if __name__ == "__main__":
    main()
