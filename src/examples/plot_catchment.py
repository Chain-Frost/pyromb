"""Interactive demonstration of the reusable headless plotting API."""

import matplotlib.pyplot as plt

from pyromb.network import inspect_features
from pyromb.plotting import plot_geometry, plot_incidence


def plot_catchment(connected, tr, tc, tb):
    """Display a catchment and both legacy incidence views."""
    plot_geometry(inspect_features(tc, tb, tr), ax=plt.subplots(figsize=(10, 7))[1])
    for matrix, title in zip(connected, ("Downstream", "Upstream"), strict=True):
        plot_incidence(matrix, ax=plt.subplots()[1], title=title)
    plt.show()
