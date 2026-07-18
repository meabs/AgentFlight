# ADR 0001: Append-only journey events

Status: accepted

Journey evidence is stored as an append-only event stream. Mutable journey rows are projections
used for listing and filtering; they are not the audit record. This separates recorded facts from
views that can evolve and makes later replay, comparison, and tamper-evidence practical.

