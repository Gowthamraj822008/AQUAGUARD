
import wntr
import folium

from pathlib import Path
from streamlit_folium import st_folium


# =========================================================
# AQUAGUARD - INTERACTIVE NET3 ENGINEERING MAP
# =========================================================

NETWORK_FILE = (
    Path(wntr.__file__).parent
    / "library"
    / "networks"
    / "Net3.inp"
)

SENSOR_NODES = ["20", "15", "40"]


# =========================================================
# LOAD NETWORK
# =========================================================

def load_network():

    return wntr.network.WaterNetworkModel(
        str(NETWORK_FILE)
    )


# =========================================================
# NODE COORDINATES
# =========================================================

def get_coordinates(wn, node_name):

    node = wn.get_node(str(node_name))

    if node.coordinates is None:
        return None

    x, y = node.coordinates

    if x is None or y is None:
        return None

    return float(x), float(y)


# =========================================================
# PIPE INFORMATION
# =========================================================

def get_pipe_information(pipe_name):

    wn = load_network()

    pipe = wn.get_link(str(pipe_name))

    return {
        "pipe": str(pipe_name),
        "start": pipe.start_node_name,
        "end": pipe.end_node_name,
        "length": pipe.length,
        "diameter": pipe.diameter,
        "roughness": pipe.roughness
    }


# =========================================================
# CREATE INTERACTIVE MAP
# =========================================================

