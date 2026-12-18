"""Lesson video analytics dashboard (Streamlit).  Run:  streamlit run app.py"""
import time

import pandas as pd
import streamlit as st

from src import api_client, charts, data, summary, sync

st.set_page_config(page_title="Lesson Video Analytics | President University", layout="wide")

st.markdown("""
<style>
html, body, [class*="css"], .stApp { font-family: "Segoe UI", "Helvetica Neue", Arial, sans-serif; }
.block-container { padding: 3.2rem 2rem 2rem 2rem; max-width: 1400px; }
#MainMenu, footer { visibility: hidden; }

/* Top bar */
.topbar { display: flex; justify-content: space-between; align-items: center; background: #12306B;
          color: #fff; padding: 0.7rem 1.2rem; border-radius: 8px; border-bottom: 3px solid #C8102E;
          margin-bottom: 1rem; }
.topbar .title { font-size: 1.15rem; font-weight: 600; }
.topbar .sub { font-size: 0.8rem; color: #C9D6EE; }
.topbar .right { font-size: 0.8rem; color: #C9D6EE; text-align: right; }

/* KPI cards */
.kpi { background: #fff; border: 1px solid #E3E8F0; border-radius: 8px; padding: 0.9rem 1.1rem;
       border-left: 4px solid #12306B; margin-bottom: 0.5rem; }
.kpi-label { font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.04em; color: #5B6678; }
.kpi-value { font-size: 1.9rem; font-weight: 600; color: #12306B; line-height: 1.25; }
.kpi-sub { font-size: 0.8rem; color: #5B6678; }
.kpi-delta { font-size: 0.78rem; color: #5B6678; margin-top: 0.1rem; }
.up { color: #1E8E4E; font-weight: 600; }
.down { color: #C8102E; font-weight: 600; }
.flat { color: #5B6678; font-weight: 600; }

/* Chart / table cards */
[class*="st-key-card"] { background: #fff; border: 1px solid #E3E8F0; border-radius: 8px;
                         padding: 0.9rem 1.1rem 0.5rem 1.1rem; }
.card-title { font-size: 0.9rem; font-weight: 600; color: #1B2433; margin-bottom: 0.4rem; }
.card-note { font-size: 0.75rem; color: #5B6678; }

.stTabs [data-baseweb="tab-list"] { gap: 1.2rem; border-bottom: 1px solid #E3E8F0; }
.stTabs [aria-selected="true"] { color: #12306B; font-weight: 600; }
section[data-testid="stSidebar"] { border-right: 1px solid #E3E8F0; }
</style>
""", unsafe_allow_html=True)

con = sync.connect()
SITE = api_client.MOODLE_URL
ONE_DAY = pd.Timedelta(days=1)


# ---------------------------------------------------------------- helpers
def refresh():
    try:
        with st.spinner("Fetching new data from Moodle..."):
            res = sync.sync_all(con)
        st.cache_data.clear()
        st.toast(f"Data updated: {res['new_sessions']} new sessions.")
    except api_client.ApiError as e:
        st.error(str(e))


@st.cache_data(ttl=300, show_spinner=False)
def load_summary(site, courseids, start_ts, end_ts):
    """Cached call to Moodle's summary. `site` is only there so the cache is per Moodle address."""
    return summary.fetch(courseids, start_ts, end_ts)


def get_summary(courseids, start_ts=None, end_ts=None):
    try:
        with st.spinner("Loading totals from Moodle..."):
            return load_summary(SITE, tuple(courseids), start_ts, end_ts)
    except api_client.ApiError as e:
        st.error(str(e))
        st.stop()


def duration(seconds) -> str:
    if seconds is None or pd.isna(seconds):
        return "n/a"
    minutes = int(round(seconds / 60))
    return f"{minutes // 60} h {minutes % 60} min" if minutes >= 60 else f"{minutes} min"


def weighted_coverage(sv: pd.DataFrame):
    """Average coverage across students who started, so busy videos count more. None if no data."""
    if sv.empty or sv["studentsstarted"].sum() == 0:
        return None
    return (sv["averagecoverage"].fillna(0) * sv["studentsstarted"]).sum() / sv["studentsstarted"].sum()


