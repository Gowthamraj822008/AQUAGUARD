
import wntr
import numpy as np
import pandas as pd

DURATION = 24 * 3600
TIME_STEP = 300

PIPE_NAME = "20"
LEAK_START = 5 * 3600

def run_case(diameter_cm=None):

    wn = wntr.network.WaterNetworkModel("Net3")

    wn.options.time.duration = DURATION
    wn.options.time.hydraulic_timestep = TIME_STEP
    wn.options.time.report_timestep = TIME_STEP

    if diameter_cm is not None:

        diameter_m = diameter_cm / 100
        area = np.pi * (diameter_m / 2) ** 2

        wn = wntr.morph.split_pipe(
            wn,
            PIPE_NAME,
            PIPE_NAME + "_B",
            PIPE_NAME + "_leak_node",
            split_at_point=0.5
        )

        wn.get_node("20_leak_node").add_leak(
            wn,
            area=area,
            start_time=LEAK_START,
            end_time=DURATION
        )

    results = wntr.sim.WNTRSimulator(wn).run_sim()

    return wn, results


for diameter in [None, 2, 5]:

    label = "NORMAL" if diameter is None else f"{diameter} CM LEAK"

    print("\n", "=" * 60)
    print(label)
    print("=" * 60)

    wn, results = run_case(diameter)

    pressure = results.node["pressure"]
    tank_level = results.node["pressure"].get("1")

    selected_times = [
        20.0, 20.25, 20.5, 20.75,
        21.0, 21.25, 21.333333, 21.416667, 21.5
    ]

    for hour in selected_times:

        timestamp = round(hour * 3600 / TIME_STEP) * TIME_STEP

        print(f"\nHour: {hour:.3f}")

        for node in ["15", "20", "40", "60"]:
            print(
                f"Node {node} pressure: "
                f"{pressure.loc[timestamp, node]:.4f} m"
            )

        for tank in wn.tank_name_list:
            print(
                f"Tank {tank} level: "
                f"{results.node['head'].loc[timestamp, tank] - wn.get_node(tank).elevation:.4f} m"
            )

    print("\nPump and pipe status around event:")
    print("Inspecting available link result columns...")

    for link in ["335", "330"]:
        if link in results.link["flowrate"].columns:
            print(f"\nLink {link} flow:")
            print(
                results.link["flowrate"]
                .loc[20 * 3600:22 * 3600, link]
                .to_string()
            )

