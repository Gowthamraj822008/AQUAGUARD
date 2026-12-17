
from pathlib import Path
import wntr

NETWORK_FILE = (
    Path(wntr.__file__).parent
    / "library"
    / "networks"
    / "Net3.inp"
)

SENSOR_NODES = ["20", "15", "40"]

wn = wntr.network.WaterNetworkModel(str(NETWORK_FILE))

print("=" * 65)
print("       AQUAGUARD - CANDIDATE LEAK PIPE INSPECTION")
print("=" * 65)

for sensor in SENSOR_NODES:

    print(f"\nPipes connected to sensor node {sensor}:")
    print("-" * 45)

    found = False

    for pipe_name in wn.pipe_name_list:

        pipe = wn.get_link(pipe_name)

        start = pipe.start_node_name
        end = pipe.end_node_name

        if start == sensor or end == sensor:
            found = True

            print(
                f"Pipe: {pipe_name:10s} | "
                f"From: {start:8s} | "
                f"To: {end:8s} | "
                f"Length: {pipe.length:.2f} m"
            )

    if not found:
        print("No directly connected pipes found.")

print("\nInspection completed.")
