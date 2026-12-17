
import wntr
from pathlib import Path

NETWORK_FILE = (
    Path(wntr.__file__).parent
    / "library"
    / "networks"
    / "Net3.inp"
)

wn = wntr.network.WaterNetworkModel(
    str(NETWORK_FILE)
)

pipe_name = "20"
pipe = wn.get_link(pipe_name)

print("AQUAGUARD - PIPE INSPECTION")
print("=" * 50)

print("\nPIPE PROPERTIES")

print("Pipe name:", pipe_name)
print("Start node:", pipe.start_node_name)
print("End node:", pipe.end_node_name)
print("Pipe length:", pipe.length, "metres")
print("Pipe diameter:", pipe.diameter, "metres")
print("Pipe diameter:", pipe.diameter * 100, "cm")
print("Roughness:", pipe.roughness)
print("Status:", pipe.initial_status)

# ---------------------------------------------
# CONNECTED NODE INSPECTION
# ---------------------------------------------

print("\nCONNECTED NODES")
print("=" * 50)

for node_name in [
    pipe.start_node_name,
    pipe.end_node_name
]:

    node = wn.get_node(node_name)

    print("\nNode:", node_name)
    print("Elevation:", node.elevation)

    print("Connected links:")

    for link_name in wn.get_links_for_node(
        node_name
    ):

        link = wn.get_link(link_name)

        print(
            f"  Link {link_name}: "
            f"{link.start_node_name} -> "
            f"{link.end_node_name}"
        )

# ---------------------------------------------
# ALL JUNCTIONS
# ---------------------------------------------

print("\nALL NETWORK JUNCTIONS")
print("=" * 50)

for name, node in wn.junctions():

    print(
        f"Junction {name}: "
        f"Elevation = {node.elevation}"
    )

print("\nInspection completed.")

print("\nDOWNSTREAM PIPE INSPECTION")
print("=" * 50)

for pipe_id in ["133"]:

    pipe = wn.get_link(pipe_id)

    print("\nPipe:", pipe_id)
    print("Start:", pipe.start_node_name)
    print("End:", pipe.end_node_name)
    print("Length:", pipe.length)
    print("Diameter:", pipe.diameter)
    print("Roughness:", pipe.roughness)

print("\nJUNCTION 127")

node = wn.get_node("127")

print("Elevation:", node.elevation)

print("Connected links:")

for link_id in wn.get_links_for_node("127"):

    link = wn.get_link(link_id)

    print(
        f"{link_id}: "
        f"{link.start_node_name} -> "
        f"{link.end_node_name}"
    )
