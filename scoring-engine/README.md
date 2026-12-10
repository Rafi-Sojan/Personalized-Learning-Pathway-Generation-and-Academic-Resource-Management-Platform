# Scoring Engine Specification

**Document ID:** ILR-CPP-001
**Version:** 1.0
**Status:** Development baseline
**Last reviewed:** 2026-10-27

## Purpose

The C++ engine ranks incomplete concepts by difficulty, learning gap, and prerequisite readiness. Build it with:

```bash
cmake -S . -B build
cmake --build build
ctest --test-dir build
```

The public headers under `include/scoring` define the native types and scorer contract. The executable under `src/main.cpp` is a demonstration boundary; the backend currently retains a Python integration/fallback path. Native deployment, ABI compatibility, benchmarking, and packaging are not yet production-approved.

For service integration, invoke `scoring-cli --stdin` with one record per line in the form `concept-id|difficulty|progress|prerequisite-ready` and read ranked records as `concept-id|score`. Configure the backend with `SCORING_ENGINE_PATH`.

Supply a nonempty ID, an integer difficulty, a finite progress value, and an integer readiness flag (zero is false). Blank lines are ignored. A malformed record rejects the batch with exit status 2 and its line number on stderr.

Scores use the Python fallback's `round(value, 2)` convention, including round-to-even for exact halfway values. Rows are sorted by descending rounded score. Equal scores retain their input order.
