
import wntr
import pandas as pd
import matplotlib.pyplot as plt

# --------------------------------
# 1. LOAD THE NET3 WATER NETWORK
# --------------------------------

print("Loading Net3 water distribution network...")

wn = wntr.network.WaterNetworkModel("Net3")

# Set simulation duration to 24 hours
wn.options.time.duration = 24 * 60 * 60

# --------------------------------
# 2. RUN HYDRAULIC SIMULATION
# --------------------------------

print("Running 24-hour hydraulic simulation...")

sim = wntr.sim.EpanetSimulator(wn)
results = sim.run_sim()

print("Simulation completed successfully!")

# --------------------------------
# 3. EXTRACT PRESSURE DATA
# --------------------------------

pressure = results.node["pressure"]

# Pressure readings at the 5-hour mark
pressure_at_5hr = pressure.loc[5 * 60 * 60]

print("\nPressure readings at 5 hours:")
print(pressure_at_5hr.head(15))

# --------------------------------
# 4. DISPLAY NETWORK INFORMATION
# --------------------------------

print("\nNETWORK INFORMATION")
print("-------------------")

print("Number of nodes:", wn.num_nodes)
print("Number of links:", wn.num_links)
print("Number of junctions:", wn.num_junctions)
print("Number of pipes:", wn.num_pipes)

# --------------------------------
# 5. PLOT PRESSURE DISTRIBUTION
# --------------------------------

print("\nGenerating network pressure plot...")

wntr.graphics.plot_network(
    wn,
    node_attribute=pressure_at_5hr,
    node_size=30,
    title="Net3 Water Network - Pressure at 5 Hours"
)

plt.tight_layout()
plt.show()

# --------------------------------
# 6. SAVE PRESSURE DATA
# --------------------------------

pressure.to_csv("net3_pressure_data.csv")

print("\nPressure data saved to net3_pressure_data.csv")
print("AquaGuard initial simulation finished!")
