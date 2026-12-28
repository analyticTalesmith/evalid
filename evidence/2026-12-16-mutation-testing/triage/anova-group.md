# Triage: anova / independent / bounds (DR-0041)

| mutant | decision | reason |
|---|---|---|
| bounds.x_failure_rate_upper_bound__mutmut_18 | gap: killed by tests/test_bounds_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| bounds.x_failure_rate_upper_bound__mutmut_19 | gap: killed by tests/test_bounds_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| bounds.x_failure_rate_upper_bound__mutmut_20 | gap: killed by tests/test_bounds_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| bounds.x_clopper_pearson_interval__mutmut_7 | equivalent | _solve_upper(n, n, alpha) starts with low=high=1.0 and returns 1.0, same as the shortcut |
| bounds.x_clopper_pearson_interval__mutmut_9 | gap: killed by tests/test_bounds_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| bounds.x_clopper_pearson_interval__mutmut_18 | equivalent | _solve_upper(n, n, alpha) returns 1.0 so 1 - that = 0.0, same as the shortcut |
| bounds.x_clopper_pearson_interval__mutmut_22 | gap: killed by tests/test_bounds_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| bounds.x__solve_upper__mutmut_3 | equivalent | bracket [f/n, 2]: any p >= 1 has cdf 0 so bisection halves back into [0,1]; same root |
| bounds.x__solve_upper__mutmut_5 | equivalent | bisection converges to float precision in ~55 steps; a 201st step changes nothing |
| bounds.x__solve_upper__mutmut_16 | equivalent | cdf(middle) == alpha exactly has probability ~0; same root to float precision |
| bounds.x__binomial_cdf__mutmut_1 | unreachable in practice | p == 0 is unreachable: middle is always > 0 (high only halves from 1.0, 200 times) |
| bounds.x__binomial_cdf__mutmut_3 | unreachable in practice | p <= 0 branch unreachable from any public caller (see mutmut_1) |
| bounds.x__binomial_cdf__mutmut_4 | gap: killed by tests/test_bounds_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| bounds.x__binomial_cdf__mutmut_5 | gap: killed by tests/test_bounds_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| bounds.x__binomial_cdf__mutmut_6 | equivalent | at p == 1 (only reached at confidence 1-2**-52) cdf 1.0 vs 0.0 moves low/high to the same 1.0 limit |
| bounds.x_binomial_upper_tail__mutmut_1 | gap: killed by tests/test_bounds_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| bounds.x_binomial_upper_tail__mutmut_2 | gap: killed by tests/test_bounds_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| bounds.x_binomial_upper_tail__mutmut_3 | gap: killed by tests/test_bounds_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| bounds.x_binomial_upper_tail__mutmut_4 | gap: killed by tests/test_bounds_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| bounds.x_binomial_upper_tail__mutmut_6 | gap: killed by tests/test_bounds_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| bounds.x_binomial_upper_tail__mutmut_9 | gap: killed by tests/test_bounds_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| bounds.x_binomial_upper_tail__mutmut_45 | gap: killed by tests/test_bounds_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| independent.x_fisher_exact_two_sided__mutmut_49 | unreachable in practice | tolerance > 0 already admits the observed table; a table exactly at observed+tolerance has ~0 probability |
| independent.x_fisher_exact_two_sided__mutmut_55 | gap: killed by tests/test_independent_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| independent.x_newcombe_independent_difference__mutmut_8 | gap: killed by tests/test_independent_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| independent.x_newcombe_independent_difference__mutmut_15 | gap: killed by tests/test_independent_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| independent.x_newcombe_independent_difference__mutmut_41 | gap: killed by tests/test_independent_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| independent.x_newcombe_independent_difference__mutmut_42 | gap: killed by tests/test_independent_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| independent.x_score_ratio_interval__mutmut_40 | equivalent | initial upper bracket only; the doubling loop and 200-step bisection find the same root |
| independent.x_score_ratio_interval__mutmut_45 | equivalent | initial upper bracket only; same root |
| independent.x_score_ratio_interval__mutmut_46 | equivalent | initial upper bracket only; same root |
| independent.x_score_ratio_interval__mutmut_48 | unreachable in practice | statistic(ceiling) exactly == -critical has ~0 probability; same bracket |
| independent.x_score_ratio_interval__mutmut_50 | killed by timeout | infinite/very slow loop under the mutation |
| independent.x_score_ratio_interval__mutmut_51 | killed by timeout | infinite/very slow loop under the mutation |
| independent.x_score_ratio_interval__mutmut_52 | equivalent | bracket growth factor only; same root |
| independent.x_score_ratio_interval__mutmut_66 | gap: killed by tests/test_independent_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| independent.x_score_ratio_interval__mutmut_67 | gap: killed by tests/test_independent_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| independent.x_score_ratio_statistic__mutmut_30 | gap: killed by tests/test_independent_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| independent.x_score_ratio_statistic__mutmut_55 | gap: killed by tests/test_independent_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| independent.x_score_ratio_statistic__mutmut_57 | gap: killed by tests/test_independent_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| independent.x_score_ratio_statistic__mutmut_58 | gap: killed by tests/test_independent_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| independent.x_score_ratio_statistic__mutmut_59 | gap: killed by tests/test_independent_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| independent.x_score_ratio_statistic__mutmut_60 | gap: killed by tests/test_independent_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| independent.x_score_ratio_statistic__mutmut_61 | gap: killed by tests/test_independent_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| independent.x_score_ratio_statistic__mutmut_62 | gap: killed by tests/test_independent_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| independent.x_score_ratio_statistic__mutmut_63 | gap: killed by tests/test_independent_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| independent.x_score_ratio_statistic__mutmut_64 | equivalent | gap >= 0 vs > 0: gap == 0 is already returned by the first branch |
| independent.x_score_ratio_statistic__mutmut_65 | gap: killed by tests/test_independent_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| independent.x_score_ratio_statistic__mutmut_66 | gap: killed by tests/test_independent_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| independent.x__bisect__mutmut_2 | equivalent | converges to float precision in ~55 steps; extra step changes nothing |
| independent.x__bisect__mutmut_8 | unreachable in practice | function(middle) == target exactly has ~0 probability; same root |
| anova.x_welch_anova__mutmut_12 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x_welch_anova__mutmut_15 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x_welch_anova__mutmut_16 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x_welch_anova__mutmut_25 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x_welch_anova__mutmut_28 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x_welch_anova__mutmut_29 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x_welch_anova__mutmut_39 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x_welch_anova__mutmut_42 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x_welch_anova__mutmut_43 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x_welch_anova__mutmut_58 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x_welch_anova__mutmut_61 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x_welch_anova__mutmut_62 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x_eta_squared_interval__mutmut_14 | unreachable in practice | cdf(0) == target exactly has ~0 probability |
| anova.x_eta_squared_interval__mutmut_22 | equivalent | initial bracket only; the doubling loop and bisection find the same root |
| anova.x_eta_squared_interval__mutmut_23 | equivalent | initial bracket only; same root |
| anova.x_eta_squared_interval__mutmut_25 | unreachable in practice | cdf(high) == target exactly has ~0 probability |
| anova.x_eta_squared_interval__mutmut_27 | killed by timeout | infinite/very slow loop under the mutation |
| anova.x_eta_squared_interval__mutmut_28 | equivalent | bracket growth factor only; same root |
| anova.x_eta_squared_interval__mutmut_29 | killed by timeout | infinite/very slow loop under the mutation |
| anova.x_eta_squared_interval__mutmut_30 | equivalent | loop ends on <= vs <: differs only if the width equals the tolerance exactly |
| anova.x_eta_squared_interval__mutmut_31 | killed by timeout | infinite/very slow loop under the mutation |
| anova.x_eta_squared_interval__mutmut_37 | not worth a test | only loosens the ncp bisection tolerance from 1e-12 to 2e-12 for ncp<2; eta squared differs below 1e-11 |
| anova.x_eta_squared_interval__mutmut_41 | killed by timeout | infinite/very slow loop under the mutation |
| anova.x_eta_squared_interval__mutmut_43 | unreachable in practice | cdf(middle) == target exactly has ~0 probability |
| anova.x_analyze_anova__mutmut_13 | gap: killed by tests/test_anova_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| anova.x_analyze_anova__mutmut_14 | gap: killed by tests/test_anova_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| anova.x_analyze_anova__mutmut_15 | gap: killed by tests/test_anova_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| anova.x_analyze_anova__mutmut_38 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x_analyze_anova__mutmut_41 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x_analyze_anova__mutmut_42 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x_analyze_anova__mutmut_49 | unreachable in practice | stdev == 1e-10 * max exactly has ~0 probability; both sides of the threshold are tested |
| anova.x_analyze_anova__mutmut_50 | gap: killed by tests/test_anova_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| anova.x_analyze_anova__mutmut_85 | gap: killed by tests/test_anova_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| anova.x_analyze_anova__mutmut_87 | gap: killed by tests/test_anova_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| anova.x_analyze_anova__mutmut_137 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x_analyze_anova__mutmut_140 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x_analyze_anova__mutmut_141 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x_analyze_anova__mutmut_147 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x__notes__mutmut_2 | gap: killed by tests/test_anova_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| anova.x__notes__mutmut_3 | gap: killed by tests/test_anova_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| anova.x__warnings__mutmut_6 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x__warnings__mutmut_9 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x__warnings__mutmut_10 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x__warnings__mutmut_11 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x__warnings__mutmut_14 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x__warnings__mutmut_17 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x__warnings__mutmut_18 | equivalent | zip(strict=...) over lists all derived from one groups/names list inside the function; lengths always equal |
| anova.x__warnings__mutmut_24 | unreachable in practice | skewness == 1.0 exactly has ~0 probability; both sides of the threshold are tested |
| anova.x__warnings__mutmut_46 | gap: killed by tests/test_anova_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |
| anova.x__warnings__mutmut_50 | gap: killed by tests/test_anova_edge_cases.py | verified killed in the final run (tests/test_*_edge_cases.py) |

Summary (101 mutants): gap 42; equivalent 42; unreachable in practice 10; killed by timeout 6; not worth a test 1.

Every row was checked against the final full mutmut run with tools/verify.py: each gap is killed there (or, for the encoding rows marked so, killed on Windows by hand), and each timeout row is still caught. "Unreachable in practice" marks a mutant that changes behaviour only on an exact floating-point tie or an input shown unreachable by a sweep; unlike "equivalent", that is evidence, not proof.
