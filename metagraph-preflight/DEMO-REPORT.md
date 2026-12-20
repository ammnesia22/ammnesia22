# Metagraph Preflight Report

**Health score:** 48/100

## Metrics

- `neurons`: 10
- `validators_with_permit`: 2
- `active_ratio`: 0.8
- `stake_hhi`: 0.355003
- `stake_top5_share`: 0.953368
- `stake_gini`: 0.7
- `incentive_hhi`: 0.1958
- `incentive_top_decile_share`: 0.28
- `emission_hhi`: 0.15
- `zero_incentive_miner_ratio`: 0.25
- `duplicate_coldkey_groups`: 1
- `duplicate_endpoint_groups`: 1
- `stale_neurons_over_7200_blocks`: 2
- `median_trust`: 0.81
- `median_consensus`: 0.795

## Findings

### [HIGH] STAKE_CONCENTRATION
- Evidence: Top 5 UIDs hold 95.3% of observed stake.
- Recommended action: Review validator diversity and whether a small set can dominate consensus.

### [MEDIUM] SHARED_COLDKEYS
- Evidence: 1 coldkey(s) control multiple UIDs.
- Recommended action: Review Sybil exposure; shared ownership alone is not proof of abuse.

### [MEDIUM] SHARED_ENDPOINTS
- Evidence: 1 axon endpoint(s) are shared by multiple UIDs.
- Recommended action: Verify whether endpoints are intentional relays or duplicated miner infrastructure.

### [HIGH] STALE_NEURONS
- Evidence: 2 neuron(s) have last_update more than 7,200 blocks behind.
- Recommended action: Check validator liveness and weight-setting cadence at the snapshot block.

## Snapshot drift

```json
{
  "uids_added": [
    9
  ],
  "uids_removed": [],
  "common_uids": 9,
  "mean_abs_stake_delta": 17.111111,
  "mean_abs_incentive_delta": 0.005111,
  "validator_permits_before": 2,
  "validator_permits_after": 2
}
```

> Explainable triage only. Concentration or shared infrastructure is a signal to investigate, not proof of collusion or abuse.

