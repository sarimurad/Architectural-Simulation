# Attacker-view live re-key results

The primary matrix records attacker probe contention per round and set (0–8).
Victim fills and L2 cross-PID eviction counters are retained separately for accounting.
Each `.npz` contains `trace` as int16 `[R,256]` and `key_epoch` as `[R]`.
All numeric results below come from completed simulator runs.

run_type  rekey_every  repetitions  mean_probe_contention  std_probe_contention  mean_nonzero_sets  mean_cross_pid_evictions  mean_probe_to_cross_pid_ratio  all_checks_pass
    idle          NaN            1                 0.0000                   NaN             0.0000                    0.0000                            NaN             True
 rekeyed       1.0000            1               427.0000                   NaN           211.0000                  427.0000                         1.0000             True
 rekeyed       2.0000            1               439.0000                   NaN           160.0000                  368.0000                         1.1929             True
 rekeyed       4.0000            1               428.0000                   NaN           115.0000                  400.0000                         1.0700             True
 rekeyed       8.0000            1               441.0000                   NaN            85.0000                  432.0000                         1.0208             True
 rekeyed      16.0000            1               428.0000                   NaN            47.0000                  426.0000                         1.0047             True
 rekeyed      32.0000            1               427.0000                   NaN            30.0000                  427.0000                         1.0000             True
 rekeyed      64.0000            1               427.0000                   NaN            20.0000                  427.0000                         1.0000             True
  static       0.0000            1               427.0000                   NaN            10.0000                  427.0000                         1.0000             True

## Run checks

       run deterministic_repeat  all_checks_pass
static_r01                 None             True
    k1_r01                 None             True
    k2_r01                 None             True
    k4_r01                 None             True
    k8_r01                 None             True
   k16_r01                 None             True
   k32_r01                 None             True
   k64_r01                 None             True
  idle_r00                 None             True

## Attacker-recoverable contention vs Table 7.4

recoverable_share = mean per-round attacker probe contention inside the
static footprint F0, as a fraction of the static run -- the attacker
counterpart of Table 7.4's Recoverable column (model raw/(R+1), plus a
chance-overlap floor |F0|/256).

 rekey_every  rotations  recoverable_share  model_1_over_Rp1  model_with_floor
           1         77             0.0562            0.0128            0.0514
           2         37             0.0649            0.0263            0.0644
           4         19             0.0973            0.0500            0.0871
           8          9             0.1529            0.1000            0.1352
          16          4             0.2365            0.2000            0.2313
          32          2             0.3958            0.3333            0.3594
          64          1             0.8244            0.5000            0.5195
