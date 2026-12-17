
import pandas as pd

df = pd.read_csv("aquaguard_detection_details.csv")

# Focus on the suspicious time interval
df = df[
    df["Time_Hours"].between(20, 21.5)
]

for diameter in sorted(df["Leak_Diameter_cm"].unique()):

    subset = df[df["Leak_Diameter_cm"] == diameter]

    print("\n" + "=" * 75)
    print(f"LEAK DIAMETER: {diameter} cm")
    print("=" * 75)

    pivot = subset.pivot_table(
        index="Time_Hours",
        columns="Sensor_Node",
        values="Pressure_Residual_m"
    )

    print(pivot.round(4).to_string())