def delta_html(diff, compare_label, unit="") -> str:
    """A small coloured line such as '+12 vs previous 7 days'. Empty when there is nothing to compare."""
    if compare_label is None or diff is None:
        return ""
    rounded = round(diff)
    if rounded == 0:
        css, text = "flat", "no change"
    else:
        css, text = ("up" if rounded > 0 else "down"), f"{rounded:+,}{unit}"
    return f'<span class="{css}">{text}</span> vs {compare_label}'


def kpi(col, label: str, value, sub: str = "", delta: str = ""):
    col.markdown(f'<div class="kpi"><div class="kpi-label">{label}</div>'
                 f'<div class="kpi-value">{value}</div><div class="kpi-sub">{sub}&nbsp;</div>'
                 f'<div class="kpi-delta">{delta}&nbsp;</div></div>', unsafe_allow_html=True)


def card_title(text: str, note: str = ""):
    st.markdown(f'<div class="card-title">{text}</div>' + (f'<div class="card-note">{note}</div>' if note else ""),
                unsafe_allow_html=True)


def topbar(right: str):
    st.markdown('<div class="topbar"><div><div class="title">Lesson Video Analytics</div>'
                '<div class="sub">President University &middot; E-Technology / PJJ (Online Learning)</div></div>'
                f'<div class="right">{right}</div></div>', unsafe_allow_html=True)


def progress_col(label: str):
    return st.column_config.ProgressColumn(label, format="%d%%", min_value=0, max_value=100)


# ---------------------------------------------------------------- sidebar: data
with st.sidebar:
    st.markdown("**Data**")
    if st.button("Refresh data", width="stretch"):
        refresh()
    elif sync.source_changed(con) or time.time() - sync.last_sync_time(con) > 120:  # auto-refresh
        refresh()
    last = sync.last_sync_time(con)
    last_text = (pd.Timestamp(last, unit="s", tz="UTC").tz_convert(data.TZ).strftime("%d %b %Y, %H:%M")
                 if last else "never")
    st.caption(f"Last updated: {last_text}")
    anonymise = st.toggle("Hide student names", value=True,
                          help="Shows anonymous codes (for example S-1a2b3c) instead of names and student IDs.")

d = data.load(con)
courses = d["courses"]
sessions = data.label_students(d["sessions"], anonymise)

if courses.empty or sessions.empty:
    topbar(f"Source: Moodle video analytics plugin<br>Updated {last_text}")
    st.info("No data yet. Make sure Moodle is reachable, then press Refresh data. "
            "Sessions appear after a student's viewing session has finished.")
    st.stop()

# ---------------------------------------------------------------- sidebar: filters
today = pd.Timestamp.now(tz=data.TZ).tz_localize(None).normalize()
first_day = sessions["date"].min()
names = dict(zip(courses["id"], courses["shortname"]))

with st.sidebar:
    st.markdown("**Filters**")
    # Keys include the site address, so the filters reset when the data source changes.
    chosen = st.multiselect("Courses", list(names), default=list(names), format_func=names.get,
                            key=f"courses|{SITE}|{sorted(names)}")
    preset = st.selectbox("Period", ["Last 7 days", "Last 30 days", "All time", "Custom range"],
                          key=f"preset|{SITE}",
                          help="Every number on the Overview, Videos, Students and Activity tabs follows this period. "
                               "The Student profile tab always shows a student's full history.")
    if preset == "Custom range":
        picked = st.date_input("Dates", (max(first_day, today - 6 * ONE_DAY).date(), today.date()),
                               min_value=first_day.date(), max_value=today.date(), key=f"custom|{SITE}")
        if len(picked) != 2:
            st.info("Select an end date.")
            st.stop()
        start, end = pd.Timestamp(picked[0]), pd.Timestamp(picked[1])
    elif preset == "All time":
        start, end = first_day, today
    else:
        days = 7 if preset == "Last 7 days" else 30
        start, end = today - (days - 1) * ONE_DAY, today
    with st.popover("Definitions", width="stretch"):
        st.markdown(
            "**Viewing session:** one visit in which a student played a video.\n\n"
            "**Coverage:** share of a video a student has watched, each part counted once.\n\n"
            "**Completed:** at least 90% coverage.\n\n"
            "**Watch time:** time the video was playing while the student was active.\n\n"
            "Only enrolled students are counted; teachers and administrators are excluded. "
            "A session appears after it has finished."
        )

