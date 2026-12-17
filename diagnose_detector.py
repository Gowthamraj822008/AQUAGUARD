
import pandas as pd
import numpy as np

df = pd.read_csv("aquaguard_detection_details.csv")

print("=" * 65)
print("AQUAGUARD - EXTREME Z-SCORE INVESTIGATION")
print("=" * 65)

# Sort by absolute Z-score
df["Absolute_Z"] = df["Z_Score"].abs()

# Show the largest anomalies
top = df.sort_values(
    "Absolute_Z",
    ascending=False
).head(15)

print("\nTOP 15 EXTREME Z-SCORES")
print("-" * 65)

print(
    top[
        [
            "Leak_Diameter_cm",
            "Time_Hours",
            "Sensor_Node",
            "Pressure_Residual_m",
            "Z_Score",
            "Anomaly"
        ]
    ].to_string(index=False)
)

# Summarise by leak size
print("\nSUMMARY BY LEAK SIZE")
print("-" * 65)

for diameter, group in df.groupby("Leak_Diameter_cm"):

    print(f"\nLeak diameter: {diameter} cm")

    print(
        "Maximum absolute residual:",
        round(group["Pressure_Residual_m"].abs().max(), 6),
        "m"
    )

    print(
        "Maximum absolute Z-score:",
        round(group["Absolute_Z"].max(), 3)
    )

    print(
        "Mean absolute residual:",
        round(group["Pressure_Residual_m"].abs().mean(), 6),
        "m"
    )

print("\nDIAGNOSTIC COMPLETED!")
