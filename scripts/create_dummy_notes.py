"""Create sample dummy PDF lecture notes for testing.

Usage:
    python scripts/create_dummy_notes.py
"""
from __future__ import annotations

from pathlib import Path


def create_lecture_pdf(output_path: Path) -> None:
    """Create a PDF with sample electrical engineering lecture notes."""
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm

    output_path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(output_path), pagesize=A4)
    width, height = A4

    def line(y_cm: float, text: str, size: int = 11) -> None:
        c.setFont("Helvetica-Bold" if size > 11 else "Helvetica", size)
        c.drawString(2 * cm, y_cm * cm, text)

    # Page 1
    line(27, "ELEC3117 — Electrical Engineering Fundamentals", size=14)
    line(26, "Week 1: Circuit Analysis Fundamentals")
    line(24.5, "1. Ohm's Law", size=12)
    line(23.5, "Ohm's Law relates voltage, current and resistance:")
    line(22.5, "    V = I * R")
    line(21.5, "where V is voltage (Volts), I is current (Amperes),")
    line(20.5, "and R is resistance (Ohms).")
    line(19.5, "Example: A resistor of 100 Ohm with 2 A of current")
    line(18.5, "has a voltage drop of 200 V across it.")

    line(17, "2. Kirchhoff's Laws", size=12)
    line(16, "KVL (Kirchhoff's Voltage Law):")
    line(15, "  The sum of all voltages around any closed loop is zero.")
    line(14, "  Sum(V) = 0")
    line(13, "KCL (Kirchhoff's Current Law):")
    line(12, "  The sum of currents entering a node equals the sum")
    line(11, "  of currents leaving the node.")
    line(10, "  Sum(I_in) = Sum(I_out)")

    line(8.5, "3. Power Dissipation", size=12)
    line(7.5, "Power dissipated by a resistor: P = V * I = I^2 * R = V^2 / R")
    line(6.5, "Units: Watts (W)")
    line(5.5, "A 100 Ohm resistor with 1 A current dissipates 100 W.")

    c.showPage()

    # Page 2
    line(27, "Week 1 (continued): AC Circuits", size=14)
    line(25.5, "4. Sinusoidal Signals", size=12)
    line(24.5, "A sinusoidal voltage: v(t) = V_m * sin(omega*t + phi)")
    line(23.5, "  V_m = peak amplitude")
    line(22.5, "  omega = 2*pi*f = angular frequency (rad/s)")
    line(21.5, "  phi = phase angle (radians)")
    line(20.5, "  f = frequency (Hz), T = 1/f = period (s)")

    line(19, "5. RMS Values", size=12)
    line(18, "Root Mean Square (RMS) is used for power calculations.")
    line(17, "For a sinusoid: V_rms = V_m / sqrt(2) ≈ 0.707 * V_m")
    line(16, "Australian mains: 230 V RMS, 50 Hz.")
    line(15, "Peak voltage: 230 * sqrt(2) ≈ 325 V")

    line(13.5, "6. Impedance", size=12)
    line(12.5, "In AC circuits, impedance Z generalises resistance:")
    line(11.5, "  Resistor:  Z_R = R  (purely real)")
    line(10.5, "  Capacitor: Z_C = 1/(j*omega*C)  (imaginary, frequency-dependent)")
    line(9.5,  "  Inductor:  Z_L = j*omega*L  (imaginary, frequency-dependent)")
    line(8.5,  "Total series impedance: Z_total = Z_R + Z_C + Z_L")

    line(7, "7. Resonance", size=12)
    line(6, "Series resonance occurs when Im(Z) = 0:")
    line(5, "  omega_0 = 1 / sqrt(L*C),  f_0 = omega_0 / (2*pi)")

    c.showPage()
    c.save()
    print(f"Created: {output_path}")


def main() -> None:
    root = Path(__file__).parent.parent
    pdf_path = root / "notes" / "ELEC3117" / "Week 1 - Intro" / "lecture.pdf"
    create_lecture_pdf(pdf_path)
    print("Done. Dummy notes created.")


if __name__ == "__main__":
    main()
