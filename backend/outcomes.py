NORMAL = {"Local", "Remote", "EVDisconnected"}
ABNORMAL = {"EmergencyStop", "PowerLoss", "HardReset"}


def classify(meter_start, meter_stop, reason, had_fault):
    if meter_start is None:
        return "unknown", "missing_start"
    if meter_stop < meter_start:
        return "unknown", "invalid_meter"
    if had_fault:
        return "failed", "fault"
    if meter_stop - meter_start < 100:  # under 0.1 kWh
        return "failed", "low_energy"
    if reason in ABNORMAL:
        return "failed", reason
    if reason in NORMAL:
        return "successful", reason
    return "unknown", reason