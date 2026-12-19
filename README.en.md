# PhysicsLite Structural · 0.1.0-rc.2

[繁體中文](README.md) · [MPL 2.0](LICENSE) · [Provenance](docs/SOURCES.md) · [Numerical method](METHOD.md)

![Computed frame response of synthetic wing box B](docs/assets/cover.svg)

A local, CPU-based workbench for linear static 3D frames, pin-jointed trusses and tension-only stays. Build a model in the browser, inspect reactions and signed local end moments, then export inputs, refinement history and results. The interface and detailed tutorials use Traditional Chinese. The examples and data use fixed units and numbered nodes.

## Run on Windows

Use 64-bit Python 3.12. In the extracted source directory, create an isolated environment if NumPy is missing.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\Verify.cmd
.\Start.cmd
```

Check for exit code 0 after verification. Open the loopback URL printed by the launcher if the browser does not start. Save your model before closing the tab and stop the server with Ctrl+C. Only the dependency installation needs package access. Keep the server on loopback.

From the top **算例** menu pick a case, then **重算兩組原題** to rerun the two bundled inputs at their default settings. Switch A/B and click **加密網格與分析** for each detailed analysis. **完整 JSON** includes the model. **構件 CSV**, **反力 CSV** and the refinement CSV contain element forces, nodal reactions and mesh history. Reopening a result restores inputs and requires a new solve.

| Experiment | Change | Observable, A → B |
|---|---|---|
| [Wing box](docs/wing.md) | Move lift from front to rear spar at constant total lift | Tip Uz at N66 minus N65, −4.751 → +4.564 mm |
| [Offshore jacket](docs/offshore.md) | Remove one diagonal | N1–N6 tension, +30.045 → +72.324 kN |
| [Grandstand roof](docs/stadium.md) | Add upward pressure to a central patch | N7 Uz, −43.403 → +69.750 mm. Slack stays, 0 → 11 |
| [Server rack](docs/rack.md) | Add rear bracing | Front drift drops 25.37%, rear drift drops 88.04% |

![Identical stress scale for the two grandstand roof models, dashed slack cables](docs/assets/stadium.svg)

## Reproduce and interpret

Run `python -B catalog.py` to recompute the [13-case catalog](data/README.md) and verify its SQLite, JSON and CSV forms. Run `python -B audit_mesh.py` for the 81 synthetic mesh samples. [Reproduction guide](docs/REPRODUCE.md).

Forces are in kN, dimensions in m, moments in kN·m, translations in mm and stresses in MPa. The section input for E uses GPa. Positive member force denotes tension. Stress is a maximum absolute normal stress estimate at the member level. A pure truss has no beam refinement pass. Local moments near zero may have no relative change estimate.

All examples are educational. The Danjiang Bridge example is a simplified beam/cable model only, **簡化梁／索模型，非實橋驗算**. No certification, capacity check, plate/shell or continuum stress analysis, contact, buckling, fatigue, dynamics or as-built validation is included.

[Contributing](CONTRIBUTING.md) · [Support](SUPPORT.md) · [Security](SECURITY.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)