if not chosen:
    topbar(f"Updated {last_text}")
    st.warning("Select at least one course in the sidebar.")
    st.stop()

# Period as Unix times (Jakarta days), and the equal-length period just before it.
length = (end - start).days + 1


def to_ts(day, end_of_day=False):
    stamp = (day + ONE_DAY if end_of_day else day).tz_localize(data.TZ)
    return int(stamp.timestamp()) - (1 if end_of_day else 0)


start_ts, end_ts = to_ts(start), to_ts(end, True)
all_time = preset == "All time"
if all_time:
    compare_label = prev_start_ts = prev_end_ts = None
else:
    prev_end = start - ONE_DAY
    prev_start = prev_end - (length - 1) * ONE_DAY
    prev_start_ts, prev_end_ts = to_ts(prev_start), to_ts(prev_end, True)
    compare_label = f"previous {length} days"

courseids = tuple(sorted(int(c) for c in chosen))
in_courses = sessions["courseid"].isin(courseids)
s = sessions[in_courses & sessions["start"].between(start_ts, end_ts)]
sp = (sessions[in_courses & sessions["start"].between(prev_start_ts, prev_end_ts)]
      if compare_label else sessions.iloc[0:0])

cur = get_summary(courseids, None if all_time else start_ts, None if all_time else end_ts)
prv = get_summary(courseids, prev_start_ts, prev_end_ts) if compare_label else None
sv = cur["videos"]
ss = data.label_students(cur["students"], anonymise)

period_text = "All time" if all_time else f"{start:%d %b} to {end:%d %b %Y}"
topbar(f"Period: {period_text}<br>Updated {last_text}")

# ---------------------------------------------------------------- numbers for the cards
enrolled_total = int(cur["enrolled"]["enrolled"].sum())
students_now, students_before = s["student"].nunique(), sp["student"].nunique()
watch_now, watch_before = s["timewatched"].sum(), sp["timewatched"].sum()
cov_now = weighted_coverage(sv)
cov_before = weighted_coverage(prv["videos"]) if prv else None

k1, k2, k3, k4 = st.columns(4)
kpi(k1, "Students who watched", students_now, f"of {enrolled_total} enrolled",
    delta_html(students_now - students_before, compare_label))
kpi(k2, "Viewing sessions", len(s), f"{len(s) / max(students_now, 1):.1f} per student",
    delta_html(len(s) - len(sp), compare_label))
kpi(k3, "Total watch time", duration(watch_now),
    f"{duration(s['timewatched'].mean())} per session" if s["timewatched"].notna().any() else "",
    delta_html((watch_now - watch_before) / 60, compare_label, " min"))
kpi(k4, "Average coverage", "n/a" if cov_now is None else f"{cov_now:.0f}%",
    f"{int(sv['studentscompleted'].sum())} of {int(sv['studentsstarted'].sum())} started videos completed",
    delta_html(None if cov_now is None or cov_before is None else cov_now - cov_before, compare_label, " pts"))
st.write("")


# ---------------------------------------------------------------- tabs
def tab_overview():
    left, right = st.columns([2, 1])
    with left.container(key="card_activity"):
        by = st.radio("Group by", ["Day", "Week"], horizontal=True, label_visibility="collapsed")
        card_title("Viewing activity", f"Sessions and students per {by.lower()}")
        st.plotly_chart(charts.views_over_time(s, "date" if by == "Day" else "week", start, end), width="stretch")
    with right.container(key="card_status"):
        card_title("Completion status", "Students across all videos, in the selected period")
        st.plotly_chart(charts.completion_donut(sv), width="stretch")

    left, right = st.columns(2)
    with left.container(key="card_coverage"):
        card_title("Coverage by video", "Average % of each video watched. Low values mean students stop early.")
        st.plotly_chart(charts.coverage_per_video(sv), width="stretch")
    with right.container(key="card_courses"):
        card_title("Courses", "'Not watched' is a count: Moodle gives no names of students without viewing.")
        rows = []
        for _, e in cur["enrolled"].iterrows():
            cid, enrolled = e["courseid"], int(e["enrolled"])
            watched = ss[ss["courseid"] == cid]["student"].nunique()
            v = sv[sv["courseid"] == cid]
            rows.append({"Course": names.get(cid, cid), "Enrolled": enrolled, "Watched": watched,
                         "Not watched": max(enrolled - watched, 0), "Videos": len(v),
                         "Avg coverage": weighted_coverage(v) or 0})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch",
                     column_config={"Avg coverage": progress_col("Avg coverage")})


