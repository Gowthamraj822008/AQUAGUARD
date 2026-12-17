
import pandas as pd

from simulation import run_scenario
from detector import detect_leak

LEAK_SIZES = [1, 2, 3, 5]

print("=" * 65)
print("          AQUAGUARD - LEAK SIZE VALIDATION")
print("=" * 65)

# Run normal scenario once
print("\nGenerating normal baseline...")
normal = run_scenario()

results = []

for size in LEAK_SIZES:

    print(f"\nTesting {size} cm leak...")

    observed = run_scenario(leak_diameter_cm=size)

    report, residuals = detect_leak(normal, observed)

    alerts = report[report["leak_detected"]]

    valid = report["valid_operating_state"]

    if not alerts.empty:
        detection_time = alerts.index[0]
        status = "DETECTED"
    else:
        detection_time = None
        status = "NOT DETECTED"

    # Maximum pressure drop in valid operating-state comparisons
    maximum_drop = (
        -residuals.loc[valid].min().max()
        if valid.any()
        else None
    )

    results.append({
        "Leak Size (cm)": size,
        "Detection Status": status,
        "Detection Time (h)": detection_time,
        "Maximum Pressure Drop (m)": maximum_drop,
        "Valid Readings": int(valid.sum())
    })

# Display results
summary = pd.DataFrame(results)

print("\n" + "=" * 65)
print("                 VALIDATION SUMMARY")
print("=" * 65)

print(summary.to_string(index=False))

summary.to_csv("leak_size_validation.csv", index=False)

print("\nSaved: leak_size_validation.csv")
