"""Colours, styles and chart settings both pages share."""
import plotly.graph_objects as go
import streamlit as st

INK, RED, DOT, GRID, TEXT = "#1d3f8f", "#c22a2a", "#8ea3d3", "#dfe6f3", "#16203a"


def style() -> None:
    st.html("""<style>
.block-container{max-width:1120px;padding-top:4.2rem;padding-bottom:4rem}
.page{border-bottom:2px solid #1d3f8f;padding:0 0 31px 26px;position:relative;
 background:repeating-linear-gradient(#fff 0 31px,#dfe6f3 31px 32px)}
.page:before{content:"";position:absolute;left:10px;top:0;bottom:0;border-left:2px solid #e08a8a}
.page h1{font-size:clamp(28px,4.4vw,44px);line-height:64px;letter-spacing:-.02em;margin:0;padding:0;color:#1d3f8f;position:relative;top:5px}
.page p{margin:0;font-size:17px;line-height:32px;max-width:64ch;position:relative;top:4px}
.help{border-top:1px solid #dfe6f3;padding:14px 0;display:grid;grid-template-columns:minmax(150px,1.1fr) 74px 3fr;gap:4px 20px;align-items:baseline;font-size:16px}
.help b{font-size:17px}.help .avg{color:#c22a2a;font-weight:700;font-variant-numeric:tabular-nums}.help .avg.ok{color:#16203a}
.help span{line-height:1.5}
@media(max-width:640px){.help{grid-template-columns:1fr auto}.help .why{grid-column:1/-1}}
.answer{font-size:19px;line-height:1.55;max-width:62ch;margin:0}.answer b{color:#1d3f8f}
</style>""")


def page(title: str, text: str) -> None:
    st.html(f"""<div class="page"><h1>{title}</h1>
<p>{text}</p></div>""")


def esc(text) -> str:
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def show(figure: go.Figure, height: int, **layout) -> None:
    figure.update_layout(**{**dict(height=height, margin=dict(l=8, r=8, t=30, b=8), plot_bgcolor="#fff", paper_bgcolor="#fff",
                                   font=dict(color=TEXT, size=14), legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0),
                                   hoverlabel=dict(bgcolor="#fff", font_size=14), dragmode=False), **layout})
    figure.update_xaxes(automargin=True, zeroline=False, fixedrange=True)
    figure.update_yaxes(automargin=True, zeroline=False, fixedrange=True)
    st.plotly_chart(figure, width="stretch", config={"displayModeBar": False}, theme=None)