def tab_videos():
    with st.container(key="card_videotable"):
        card_title("All videos", "Sorted by students started")
        t = sv.assign(Course=sv["courseid"].map(names), **{"Avg time (min)": (sv["averagetimewatched"] / 60).round(1)})
        cols = {"title": "Video", "Course": "Course", "studentsstarted": "Started", "studentscompleted": "Completed",
                "averagecoverage": "Avg coverage", "Avg time (min)": "Avg time (min)"}
        st.dataframe(t.sort_values("studentsstarted", ascending=False)[list(cols)].rename(columns=cols),
                     hide_index=True, width="stretch", column_config={"Avg coverage": progress_col("Avg coverage")})
        st.caption("Exactly where in a video students stop is not available yet.")
    left, right = st.columns(2)
    with left.container(key="card_top"):
        card_title("Most watched")
        st.plotly_chart(charts.videos_ranked(sv, True), width="stretch")
    with right.container(key="card_bottom"):
        card_title("Least watched")
        st.plotly_chart(charts.videos_ranked(sv, False), width="stretch")


def tab_students():
    stu = (ss.groupby("student").agg(videosstarted=("videosstarted", "sum"), videoscompleted=("videoscompleted", "sum"),
                                     totaltimewatched=("totaltimewatched", "sum"), sessions=("sessions", "sum"),
                                     lastviewed=("lastviewed", "max")).reset_index())
    stu["lastviewed_dt"] = data.to_local(stu["lastviewed"])
    left, right = st.columns([3, 2])
    with left.container(key="card_studenttable"):
        card_title("Students", "Sorted by most recent viewing. Open the Student profile tab for details.")
        t = stu.assign(**{"Completed (%)": (stu["videoscompleted"] / stu["videosstarted"].where(stu["videosstarted"] > 0) * 100).fillna(0),
                          "Watch time": stu["totaltimewatched"].map(duration),
                          "Last viewed": stu["lastviewed_dt"].dt.strftime("%d %b %Y %H:%M")})
        cols = {"student": "Student", "videosstarted": "Videos started", "Completed (%)": "Completed",
                "Watch time": "Watch time", "sessions": "Sessions", "Last viewed": "Last viewed"}
        st.dataframe(t.sort_values("lastviewed", ascending=False)[list(cols)].rename(columns=cols),
                     hide_index=True, width="stretch", column_config={"Completed": progress_col("Completed")})
    with right.container(key="card_studentchart"):
        card_title("Most watch time", "Top 10 students")
        st.plotly_chart(charts.student_activity(stu), width="stretch")


def tab_activity():
    with st.container(key="card_heat"):
        card_title("When students watch", "Sessions by day of week and hour (Jakarta time)")
        st.plotly_chart(charts.heatmap(s), width="stretch")
    with st.container(key="card_log"):
        card_title("Session log", "One row per viewing session")
        log = s.assign(Started=s["start_dt"].dt.strftime("%d %b %Y %H:%M"), Minutes=s["minutes"].round(1))
        cols = {"Started": "Started", "student": "Student", "title": "Video", "Minutes": "Minutes watched",
                "coverage": "Coverage (%)", "pauses": "Pauses", "rewinds": "Rewinds", "replays": "Replays"}
        view = log.sort_values("start", ascending=False)[list(cols)].rename(columns=cols)
        st.dataframe(view, hide_index=True, width="stretch", height=320)
        st.download_button("Download as CSV", view.to_csv(index=False), "sessions.csv", "text/csv")


