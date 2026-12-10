
import numpy as np
import matplotlib.pyplot as plt

# ============================================================
# USER PARAMETERS (all in microseconds)
# ============================================================

def plotting(b,s,w,e,g):


# b_us = 1.15      # RX pretrigger start offset from TX start
# s_us = 0.75      # Pulse setup time
# w_us = 0.15      # Pulse width
# e_us = 0.3       # Pulse holdover after pulse
# g_us = 0.25      # RX pretrigger stop offset from TX stop

    b_us = b
    s_us = s
    w_us = w
    e_us = e
    g_us = g

# BAlLOON TEST PULSE

# b_us = 1
# s_us = 0.0
# w_us = 61
# e_us = -0.5
# g_us = 0.5

# ============================================================
# VALIDATION
# ============================================================

    # assert b_us >= 0, "b must be >= 0"
    # assert s_us >= 0, "s must be >= 0"
    # assert w_us > 0, "w must be > 0"

    if b_us < 0 or s_us < 0 or w_us <= 0:
        print("ERROR DECTECTOR Alex")
        return False

    # ============================================================
    # TIMING CALCULATIONS (microseconds)
    # ============================================================

    # TX pretrigger
    tx_pre_start = 0.0
    tx_pre_end = s_us + w_us + e_us
    print(f"tx_pre_end: {tx_pre_end}")

    # RX pretrigger
    rx_pre_start = b_us
    rx_pre_end = tx_pre_end + g_us
    print(f"rx_pre_start: {rx_pre_start}")
    print(f"rx_pre_end: {rx_pre_end}")

    # TX trigger
    tx_trigger_start = s_us
    tx_trigger_end = s_us + w_us
    print(f"tx_trigger_start: {tx_trigger_start}")
    print(f"tx_trigger_end: {tx_trigger_end}")

    # RX trigger
    rx_trigger_start = s_us
    rx_trigger_end = s_us + w_us

    # ============================================================
    # TIME AXIS
    # ============================================================

    time_start_us = min(0, rx_pre_start) - 1.0
    time_end_us = max(
        tx_pre_end,
        rx_pre_end,
        tx_trigger_end
    ) + 1.0

    print("TIME END:", time_end_us)

    t_us = np.linspace(time_start_us, time_end_us, 20000)

    # ============================================================
    # SQUARE WAVE GENERATOR
    # ============================================================

    def square_wave(name, t, start, end):
        new_y = 1.0
        if name == "TX Pretrigger":
            new_y = 1.2
        if name == "RX Pretrigger":
            new_y = 1.5
        return np.where(
            (t >= start) & (t < end),
            new_y,
            0.0
        )

    # ============================================================
    # SINE WAVE DURING PULSE WIDTH
    # ============================================================

    #TODO FOR HIGHER W
    if w_us > .15:
        frequency = 1e6  # 1 MHz

        sine = (np.sin(
            2 * np.pi * frequency * (t_us - s_us) * 1e-6
        ) + 1) / 2

        # Only display sine wave during pulse width
        sine_mask = (
            (t_us >= tx_trigger_start) &
            (t_us <= tx_trigger_end)
        )

        sine = np.where(sine_mask, sine, np.nan)
    #TODO USER FOR SMALLER W - PRACTICE TO KEEP THE SINEWAVE BETWEEN 0-1
    else:
        #frequency = 1 / (0.15e-6)  # 6.667 MHz
        frequency = 1 / float(f"{w_us}e-6")
        sine = (np.sin(
            2 * np.pi * frequency * (t_us - s_us) * 1e-6
        ) + 1) / 2

        sine_mask = (
            (t_us >= s_us) &
            (t_us <= s_us + 0.15)
        )

        sine = np.where(sine_mask, sine, np.nan)

    # ============================================================
    # CREATE FIGURE - SINGLE SET OF AXES
    # ============================================================

    fig, ax = plt.subplots(figsize=(6, 6))

    fig.suptitle(
        "TX / RX Timing Diagram",
        fontsize=16,
        fontweight="bold"
    )

    # ============================================================
    # OVERLAID SQUARE WAVES
    # ============================================================

    waveforms = [
        ("TX Pretrigger", tx_pre_start, tx_pre_end, "dodgerblue", "-"),
        ("RX Pretrigger", rx_pre_start, rx_pre_end, "limegreen", "-"),
        ("TX Trigger", tx_trigger_start, tx_trigger_end, "black", "-"),
        ("RX Trigger", rx_trigger_start, rx_trigger_end, "black", "--"),
    ]

    count = 0
    for name, start, end, color, linestyle in waveforms:

        wave = square_wave(name, t_us, start, end)

        ax.step(
            t_us,
            wave,
            where="post",
            color=color,
            linestyle=linestyle,
            linewidth=2,
            label=name,
            zorder=3
        )

    # ============================================================
    # SINE WAVE - SAME AXES
    # ============================================================

    ax.plot(
        t_us,
        sine,
        color="darkorange",
        linewidth=1.5,
        label="Sine Wave",
        zorder=4
    )

    # ============================================================
    # TIMING REFERENCE LINES
    # ============================================================

    reference_points = [
        (0, "TX Start"),
        (b_us, "RX Start"),
        (s_us, "Trigger Start"),
        (s_us + w_us, "Trigger End"),
        (tx_pre_end, "TX Stop"),
        (rx_pre_end, "RX Stop"),
    ]

    for x, label in reference_points:

        ax.axvline(
            x,
            color="gray",
            linestyle=":",
            linewidth=0.8,
            alpha=0.4,
            zorder=1
        )

    # ============================================================
    # FORMATTING
    # ============================================================

    # if w_us < 2:
    #     ax.set_xlim(time_start_us, time_end_us)
    #     ax.set_xlim(-0.25, 1.75)
    # else:
    #     ax.set_xlim(time_start_us, time_end_us)


    ax.set_xlim(time_start_us, time_end_us)

    # Leave room for square waves (0 to 1)
    # and sine wave (-1 to +1)
    ax.set_ylim(0, 2)

    ax.set_yticks([-1, 0, 1, ])
    ax.set_yticklabels(["","OFF", "ON"])

    ax.set_xlabel("Time (microseconds)")
    ax.set_ylabel("Signal Level")

    ax.set_title("Overlaid Digital Timing Signals and Reference Wave")

    ax.grid(True, alpha=0.3)

    ax.legend(loc="lower right")

    plt.tight_layout()
    #plt.show()


    print("\nCalculated Timing (microseconds)")
    print("----------------------------------")

    print(f"TX Pretrigger: {tx_pre_start:.3f} -> {tx_pre_end:.3f}")
    print(f"RX Pretrigger: {rx_pre_start:.3f} -> {rx_pre_end:.3f}")
    print(f"TX Trigger:    {tx_trigger_start:.3f} -> {tx_trigger_end:.3f}")
    print(f"RX Trigger:    {rx_trigger_start:.3f} -> {rx_trigger_end:.3f}")

    return fig

    # ============================================================
    # PRINT CALCULATED TIMINGS
    # ============================================================

