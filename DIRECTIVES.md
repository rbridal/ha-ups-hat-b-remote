# ha-ups-hat-b-remote — Directives

Home Assistant integration that displays Waveshare UPS HAT (B) data published by the remote Pi agent.

## Ownership
- **Computa-Rob** owns this host UPS integration. Masta-Rob only routes. Flag Rob only for policy changes.
- Before working on this project, read this file. Conflict = STOP and ask Rob. Safety always wins.

## Safety (always wins)
- Low-battery shutdown behavior changes need Rob's OK (power safety).

## Directives (priority order, highest first)
- Pair with `ups-hat-b-remote`; keep reporting password handling out of git.
- Both HA instances are production; target by hardware location.
- Domain stays `waveshare_ups_hat_b_remote` so this can be installed next to the (E) integrations.

## Non-goals
- Not the I2C HAT driver itself (see ups-hat-b-remote).
- No (E)-only entities: cells, AC adapter, remaining capacity, runtime, time to full, power switch.

## Standing rules that apply here
- No secrets in git. Deploy via MyHACS approve policy.
- All questions and approval requests must be cards (RULES.md #12). Every card ends with “Let’s Discuss.”

## Change log
- 2026-12-05 — Masta-Rob — Initial DIRECTIVES.md for the HAT (B) remote integration.
- 2026-12-10 — Rob — Ownership to Computa-Rob.
