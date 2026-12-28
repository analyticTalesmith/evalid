# means.py mutation triage (DR-0041)

| mutant | decision | reason |
|---|---|---|
| noncentrality_interval__mutmut_5 | killed by timeout | mutant never converges / loops forever |
| noncentrality_interval__mutmut_6 | equivalent | only the first bracket guess (10 vs 11); expansion and bisection reach the same root |
| noncentrality_interval__mutmut_7 | gap: killed by test_noncentrality_interval_at_t_zero_is_symmetric (t=0 divides by |t|) | plausible fault no test caught |
| noncentrality_interval__mutmut_8 | equivalent | only the first bracket guess (3|t| vs 2|t|); same root |
| noncentrality_interval__mutmut_11 | equivalent | bracket start moved; the low loop widens it until valid, same root |
| noncentrality_interval__mutmut_12 | equivalent | bracket start moved; the high loop widens it until valid, same root |
| noncentrality_interval__mutmut_19 | unreachable in practice | < vs <=: differs only when the CDF equals the target exactly (measure zero) |
| noncentrality_interval__mutmut_20 | killed by timeout | mutant never converges / loops forever |
| noncentrality_interval__mutmut_21 | killed by timeout | mutant never converges / loops forever |
| noncentrality_interval__mutmut_28 | equivalent | > vs >=: differs only when the CDF equals the target exactly |
| noncentrality_interval__mutmut_29 | killed by timeout | mutant never converges / loops forever |
| noncentrality_interval__mutmut_30 | killed by timeout | mutant never converges / loops forever |
| noncentrality_interval__mutmut_31 | gap: killed by test_noncentrality_interval_at_t_zero_is_symmetric (t=0 divides by |t|) | plausible fault no test caught |
| noncentrality_interval__mutmut_32 | unreachable in practice | > vs >= on a 1e-12 stopping width; hitting it exactly is measure zero |
| noncentrality_interval__mutmut_33 | killed by timeout | mutant never converges / loops forever |
| noncentrality_interval__mutmut_39 | not worth a test | stopping width 2e-12 vs 1e-12 for |t|<2; result moves ~1e-12, below solver and oracle tolerance |
| noncentrality_interval__mutmut_42 | killed by timeout | mutant never converges / loops forever |
| noncentrality_interval__mutmut_43 | killed by timeout | mutant never converges / loops forever |
| noncentrality_interval__mutmut_44 | killed by timeout | mutant never converges / loops forever |
| noncentrality_interval__mutmut_51 | equivalent | > vs >= in bisection: differs only when the CDF equals the target exactly |
| noncentrality_interval__mutmut_58 | killed by timeout | mutant never converges / loops forever |
| noncentrality_interval__mutmut_59 | killed by timeout | mutant never converges / loops forever |
| skewness__mutmut_2 | gap: killed by test_skewness_is_defined_from_three_values | plausible fault no test caught |
| skewness__mutmut_3 | gap: killed by test_skewness_is_defined_from_three_values | plausible fault no test caught |
| skewness__mutmut_13 | gap: killed by test_a_group_with_no_spread_is_not_checked_for_skew | plausible fault no test caught |
| analyze_means__mutmut_9 | gap: killed by test_a_confidence_level_outside_zero_to_one_is_refused | plausible fault no test caught |
| analyze_means__mutmut_10 | gap: killed by test_a_confidence_level_outside_zero_to_one_is_refused | plausible fault no test caught |
| analyze_means__mutmut_11 | gap: killed by test_a_confidence_level_outside_zero_to_one_is_refused | plausible fault no test caught |
| analyze_means__mutmut_86 | gap: killed by test_a_cluster_per_unit_is_accepted_and_the_clustering_note_says_so | plausible fault no test caught |
| analyze_means__mutmut_88 | gap: killed by test_a_cluster_per_unit_is_accepted_and_the_clustering_note_says_so | plausible fault no test caught |
| analyze_means__mutmut_146 | gap: killed by test_units_counts_pairs_when_paired_and_every_unit_when_independent | plausible fault no test caught |
| analyze_means__mutmut_150 | gap: killed by test_units_counts_pairs_when_paired_and_every_unit_when_independent | plausible fault no test caught |
| analyze_means__mutmut_153 | gap: killed by test_a_cluster_per_unit_is_accepted_and_the_clustering_note_says_so | plausible fault no test caught |
| analyze_means__mutmut_154 | gap: killed by test_averaged_repeats_are_counted_and_noted | plausible fault no test caught |
| _paired__mutmut_5 | equivalent | zip strict relaxed; private; both lists are built from the same units list |
| _paired__mutmut_8 | equivalent | zip strict relaxed; private; both lists are built from the same units list |
| _paired__mutmut_9 | equivalent | zip strict relaxed; private; both lists are built from the same units list |
| _paired__mutmut_13 | gap: killed by test_identical_values_in_both_paired_groups_are_refused_not_divided_by | plausible fault no test caught |
| _paired__mutmut_14 | gap: killed by test_paired_differences_that_vary_only_by_rounding_noise_are_refused | plausible fault no test caught |
| _welch__mutmut_18 | gap: killed by test_all_zero_independent_groups_are_refused_not_divided_by | plausible fault no test caught |
| _welch__mutmut_19 | gap: killed by test_independent_groups_that_vary_only_by_rounding_noise_are_refused | plausible fault no test caught |
| group_summary__mutmut_6 | equivalent | only differs at n=1, where t_quantile(df=0) raises ValueError anyway; n>=2 enforced upstream |
| group_summary__mutmut_8 | unreachable in practice | only differs at n=1, which raises ValueError either way; unreachable (n>=2 upstream) |
| group_summary__mutmut_9 | gap: killed by test_group_summaries_have_the_t_interval_of_their_own_mean | plausible fault no test caught |
| group_summary__mutmut_10 | equivalent | sd fallback only used at n=1, which raises ValueError in t_quantile regardless |
| group_summary__mutmut_12 | gap: killed by test_group_summaries_have_the_t_interval_of_their_own_mean | plausible fault no test caught |
| group_summary__mutmut_13 | gap: killed by test_group_summaries_have_the_t_interval_of_their_own_mean | plausible fault no test caught |
| group_summary__mutmut_20 | gap: killed by test_group_summaries_have_the_t_interval_of_their_own_mean | plausible fault no test caught |
| group_summary__mutmut_23 | gap: killed by test_group_summaries_have_the_t_interval_of_their_own_mean | plausible fault no test caught |
| group_summary__mutmut_24 | gap: killed by test_group_summaries_have_the_t_interval_of_their_own_mean | plausible fault no test caught |
| group_summary__mutmut_25 | gap: killed by test_group_summaries_have_the_t_interval_of_their_own_mean | plausible fault no test caught |
| check_clusters__mutmut_9 | gap: killed by test_a_cluster_per_unit_is_accepted_and_the_clustering_note_says_so | plausible fault no test caught |
| _values_by_unit__mutmut_40 | gap: killed by test_averaged_repeats_are_counted_and_noted | plausible fault no test caught |
| _notes__mutmut_2 | gap: killed by test_the_design_note_says_which_design_was_run | plausible fault no test caught |
| _notes__mutmut_26 | gap: killed by test_a_cluster_per_unit_is_accepted_and_the_clustering_note_says_so | plausible fault no test caught |
| _notes__mutmut_27 | gap: killed by test_without_clusters_the_note_says_none_were_declared | plausible fault no test caught |
| _notes__mutmut_37 | gap: killed by test_averaged_repeats_are_counted_and_noted | plausible fault no test caught |
| _skewed__mutmut_4 | equivalent | zip strict relaxed; names and groups are both 2-tuples |
| _skewed__mutmut_7 | equivalent | zip strict relaxed; names and groups are both 2-tuples |
| _skewed__mutmut_8 | equivalent | zip strict relaxed; names and groups are both 2-tuples |
| _skewed__mutmut_14 | unreachable in practice | > vs >= at skewness exactly 1.0; no sample reaches it (searched integer samples n<=8, all two-point samples n<2000); threshold is a convention |
| _warnings__mutmut_6 | gap: killed by test_few_pairs_warning_stops_at_ten_pairs | plausible fault no test caught |
| _warnings__mutmut_10 | gap: killed by test_three_pairs_with_one_outlying_difference_are_called_skewed | plausible fault no test caught |
| _warnings__mutmut_15 | equivalent | zip strict relaxed; paired first/second always equal length |
| _warnings__mutmut_18 | equivalent | zip strict relaxed; paired first/second always equal length |
| _warnings__mutmut_19 | equivalent | zip strict relaxed; paired first/second always equal length |
| _warnings__mutmut_21 | gap: killed by test_skew_warnings_name_what_is_skewed_on_either_side_of_the_threshold | plausible fault no test caught |
| _warnings__mutmut_23 | unreachable in practice | > vs >= at skewness exactly 1.0; unreachable in practice (see _skewed__mutmut_14) |
| _warnings__mutmut_48 | equivalent | zip strict relaxed; names and (first, second) are both 2-tuples |
| _warnings__mutmut_51 | equivalent | zip strict relaxed; names and (first, second) are both 2-tuples |
| _warnings__mutmut_52 | equivalent | zip strict relaxed; names and (first, second) are both 2-tuples |
| _warnings__mutmut_53 | gap: killed by test_few_units_warning_stops_at_ten_units_per_group | plausible fault no test caught |
| _warnings__mutmut_69 | gap: killed by test_sd_warning_needs_a_ratio_above_two_at_any_scale | plausible fault no test caught |
| _warnings__mutmut_70 | gap: killed by test_sd_warning_needs_a_ratio_above_two_at_any_scale | plausible fault no test caught |
| _warnings__mutmut_98 | gap: killed by test_rating_scale_warning_covers_up_to_seven_levels | plausible fault no test caught |

Summary (75 mutants): gap 38; equivalent 20; killed by timeout 11; unreachable in practice 5; not worth a test 1.

Every row was checked against the final full mutmut run with tools/verify.py: each gap is killed there (or, for the encoding rows marked so, killed on Windows by hand), and each timeout row is still caught. "Unreachable in practice" marks a mutant that changes behaviour only on an exact floating-point tie or an input shown unreachable by a sweep; unlike "equivalent", that is evidence, not proof.