def tab_profile():
    pool = sessions[in_courses]
    if pool.empty:
        st.info("No viewing sessions yet for the selected courses.")
        return
    if anonymise:
        st.caption("Names are hidden. Turn off 'Hide student names' in the sidebar to see names.")

    people = pool.groupby("studentid").agg(student=("student", "first")).sort_values("student")
    labels = people["student"].to_dict()
    pick = st.selectbox("Student", list(labels), format_func=labels.get, key=f"student|{SITE}",
                        help="Shows this student's full history in the selected courses, whatever the Period filter says.")
    sd = pool[pool["studentid"] == pick]

    # Exact totals from Moodle (all time) and class averages for comparison.
    everyone = get_summary(courseids)["students"]
    per_student = everyone.groupby("studentid").agg(time=("totaltimewatched", "sum"), sessions=("sessions", "sum"))
    mine = everyone[everyone["studentid"] == pick]
    started = int(mine["videosstarted"].sum()) if not mine.empty else sd["videoid"].nunique()
    completed = int(mine["videoscompleted"].sum()) if not mine.empty else 0
    avg_time = per_student["time"].mean() if not per_student.empty else None
    avg_sessions = per_student["sessions"].mean() if not per_student.empty else None

    k1, k2, k3, k4 = st.columns(4)
    kpi(k1, "Videos watched", started, f"{completed} completed")
    kpi(k2, "Watch time", duration(sd["timewatched"].sum()),
        f"class average {duration(avg_time)}" if avg_time is not None else "")
    kpi(k3, "Sessions", len(sd), f"class average {avg_sessions:.1f}" if avg_sessions is not None else "")
    kpi(k4, "Last viewed", sd["start_dt"].max().strftime("%d %b, %H:%M"), f"active on {sd['date'].nunique()} days")

    h1, h2, h3, h4 = st.columns(4)
    kpi(h1, "Average session", duration(sd["timewatched"].mean()), "active watch time")
    kpi(h2, "Pauses per session", f"{sd['pauses'].mean():.1f}")
    kpi(h3, "Rewinds per session", f"{sd['rewinds'].mean():.1f}")
    kpi(h4, "Replays per session", f"{sd['replays'].mean():.1f}")
    st.caption("Class averages are over students who have watched at least one video. "
               "These numbers describe viewing habits, not ability: talk to the student before drawing conclusions.")

    left, right = st.columns(2)
    with left.container(key="card_pdaily"):
        card_title("Watch time per day", "Minutes of active viewing")
        st.plotly_chart(charts.student_daily(sd, today), width="stretch")
    with right.container(key="card_phours"):
        card_title("When this student watches", "Sessions by hour of the day")
        st.plotly_chart(charts.student_hours(sd), width="stretch")

    with st.container(key="card_pvideos"):
        card_title("Videos this student watched")
        vid = (sd.groupby(["courseid", "videoid", "title"])
               .agg(Sessions=("id", "count"), Best=("coverage", "max"), Time=("timewatched", "sum"), Last=("start", "max"))
               .reset_index())
        vid["Course"] = vid["courseid"].map(names)
        vid["Watch time"] = vid["Time"].map(duration)
        vid["Last watched"] = data.to_local(vid["Last"]).dt.strftime("%d %b %Y %H:%M")
        vid["Best session coverage"] = vid["Best"].fillna(0)
        cols = ["title", "Course", "Best session coverage", "Sessions", "Watch time", "Last watched"]
        st.dataframe(vid.sort_values("Last", ascending=False)[cols].rename(columns={"title": "Video"}),
                     hide_index=True, width="stretch",
                     column_config={"Best session coverage": progress_col("Best session coverage")})
        st.caption("'Best session coverage' is the most the student watched in one session. Moodle's completion rule "
                   "combines all sessions, so the 'completed' count above can be higher than what you see here.")

    with st.container(key="card_psessions"):
        card_title("Recent sessions", "Latest 15")
        recent = sd.sort_values("start", ascending=False).head(15)
        recent = recent.assign(Started=recent["start_dt"].dt.strftime("%d %b %Y %H:%M"), Minutes=recent["minutes"].round(1))
        cols = {"Started": "Started", "title": "Video", "Minutes": "Minutes watched", "coverage": "Coverage (%)",
                "pauses": "Pauses", "rewinds": "Rewinds", "replays": "Replays"}
        st.dataframe(recent[list(cols)].rename(columns=cols), hide_index=True, width="stretch")


tabs = st.tabs(["Overview", "Videos", "Students", "Student profile", "Activity"])
no_data = "No viewing in this period. Try a longer period (Period in the sidebar)."
for tab, render in zip(tabs, [tab_overview, tab_videos, tab_students, tab_profile, tab_activity]):
    with tab:
        if render is not tab_profile and (s.empty or sv.empty):
            st.info(no_data)
        else:
            render()
            