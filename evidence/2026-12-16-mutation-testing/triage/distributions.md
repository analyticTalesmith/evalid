# distributions.py mutation triage (DR-0041)

| mutant | decision | reason / killing test (tests/test_distributions_edge_cases.py) |
|---|---|---|
| regularized_beta__mutmut_1 | gap | killed by test_regularized_beta_matches_scipy / _complement_symmetry / _outside_the_open_interval (no direct test before) |
| regularized_beta__mutmut_2 | gap | killed by test_regularized_beta_matches_scipy / _complement_symmetry / _outside_the_open_interval (no direct test before) |
| regularized_beta__mutmut_3 | gap | killed by test_regularized_beta_matches_scipy / _complement_symmetry / _outside_the_open_interval (no direct test before) |
| regularized_beta__mutmut_4 | gap | killed by test_regularized_beta_matches_scipy / _complement_symmetry / _outside_the_open_interval (no direct test before) |
| regularized_beta__mutmut_5 | gap | killed by test_regularized_beta_matches_scipy / _complement_symmetry / _outside_the_open_interval (no direct test before) |
| regularized_beta__mutmut_6 | gap | killed by test_regularized_beta_matches_scipy / _complement_symmetry / _outside_the_open_interval (no direct test before) |
| regularized_beta__mutmut_7 | gap | killed by test_regularized_beta_matches_scipy / _complement_symmetry / _outside_the_open_interval (no direct test before) |
| regularized_beta__mutmut_8 | gap | killed by test_regularized_beta_matches_scipy / _complement_symmetry / _outside_the_open_interval (no direct test before) |
| regularized_beta__mutmut_9 | gap | killed by test_regularized_beta_matches_scipy / _complement_symmetry / _outside_the_open_interval (no direct test before) |
| regularized_beta__mutmut_10 | gap | killed by test_regularized_beta_matches_scipy / _complement_symmetry / _outside_the_open_interval (no direct test before) |
| regularized_beta__mutmut_11 | gap | killed by test_regularized_beta_matches_scipy / _complement_symmetry / _outside_the_open_interval (no direct test before) |
| _beta_tails__mutmut_1 | gap | killed by test_regularized_beta_outside_the_open_interval (x=0) |
| _beta_tails__mutmut_3 | gap | killed by test_f_tails_when_the_value_underflows_to_the_lower_end |
| _beta_tails__mutmut_4 | gap | killed by test_f_tails_when_the_value_underflows_to_the_lower_end (upper tail) |
| _beta_tails__mutmut_5 | gap | killed by test_f_tails_when_the_value_saturates_to_the_upper_end |
| _beta_tails__mutmut_7 | gap | killed by test_regularized_beta_outside_the_open_interval (x>=1) |
| _beta_tails__mutmut_8 | gap | killed by test_f_tails_when_the_value_saturates_to_the_upper_end |
| _beta_tails__mutmut_23 | equivalent | at exact equality both expansions are valid and agree to rounding |
| _beta_tails__mutmut_26 | equivalent | only picks between two convergent expansions; the tail is not extreme in the shifted window |
| _beta_tails__mutmut_29 | equivalent | as 26, a slightly different switch point gives the same value |
| _beta_fraction__mutmut_14 | unreachable in practice | guard for an exactly-zero Lentz denominator; unreachable (0 hits across a grid; first iteration provably positive in the branch used) |
| _beta_fraction__mutmut_16 | unreachable in practice | differs only when |d| is exactly 1e-300 |
| _beta_fraction__mutmut_23 | equivalent | one extra iteration at the cap; cases reaching it are not converged to a stated accuracy |
| _beta_fraction__mutmut_61 | unreachable in practice | guard for an exactly-zero Lentz denominator; unreachable (0 hits across a grid; first iteration provably positive in the branch used) |
| _beta_fraction__mutmut_63 | unreachable in practice | differs only when |d| is exactly 1e-300 |
| _beta_fraction__mutmut_70 | unreachable in practice | guard for an exactly-zero Lentz denominator; unreachable (0 hits across a grid; first iteration provably positive in the branch used) |
| _beta_fraction__mutmut_72 | unreachable in practice | differs only when |d| is exactly 1e-300 |
| _beta_fraction__mutmut_77 | killed by timeout | loop never ends or runs to its cap; mutmut times it out |
| _beta_fraction__mutmut_78 | killed by timeout | loop never ends or runs to its cap; mutmut times it out |
| _beta_fraction__mutmut_79 | killed by timeout | loop never ends or runs to its cap; mutmut times it out |
| _beta_fraction__mutmut_80 | unreachable in practice | differs only when |d*c-1| is exactly 1e-15 |
| f_tails__mutmut_1 | equivalent | at value 0 the ratio is 0 and _beta_tails returns (0, 1) anyway |
| f_tails__mutmut_3 | gap | killed by test_f_tails_at_or_below_zero |
| f_quantile__mutmut_3 | gap | killed by test_f_quantile_rejects_probabilities_outside_the_open_interval (message) |
| f_quantile__mutmut_4 | gap | killed by same |
| f_quantile__mutmut_5 | gap | killed by same |
| f_quantile__mutmut_11 | gap | killed by test_f_quantile_rejects_invalid_degrees_of_freedom |
| f_quantile__mutmut_12 | gap | killed by test_f_quantile_rejects_invalid_degrees_of_freedom |
| f_quantile__mutmut_13 | gap | killed by test_f_quantile_rejects_invalid_degrees_of_freedom |
| f_quantile__mutmut_15 | gap | killed by test_f_quantile_rejects_invalid_degrees_of_freedom |
| f_quantile__mutmut_18 | gap | killed by test_f_quantile_rejects_invalid_degrees_of_freedom |
| f_quantile__mutmut_23 | gap | killed by test_f_quantile_keeps_precision_in_the_upper_tail |
| f_quantile__mutmut_24 | equivalent | at p = 0.5 both tails give the median to rounding |
| f_quantile__mutmut_25 | gap | killed by test_f_quantile_keeps_precision_in_the_upper_tail |
| f_quantile__mutmut_46 | equivalent | differs only when the tail equals the target exactly |
| f_quantile__mutmut_47 | equivalent | as 46 |
| f_quantile__mutmut_48 | gap | killed by test_f_quantile_refuses_an_unrepresentable_answer |
| f_quantile__mutmut_57 | equivalent | bisection converges in about 70 steps; the cap is never reached |
| f_quantile__mutmut_66 | unreachable in practice | differs only when the interval width is exactly 1e-15 |
| t_quantile__mutmut_20 | equivalent | p == 0.5 returns 0.0 before this line |
| _noncentral_t_normal_approximation__mutmut_1 | gap | killed by test_noncentral_t_cdf_beyond_the_series_range_is_the_documented_approximation / test_noncentral_t_cdf_when_t_squared_overflows |
| _noncentral_t_normal_approximation__mutmut_3 | gap | killed by test_noncentral_t_cdf_beyond_the_series_range_is_the_documented_approximation / test_noncentral_t_cdf_when_t_squared_overflows |
| _noncentral_t_normal_approximation__mutmut_4 | gap | killed by test_noncentral_t_cdf_beyond_the_series_range_is_the_documented_approximation / test_noncentral_t_cdf_when_t_squared_overflows |
| _noncentral_t_normal_approximation__mutmut_7 | gap | killed by test_noncentral_t_cdf_beyond_the_series_range_is_the_documented_approximation / test_noncentral_t_cdf_when_t_squared_overflows |
| _noncentral_t_normal_approximation__mutmut_8 | gap | killed by test_noncentral_t_cdf_beyond_the_series_range_is_the_documented_approximation / test_noncentral_t_cdf_when_t_squared_overflows |
| _noncentral_t_normal_approximation__mutmut_9 | gap | killed by test_noncentral_t_cdf_beyond_the_series_range_is_the_documented_approximation / test_noncentral_t_cdf_when_t_squared_overflows |
| _noncentral_t_normal_approximation__mutmut_12 | gap | killed by test_noncentral_t_cdf_beyond_the_series_range_is_the_documented_approximation / test_noncentral_t_cdf_when_t_squared_overflows |
| _noncentral_t_normal_approximation__mutmut_14 | gap | killed by test_noncentral_t_cdf_beyond_the_series_range_is_the_documented_approximation / test_noncentral_t_cdf_when_t_squared_overflows |
| _noncentral_t_normal_approximation__mutmut_17 | gap | killed by test_noncentral_t_cdf_beyond_the_series_range_is_the_documented_approximation / test_noncentral_t_cdf_when_t_squared_overflows |
| _noncentral_t_normal_approximation__mutmut_21 | gap | killed by test_noncentral_t_cdf_beyond_the_series_range_is_the_documented_approximation / test_noncentral_t_cdf_when_t_squared_overflows |
| noncentral_t_cdf__mutmut_18 | gap | killed by test_noncentral_t_cdf_at_zero_and_one |
| noncentral_t_cdf__mutmut_21 | gap | killed by test_noncentral_t_cdf_at_the_series_limit_uses_the_exact_series |
| noncentral_t_cdf__mutmut_24 | gap | killed by test_noncentral_t_cdf_when_t_squared_overflows |
| noncentral_t_cdf__mutmut_52 | equivalent | normal is 0.5 here and the beta term is <= 1, so the sum cannot exceed 1 |
| noncentral_t_cdf__mutmut_113 | equivalent | q_scale is 0 only for ncp = 0, handled earlier |
| noncentral_t_cdf__mutmut_184 | killed by timeout | loop never ends or runs to its cap; mutmut times it out |
| noncentral_t_cdf__mutmut_185 | unreachable in practice | differs only when weight is exactly 1e-18 |
| noncentral_t_cdf__mutmut_187 | unreachable in practice | q_beta reaches 0 first; the remaining p terms are below rounding (0 differences over 3000 random inputs) |
| noncentral_t_cdf__mutmut_188 | equivalent | as 187 |
| noncentral_t_cdf__mutmut_189 | equivalent | early exit only; the weight test ends the loop with the same sum |
| noncentral_t_cdf__mutmut_190 | equivalent | as 189 (p_beta cannot be 0 while q_beta is not) |
| noncentral_t_cdf__mutmut_191 | equivalent | as 189 |
| noncentral_t_cdf__mutmut_196 | killed by timeout | loop never ends or runs to its cap; mutmut times it out |
| noncentral_t_cdf__mutmut_204 | unreachable in practice | clamp never binds (0 differences over 3000 random inputs) |
| noncentral_t_cdf__mutmut_214 | equivalent | as 204 |
| noncentral_t_cdf__mutmut_228 | unreachable in practice | differs only when weight is exactly 1e-18 |
| noncentral_t_cdf__mutmut_235 | gap | killed by test_noncentral_t_cdf_never_exceeds_one (unclamped series gives 1.0000000000000007) |
| _noncentral_f_normal_approximation__mutmut_12 | gap | killed by test_noncentral_f_cdf_beyond_the_series_range_is_the_documented_approximation |
| _noncentral_f_normal_approximation__mutmut_31 | gap | killed by test_noncentral_f_cdf_beyond_the_series_range_is_the_documented_approximation |
| noncentral_f_cdf__mutmut_1 | gap | killed by test_noncentral_f_cdf_at_or_below_zero (log(0) error) |
| noncentral_f_cdf__mutmut_3 | gap | killed by test_noncentral_f_cdf_at_or_below_zero |
| noncentral_f_cdf__mutmut_15 | gap | killed by test_noncentral_f_cdf_at_the_series_limit_uses_the_exact_series |
| noncentral_f_cdf__mutmut_96 | killed by timeout | loop never ends or runs to its cap; mutmut times it out |
| noncentral_f_cdf__mutmut_97 | unreachable in practice | differs only when found is exactly 1e-18 |
| noncentral_f_cdf__mutmut_105 | killed by timeout | loop never ends or runs to its cap; mutmut times it out |
| noncentral_f_cdf__mutmut_113 | equivalent | clamp never binds (as nct 204) |
| noncentral_f_cdf__mutmut_122 | unreachable in practice | differs only when found is exactly 1e-18 |
| noncentral_f_cdf__mutmut_129 | gap | killed by test_noncentral_f_cdf_never_exceeds_one (unclamped mixture gives 1.0000000000000024) |
| chi2_survival__mutmut_16 | gap | killed by test_chi2_survival_matches_scipy (a test point sits at x == a + 1) |
| chi2_survival__mutmut_18 | gap | killed by test_chi2_survival_just_above_the_mean_with_very_many_degrees_of_freedom |
| chi2_survival__mutmut_24 | equivalent | iteration cap; the series converges long before |
| chi2_survival__mutmut_34 | equivalent | differs only when the term equals the tolerance exactly |
| chi2_survival__mutmut_53 | equivalent | the first step overwrites c with b + an/c; an/c is negligible either way |
| chi2_survival__mutmut_63 | equivalent | iteration cap, never reached |
| chi2_survival__mutmut_78 | equivalent | guard for an exactly-zero Lentz denominator; 0 hits over a grid of df and x |
| chi2_survival__mutmut_80 | unreachable in practice | differs only when |d| is exactly 1e-300 |
| chi2_survival__mutmut_86 | equivalent | as 78 |
| chi2_survival__mutmut_88 | equivalent | as 80 |
| chi2_survival__mutmut_93 | not worth a test | convergence check disabled; result identical, only runtime (10,000 iterations) |
| chi2_survival__mutmut_94 | not worth a test | as 93 |
| chi2_survival__mutmut_95 | not worth a test | as 93 |
| chi2_survival__mutmut_96 | unreachable in practice | differs only when |d*c-1| is exactly 1e-16 |
| chi2_quantile__mutmut_3 | gap | killed by test_chi2_quantile_rejects_probabilities_outside_the_open_interval |
| chi2_quantile__mutmut_4 | gap | killed by same |
| chi2_quantile__mutmut_5 | gap | killed by same |
| chi2_quantile__mutmut_10 | gap | killed by test_chi2_quantile_keeps_precision_in_the_upper_tail |
| chi2_quantile__mutmut_11 | equivalent | at p = 0.5 both tails give the median to rounding |
| chi2_quantile__mutmut_12 | gap | killed by test_chi2_quantile_keeps_precision_in_the_upper_tail |
| chi2_quantile__mutmut_32 | gap | killed by test_chi2_quantile_underflows_to_zero_when_the_mass_is_below_the_smallest_double |
| chi2_quantile__mutmut_42 | equivalent | tail equals target exactly only |
| chi2_quantile__mutmut_45 | equivalent | as 42 |
| chi2_quantile__mutmut_47 | equivalent | iteration cap never reached |
| chi2_quantile__mutmut_56 | unreachable in practice | differs only at exactly 1e-14 |

Summary (113 mutants): gap 57; equivalent 29; unreachable in practice 17; killed by timeout 7; not worth a test 3.

Every row was checked against the final full mutmut run with tools/verify.py: each gap is killed there (or, for the encoding rows marked so, killed on Windows by hand), and each timeout row is still caught. "Unreachable in practice" marks a mutant that changes behaviour only on an exact floating-point tie or an input shown unreachable by a sweep; unlike "equivalent", that is evidence, not proof.
