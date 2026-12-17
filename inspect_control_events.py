
import wntr
import pandas as pd

wn = wntr.network.WaterNetworkModel("Net3")
wn.options.time.duration = 24 * 60 * 60

sim = wntr.sim.WNTRSimulator(wn)
results = sim.run_sim()

print("=" * 65)
print("AQUAGUARD - CONTROL EVENT INVESTIGATION")
print("=" * 65)

# Extract link status and flow data
status = results.link["status"]
flow = results.link["flowrate"]

# Inspect Tank 1
tank = wn.get_node("1")
tank_levels = results.node["head"]["1"] - tank.elevation

# Inspect pump 335 and pipe 330
links_to_inspect = ["335", "330"]

print("\nTANK 1, PUMP 335 AND PIPE 330")
print("-" * 65)

for hour in range(18, 25):

    timestamp = hour * 3600

    print(f"\nHOUR {hour}")
    print("Tank 1 level:", round(tank_levels.loc[timestamp], 4), "m")

    for link_name in links_to_inspect:

        print(
            link_name,
            "| Status:", status.loc[timestamp, link_name],
            "| Flow:", round(flow.loc[timestamp, link_name], 5)
        )

print("\nINVESTIGATION COMPLETED!")
