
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

CANDIDATE_PIPES = [
    "20",
    "133",
    "151",
    "40",
    "201"
]

print("=" * 75)
print("AQUAGUARD - CANDIDATE PIPE COMPARISON")
print("=" * 75)

for pipe_id in CANDIDATE_PIPES:

    pipe = wn.get_link(pipe_id)

    print(f"\nPIPE {pipe_id}")
    print("-" * 45)

    print("Start node:", pipe.start_node_name)
    print("End node:", pipe.end_node_name)

    print(
        f"Length: {pipe.length:.4f} metres"
    )

    print(
        f"Diameter: {pipe.diameter:.4f} metres"
    )

    print(
        f"Roughness: {pipe.roughness}"
    )

    print("Status:", pipe.initial_status)

print("\nInspection completed.")
