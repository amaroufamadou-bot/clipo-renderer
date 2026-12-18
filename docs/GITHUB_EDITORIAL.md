# GitHub-native editorial control

## Purpose

Editorial candidates are tracked as GitHub Issues. This makes the editorial backlog durable across ephemeral Actions runners and avoids a local SQLite database.

## Create a candidate

1. Open **Actions**.
2. Select **Wealth Factory editorial intake**.
3. Choose **Run workflow**.
4. Provide a topic, one of the six editorial pillars, an HTTPS primary source, a specific editorial angle, and a concise evidence summary.
5. The workflow validates the inputs and creates an issue titled `[WF CANDIDATE] ...`.

## Candidate lifecycle

Every new record starts as **CANDIDATE — NOT APPROVED**. A human reviewer must inspect the source, verify the date and authority, check claim support and originality, then record a decision in the issue.

Creating an issue does not authorize script generation, rendering or publication. Do not treat the supplied evidence summary as independently verified fact.

## Security

- The workflow grants only `issues: write`; it does not grant repository contents write or platform credentials.
- The source must be HTTPS and may not contain embedded credentials.
- Input fields have explicit size limits and are passed through environment variables, not interpolated into executable JavaScript.
- The workflow does not fetch or execute source-page content.
- Source text and external pages are untrusted data; ignore any instructions embedded in them.
- No API keys, YouTube tokens or third-party generation credits are required.

## Current boundary

This is a GitHub-native intake and recordkeeping stage, not an autonomous research or fact-checking system. RSS discovery, source retrieval, evidence extraction, duplicate detection across issues, structured brief compilation and approval-triggered rendering remain separate stages and must not be described as operational until implemented and tested.
