
import wntr
import numpy as np
import pandas as pd

# ==========================================
# AQUAGUARD: CONTROL EVENT COMPARISON
# ==========================================

DURATION = 24 * 3600
HYDRAULIC_STEP = 300

PIPE_NAME = "20"
LEAK_DIAMETER_CM = 1

def run_network(with_leak=False):

    wn = wntr.network.WaterNetworkModel("Net3")

    wn.options.time.duration = DURATION
    wn.options.time.hydraulic_timestep = HYDRAULIC_STEP
    wn.options.time.report_timestep = HYDRAULIC_STEP

    if with_leak:

        diameter_m = LEAK_DIAMETER_CM / 100
        area = np.pi * (diameter_m / 2) ** 2

        leak_node_name = PIPE_NAME + "_leak_node"

        wn = wntr.morph.split_pipe(
            wn,
            PIPE_NAME,
            PIPE_NAME + "_B",
            leak_node_name,
            split_at_point=0.5
        )

        wn.get_node(leak_node_name).add_leak(
            wn,
            area=area,
            start_time=5 * 3600,
            end_time=DURATION
        )

    simulator = wntr.sim.WNTRSimulator(wn)
    results = simulator.run_sim()

    return wn, results


print("=" * 65)
print("AQUAGUARD - NORMAL VS LEAK CONTROL COMPARISON")
print("=" * 65)

print("\nRunning normal network...")
wn_normal, normal = run_network(False)

print("Running leaking network...")
wn_leak, leaking = run_network(True)

# ==========================================
# 1. EXTRACT OPERATING DATA
# ==========================================

def extract_data(wn, results, label):

    tank = wn.get_node("1")

    levels = (
        results.node["head"]["1"] - tank.elevation
    )

    pump_status = results.link["status"]["335"]
    pipe_status = results.link["status"]["330"]

    df = pd.DataFrame({
        "Tank_Level": levels,
        "Pump_335_Status": pump_status,
        "Pipe_330_Status": pipe_status
    })

    df.index.name = "Time_seconds"
    df["Scenario"] = label

    return df


normal_df = extract_data(
    wn_normal, normal, "Normal"
)

leak_df = extract_data(
    wn_leak, leaking, "Leak"
)

# ==========================================
# 2. COMPARE HOURS 20 TO 24
# ==========================================

print("\nCONTROL STATES FROM HOUR 20 TO 24")
print("=" * 65)

for label, df in [
    ("NORMAL NETWORK", normal_df),
    ("LEAK NETWORK", leak_df)
]:

    print(f"\n{label}")

    selected = df[
        (df.index >= 20 * 3600) &
        (df.index <= 24 * 3600)
    ]

    selected = selected.copy()
    selected["Hour"] = selected.index / 3600

    print(
        selected[
            [
                "Hour",
                "Tank_Level",
                "Pump_335_Status",
                "Pipe_330_Status"
            ]
        ].to_string(index=False)
    )

# ==========================================
# 3. IDENTIFY CONTROL TRANSITIONS
# ==========================================

def show_transitions(df, label):

    print(f"\n{label} - CONTROL TRANSITIONS")

    for column in [
        "Pump_335_Status",
        "Pipe_330_Status"
    ]:

        changes = df[column].ne(df[column].shift())

        transition_rows = df[changes]

        print(f"\n{column}")

        for timestamp, row in transition_rows.iterrows():

            if timestamp >= 18 * 3600:

                print(
                    f"Time: {timestamp / 3600:.2f} hours | "
                    f"Status: {row[column]} | "
                    f"Tank level: {row['Tank_Level']:.4f} m"
                )


show_transitions(normal_df, "NORMAL NETWORK")
show_transitions(leak_df, "LEAK NETWORK")

print("\nCONTROL COMPARISON COMPLETED!")
