
import pandas as pd

df = pd.read_csv("aquaguard_detection_details.csv")

# Focus on sensor node 60 and suspicious time period
df = df[
    (df["Sensor_Node"] == 60) &
    (df["Time_Hours"].between(19, 22))
]

for diameter in sorted(df["Leak_Diameter_cm"].unique()):

    subset = df[df["Leak_Diameter_cm"] == diameter]

    print("\n" + "=" * 65)
    print(f"LEAK DIAMETER: {diameter} cm")
    print("=" * 65)

    print(
        subset[
            [
                "Time_Hours",
                "Pressure_Residual_m",
                "Z_Score",
                "Anomaly"
            ]
        ].to_string(index=False)
    )
