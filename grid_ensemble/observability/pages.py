from html import escape
from urllib.parse import quote

from grid_ensemble.contract import TraceEvent
from grid_ensemble.observability.models import Snapshot


def leaderboard_page(state: Snapshot) -> str:
    announcement = (
        f"<p>{escape(state.announcements[-1].text)}</p>" if state.announcements else ""
    )
    hinted = {(hint.team, hint.rung) for hint in state.hints}
    rows = sorted(state.results, key=lambda row: (row.worst, row.mean), reverse=True)
    lines: list[str] = []
    for rank, row in enumerate(rows, start=1):
        rung = escape(row.rung)
        if (row.team, row.rung) in hinted:
            rung += " (hinted, not mastered)"
        team = f'<a href="/teams/{quote(row.team, safe="")}/trace">{escape(row.team)}</a>'
        lines.append("".join((
            f"<tr><td>{rank}</td><td>{team}</td><td>{rung}</td>",
            f"<td>{escape(row.strategy)}</td><td>{row.worst}</td><td>{row.mean}</td></tr>",
        )))
    header = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta http-equiv="refresh" content="5"><title>Leaderboard</title></head>'
    )
    table_head = (
        f"<body>{announcement}<h1>Leaderboard</h1><table><thead><tr>"
        "<th>Rank</th><th>Team</th><th>Rung</th><th>Strategy</th><th>Worst</th><th>Mean</th>"
    )
    return "".join((header, table_head, f"</tr></thead><tbody>{''.join(lines)}</tbody></table></body></html>"))


def trace_page(team: str, events: tuple[TraceEvent, ...]) -> str:
    rows = "".join(
        "".join((
            f"<tr><td>{event.step}</td><td>{event.kind}</td>",
            f"<td>{escape(event.model_dump_json(exclude={'step', 'kind'}))}</td></tr>",
        ))
        for event in events
    )
    head = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        f"<title>Team trace</title></head><body><h1>Trace: {escape(team)}</h1>"
    )
    table_head = "<table><thead><tr><th>Step</th><th>Kind</th><th>Details</th></tr></thead>"
    return "".join((head, table_head, f"<tbody>{rows}</tbody></table></body></html>"))
