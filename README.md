# First-Principles-AI

An experimental research platform for interpretable document chunking, retrieval, and tool-using agents built from first principles.

## Research scope

- Structure-aware Arabic/English chunking with heading, paragraph, list, table, and code-fence preservation.
- Reproducible baselines: fixed-size and recursive splitting.
- Transparent chunk metadata and deterministic evaluation utilities.
- Later stages: lexical/hybrid retrieval, explainable tool routing, and benchmark dashboard.

## Status

Foundational implementation in progress. No performance claims are made until benchmark runs are recorded.

## Quick start

```bash
python -m pip install -e ".[dev]"
pytest
python -m first_principles_ai.cli chunk examples/sample_ar.md --max-chars 900
```

## Research integrity

All benchmark results must record dataset version, configuration, software version, and random seed where applicable. The project distinguishes implemented functionality from planned work.
