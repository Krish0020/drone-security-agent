"""Streamlit dashboard. It only reads saved results, so it needs no API key.

Start it with: python -m streamlit run app.py
"""
import os
import shutil
import tempfile
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from drone_agent import config
from drone_agent import paths
from drone_agent.answers import answer, frame_line
from drone_agent.index import Index
from drone_agent.rules import recommend

# Each level has a colour, a shape and a word, so colour is never the only clue.
LEVELS = ["HIGH", "MEDIUM", "No alert"]
COLOURS = alt.Scale(domain=LEVELS, range=["#dc3c3d", "#fbb315", "#8a8a8a"])
SHAPES = alt.Scale(domain=LEVELS, range=["triangle-up", "diamond", "circle"])
ICONS = {"HIGH": "🔴", "MEDIUM": "🟡"}


def database_path() -> Path | None:
    """Use your own run if there is one, otherwise the saved demo results.

    Each demo visitor gets a private copy, so one visitor's Confirm or Dismiss
    does not change what the next visitor sees.
    """
    if paths.DATABASE.exists():
        return paths.DATABASE
    if not paths.DEMO_DATABASE.exists():
        return None
    if "demo_copy" not in st.session_state:
        copy = Path(tempfile.mkdtemp()) / "index.db"
        shutil.copyfile(paths.DEMO_DATABASE, copy)
        st.session_state.demo_copy = copy
    return st.session_state.demo_copy


def zone_name(zone: str | None) -> str:
    return zone.replace("_", " ").capitalize() if zone else "Unknown zone"


def load_data(index: Index) -> tuple[list[dict], list[dict]]:
    """Read frames and alerts, and give each frame its objects and alert level."""
    alerts = [dict(row) for row in index.alerts()]
    frames = [dict(row) for row in index.frames()]
    objects: dict[int, list[dict]] = {}
    for row in index.objects():
        objects.setdefault(row["frame_id"], []).append(dict(row))

    for frame in frames:
        frame["objects"] = objects.get(frame["frame_id"], [])
        frame["alerts"] = [
            a for a in alerts
            if a["zone"] == frame["zone"] and a["first_time"] <= frame["time"] <= a["last_time"]
        ]
        levels = {a["level"] for a in frame["alerts"]}
        frame["level"] = next((level for level in LEVELS if level in levels), "No alert")
    return frames, alerts


def log_text(frame: dict) -> str:
    return f"NOT CHECKED: {frame['error']}" if frame["error"] else frame["log"]


def site_map(frame: dict) -> alt.LayerChart:
    width, height = config.SITE_SIZE
    zones = pd.DataFrame([
        {"zone": zone_name(zone) + (" (no entry)" if zone in config.RESTRICTED_ZONES else ""),
         "left": box[0], "bottom": box[1], "right": box[2], "top": box[3],
         "middle": (box[0] + box[2]) / 2}
        for zone, box in config.ZONE_BOXES.items()
    ])
    x = alt.X("left:Q", scale=alt.Scale(domain=[0, width]), axis=None)
    y = alt.Y("bottom:Q", scale=alt.Scale(domain=[0, height]), axis=None)
    boxes = alt.Chart(zones).mark_rect(
        fill="#383838", stroke="#8a8a8a", cornerRadius=4,
    ).encode(x=x, y=y, x2="right:Q", y2="top:Q", tooltip=alt.Tooltip("zone:N", title="Zone"))
    labels = alt.Chart(zones).mark_text(
        baseline="bottom", dy=-4, color="#d0d0d0", fontSize=12,
    ).encode(x="middle:Q", y="top:Q", text="zone:N")
    if frame["zone"] is None:
        return (boxes + labels).properties(height=300)

    position = pd.DataFrame([{"x": frame["x"], "y": frame["y"], "level": frame["level"]}])
    drone = alt.Chart(position).mark_point(
        filled=True, size=260, opacity=1, stroke="#191919", strokeWidth=2,
    ).encode(
        x="x:Q", y="y:Q",
        color=alt.Color("level:N", scale=COLOURS, legend=None),
        shape=alt.Shape("level:N", scale=SHAPES, legend=None),
        tooltip=[alt.Tooltip("level:N", title="Drone here"), "x:Q", "y:Q"],
    )
    return (boxes + labels + drone).properties(height=300)


