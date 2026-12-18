"""Plotly chart functions. Each takes a DataFrame and returns a figure.

Colours are in one place (top of the file) so they are easy to change.
Chart titles are drawn by the page (app.py), not here.
"""
import pandas as pd
import plotly.express as px

NAVY = "#12306B"    # main colour (President University blue)
BLUE = "#6F93C9"    # lighter blue
RED = "#C8102E"     # accent, used only for low values
GREY = "#C9D0DB"
TEXT = "#1B2433"
GRID = "#E9EDF3"
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _style(fig, height: int = 300, legend: bool = False):
    fig.update_layout(
        height=height, template="plotly_white", paper_bgcolor="white", plot_bgcolor="white",
        font=dict(family="Segoe UI, Arial, sans-serif", color=TEXT, size=12),
        margin=dict(l=0, r=10, t=10, b=0), legend_title_text="", showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1),
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False, linecolor=GRID)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor=GRID)
    return fig


def views_over_time(s: pd.DataFrame, by: str, start=None, end=None):
    """Sessions and students per day or week. For days, empty days are shown as zero."""
    g = s.groupby(by).agg(Sessions=("id", "count"), Students=("student", "nunique")).reset_index()
    if by == "date" and start is not None:
        full = pd.date_range(start, end, freq="D")
        g = g.set_index("date").reindex(full, fill_value=0).rename_axis("date").reset_index()
    fig = px.line(g, x=by, y=["Sessions", "Students"], markers=True, color_discrete_sequence=[NAVY, BLUE])
    fig.update_xaxes(title="")
    fig.update_yaxes(title="", rangemode="tozero")
    return _style(fig, 300, legend=True)


def completion_donut(sv: pd.DataFrame):
    """Across all videos: how many student-video pairs are completed, in progress or not started."""
    completed = int(sv["studentscompleted"].sum())
    started = int(sv["studentsstarted"].sum())
    notstarted = int((sv["enrolled"] - sv["studentsstarted"]).clip(lower=0).sum())
    d = pd.DataFrame({"Status": ["Completed", "In progress", "Not started"],
                      "Count": [completed, max(started - completed, 0), notstarted]})
    fig = px.pie(d, names="Status", values="Count", hole=0.68, color="Status",
                 color_discrete_map={"Completed": NAVY, "In progress": BLUE, "Not started": GREY})
    fig.update_traces(textinfo="none", sort=False)
    _style(fig, 300, legend=True)
    fig.update_layout(legend=dict(orientation="h", yanchor="top", y=-0.02, xanchor="center", x=0.5))
    return fig


def coverage_per_video(sv: pd.DataFrame):
    d = sv.assign(averagecoverage=sv["averagecoverage"].fillna(0)).sort_values("averagecoverage")
    d = d.assign(label=d["averagecoverage"].round(0).astype(int).astype(str) + "%")
    fig = px.bar(d, x="averagecoverage", y="title", orientation="h", text="label",
                 color="averagecoverage", color_continuous_scale=[RED, BLUE, NAVY], range_color=[0, 100])
    fig.update_traces(width=0.5, textposition="outside", cliponaxis=False)
    fig.update_xaxes(title="", range=[0, 110], ticksuffix="%")
    fig.update_yaxes(title="")
    fig.update_coloraxes(showscale=False)
    return _style(fig, max(260, 60 + 36 * len(d)))


def videos_ranked(sv: pd.DataFrame, top: bool, n: int = 5):
    d = sv.sort_values("studentsstarted", ascending=not top).head(n).sort_values("studentsstarted")
    fig = px.bar(d, x="studentsstarted", y="title", orientation="h", text="studentsstarted",
                 color_discrete_sequence=[NAVY if top else BLUE])
    fig.update_traces(width=0.5, textposition="outside", cliponaxis=False)
    fig.update_xaxes(title="Students who started", rangemode="tozero")
    fig.update_yaxes(title="")
    return _style(fig, max(240, 70 + 36 * len(d)))


def heatmap(s: pd.DataFrame):
    g = s.groupby(["weekday", "hour"]).size().reset_index(name="Sessions")
    grid = g.pivot(index="weekday", columns="hour", values="Sessions").reindex(WEEKDAYS)
    grid = grid.reindex(columns=range(24))
    fig = px.imshow(grid, aspect="auto", color_continuous_scale="Blues",
                    labels=dict(x="Hour of day (Jakarta time)", y="", color="Sessions"))
    return _style(fig, 320)


def student_activity(stu: pd.DataFrame, n: int = 10):
    """Top students by watch time. Needs columns: student, totaltimewatched (seconds)."""
    d = stu.sort_values("totaltimewatched", ascending=False).head(n).sort_values("totaltimewatched")
    d = d.assign(minutes=(d["totaltimewatched"].fillna(0) / 60).round(0))
    fig = px.bar(d, x="minutes", y="student", orientation="h", text="minutes", color_discrete_sequence=[NAVY])
    fig.update_traces(width=0.5, textposition="outside", cliponaxis=False)
    fig.update_xaxes(title="Minutes watched", rangemode="tozero")
    fig.update_yaxes(title="")
    return _style(fig, max(240, 70 + 36 * len(d)))


def student_daily(sd: pd.DataFrame, end):
    """One student: minutes watched per day, from their first day to today (empty days = 0)."""
    g = sd.groupby("date")["minutes"].sum().round(1)
    full = pd.date_range(g.index.min(), max(g.index.max(), end), freq="D")
    d = g.reindex(full, fill_value=0).rename_axis("date").reset_index(name="Minutes")
    fig = px.bar(d, x="date", y="Minutes", color_discrete_sequence=[NAVY])
    fig.update_xaxes(title="")
    fig.update_yaxes(title="Minutes watched", rangemode="tozero")
    return _style(fig, 260)


def student_hours(sd: pd.DataFrame):
    """One student: number of sessions by hour of the day."""
    g = sd.groupby("hour").size().reindex(range(24), fill_value=0).rename_axis("hour").reset_index(name="Sessions")
    fig = px.bar(g, x="hour", y="Sessions", color_discrete_sequence=[BLUE])
    fig.update_xaxes(title="Hour of day (Jakarta time)", dtick=3, range=[-0.5, 23.5])
    fig.update_yaxes(title="Sessions", rangemode="tozero")
    return _style(fig, 260)
