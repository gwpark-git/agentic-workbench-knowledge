"""Explicit synthetic template calculation; never consumes returned agent code.

"""
import math
import time


def synthetic_decay(task_root, *, rate=1.25, upper=4.0, steps=10000, timeout=30.0):
    """Use the public fixed template, then NumPy/Matplotlib for local display.

    task_root is explicit caller-owned output. This operation launches the
    template's fixed synthetic worker, never native AI or proposed Python.
    """
    if type(timeout) not in (int, float) or not math.isfinite(timeout) or not 0 < timeout <= 60:
        raise ValueError("Synthetic wait timeout must be finite and within60seconds.")
    import numpy as np
    import matplotlib.pyplot as plt
    from wb_interactive import LocalClient

    client = LocalClient(task_root, allowed_operations=("integrate_decay",))
    task_id = client.submit({"operation": "integrate_decay",
                             "parameters": {"rate": rate, "upper": upper, "steps": steps},
                             "policy": {"execution": "sandbox", "data_access": "synthetic"}})
    deadline = time.monotonic() + timeout
    while client.status(task_id)["state"] not in {"succeeded", "failed", "cancelled"}:
        if time.monotonic() >= deadline:
            error = TimeoutError("Synthetic wait ended; inspect the retained task_id through the public template client.")
            error.task_id = task_id
            raise error
        time.sleep(min(0.05, max(0, deadline - time.monotonic())))
    result = client.result(task_id)
    if result["state"] != "succeeded":
        raise RuntimeError("The fixed synthetic template did not succeed.")
    series = result["result"]["series"]
    x, y = np.asarray(series["x"], dtype=float), np.asarray(series["y"], dtype=float)
    with plt.style.context("default"):
        figure, axes = plt.subplots()
        axes.plot(x, y, label="synthetic exp(-rate*x)")
        axes.set(xlabel="synthetic x", ylabel="response")
        axes.legend()
    return {"task_id": task_id, "result": result, "figure": figure, "axes": axes,
            "plot_grid_trapezoid": float(np.trapezoid(y, x)), "generated_code_executed": False}
