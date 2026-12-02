# 04 · Hardware and software upgrades in the field

How a change reaches units in service: from the release note to the
configuration database. Applied to the PR-001 campaign in
[upgrade-campaign.md](generated/upgrade-campaign.md).

## 1 · Is the release applicable?

The compatibility matrix lives in [`data/catalogue.yaml`](../data/catalogue.yaml)
(`firmware:`) and is checked for every unit by `reparo/upgrade.py: compatible`:

- the release is in state *released* (not withdrawn, not obsolete);
- the unit's hardware revision is supported;
- the interlocking software at the site meets the minimum the release needs.

A unit that fails a check is listed as *blocked* with the reason; it is never
silently left out. For PR-001, checking 2.8.0 instead of 2.7.3 blocks every
unit: 12 for hardware revision A, 36 for interlocking software 4.2.3 < 4.3.0.

## 2 · Plan the nights

Field work on signalling happens in **possessions**: hours without traffic,
granted by the infrastructure manager, typically 3 hours on the urban line and 3.5 on
a regional line. The planner:

- fills each possession with `setup 0.5 h + n × 0.58 h + close 0.25 h`
  (20 min flash, 15 min functional test per unit);
- assigns two crews per night, one site each;
- starts with the sites whose units have the earliest predicted problem
  (for PR-001, the next predicted reset), and finishes partly done sites first;
- flags any unit whose slot is less than 48 h before its predicted reset, so it
  gets a planned restart in an earlier possession.

## 3 · On site

Checklists before, after each unit, and rollback criteria are printed in the
campaign plan. Three rules matter most:

1. **Rollback is a swap, not a re-flash.** The crew carries a spare loaded with the
   current version; a swap takes 8 minutes and always works.
2. **Stop with margin.** If the possession time left is shorter than the rollback
   time for the units still to do, stop and hand back the possession.
3. **Test what the signaller sees.** Points thrown both ways with detection, signal
   aspects checked from the workstation: the unit reporting its version is not a test.

## 4 · Close

- Configuration database updated the same night (version, checksum, technician).
- Night report to the customer: done, rolled back, blocked, with reasons.
- Campaign closed when every unit in scope is on the target version, or has an
  accepted reason not to be.

## Release pilot

Lesson from PR-001: 2.7.2 reached 48 units in two weeks, before any of them
had run for 50 days. From now on a release goes to one site for 60 days before
the fleet, unless it fixes a safety or S1 issue.
