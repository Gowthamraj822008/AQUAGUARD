
import streamlit as st

from network_map import (
    build_network_figure,
    get_pipe_information
)

st.set_page_config(
    page_title="AquaGuard GIS Network",
    page_icon="💧",
    layout="wide"
)

st.title("💧 AquaGuard")
st.caption(
    "HYDRAULIC DIGITAL TWIN  /  NETWORK ASSET MONITORING"
)

st.divider()

left, right = st.columns([3.5, 1])

with left:

    st.subheader("Water Distribution Network")

    selected_pipe = st.selectbox(
        "Select pipeline",
        ["20", "133", "151", "40", "201"]
    )

    fig = build_network_figure(
        highlight_pipe=selected_pipe
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
        config={
            "scrollZoom": True,
            "displaylogo": False,
            "modeBarButtonsToRemove": [
                "lasso2d",
                "select2d"
            ]
        }
    )

with right:

    info = get_pipe_information(selected_pipe)

    st.subheader("Asset Information")

    st.metric(
        "Selected Pipeline",
        f"Pipe {info['pipe']}"
    )

    st.markdown("**Component details**")

    st.write("Type: Pipeline")
    st.write("Status: Selected for inspection")
    st.write(f"From: {info['start']}")
    st.write(f"To: {info['end']}")
    st.write(f"Length: {info['length']:.2f} m")
    st.write(f"Diameter: {info['diameter']:.3f} m")
    st.write(f"Roughness: {info['roughness']}")

    st.divider()

    st.markdown("**Monitoring sensors**")

    st.write("Node 20")
    st.write("Node 15")
    st.write("Node 40")

    st.info(
        "The red pipeline represents the selected "
        "candidate pipe, not an independently confirmed "
        "physical leak."
    )