def timeline(frames: list[dict]) -> alt.Chart:
    data = pd.DataFrame([
        {"Frame": f["frame_id"], "Order": number, "Time": f["time"].replace("T", " "),
         "Zone": zone_name(f["zone"]), "Status": f["level"], "Log": log_text(f)}
        for number, f in enumerate(frames, start=1)
    ])
    return alt.Chart(data).mark_point(filled=True, size=130, opacity=1).encode(
        x=alt.X("Order:Q", title="Frame order (time gaps are not to scale)",
                axis=alt.Axis(tickMinStep=1, format="d", grid=False)),
        y=alt.Y("Zone:N", title=None, sort=[zone_name(z) for z in config.ZONES],
                axis=alt.Axis(labelOverlap=False, labelLimit=200)),
        color=alt.Color("Status:N", scale=COLOURS, legend=alt.Legend(orient="top", title=None)),
        shape=alt.Shape("Status:N", scale=SHAPES),
        tooltip=["Frame", "Time", "Zone", "Status", "Log"],
    ).properties(height=300)


def frame_table(frames: list[dict]) -> None:
    st.dataframe(
        [{"Frame": f["frame_id"], "Time": f["time"].replace("T", " "),
          "Zone": zone_name(f["zone"]), "Status": f["level"], "Log": log_text(f)}
         for f in frames],
        hide_index=True,
        column_config={"Frame": st.column_config.NumberColumn(width="small"),
                       "Status": st.column_config.TextColumn(width="small"),
                       "Log": st.column_config.TextColumn(width="large")},
    )


def replay(frames: list[dict]) -> None:
    """The part that moves: current frame, map and log."""
    state = st.session_state
    if state.playing and state.position < len(frames):
        state.position += 1  # must happen before the slider is drawn
    if len(frames) > 1:
        st.slider("Patrol position", 1, len(frames), key="position")
    frame = frames[state.position - 1]

    left, right = st.columns(2)
    with left:
        st.subheader(f"Frame {frame['frame_id']}")
        st.caption(f"{frame['time'].replace('T', ' ')} · {zone_name(frame['zone'])}")
        with st.container(border=True):
            st.text(frame["text"])
        if frame["log"]:
            st.markdown("**Agent log**")
            st.text(frame["log"])
        if frame["error"]:
            st.error(f"This frame was not checked: {frame['error']}")
        for alert in frame["alerts"]:
            box = st.error if alert["level"] == "HIGH" else st.warning
            box(f"{alert['level']}: {alert['reason']}", icon=ICONS[alert["level"]])
        if frame["zone"]:
            st.caption(f"Altitude {frame['altitude']:g} m · Battery {frame['battery']:g}%")
        st.caption("Text frame. Video comes in a later stage.")
    with right:
        st.subheader("Site map")
        st.altair_chart(site_map(frame))
        st.caption("Example layout. The marker is the drone, not the person.")

    st.subheader("Live log")
    frame_table(frames[:state.position][::-1])


def save_review(alert_id: int, status: str) -> None:
    """Streamlit runs each click in a new thread, and SQLite does not share a
    connection between threads, so the click opens its own."""
    index = Index(database_path())
    index.review_alert(alert_id, status)
    index.close()


def alert_list(alerts: list[dict]) -> None:
    st.caption("Nobody is called automatically. A human confirms or dismisses each alert.")
    if not alerts:
        st.info("No alerts in this patrol.")
    for alert in alerts:
        with st.container(border=True):
            info, confirm, dismiss = st.columns([6, 1, 1], vertical_alignment="center")
            with info:
                st.markdown(f"{ICONS[alert['level']]} **{alert['level']}** · {alert['reason']}")
                last = f"–{alert['last_frame']}" if alert["last_frame"] != alert["first_frame"] else ""
                st.caption(
                    f"{alert['first_time'].replace('T', ' ')} · {zone_name(alert['zone'])} · "
                    f"frame {alert['first_frame']}{last} · confidence {alert['confidence']:.1f} · "
                    f"{alert['status']}")
                if alert["second_look"]:
                    st.caption("👁️ Low confidence: take a second look before you confirm.")
                st.markdown(f"**Recommended:** {recommend(alert['rule'], alert['second_look'])}")
            if alert["status"] == "open":
                confirm.button("Confirm", key=f"confirm_{alert['id']}",
                               on_click=save_review, args=(alert["id"], "confirmed"))
                dismiss.button("Dismiss", key=f"dismiss_{alert['id']}",
                               on_click=save_review, args=(alert["id"], "dismissed"))


