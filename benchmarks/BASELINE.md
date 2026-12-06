# Layout performance baseline

Run with:

```powershell
.\.venv\Scripts\python.exe benchmarks/layout_benchmark.py --tabs 500 --groups 48
```

Reference run: Windows x64, Python 3.13.13, 2026-12-06. Timings are local
measurements, not hard CI thresholds.

| Workload | Build | Serialize | Restore | Minimum-size query |
| --- | ---: | ---: | ---: | ---: |
| 500-tab group | 299.173 ms | 6.237 ms | 4.115 ms | 0.160 ms |
| 48 nested groups | 14.864 ms | 0.721 ms | 0.757 ms | 0.135 ms |
| Workbench envelope with 500 tabs | — | 6.637 ms | 10.101 ms | — |

`tests/test_performance.py` runs a smaller smoke workload to ensure the
benchmark exercises item counts, nested trees, and restore paths correctly.
