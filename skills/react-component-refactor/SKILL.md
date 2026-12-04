---
name: react-component-refactor
description: Restructure existing React components while preserving public props, interaction behavior, and state lifetime.
---

# React Component Refactor

Before extraction, trace callers and baseline affected interactions. Check keys, state ownership, providers, refs, effects, and rendering boundaries. After moving the component, exercise the same interactions to verify mount behavior and controlled or uncontrolled state.

For broader refactors, contribute these checks to focused-refactor’s verification plan. Route functionality changes to react-component-builder and performance work to react-performance-profiling.
