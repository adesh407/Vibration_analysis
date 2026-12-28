"""Plotly helpers shared by all pages."""
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

# Full numbers on log axes; Plotly's default shortens 20 and 0.2 to "2".
LOG_TICKS = [float(f"{m}e{n}") for n in range(-9, 7) for m in (1, 2, 3, 5)]


def colors():
    """Blue and orange for the viewer's current light or dark theme."""
    if st.context.theme.type == "dark":
        return "#338ced", "#e76624"
    return "#257de0", "#f47230"


def show(fig, height, key):
    fig.update_layout(height=height, margin={"l": 10, "r": 10, "t": 30, "b": 10})
    st.plotly_chart(fig, width="stretch", key=key, config={"displaylogo": False})


def line(x, y, name, color=None, dash="solid"):
    return go.Scatter(
        x=x,
        y=y,
        name=name,
        mode="lines",
        line={"width": 2, "color": color or colors()[0], "dash": dash, "simplify": False},
        hovertemplate="%{y:.4g}",
    )


def fine_ticks(values):
    """Closer axis labels for a log axis that covers less than one decade."""
    if max(values) >= 10 * min(values):
        return {}
    steps = (1, 1.5, 2, 3, 4, 5, 6, 8)
    ticks = [float(f"{m}e{n}") for n in range(-9, 7) for m in steps]
    return {"tickvals": ticks, "ticktext": [f"{v:g}" for v in ticks]}


def log_axes(fig):
    ticks = {"tickvals": LOG_TICKS, "ticktext": [f"{v:g}" for v in LOG_TICKS]}
    fig.update_xaxes(type="log", **ticks)
    fig.update_yaxes(type="log", **ticks)


def stacked_lines(x, x_title, panels, scale="linear"):
    """One panel per quantity, because units differ. Zooming in time or frequency is linked."""
    fig = make_subplots(rows=len(panels), shared_xaxes=True, vertical_spacing=0.06)
    for row, (title, y) in enumerate(panels.items(), start=1):
        fig.add_trace(line(x, y, title), row=row, col=1)
        fig.update_yaxes(title_text=title, row=row, col=1)
    fig.update_xaxes(hoverformat=".4g")
    if scale == "log":
        log_axes(fig)
        fig.update_xaxes(**fine_ticks(x))
        for row, y in enumerate(panels.values(), start=1):
            fig.update_yaxes(**fine_ticks(y), row=row, col=1)
    fig.update_xaxes(title_text=x_title, row=len(panels), col=1)
    fig.update_layout(showlegend=False, hovermode="x unified")
    return fig
