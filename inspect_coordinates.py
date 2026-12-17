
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

print("=" * 60)
print("       AQUAGUARD - NETWORK COORDINATE INSPECTION")
print("=" * 60)

nodes_with_coordinates = 0

for node_name in wn.node_name_list:

    node = wn.get_node(node_name)
    coordinates = node.coordinates

    if coordinates is not None:
        if len(coordinates) == 2:
            x, y = coordinates

            if x is not None and y is not None:
                nodes_with_coordinates += 1

print("\nTotal nodes:", len(wn.node_name_list))
print("Nodes with coordinates:", nodes_with_coordinates)

print("\nSample node coordinates:")

for node_name in wn.node_name_list[:10]:

    node = wn.get_node(node_name)

    print(
        node_name,
        "->",
        node.coordinates
    )

print("\nSample pipe connections:")

for pipe_name in wn.pipe_name_list[:10]:

    pipe = wn.get_link(pipe_name)

    print(
        pipe_name,
        "->",
        pipe.start_node_name,
        "to",
        pipe.end_node_name
    )

print("\nInspection completed.")
