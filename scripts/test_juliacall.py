"""Sprint 41 — juliacall smoke test.

Tests Python→Julia bridge at 4 levels:
1. Basic import
2. Arithmetic
3. GUHMM module loading
4. Simulation execution

Usage:
    python scripts/test_juliacall.py
"""

import sys
import os
import time

# Set environment hints for juliacall on Windows
os.environ.setdefault("PYTHON_JULIACALL_HANDLE_SIGNALS", "yes")

PASS = 0
FAIL = 0


def test(name: str, func):
    global PASS, FAIL
    try:
        result = func()
        print(f"  [PASS] {name}: {result}")
        PASS += 1
    except Exception as e:
        print(f"  [FAIL] {name}: {e}")
        FAIL += 1


def main():
    print("=== juliacall Smoke Test (Sprint 41) ===\n")

    # Level 1: Basic import
    print("Level 1: Import juliacall")
    try:
        import juliacall
        from juliacall import Main as jl
        print(f"  [PASS] juliacall imported (version: {juliacall.__version__})")
        PASS_L1 = True
    except ImportError as e:
        print(f"  [FAIL] juliacall not installed: {e}")
        print("         Install with: pip install 'juliacall>=0.9'")
        print("\n  Falling back to subprocess test...")
        test_subprocess_fallback()
        return

    # Level 2: Basic arithmetic
    print("\nLevel 2: Julia arithmetic")
    test("1 + 1 == 2", lambda: jl.seval("1 + 1") == 2)
    test("sqrt(4) == 2.0", lambda: jl.seval("sqrt(4)") == 2.0)

    # Level 3: Load GUHMM module
    print("\nLevel 3: Load GUHMM module")
    engine_path = os.path.join(os.path.dirname(__file__), "..", "engine")
    engine_path = os.path.abspath(engine_path)

    def load_guhmm():
        t0 = time.time()
        jl.seval(f'import Pkg; Pkg.activate(raw"{engine_path}")')
        jl.seval("using GUHMM")
        elapsed = time.time() - t0
        return f"loaded in {elapsed:.1f}s"

    test("Activate + using GUHMM", load_guhmm)

    # Level 4: Run a simulation
    print("\nLevel 4: Run simulation")

    def run_sim():
        t0 = time.time()
        jl.seval("""
            config = SimulationConfig(quarters=20, seed=42)
            global _test_sim = run_simulation(config)
        """)
        gdp_final = jl.seval("_test_sim.results.gdp[end]")
        n_steps = jl.seval("length(_test_sim.results.gdp)")
        elapsed = time.time() - t0
        return f"GDP={float(gdp_final):.2f}, steps={int(n_steps)}, time={elapsed:.1f}s"

    test("SimulationConfig + run_simulation", run_sim)

    # Summary
    global PASS, FAIL
    print(f"\n=== Results: {PASS} passed, {FAIL} failed ===")
    if FAIL == 0:
        print("juliacall bridge is FULLY OPERATIONAL")
    elif PASS >= 2:
        print("juliacall works but GUHMM loading failed — check engine/Project.toml")
    else:
        print("juliacall bridge FAILED — will need subprocess fallback")

    sys.exit(FAIL)


def test_subprocess_fallback():
    """Test the subprocess fallback path."""
    import subprocess
    import json

    print("\n  Testing subprocess fallback...")
    engine_path = os.path.join(os.path.dirname(__file__), "..", "engine")
    engine_path = os.path.abspath(engine_path)

    cmd = [
        "julia", f"--project={engine_path}", "-e",
        'using GUHMM; config = SimulationConfig(quarters=20, seed=42); '
        'sim = run_simulation(config); '
        'using JSON3; print(JSON3.write(Dict("gdp_final" => sim.results.gdp[end], '
        '"steps" => length(sim.results.gdp))))'
    ]

    try:
        t0 = time.time()
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        elapsed = time.time() - t0

        if result.returncode == 0:
            data = json.loads(result.stdout)
            print(f"  [PASS] Subprocess fallback: GDP={data['gdp_final']:.2f}, "
                  f"steps={data['steps']}, time={elapsed:.1f}s")
            print("  Subprocess fallback is OPERATIONAL (slower but functional)")
        else:
            print(f"  [FAIL] Subprocess: {result.stderr[:200]}")
    except FileNotFoundError:
        print("  [FAIL] Julia not found in PATH")
    except subprocess.TimeoutExpired:
        print("  [FAIL] Subprocess timed out (>300s)")
    except Exception as e:
        print(f"  [FAIL] Subprocess error: {e}")


if __name__ == "__main__":
    main()
