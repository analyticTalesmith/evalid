# Triage: statistics/categorical.py (DR-0041)

| mutant | decision | reason |
|---|---|---|
| x__compositions__mutmut_10 | equivalent | lower bound is a redundant prune; the single-cell base case rejects the same overfull splits, and only listed splits count as work |
| x__margins__mutmut_5 | gap: killed by test_ragged_tables_are_refused_not_truncated | relaxed zip silently truncates a ragged table passed to the public freeman_halton/monte_carlo_exact |
| x__margins__mutmut_7 | gap: killed by test_ragged_tables_are_refused_not_truncated | same |
| x__margins__mutmut_8 | gap: killed by test_ragged_tables_are_refused_not_truncated | same |
| x__trimmed__mutmut_3 | gap: killed by test_exact_test_needs_two_nonempty_rows_and_two_nonempty_columns | one non-empty row or column must be refused |
| x__trimmed__mutmut_5 | gap: killed by test_exact_test_needs_two_nonempty_rows_and_two_nonempty_columns | one non-empty row or column must be refused |
| x__trimmed__mutmut_9 | gap: killed by test_exact_test_needs_two_nonempty_rows_and_two_nonempty_columns | one non-empty row or column must be refused |
| x__trimmed__mutmut_19 | equivalent | zip lengths already guaranteed equal: _margins validated rectangularity and kept rows are built from the same filtered columns |
| x__trimmed__mutmut_22 | equivalent | zip lengths already guaranteed equal: _margins validated rectangularity and kept rows are built from the same filtered columns |
| x__trimmed__mutmut_23 | equivalent | zip lengths already guaranteed equal: _margins validated rectangularity and kept rows are built from the same filtered columns |
| x__trimmed__mutmut_26 | equivalent | zip lengths already guaranteed equal: _margins validated rectangularity and kept rows are built from the same filtered columns |
| x__trimmed__mutmut_29 | equivalent | zip lengths already guaranteed equal: _margins validated rectangularity and kept rows are built from the same filtered columns |
| x__trimmed__mutmut_30 | equivalent | zip lengths already guaranteed equal: _margins validated rectangularity and kept rows are built from the same filtered columns |
| x__trimmed__mutmut_34 | equivalent | zip lengths already guaranteed equal: _margins validated rectangularity and kept rows are built from the same filtered columns |
| x__trimmed__mutmut_36 | equivalent | zip lengths already guaranteed equal: _margins validated rectangularity and kept rows are built from the same filtered columns |
| x__trimmed__mutmut_37 | equivalent | zip lengths already guaranteed equal: _margins validated rectangularity and kept rows are built from the same filtered columns |
| x__freeman_halton__mutmut_27 | equivalent | zip operands equal length by construction (rectangular trimmed table; compositions have len(state) cells) |
| x__freeman_halton__mutmut_29 | equivalent | zip operands equal length by construction (rectangular trimmed table; compositions have len(state) cells) |
| x__freeman_halton__mutmut_30 | equivalent | zip operands equal length by construction (rectangular trimmed table; compositions have len(state) cells) |
| x__freeman_halton__mutmut_40 | equivalent | extra unused tail slot |
| x__freeman_halton__mutmut_50 | equivalent | j=-1 only overwrites tail[len], which is never read afterwards |
| x__freeman_halton__mutmut_74 | equivalent | values dict is a memo cache; output identical |
| x__freeman_halton__mutmut_75 | equivalent | values dict is a memo cache; output identical |
| x__freeman_halton__mutmut_84 | equivalent | zip operands equal length by construction (rectangular trimmed table; compositions have len(state) cells) |
| x__freeman_halton__mutmut_87 | equivalent | zip operands equal length by construction (rectangular trimmed table; compositions have len(state) cells) |
| x__freeman_halton__mutmut_88 | equivalent | zip operands equal length by construction (rectangular trimmed table; compositions have len(state) cells) |
| x__freeman_halton__mutmut_93 | gap: killed by test_budget_is_spent_exactly_when_a_reused_list_counts_again | off-by-one in budget accounting of reused lists |
| x__freeman_halton__mutmut_145 | equivalent | key of the initial layer entry is never read |
| x__freeman_halton__mutmut_162 | unreachable in practice | tie needs a float sum exactly equal to observed + log(1+1e-7); unreachable |
| x__freeman_halton__mutmut_171 | unreachable in practice | tie needs a float sum exactly equal to observed + log(1+1e-7); unreachable |
| x__freeman_halton__mutmut_175 | equivalent | re-listing instead of reusing adds the same work count; p and fallback decision identical, only slower |
| x__freeman_halton__mutmut_199 | equivalent | merge key rounding 9 vs 10 digits only merges float-noise duplicates; same p |
| x__freeman_halton__mutmut_205 | unreachable in practice | final loop is dead: the last column is fully determined so every partial table is resolved earlier (checked: layer always empty at that point) |
| x__freeman_halton__mutmut_206 | unreachable in practice | final loop is dead: the last column is fully determined so every partial table is resolved earlier (checked: layer always empty at that point) |
| x__freeman_halton__mutmut_207 | unreachable in practice | final loop is dead: the last column is fully determined so every partial table is resolved earlier (checked: layer always empty at that point) |
| x__freeman_halton__mutmut_208 | unreachable in practice | final loop is dead: the last column is fully determined so every partial table is resolved earlier (checked: layer always empty at that point) |
| x__freeman_halton__mutmut_209 | unreachable in practice | final loop is dead: the last column is fully determined so every partial table is resolved earlier (checked: layer always empty at that point) |
| x__freeman_halton__mutmut_210 | unreachable in practice | final loop is dead: the last column is fully determined so every partial table is resolved earlier (checked: layer always empty at that point) |
| x__freeman_halton__mutmut_215 | gap: killed by test_exact_p_value_is_a_probability | rounding pushes the raw sum above 1 (e.g. 1.0000000000000018) |
| x_monte_carlo_exact__mutmut_8 | gap: killed by test_monte_carlo_counts_tables_exactly_as_probable_as_the_observed_one | tied tables must count as hits |
| x_monte_carlo_exact__mutmut_12 | gap: killed by test_monte_carlo_counts_tables_exactly_as_probable_as_the_observed_one | tied tables must count as hits |
| x_monte_carlo_exact__mutmut_15 | gap: killed by test_monte_carlo_is_reproducible_for_a_seed | unseeded generator |
| x_monte_carlo_exact__mutmut_38 | unreachable in practice | threshold already carries +1e-7 slack, so value == threshold is unreachable |
| x_monte_carlo_exact__mutmut_44 | gap: killed by test_monte_carlo_p_is_one_when_every_permutation_is_as_extreme | (1+hits)/(1+replicates) formula |
| x_monte_carlo_exact__mutmut_46 | gap: killed by test_monte_carlo_counts_tables_exactly_as_probable_as_the_observed_one / ..._p_is_one_... | standard error formula |
| x_monte_carlo_exact__mutmut_48 | gap: killed by test_monte_carlo_counts_tables_exactly_as_probable_as_the_observed_one / ..._p_is_one_... | standard error formula |
| x_monte_carlo_exact__mutmut_49 | gap: killed by test_monte_carlo_counts_tables_exactly_as_probable_as_the_observed_one / ..._p_is_one_... | standard error formula |
| x_noncentral_chi2_cdf__mutmut_6 | gap: killed by test_noncentral_chi2_without_noncentrality_is_the_central_chi2 | noncentrality 0 would reach log(0) |
| x_noncentral_chi2_cdf__mutmut_8 | gap: killed by test_noncentral_chi2_without_noncentrality_is_the_central_chi2 | central branch arguments |
| x_noncentral_chi2_cdf__mutmut_9 | gap: killed by test_noncentral_chi2_without_noncentrality_is_the_central_chi2 | central branch arguments |
| x_noncentral_chi2_cdf__mutmut_10 | gap: killed by test_noncentral_chi2_without_noncentrality_is_the_central_chi2 | central branch arguments |
| x_noncentral_chi2_cdf__mutmut_11 | gap: killed by test_noncentral_chi2_without_noncentrality_is_the_central_chi2 | central branch arguments |
| x_noncentral_chi2_cdf__mutmut_63 | killed by timeout | summation index reset: loop never ends |
| x_noncentral_chi2_cdf__mutmut_71 | killed by timeout | loop no longer stops on negligible weight; times out in the suite |
| x_noncentral_chi2_cdf__mutmut_72 | unreachable in practice | <= vs < on a float weight equal to 1e-18: unreachable tie |
| x_noncentral_chi2_cdf__mutmut_80 | killed by timeout | summation index reset: loop never ends |
| x_noncentral_chi2_cdf__mutmut_88 | not worth a test | gamma overshoot of 1 is at most one ulp and the final clamp absorbs it; no observable change found over a grid |
| x_noncentral_chi2_cdf__mutmut_97 | unreachable in practice | <= vs < on a float weight equal to 1e-18: unreachable tie |
| x_noncentral_chi2_cdf__mutmut_104 | gap: killed by test_noncentral_chi2_cdf_never_exceeds_one | cdf returned 1.0000000000000004 |
| x__noncentrality_for__mutmut_7 | not worth a test | starting bracket; root agrees to the 1e-12 bisection tolerance |
| x__noncentrality_for__mutmut_14 | unreachable in practice | tie of CDF with target unreachable |
| x__noncentrality_for__mutmut_15 | killed by timeout | bracket never grows |
| x__noncentrality_for__mutmut_17 | not worth a test | bracket growth factor; root agrees to bisection tolerance |
| x__noncentrality_for__mutmut_19 | equivalent | bisection stops by tolerance in about 40-60 steps, far before 200 |
| x__noncentrality_for__mutmut_30 | unreachable in practice | tie of CDF with target unreachable |
| x__noncentrality_for__mutmut_33 | not worth a test | changes only the bisection stopping tolerance, below the documented 1e-12 precision |
| x__noncentrality_for__mutmut_34 | not worth a test | changes only the bisection stopping tolerance, below the documented 1e-12 precision |
| x__noncentrality_for__mutmut_35 | not worth a test | changes only the bisection stopping tolerance, below the documented 1e-12 precision |
| x__noncentrality_for__mutmut_41 | not worth a test | changes only the bisection stopping tolerance, below the documented 1e-12 precision |
| x_cramers_v_interval__mutmut_14 | unreachable in practice | tie of chi-square CDF with 1 - alpha/2 unreachable |
| x_cramers_v_interval__mutmut_49 | gap: killed by test_the_upper_end_of_v_never_exceeds_one | V upper bound clamp at 1 |
| x__check_design__mutmut_13 | gap: killed by test_confidence_level_outside_the_open_interval_is_refused | confidence 0.5 accepted |
| x__check_design__mutmut_14 | gap: killed by test_confidence_level_outside_the_open_interval_is_refused | confidence 0.5 accepted |
| x__check_design__mutmut_15 | killed by timeout | confidence 1.0 accepted gives alpha 0 and an endless search; also test_confidence_level_outside_the_open_interval_is_refused (1.5) |
| x__check_design__mutmut_31 | gap: killed by test_repeated_units_are_named_and_counted | count of other repeating units in the message |
| x__check_design__mutmut_32 | gap: killed by test_repeated_units_are_named_and_counted | count of other repeating units in the message |
| x__check_design__mutmut_33 | gap: killed by test_repeated_units_are_named_and_counted | count of other repeating units in the message |
| x__check_design__mutmut_34 | gap: killed by test_repeated_units_are_named_and_counted | count of other repeating units in the message |
| x__check_design__mutmut_35 | gap: killed by test_repeated_units_are_named_and_counted | count of other repeating units in the message |
| x__check_design__mutmut_36 | gap: killed by test_repeated_units_are_named_and_counted | count of other repeating units in the message |
| x__check_design__mutmut_57 | gap: killed by test_clusters_of_one_unit_each_are_accepted | one-unit clusters must not be refused |
| x_analyze_categorical__mutmut_2 | gap: killed by test_a_missing_group_is_reported_with_the_data_label | label reaches the error message |
| x_analyze_categorical__mutmut_57 | gap: killed by test_expected_counts_of_exactly_five_are_not_sparse | sparse threshold |
| x_analyze_categorical__mutmut_58 | gap: killed by test_expected_counts_just_above_five_are_not_sparse | sparse threshold |
| x_analyze_categorical__mutmut_62 | gap: killed by test_an_expected_count_of_exactly_one_does_not_switch_to_the_exact_test | expected < 1 rule |
| x_analyze_categorical__mutmut_63 | gap: killed by test_an_expected_count_of_exactly_one_does_not_switch_to_the_exact_test | expected < 1 rule |
| x_analyze_categorical__mutmut_64 | gap: killed by test_exactly_a_fifth_of_cells_sparse_does_not_switch_to_the_exact_test | 20% rule |
| x_analyze_categorical__mutmut_65 | gap: killed by test_one_sparse_cell_in_ten_does_not_switch_to_the_exact_test | 20% rule |
| x_analyze_categorical__mutmut_93 | gap: killed by test_the_analysis_uses_its_published_seed_for_the_fallback | fallback seed |
| x_analyze_categorical__mutmut_103 | killed by timeout (and test_v_interval_level_is_one_minus_two_alpha) | alpha/v_level wrong sends the noncentrality search into an endless loop |
| x_analyze_categorical__mutmut_104 | killed by timeout (and test_v_interval_level_is_one_minus_two_alpha) | alpha/v_level wrong sends the noncentrality search into an endless loop |
| x_analyze_categorical__mutmut_106 | killed by timeout (and test_v_interval_level_is_one_minus_two_alpha) | alpha/v_level wrong sends the noncentrality search into an endless loop |
| x_analyze_categorical__mutmut_107 | killed by timeout (and test_v_interval_level_is_one_minus_two_alpha) | alpha/v_level wrong sends the noncentrality search into an endless loop |
| x_analyze_categorical__mutmut_108 | killed by timeout (and test_v_interval_level_is_one_minus_two_alpha) | alpha/v_level wrong sends the noncentrality search into an endless loop |
| x_analyze_categorical__mutmut_128 | unreachable in practice | tie of 1 - survival with alpha unreachable |
| x_analyze_categorical__mutmut_132 | gap: killed by test_cells_report_their_observed_counts | observed count in cell |
| x_analyze_categorical__mutmut_210 | gap: killed by test_notes_say_whether_clusters_were_declared | notes dropped |
| x_analyze_categorical__mutmut_218 | gap: killed by test_clusters_of_one_unit_each_are_accepted | cluster-declared note |
| x_analyze_categorical__mutmut_220 | gap: killed by test_notes_say_whether_clusters_were_declared | cluster-declared note inverted |
| x__share__mutmut_7 | gap: killed by test_shares_report_the_count_the_group_total_and_the_wilson_interval_at_the_confidence | Wilson interval ignores confidence level |
| x__share__mutmut_10 | gap: killed by test_shares_report_the_count_the_group_total_and_the_wilson_interval_at_the_confidence | Wilson interval ignores confidence level |
| x__share__mutmut_20 | gap: killed by test_shares_report_the_count_the_group_total_and_the_wilson_interval_at_the_confidence | Wilson interval ignores confidence level |
| x__notes__mutmut_5 | gap: killed by test_notes_say_whether_clusters_were_declared | note text prefix lost |
| x__notes__mutmut_7 | gap: killed by test_notes_say_whether_clusters_were_declared / test_clusters_of_one_unit_each_are_accepted | branch of note |
| x__notes__mutmut_8 | gap: killed by test_notes_say_whether_clusters_were_declared / test_clusters_of_one_unit_each_are_accepted | branch of note |
| x__warnings__mutmut_3 | gap: killed by test_groups_of_exactly_five_units_draw_no_warning | fewer-than-5 boundary |

Summary (106 mutants): gap 50; equivalent 24; unreachable in practice 15; killed by timeout 10; not worth a test 7.

Every row was checked against the final full mutmut run with tools/verify.py: each gap is killed there (or, for the encoding rows marked so, killed on Windows by hand), and each timeout row is still caught. "Unreachable in practice" marks a mutant that changes behaviour only on an exact floating-point tie or an input shown unreachable by a sweep; unlike "equivalent", that is evidence, not proof.