def search_form(index: Index, frames: list[dict]) -> None:
    a, b, c, d = st.columns(4)
    obj = a.text_input("Object", placeholder="person, truck, dog")
    zone = b.selectbox("Zone", [None] + config.ZONES,
                       format_func=lambda z: zone_name(z) if z else "All zones")
    start = c.time_input("From", value=None)
    end = d.time_input("To", value=None)
    found = {row["frame_id"] for row in index.search(
        obj.strip() or None, zone,
        start.strftime("%H:%M") if start else None,
        end.strftime("%H:%M") if end else None)}
    st.caption(f"{len(found)} frames found")
    if found:
        frame_table([f for f in frames if f["frame_id"] in found])


def gemini_key() -> str | None:
    """Host secrets first, then .env. The key is never in the code."""
    try:
        if "GEMINI_API_KEY" in st.secrets:
            return st.secrets["GEMINI_API_KEY"]
    except Exception:            # no secrets file at all, which is fine
        pass
    return os.environ.get("GEMINI_API_KEY") or None


def chat_tab(index: Index) -> None:
    st.caption("Answers come only from the frames in the index. If the record does not "
               "say, the agent says it does not know. Every answer names its frames.")

    if not gemini_key():
        st.info("This demo has no API key, so live questions are turned off here. "
                "Run it with your own key to ask anything: `python -m drone_agent ask \"...\"`")
        return

    for example in ["What objects were in the video?",
                    "Was anyone in the restricted yard?",
                    "What is the guard's name?"]:
        st.caption(f"Try: {example}")

    question = st.text_input("Ask about this patrol", key="question")
    if not question:
        return
    os.environ.setdefault("GEMINI_API_KEY", gemini_key())
    with st.spinner("Reading the index..."):
        try:
            text, used = answer(question, index)
        except Exception as error:
            st.error(f"Could not answer right now: {error}")
            return
    st.markdown(f"**{text}**")
    if used:
        st.caption("From frame " + ", ".join(str(f) for f in used))
        for frame in [f for f in index.frames() if f["frame_id"] in used]:
            st.caption(f"· {frame_line(frame)}")


def main() -> None:
    st.set_page_config(page_title="Drone Security Analyst", page_icon="🛰️", layout="wide")
    st.title("Drone Security Analyst")
    path = database_path()
    if path is None:
        st.error("No saved results yet. Run this first: python -m drone_agent run")
        st.stop()

    if path != paths.DATABASE:
        st.info("Demo with saved results. Your Confirm and Dismiss choices last only for this visit.")

    index = Index(path)
    frames, alerts = load_data(index)
    if not frames:
        st.error("The index is empty. Run this first: python -m drone_agent run")
        st.stop()

    summary = index.note("summary")
    if summary:
        st.success(f"**Patrol summary:** {summary}")
        st.caption("Written by Gemini from the frame index, saved with the results.")

    open_alerts = [a for a in alerts if a["status"] == "open"]
    numbers = st.columns(4)
    numbers[0].metric("Frames", len(frames))
    numbers[1].metric("Open alerts", len(open_alerts))
    numbers[2].metric("Need a second look", sum(a["second_look"] for a in open_alerts))
    numbers[3].metric("Frames not checked", sum(f["error"] is not None for f in frames))

    st.session_state.setdefault("position", 1)
    # A new run can have fewer frames than the saved position.
    st.session_state.position = min(st.session_state.position, len(frames))
    playing = st.toggle("Play patrol", key="playing")
    # A fragment reruns alone, so the rest of the page stays still while it plays.
    st.fragment(replay, run_every=1 if playing else None)(frames)

    st.subheader("Timeline")
    st.altair_chart(timeline(frames))

    alerts_tab, search_tab, ask_tab = st.tabs(["Alerts", "Search", "Ask"])
    with alerts_tab:
        alert_list(alerts)
    with search_tab:
        search_form(index, frames)
    with ask_tab:
        chat_tab(index)
    index.close()


main()
