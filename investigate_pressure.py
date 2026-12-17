
import pandas as pd

df = pd.read_csv("pressure_time_series.csv")

print("=" * 65)
print("AQUAGUARD - INVESTIGATING THE HOUR 22 PRESSURE JUMP")
print("=" * 65)

# Inspect the final five hourly observations
df["Time_hours"] = df["Time_seconds"] / 3600

selected = df[df["Time_hours"].between(20, 24)]

for node in ["20", "15", "40", "60"]:

    print(f"\nJUNCTION {node}")
    print("-" * 45)

    columns = [
        "Time_hours",
        f"{node}_normal",
        f"{node}_leak",
        f"{node}_change"
    ]

    print(selected[columns].to_string(index=False))

print("\nInvestigation completed.")
