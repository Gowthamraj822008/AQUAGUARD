
import wntr

wn = wntr.network.WaterNetworkModel("Net3")
wn.options.time.duration = 24 * 60 * 60

sim = wntr.sim.WNTRSimulator(wn)
results = sim.run_sim()

print("=" * 60)
print("AQUAGUARD - CORRECTED NETWORK INSPECTION")
print("=" * 60)

# ==========================================
# 1. INSPECT TANK LEVELS
# ==========================================

print("\nTANK LEVELS")
print("-" * 50)

tank_heads = results.node["head"]

selected_times = [18, 19, 20, 21, 22, 23, 24]

for tank_name in wn.tank_name_list:

    tank = wn.get_node(tank_name)

    # Convert tank hydraulic head to water level
    levels = tank_heads[tank_name] - tank.elevation

    print(f"\nTank: {tank_name}")
    print("Elevation:", tank.elevation)

    for hour in selected_times:
        timestamp = hour * 3600

        if timestamp in levels.index:
            print(
                f"Hour {hour}: "
                f"{levels.loc[timestamp]:.4f} m"
            )

# ==========================================
# 2. INSPECT DEMAND PATTERNS
# ==========================================

print("\nDEMAND PATTERNS")
print("-" * 50)

for pattern_name in wn.pattern_name_list:

    pattern = wn.get_pattern(pattern_name)

    print(f"\nPattern {pattern_name}:")
    print("Hourly multipliers:", pattern.multipliers)

# ==========================================
# 3. INSPECT NETWORK CONTROLS
# ==========================================

print("\nNETWORK CONTROLS")
print("-" * 50)

for control_name in wn.control_name_list:

    control = wn.get_control(control_name)

    print(f"\n{control_name}")
    print(control)

print("\nINSPECTION COMPLETED!")