def build_network_map(highlight_pipe=None):

    wn = load_network()

    highlight_pipe = (
        str(highlight_pipe)
        if highlight_pipe is not None
        else None
    )

    # -----------------------------------------------------
    # COLLECT ALL NODE COORDINATES
    # -----------------------------------------------------

    coordinates = {}

    for node_name in wn.node_name_list:

        point = get_coordinates(
            wn,
            node_name
        )

        if point is not None:
            coordinates[str(node_name)] = point

    if not coordinates:

        raise ValueError(
            "No network coordinates available."
        )

    all_x = [p[0] for p in coordinates.values()]
    all_y = [p[1] for p in coordinates.values()]

    min_x, max_x = min(all_x), max(all_x)
    min_y, max_y = min(all_y), max(all_y)

    center_x = (min_x + max_x) / 2
    center_y = (min_y + max_y) / 2

    # -----------------------------------------------------
    # CREATE MAP USING LOCAL COORDINATES
    # -----------------------------------------------------

    network_map = folium.Map(
        location=[center_y, center_x],
        crs="Simple",
        tiles=None,
        zoom_start=0,
        min_zoom=-3,
        max_zoom=6,
        control_scale=False,
        prefer_canvas=True
    )

    network_map.options["zoomSnap"] = 0.25
    network_map.options["zoomDelta"] = 0.5
    network_map.options["wheelPxPerZoomLevel"] = 80

    # -----------------------------------------------------
    # DARK ENGINEERING MAP BACKGROUND
    # -----------------------------------------------------

    background = """
    <style>
    .leaflet-container {
        background: #101923 !important;
        font-family: Arial, sans-serif;
    }

    .leaflet-control-zoom a {
        background: #1b2a39 !important;
        color: white !important;
        border-color: #42566b !important;
    }

    .leaflet-popup-content-wrapper,
    .leaflet-popup-tip {
        background: #1b2a39;
        color: white;
    }

    .leaflet-tooltip {
        background: #172635;
        color: white;
        border: 1px solid #00cfe8;
    }
    </style>
    """

    network_map.get_root().html.add_child(
        folium.Element(background)
    )

    # -----------------------------------------------------
    # 1. NORMAL PIPELINES
    # -----------------------------------------------------

    pipeline_group = folium.FeatureGroup(
        name="Water Pipelines",
        show=True
    )

    for pipe_name in wn.pipe_name_list:

        name = str(pipe_name)

        pipe = wn.get_link(name)

        start = coordinates.get(
            str(pipe.start_node_name)
        )

        end = coordinates.get(
            str(pipe.end_node_name)
        )

        if start is None or end is None:
            continue

        x1, y1 = start
        x2, y2 = end

        is_highlighted = (
            name == highlight_pipe
        )

        if is_highlighted:
            color = "#FF4057"
            weight = 7
        else:
            color = "#4387B8"
            weight = 3

        popup_html = f"""
        <div style="
            background:#1b2a39;
            color:white;
            padding:8px;
            min-width:170px;
        ">
            <h4 style="color:#00D9FF">
                PIPE {name}
            </h4>

            <b>From:</b> {pipe.start_node_name}<br>
            <b>To:</b> {pipe.end_node_name}<br>
            <b>Length:</b> {pipe.length:.2f} m<br>
            <b>Diameter:</b> {pipe.diameter:.3f} m<br>
            <b>Roughness:</b> {pipe.roughness}<br>
            <br>
            <b>Click this pipeline to inspect it.</b>
        </div>
        """

        # Actual selectable pipeline
        folium.PolyLine(
            locations=[
                [y1, x1],
                [y2, x2]
            ],
            color=color,
            weight=weight,
            opacity=0.95,
            tooltip=f"Pipeline {name}",
            popup=folium.Popup(
                popup_html,
                max_width=250
            )
        ).add_to(pipeline_group)

        # Invisible, clickable selection target
        # at the pipeline midpoint.
        midpoint_x = (x1 + x2) / 2
        midpoint_y = (y1 + y2) / 2

        folium.CircleMarker(
            location=[
                midpoint_y,
                midpoint_x
            ],
            radius=8,
            color="#FFFFFF",
            weight=8,
            opacity=0.01,
            fill=True,
            fill_color="#FFFFFF",
            fill_opacity=0.01,
            popup=folium.Popup(
                f"PIPE_ID:{name}",
                max_width=150
            ),
            tooltip=f"Select Pipe {name}"
        ).add_to(pipeline_group)

    pipeline_group.add_to(network_map)

    # -----------------------------------------------------
    # 2. PUMPS
    # -----------------------------------------------------

    pump_group = folium.FeatureGroup(
        name="Pumps",
        show=True
    )

    for pump_name in wn.pump_name_list:

        pump = wn.get_link(pump_name)

        start = coordinates.get(
            str(pump.start_node_name)
        )

        end = coordinates.get(
            str(pump.end_node_name)
        )

        if start is None or end is None:
            continue

        folium.PolyLine(
            locations=[
                [start[1], start[0]],
                [end[1], end[0]]
            ],
            color="#F5B942",
            weight=5,
            tooltip=f"Pump {pump_name}"
        ).add_to(pump_group)

    pump_group.add_to(network_map)

    # -----------------------------------------------------
    # 3. VALVES
    # -----------------------------------------------------

    valve_group = folium.FeatureGroup(
        name="Valves",
        show=True
    )

    for valve_name in wn.valve_name_list:

        valve = wn.get_link(valve_name)

        start = coordinates.get(
            str(valve.start_node_name)
        )

        end = coordinates.get(
            str(valve.end_node_name)
        )

        if start is None or end is None:
            continue

        folium.PolyLine(
            locations=[
                [start[1], start[0]],
                [end[1], end[0]]
            ],
            color="#B68CFF",
            weight=4,
            dash_array="6, 6",
            tooltip=f"Valve {valve_name}"
        ).add_to(valve_group)

    valve_group.add_to(network_map)

    # -----------------------------------------------------
    # 4. JUNCTIONS
    # -----------------------------------------------------

    junction_group = folium.FeatureGroup(
        name="Junctions",
        show=True
    )

    for node_name in wn.junction_name_list:

        point = coordinates.get(str(node_name))

        if point is None:
            continue

        x, y = point

        folium.CircleMarker(
            location=[y, x],
            radius=3,
            color="#A7B8C9",
            fill=True,
            fill_color="#D8E5EF",
            fill_opacity=0.9,
            weight=1,
            tooltip=f"Junction {node_name}"
        ).add_to(junction_group)

    junction_group.add_to(network_map)

    # -----------------------------------------------------
    # 5. PRESSURE SENSORS
    # -----------------------------------------------------

    sensor_group = folium.FeatureGroup(
        name="Pressure Sensors",
        show=True
    )

    for sensor in SENSOR_NODES:

        point = coordinates.get(str(sensor))

        if point is None:
            continue

        x, y = point

        folium.CircleMarker(
            location=[y, x],
            radius=8,
            color="#FFFFFF",
            weight=2,
            fill=True,
            fill_color="#00D9FF",
            fill_opacity=1,
            tooltip=f"Pressure Sensor - Node {sensor}",
            popup=f"Pressure Sensor at Node {sensor}"
        ).add_to(sensor_group)

        folium.Marker(
            location=[y, x],
            icon=folium.DivIcon(
                html=f"""
                <div style="
                    color:white;
                    font-size:11px;
                    font-weight:bold;
                    text-shadow:1px 1px 3px black;
                    margin-left:9px;
                    margin-top:-12px;
                ">
                    {sensor}
                </div>
                """
            )
        ).add_to(sensor_group)

    sensor_group.add_to(network_map)

    # -----------------------------------------------------
    # 6. TANKS
    # -----------------------------------------------------

    tank_group = folium.FeatureGroup(
        name="Storage Tanks",
        show=True
    )

    for tank_name in wn.tank_name_list:

        point = coordinates.get(str(tank_name))

        if point is None:
            continue

        x, y = point

        folium.Marker(
            location=[y, x],
            tooltip=f"Tank {tank_name}",
            popup=f"Storage Tank {tank_name}",
            icon=folium.Icon(
                color="orange",
                icon="tint",
                prefix="fa"
            )
        ).add_to(tank_group)

    tank_group.add_to(network_map)

    # -----------------------------------------------------
    # 7. RESERVOIRS
    # -----------------------------------------------------

    reservoir_group = folium.FeatureGroup(
        name="Reservoirs",
        show=True
    )

    for reservoir_name in wn.reservoir_name_list:

        point = coordinates.get(
            str(reservoir_name)
        )

        if point is None:
            continue

        x, y = point

        folium.Marker(
            location=[y, x],
            tooltip=f"Reservoir {reservoir_name}",
            popup=f"Reservoir {reservoir_name}",
            icon=folium.Icon(
                color="purple",
                icon="database",
                prefix="fa"
            )
        ).add_to(reservoir_group)

    reservoir_group.add_to(network_map)

    # -----------------------------------------------------
    # 8. APPROXIMATE LEAK MARKER
    # -----------------------------------------------------

    if highlight_pipe is not None:

        if highlight_pipe not in wn.pipe_name_list:

            raise ValueError(
                f"Pipe {highlight_pipe} not found."
            )

        pipe = wn.get_link(highlight_pipe)

        start = coordinates[
            str(pipe.start_node_name)
        ]

        end = coordinates[
            str(pipe.end_node_name)
        ]

        midpoint_x = (start[0] + end[0]) / 2
        midpoint_y = (start[1] + end[1]) / 2

        folium.Marker(
            location=[
                midpoint_y,
                midpoint_x
            ],
            tooltip="Approximate suspected leak location",
            popup=(
                f"Approximate leak location<br>"
                f"Pipe {highlight_pipe}"
            ),
            icon=folium.Icon(
                color="red",
                icon="exclamation-triangle",
                prefix="fa"
            )
        ).add_to(network_map)

    # -----------------------------------------------------
    # 9. LAYER CONTROL
    # -----------------------------------------------------

    folium.LayerControl(
        collapsed=False,
        position="topright"
    ).add_to(network_map)

    # -----------------------------------------------------
    # 10. FIT FULL NETWORK
    # -----------------------------------------------------

    padding = max(
        (max_x - min_x) * 0.06,
        (max_y - min_y) * 0.06,
        1
    )

    network_map.fit_bounds(
        [
            [min_y - padding, min_x - padding],
            [max_y + padding, max_x + padding]
        ]
    )

    # Keep the local engineering coordinate system.
    # No GPS or street-map conversion is performed.

    return network_map


# =========================================================
# RENDER MAP IN STREAMLIT AND RETURN SELECTED PIPE
# =========================================================

def render_network_map(
    highlight_pipe=None,
    key="aquaguard_network_map"
):

    network_map = build_network_map(
        highlight_pipe=highlight_pipe
    )

    map_data = st_folium(
        network_map,
        height=650,
        use_container_width=True,
        returned_objects=[
            "last_object_clicked",
            "last_object_clicked_popup",
            "center",
            "zoom"
        ],
        key=key
    )

    selected_pipe = None

    if map_data:

        popup = map_data.get(
            "last_object_clicked_popup"
        )

        if popup:

            import re

            match = re.search(
                r"PIPE_ID:([A-Za-z0-9_-]+)",
                str(popup)
            )

            if match:
                selected_pipe = match.group(1)

    return selected_pipe
