
from simulation import run_scenario

import wntr
from pathlib import Path


# Load Net3 to inspect pipe dimensions
network_file = (
    Path(wntr.__file__).parent
    / "library"
    / "networks"
    / "Net3.inp"
)

wn = wntr.network.WaterNetworkModel(
    str(network_file)
)

pipe = wn.get_link("20")

pipe_length = pipe.length

print("=" * 55)
print("AQUAGUARD - VARIABLE LEAK POSITION TEST")
print("=" * 55)

print(f"\nPipe 20 length: {pipe_length:.4f} metres")

positions = [0.1, 0.3, 0.5, 0.7, 0.9]

for position in positions:

    distance = position * pipe_length

    print("\n" + "-" * 45)

    print(f"Testing position: {position * 100:.0f}%")
    print(f"Distance from starting junction: {distance:.3f} m")

    data = run_scenario(
        leak_diameter_cm=2,
        leak_pipe="20",
        leak_position=position
    )

    print("Simulation successful.")
    print("Records:", len(data))

print("\nAll position tests completed.")
