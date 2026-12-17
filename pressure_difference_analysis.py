
import pandas as pd
import matplotlib.pyplot as plt

# Load previously generated pressure data
df = pd.read_csv("pressure_time_series.csv")

time_hours = df["Time_seconds"] / 3600

sensor_nodes = ["20", "15", "40", "60"]

print("AQUAGUARD - PRESSURE DIFFERENCE ANALYSIS")
print("=" * 55)

plt.figure(figsize=(11, 6))

for node in sensor_nodes:

    column = f"{node}_change"

    # Negative values indicate pressure reduction
    pressure_change = df[column]

    min_index = pressure_change.idxmin()
    max_drop = -pressure_change.loc[min_index]
    max_drop_time = time_hours.loc[min_index]

    print(f"\nJunction {node}")
    print("Maximum pressure drop:", round(max_drop, 6), "m")
    print("Time of maximum drop:", round(max_drop_time, 2), "hours")

    plt.plot(
        time_hours,
        pressure_change,
        marker="o",
        label=f"Junction {node}"
    )

# Mark leak start
plt.axvline(
    x=5,
    linestyle="--",
    label="Leak starts at hour 5"
)

plt.axhline(y=0, color="black", linewidth=0.8)

plt.xlabel("Time (hours)")
plt.ylabel("Pressure Change (m)")
plt.title("AquaGuard - Pressure Difference Over 24 Hours")

plt.legend()
plt.grid(True, alpha=0.3)
plt.tight_layout()

plt.savefig("pressure_difference_analysis.png", dpi=150)

print("\nGraph saved as pressure_difference_analysis.png")
