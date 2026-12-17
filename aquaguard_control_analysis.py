
import wntr
import numpy as np
import pandas as pd

DURATION = 24 * 3600
TIME_STEP = 300

PIPE_NAME = "20"
LEAK_START = 5 * 3600

SENSORS = ["15", "20", "40"]

def run_case(diameter_cm=None):

    wn = wntr.network.WaterNetworkModel("Net3")

    wn.options.time.duration = DURATION
    wn.options.time.hydraulic_timestep = TIME_STEP
    wn.options.time.report_timestep = TIME_STEP

    if diameter_cm is not None:

        area = np.pi * (diameter_cm / 200) ** 2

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


rows = []

for diameter in [None, 2, 5]:

    label = "Normal" if diameter is None else f"{diameter}cm"

    wn, results = run_case(diameter)

    pressure = results.node["pressure"]
    head = results.node["head"]
    flow = results.link["flowrate"]

    tank = wn.get_node("1")

    for timestamp in range(20 * 3600, 22 * 3600 + 1, TIME_STEP):

        rows.append({

            "Scenario": label,
            "Hour": timestamp / 3600,

            "Tank1_Level_m":
                head.loc[timestamp, "1"] - tank.elevation,

            "Pump335_Flow":
                flow.loc[timestamp, "335"],

            "Pipe330_Flow":
                flow.loc[timestamp, "330"],

            "Node15_Pressure":
                pressure.loc[timestamp, "15"],

            "Node20_Pressure":
                pressure.loc[timestamp, "20"],

            "Node40_Pressure":
                pressure.loc[timestamp, "40"]

        })


df = pd.DataFrame(rows)

df.to_csv("aquaguard_control_analysis.csv", index=False)

print(df.to_string(index=False))

print("\nSaved aquaguard_control_analysis.csv")
