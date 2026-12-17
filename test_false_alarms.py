
from simulation import run_scenario
from detector import detect_leak

print("Running normal baseline...")
normal = run_scenario()

print("\nTesting normal operation against itself...")

report, residuals = detect_leak(normal, normal)

alerts = report[report["leak_detected"]]

print("\n========== FALSE ALARM TEST ==========")
print("Total readings:", len(report))
print("Detected alerts:", len(alerts))

if alerts.empty:
    print("PASS: No alerts during identical normal simulation.")
else:
    print("FAIL: Unexpected alerts during normal simulation.")
    print(alerts.to_string())

print("\nFalse alarm test completed.")
