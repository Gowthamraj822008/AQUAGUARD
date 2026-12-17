
import numpy as np
import pandas as pd

from simulation import run_scenario
from localizer import (
    CANDIDATE_PIPES,
    get_fingerprint,
    LEAK_SIZE_CM
)

print("=" * 65)
print("       AQUAGUARD - LOCALISATION VALIDATION")
print("=" * 65)

print("\nGenerating normal baseline...")
normal = run_scenario()

# Generate candidate fingerprints once
candidate_fingerprints = {}

for pipe in CANDIDATE_PIPES:

    print(f"\nBuilding fingerprint for pipe {pipe}...")

    data = run_scenario(
        leak_diameter_cm=LEAK_SIZE_CM,
        leak_pipe=pipe
    )

    fingerprint, _ = get_fingerprint(normal, data)

    candidate_fingerprints[pipe] = fingerprint

matrix = pd.DataFrame(candidate_fingerprints).T

# Fixed scaling for all test cases
sensor_scale = matrix.std(axis=0).clip(lower=0.0001)

results = []

# Test each candidate as the unknown leak
for actual_pipe in CANDIDATE_PIPES:

    print(f"\nTesting unknown leak on pipe {actual_pipe}...")

    observed = run_scenario(
        leak_diameter_cm=LEAK_SIZE_CM,
        leak_pipe=actual_pipe
    )

    unknown, _ = get_fingerprint(normal, observed)

    distances = {}

    for candidate_pipe, fingerprint in candidate_fingerprints.items():

        difference = (
            fingerprint - unknown
        ) / sensor_scale

        distances[candidate_pipe] = np.sqrt(
            np.mean(difference ** 2)
        )

    ranked = sorted(
        distances.items(),
        key=lambda item: item[1]
    )

    predicted_pipe = ranked[0][0]

    results.append({
        "Actual Pipe": actual_pipe,
        "Predicted Pipe": predicted_pipe,
        "Correct": actual_pipe == predicted_pipe,
        "Distance": ranked[0][1]
    })

# Display validation results
summary = pd.DataFrame(results)

print("\n" + "=" * 65)
print("             LOCALISATION VALIDATION")
print("=" * 65)

print(summary.to_string(index=False))

accuracy = summary["Correct"].mean() * 100

print(f"\nTop-1 localisation accuracy: {accuracy:.1f}%")
print(
    f"Correctly localised: "
    f"{summary['Correct'].sum()}/{len(summary)}"
)

summary.to_csv(
    "localization_validation.csv",
    index=False
)

print("\nSaved: localization_validation.csv")
