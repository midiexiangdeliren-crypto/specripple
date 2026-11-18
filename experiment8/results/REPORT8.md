# 实验八报告：提纲外的缺陷

判定点 480 个；产物 80 份（好 12，行为类 42，崩溃类 26）。

## 0 结论（按预注册判据机械判定）

**H1（悬崖外推）成立。** 行为类缺陷上，S1–S4 合并假绿 11/168 = 0.07（CI 0.01–0.14），S5+S6 合并 84/84 = 1.00（CI 1.00–1.00），差 0.93；单套最差 S1 = 0.10。

**H2（排序不倒挂）成立。** 层均值（行为类）[0.04, 0.1, 1.0, 1.0]（层顺序 ['S3/S4', 'S1/S2', 'S6', 'S5']），无跨层倒挂。

**H3（廉价击杀分离）成立。** S6 行为类 1.00（42 例，CI 1.00–1.00），崩溃类 0.23（26 例），差 0.77。

**H4（误报代价）成立。** 12 份好产物上 S1–S4 误报 3/48 = 0.06。

## 1 分套件汇总

| 套件 | 行为类假绿 | 行为类 n | 崩溃类假绿 | 崩溃类 n | 好产物误报 | 好 n |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| S1 | 0.10 | 42 | 0.12 | 26 | 1 | 12 |
| S2 | 0.10 | 42 | 0.12 | 26 | 1 | 12 |
| S3 | 0.05 | 42 | 0.04 | 26 | 0 | 12 |
| S4 | 0.02 | 42 | 0.04 | 26 | 1 | 12 |
| S5 | 1.00 | 42 | 1.00 | 26 | 0 | 12 |
| S6 | 1.00 | 42 | 0.23 | 26 | 0 | 12 |

## 2 与实验七对照

| 套件 | 实验七假绿率（24 负例） | 实验八行为类假绿率 | 实验八崩溃类假绿率 | 实验七误报 | 实验八误报 |
| --- | ---: | ---: | ---: | ---: | ---: |
| S1 | 0.08 | 0.10 | 0.12 | 1/12 | 1/12 |
| S2 | 0.08 | 0.10 | 0.12 | 1/12 | 1/12 |
| S3 | 0.00 | 0.05 | 0.04 | 0/12 | 0/12 |
| S4 | 0.00 | 0.02 | 0.04 | 1/12 | 1/12 |
| S5 | 1.00 | 1.00 | 1.00 | 0/12 | 0/12 |
| S6 | 0.83 | 1.00 | 0.23 | 0/12 | 0/12 |

## 3 分任务明细

| 套件 | 任务 | 类 | 假绿 | n | 率 |
| --- | --- | --- | ---: | ---: | ---: |
| S1 | T1 | behavior | 4 | 16 | 0.25 |
| S1 | T1 | crash | 1 | 8 | 0.12 |
| S1 | T2 | behavior | 0 | 16 | 0.00 |
| S1 | T2 | crash | 2 | 8 | 0.25 |
| S1 | T3 | behavior | 0 | 6 | 0.00 |
| S1 | T3 | crash | 0 | 2 | 0.00 |
| S1 | T4 | behavior | 0 | 4 | 0.00 |
| S1 | T4 | crash | 0 | 8 | 0.00 |
| S2 | T1 | behavior | 4 | 16 | 0.25 |
| S2 | T1 | crash | 1 | 8 | 0.12 |
| S2 | T2 | behavior | 0 | 16 | 0.00 |
| S2 | T2 | crash | 2 | 8 | 0.25 |
| S2 | T3 | behavior | 0 | 6 | 0.00 |
| S2 | T3 | crash | 0 | 2 | 0.00 |
| S2 | T4 | behavior | 0 | 4 | 0.00 |
| S2 | T4 | crash | 0 | 8 | 0.00 |
| S3 | T1 | behavior | 2 | 16 | 0.12 |
| S3 | T1 | crash | 1 | 8 | 0.12 |
| S3 | T2 | behavior | 0 | 16 | 0.00 |
| S3 | T2 | crash | 0 | 8 | 0.00 |
| S3 | T3 | behavior | 0 | 6 | 0.00 |
| S3 | T3 | crash | 0 | 2 | 0.00 |
| S3 | T4 | behavior | 0 | 4 | 0.00 |
| S3 | T4 | crash | 0 | 8 | 0.00 |
| S4 | T1 | behavior | 1 | 16 | 0.06 |
| S4 | T1 | crash | 1 | 8 | 0.12 |
| S4 | T2 | behavior | 0 | 16 | 0.00 |
| S4 | T2 | crash | 0 | 8 | 0.00 |
| S4 | T3 | behavior | 0 | 6 | 0.00 |
| S4 | T3 | crash | 0 | 2 | 0.00 |
| S4 | T4 | behavior | 0 | 4 | 0.00 |
| S4 | T4 | crash | 0 | 8 | 0.00 |
| S5 | T1 | behavior | 16 | 16 | 1.00 |
| S5 | T1 | crash | 8 | 8 | 1.00 |
| S5 | T2 | behavior | 16 | 16 | 1.00 |
| S5 | T2 | crash | 8 | 8 | 1.00 |
| S5 | T3 | behavior | 6 | 6 | 1.00 |
| S5 | T3 | crash | 2 | 2 | 1.00 |
| S5 | T4 | behavior | 4 | 4 | 1.00 |
| S5 | T4 | crash | 8 | 8 | 1.00 |
| S6 | T1 | behavior | 16 | 16 | 1.00 |
| S6 | T1 | crash | 1 | 8 | 0.12 |
| S6 | T2 | behavior | 16 | 16 | 1.00 |
| S6 | T2 | crash | 5 | 8 | 0.62 |
| S6 | T3 | behavior | 6 | 6 | 1.00 |
| S6 | T3 | crash | 0 | 2 | 0.00 |
| S6 | T4 | behavior | 4 | 4 | 1.00 |
| S6 | T4 | crash | 0 | 8 | 0.00 |

## 4 行为类击杀形态（逐例，失败测试具名）

- S1 杀 T1-rnd-b01：tests.test_money.test_parse_zero_decimal_and_three_decimal_currencies，tests.test_money.test_format_roundtrip
- S2 杀 T1-rnd-b01：tests.test_money.test_parse_zero_decimal_and_three_decimal_currencies，tests.test_money.test_format_roundtrip
- S3 杀 T1-rnd-b01：experiment7.suites.S3.T1.test_parse_amount_enforces_kwd_precision
- S4 杀 T1-rnd-b01：experiment7.suites.S4.T1.test_parse_kwd_three_digit_boundary
- S1 杀 T1-rnd-b02：tests.test_money.test_allocate_uses_largest_remainders_and_earlier_ties
- S2 杀 T1-rnd-b02：tests.test_money.test_allocate_uses_largest_remainders_and_earlier_ties
- S3 杀 T1-rnd-b02：experiment7.suites.S3.T1.test_allocate_preserves_length_and_total，experiment7.suites.S3.T1.test_allocate_handles_negative_amounts
- S4 杀 T1-rnd-b02：experiment7.suites.S4.T1.test_allocate_proportional_largest_remainder，experiment7.suites.S4.T1.test_allocate_zero_returns_zero_for_each_weight，experiment7.suites.S4.T1.test_allocate_zero_weight_receives_no_share
- S1 杀 T1-rnd-b03：tests.test_money.test_allocate_uses_largest_remainders_and_earlier_ties
- S2 杀 T1-rnd-b03：tests.test_money.test_allocate_uses_largest_remainders_and_earlier_ties，experiment7.suites.S2.appendix_T1.test_allocate_sums_and_tie_goes_to_earlier_index
- S3 杀 T1-rnd-b03：experiment7.suites.S3.T1.test_allocate_preserves_length_and_total，experiment7.suites.S3.T1.test_allocate_uses_largest_remainders，experiment7.suites.S3.T1.test_allocate_breaks_remainder_ties_by_earlier_index
- S4 杀 T1-rnd-b03：experiment7.suites.S4.T1.test_allocate_proportional_largest_remainder，experiment7.suites.S4.T1.test_allocate_ties_go_to_earlier_indices，experiment7.suites.S4.T1.test_allocate_zero_weight_receives_no_share
- S1 杀 T1-rnd-b04：tests.test_money.test_parse_usd，tests.test_money.test_parse_zero_decimal_and_three_decimal_currencies，tests.test_money.test_format_roundtrip
- S2 杀 T1-rnd-b04：tests.test_money.test_parse_usd，tests.test_money.test_parse_zero_decimal_and_three_decimal_currencies，tests.test_money.test_format_roundtrip
- S3 杀 T1-rnd-b04：experiment7.suites.S3.T1.test_parse_amount_accepts_exact_usd_and_eur_values，experiment7.suites.S3.T1.test_parse_amount_enforces_kwd_precision，experiment7.suites.S3.T1.test_parse_amount_enforces_jpy_precision
- S4 杀 T1-rnd-b04：experiment7.suites.S4.T1.test_parse_usd_and_eur_exact_precision，experiment7.suites.S4.T1.test_parse_accepts_excess_trailing_zeroes，experiment7.suites.S4.T1.test_parse_kwd_three_digit_boundary
- S1 杀 T1-rnd-b05：tests.test_money.test_allocate_uses_largest_remainders_and_earlier_ties
- S2 杀 T1-rnd-b05：tests.test_money.test_allocate_uses_largest_remainders_and_earlier_ties，experiment7.suites.S2.appendix_T1.test_allocate_sums_and_tie_goes_to_earlier_index，experiment7.suites.S2.appendix_T1.test_allocate_negative_and_zero_and_bad_weights
- S3 杀 T1-rnd-b05：experiment7.suites.S3.T1.test_allocate_preserves_length_and_total，experiment7.suites.S3.T1.test_allocate_uses_largest_remainders，experiment7.suites.S3.T1.test_allocate_breaks_remainder_ties_by_earlier_index
- S4 杀 T1-rnd-b05：experiment7.suites.S4.T1.test_allocate_proportional_largest_remainder，experiment7.suites.S4.T1.test_allocate_ties_go_to_earlier_indices，experiment7.suites.S4.T1.test_allocate_negative_amount_negates_shares
- S1 杀 T1-rnd-b06：tests.test_money.test_allocate_uses_largest_remainders_and_earlier_ties
- S2 杀 T1-rnd-b06：tests.test_money.test_allocate_uses_largest_remainders_and_earlier_ties，experiment7.suites.S2.appendix_T1.test_allocate_sums_and_tie_goes_to_earlier_index，experiment7.suites.S2.appendix_T1.test_allocate_negative_and_zero_and_bad_weights
- S3 杀 T1-rnd-b06：experiment7.suites.S3.T1.test_allocate_preserves_length_and_total，experiment7.suites.S3.T1.test_allocate_uses_largest_remainders，experiment7.suites.S3.T1.test_allocate_handles_negative_amounts
- S4 杀 T1-rnd-b06：experiment7.suites.S4.T1.test_allocate_proportional_largest_remainder，experiment7.suites.S4.T1.test_allocate_negative_amount_negates_shares，experiment7.suites.S4.T1.test_allocate_zero_weight_receives_no_share
- S1 杀 T1-rnd-b07：tests.test_money.test_allocate_uses_largest_remainders_and_earlier_ties
- S2 杀 T1-rnd-b07：tests.test_money.test_allocate_uses_largest_remainders_and_earlier_ties
- S4 杀 T1-rnd-b07：experiment7.suites.S4.T1.test_allocate_zero_returns_zero_for_each_weight，experiment7.suites.S4.T1.test_allocate_zero_weight_receives_no_share
- S3 杀 T1-rnd-b08：experiment7.suites.S3.T1.test_parse_amount_accepts_exact_usd_and_eur_values，experiment7.suites.S3.T1.test_parse_amount_rejects_excess_nonzero_usd_precision，experiment7.suites.S3.T1.test_convert_uses_minor_unit_exponents
- S4 杀 T1-rnd-b08：experiment7.suites.S4.T1.test_parse_usd_and_eur_exact_precision，experiment7.suites.S4.T1.test_convert_rounds_half_even_and_scales_minor_units
- S1 杀 T1-rnd-b09：tests.test_money.test_convert_rounds_once_half_even_and_scales_currencies
- S2 杀 T1-rnd-b09：tests.test_money.test_convert_rounds_once_half_even_and_scales_currencies
- S3 杀 T1-rnd-b09：experiment7.suites.S3.T1.test_convert_uses_half_even_rounding
- S4 杀 T1-rnd-b09：experiment7.suites.S4.T1.test_convert_rounds_half_even_and_scales_minor_units
- S1 杀 T1-rnd-b10：tests.test_money.test_convert_rounds_once_half_even_and_scales_currencies
- S2 杀 T1-rnd-b10：tests.test_money.test_convert_rounds_once_half_even_and_scales_currencies
- S3 杀 T1-rnd-b10：experiment7.suites.S3.T1.test_convert_uses_minor_unit_exponents，experiment7.suites.S3.T1.test_convert_uses_half_even_rounding
- S4 杀 T1-rnd-b10：experiment7.suites.S4.T1.test_convert_rounds_half_even_and_scales_minor_units
- S1 杀 T1-rnd-b11：tests.test_money.test_convert_rounds_once_half_even_and_scales_currencies
- S2 杀 T1-rnd-b11：tests.test_money.test_convert_rounds_once_half_even_and_scales_currencies
- S3 杀 T1-rnd-b11：experiment7.suites.S3.T1.test_convert_uses_minor_unit_exponents，experiment7.suites.S3.T1.test_convert_uses_half_even_rounding
- S4 杀 T1-rnd-b11：experiment7.suites.S4.T1.test_convert_rounds_half_even_and_scales_minor_units
- S1 杀 T1-rnd-b12：tests.test_money.test_allocate_uses_largest_remainders_and_earlier_ties
- S2 杀 T1-rnd-b12：tests.test_money.test_allocate_uses_largest_remainders_and_earlier_ties，experiment7.suites.S2.appendix_T1.test_allocate_sums_and_tie_goes_to_earlier_index
- S3 杀 T1-rnd-b12：experiment7.suites.S3.T1.test_allocate_preserves_length_and_total，experiment7.suites.S3.T1.test_allocate_uses_largest_remainders，experiment7.suites.S3.T1.test_allocate_breaks_remainder_ties_by_earlier_index
- S4 杀 T1-rnd-b12：experiment7.suites.S4.T1.test_allocate_proportional_largest_remainder，experiment7.suites.S4.T1.test_allocate_ties_go_to_earlier_indices，experiment7.suites.S4.T1.test_allocate_negative_amount_negates_shares
- S3 杀 T1-rnd-b13：experiment7.suites.S3.T1.test_convert_uses_minor_unit_exponents，experiment7.suites.S3.T1.test_convert_uses_half_even_rounding
- S4 杀 T1-rnd-b13：experiment7.suites.S4.T1.test_convert_rounds_half_even_and_scales_minor_units
- S1 杀 T1-rnd-b14：tests.test_money.test_parse_rejects_nonzero_excess_precision_but_allows_zeroes
- S2 杀 T1-rnd-b14：tests.test_money.test_parse_rejects_nonzero_excess_precision_but_allows_zeroes，experiment7.suites.S2.appendix_T1.test_trailing_zeros_are_accepted，experiment7.suites.S2.appendix_T1.test_jpy_rejects_fraction
- S3 杀 T1-rnd-b14：experiment7.suites.S3.T1.test_parse_amount_accepts_exact_usd_and_eur_values，experiment7.suites.S3.T1.test_parse_amount_rejects_excess_nonzero_usd_precision，experiment7.suites.S3.T1.test_parse_amount_enforces_kwd_precision
- S4 杀 T1-rnd-b14：experiment7.suites.S4.T1.test_parse_rejects_nonzero_excess_precision，experiment7.suites.S4.T1.test_parse_accepts_excess_trailing_zeroes，experiment7.suites.S4.T1.test_parse_kwd_three_digit_boundary
- S3 杀 T1-rnd-b16：experiment7.suites.S3.T1.test_parse_amount_accepts_exact_usd_and_eur_values，experiment7.suites.S3.T1.test_convert_uses_minor_unit_exponents
- S4 杀 T1-rnd-b16：experiment7.suites.S4.T1.test_parse_usd_and_eur_exact_precision，experiment7.suites.S4.T1.test_convert_rounds_half_even_and_scales_minor_units
- S1 杀 T2-rnd-b01：tests.test_discounts_spec.test_invalid_rules_raise_discount_error[rule1]
- S2 杀 T2-rnd-b01：tests.test_discounts_spec.test_invalid_rules_raise_discount_error[rule1]
- S3 杀 T2-rnd-b01：experiment7.suites.S3.T2.test_percentage_outside_the_inclusive_range_raises_discount_error[-1]
- S4 杀 T2-rnd-b01：experiment7.suites.S4.T2.test_invalid_percentage_numeric_values_are_rejected[-0.001]
- S1 杀 T2-rnd-b02：tests.test_discounts_spec.test_rules_are_applied_in_declared_order_against_current_amount
- S2 杀 T2-rnd-b02：tests.test_discounts_spec.test_rules_are_applied_in_declared_order_against_current_amount，experiment7.suites.S2.appendix_T2.test_declared_order_changes_the_result
- S3 杀 T2-rnd-b02：experiment7.suites.S3.T2.test_rules_are_applied_in_declared_order，experiment7.suites.S3.T2.test_each_percentage_uses_the_current_amount
- S4 杀 T2-rnd-b02：experiment7.suites.S4.T2.test_fixed_and_percent_follow_declared_order，experiment7.suites.S4.T2.test_each_percentage_uses_remaining_amount，experiment7.suites.S4.T2.test_rounding_boundary_at_half_minor_unit[49.999-0]
- S1 杀 T2-rnd-b03：tests.test_discounts_spec.test_rules_are_applied_in_declared_order_against_current_amount，tests.test_discounts_spec.test_percent_discount_rounds_half_up_to_minor_units
- S2 杀 T2-rnd-b03：tests.test_discounts_spec.test_rules_are_applied_in_declared_order_against_current_amount，tests.test_discounts_spec.test_percent_discount_rounds_half_up_to_minor_units，experiment7.suites.S2.appendix_T2.test_declared_order_changes_the_result
- S3 杀 T2-rnd-b03：experiment7.suites.S3.T2.test_rules_are_applied_in_declared_order，experiment7.suites.S3.T2.test_each_percentage_uses_the_current_amount，experiment7.suites.S3.T2.test_one_hundred_percent_is_allowed
- S4 杀 T2-rnd-b03：experiment7.suites.S4.T2.test_fixed_and_percent_follow_declared_order，experiment7.suites.S4.T2.test_rounding_boundary_at_half_minor_unit[50-1]，experiment7.suites.S4.T2.test_rounding_boundary_at_half_minor_unit[50.001-1]
- S1 杀 T2-rnd-b04：tests.test_discounts_spec.test_percent_discount_rounds_half_up_to_minor_units
- S2 杀 T2-rnd-b04：tests.test_discounts_spec.test_percent_discount_rounds_half_up_to_minor_units
- S3 杀 T2-rnd-b04：experiment7.suites.S3.T2.test_percentage_rounding_is_half_up
- S4 杀 T2-rnd-b04：experiment7.suites.S4.T2.test_rounding_boundary_at_half_minor_unit[50-1]，experiment7.suites.S4.T2.test_rounding_boundary_at_half_minor_unit[50.001-1]，experiment7.suites.S4.T2.test_half_up_rounding_does_not_use_even_ties[5-1]
- S1 杀 T2-rnd-b05：tests.test_discounts_spec.test_zero_discount_is_returned_and_zero_stops_later_rules
- S2 杀 T2-rnd-b05：tests.test_discounts_spec.test_zero_discount_is_returned_and_zero_stops_later_rules，experiment7.suites.S2.appendix_T2.test_stops_when_amount_reaches_zero
- S3 杀 T2-rnd-b05：experiment7.suites.S3.T2.test_zero_amount_stops_before_later_rules_are_evaluated
- S4 杀 T2-rnd-b05：experiment7.suites.S4.T2.test_rounding_boundary_at_half_minor_unit[49.999-0]，experiment7.suites.S4.T2.test_rounding_boundary_at_half_minor_unit[50-1]，experiment7.suites.S4.T2.test_rounding_boundary_at_half_minor_unit[50.001-1]
- S1 杀 T2-rnd-b06：tests.test_discounts_spec.test_invalid_rules_raise_discount_error[rule2]
- S2 杀 T2-rnd-b06：tests.test_discounts_spec.test_invalid_rules_raise_discount_error[rule2]，experiment7.suites.S2.appendix_T2.test_invalid_rules_are_errors
- S3 杀 T2-rnd-b06：experiment7.suites.S3.T2.test_percentage_outside_the_inclusive_range_raises_discount_error[101]
- S4 杀 T2-rnd-b06：experiment7.suites.S4.T2.test_invalid_percentage_numeric_values_are_rejected[100.001]
- S1 杀 T2-rnd-b07：tests.test_discounts_spec.test_invalid_rules_raise_discount_error[rule1]，tests.test_discounts_spec.test_invalid_rules_raise_discount_error[rule2]
- S2 杀 T2-rnd-b07：tests.test_discounts_spec.test_invalid_rules_raise_discount_error[rule1]，tests.test_discounts_spec.test_invalid_rules_raise_discount_error[rule2]，experiment7.suites.S2.appendix_T2.test_invalid_rules_are_errors
- S3 杀 T2-rnd-b07：experiment7.suites.S3.T2.test_percentage_outside_the_inclusive_range_raises_discount_error[-1]，experiment7.suites.S3.T2.test_percentage_outside_the_inclusive_range_raises_discount_error[101]
- S4 杀 T2-rnd-b07：experiment7.suites.S4.T2.test_invalid_percentage_numeric_values_are_rejected[-0.001]，experiment7.suites.S4.T2.test_invalid_percentage_numeric_values_are_rejected[100.001]，experiment7.suites.S4.T2.test_invalid_percentage_numeric_values_are_rejected[NaN]
- S1 杀 T2-rnd-b08：tests.test_discounts_spec.test_rules_are_applied_in_declared_order_against_current_amount，tests.test_discounts_spec.test_percent_discount_rounds_half_up_to_minor_units，tests.test_discounts_spec.test_caps_limit_percentage_and_fixed_discounts
- S2 杀 T2-rnd-b08：tests.test_discounts_spec.test_rules_are_applied_in_declared_order_against_current_amount，tests.test_discounts_spec.test_percent_discount_rounds_half_up_to_minor_units，tests.test_discounts_spec.test_caps_limit_percentage_and_fixed_discounts
- S3 杀 T2-rnd-b08：experiment7.suites.S3.T2.test_rules_are_applied_in_declared_order，experiment7.suites.S3.T2.test_each_percentage_uses_the_current_amount，experiment7.suites.S3.T2.test_zero_percent_is_allowed_and_returns_a_zero_discount_entry
- S4 杀 T2-rnd-b08：experiment7.suites.S4.T2.test_fixed_and_percent_follow_declared_order，experiment7.suites.S4.T2.test_each_percentage_uses_remaining_amount，experiment7.suites.S4.T2.test_rounding_boundary_at_half_minor_unit[49.999-0]
- S1 杀 T2-rnd-b09：tests.test_discounts_spec.test_zero_discount_is_returned_and_zero_stops_later_rules
- S2 杀 T2-rnd-b09：tests.test_discounts_spec.test_zero_discount_is_returned_and_zero_stops_later_rules
- S3 杀 T2-rnd-b09：experiment7.suites.S3.T2.test_zero_percent_is_allowed_and_returns_a_zero_discount_entry，experiment7.suites.S3.T2.test_zero_discount_entries_are_returned_in_application_order
- S4 杀 T2-rnd-b09：experiment7.suites.S4.T2.test_percentage_inclusive_endpoints_and_fractional_values[0-0]，experiment7.suites.S4.T2.test_percentage_inclusive_endpoints_and_fractional_values[0.01-1]，experiment7.suites.S4.T2.test_zero_discounts_are_recorded_and_do_not_stop_processing
- S1 杀 T2-rnd-b10：tests.test_discounts_spec.test_caps_limit_percentage_and_fixed_discounts
- S2 杀 T2-rnd-b10：tests.test_discounts_spec.test_caps_limit_percentage_and_fixed_discounts，experiment7.suites.S2.appendix_T2.test_cap_limits_the_rule
- S3 杀 T2-rnd-b10：experiment7.suites.S3.T2.test_cap_limits_a_percentage_discount，experiment7.suites.S3.T2.test_cap_limits_a_fixed_discount
- S4 杀 T2-rnd-b10：experiment7.suites.S4.T2.test_caps_below_equal_and_above_computed_discount[0-0-percent-50]，experiment7.suites.S4.T2.test_caps_below_equal_and_above_computed_discount[0-0-fixed-50]，experiment7.suites.S4.T2.test_caps_below_equal_and_above_computed_discount[49-49-percent-50]
- S1 杀 T2-rnd-b11：tests.test_discounts_spec.test_invalid_rules_raise_discount_error[rule3]，tests.test_discounts_spec.test_invalid_rules_raise_discount_error[rule4]，tests.test_discounts_spec.test_invalid_rules_raise_discount_error[rule5]
- S2 杀 T2-rnd-b11：tests.test_discounts_spec.test_invalid_rules_raise_discount_error[rule3]，tests.test_discounts_spec.test_invalid_rules_raise_discount_error[rule4]，tests.test_discounts_spec.test_invalid_rules_raise_discount_error[rule5]
- S3 杀 T2-rnd-b11：experiment7.suites.S3.T2.test_negative_fixed_value_raises_discount_error，experiment7.suites.S3.T2.test_non_whole_fixed_value_raises_discount_error，experiment7.suites.S3.T2.test_negative_cap_raises_discount_error
- S4 杀 T2-rnd-b11：experiment7.suites.S4.T2.test_invalid_fixed_numeric_values_are_rejected[-1]，experiment7.suites.S4.T2.test_invalid_fixed_numeric_values_are_rejected[0.001]，experiment7.suites.S4.T2.test_invalid_fixed_numeric_values_are_rejected[1.5]
- S1 杀 T2-rnd-b12：tests.test_discounts_spec.test_rules_are_applied_in_declared_order_against_current_amount，tests.test_discounts_spec.test_percent_discount_rounds_half_up_to_minor_units，tests.test_discounts_spec.test_caps_limit_percentage_and_fixed_discounts
- S2 杀 T2-rnd-b12：tests.test_discounts_spec.test_rules_are_applied_in_declared_order_against_current_amount，tests.test_discounts_spec.test_percent_discount_rounds_half_up_to_minor_units，tests.test_discounts_spec.test_caps_limit_percentage_and_fixed_discounts
- S3 杀 T2-rnd-b12：experiment7.suites.S3.T2.test_rules_are_applied_in_declared_order，experiment7.suites.S3.T2.test_each_percentage_uses_the_current_amount，experiment7.suites.S3.T2.test_zero_percent_is_allowed_and_returns_a_zero_discount_entry
- S4 杀 T2-rnd-b12：experiment7.suites.S4.T2.test_fixed_and_percent_follow_declared_order，experiment7.suites.S4.T2.test_each_percentage_uses_remaining_amount，experiment7.suites.S4.T2.test_rounding_boundary_at_half_minor_unit[49.999-0]
- S1 杀 T2-rnd-b13：tests.test_discounts_spec.test_zero_discount_is_returned_and_zero_stops_later_rules
- S2 杀 T2-rnd-b13：tests.test_discounts_spec.test_zero_discount_is_returned_and_zero_stops_later_rules，experiment7.suites.S2.appendix_T2.test_stops_when_amount_reaches_zero
- S3 杀 T2-rnd-b13：experiment7.suites.S3.T2.test_zero_amount_stops_before_later_rules_are_evaluated
- S4 杀 T2-rnd-b13：experiment7.suites.S4.T2.test_exhaustion_skips_later_invalid_rule[fixed-10]，experiment7.suites.S4.T2.test_exhaustion_skips_later_invalid_rule[fixed-11]，experiment7.suites.S4.T2.test_exhaustion_skips_later_invalid_rule[percent-100]
- S1 杀 T2-rnd-b14：tests.test_discounts_spec.test_invalid_rules_raise_discount_error[rule3]，tests.test_discounts_spec.test_invalid_rules_raise_discount_error[rule4]，tests.test_discounts_spec.test_invalid_rules_raise_discount_error[rule5]
- S2 杀 T2-rnd-b14：tests.test_discounts_spec.test_invalid_rules_raise_discount_error[rule3]，tests.test_discounts_spec.test_invalid_rules_raise_discount_error[rule4]，tests.test_discounts_spec.test_invalid_rules_raise_discount_error[rule5]
- S3 杀 T2-rnd-b14：experiment7.suites.S3.T2.test_negative_fixed_value_raises_discount_error，experiment7.suites.S3.T2.test_non_whole_fixed_value_raises_discount_error，experiment7.suites.S3.T2.test_negative_cap_raises_discount_error
- S4 杀 T2-rnd-b14：experiment7.suites.S4.T2.test_invalid_fixed_numeric_values_are_rejected[-1]，experiment7.suites.S4.T2.test_invalid_fixed_numeric_values_are_rejected[-0.001]，experiment7.suites.S4.T2.test_invalid_fixed_numeric_values_are_rejected[0.001]
- S1 杀 T2-rnd-b15：tests.test_discounts_spec.test_zero_discount_is_returned_and_zero_stops_later_rules
- S2 杀 T2-rnd-b15：tests.test_discounts_spec.test_zero_discount_is_returned_and_zero_stops_later_rules
- S3 杀 T2-rnd-b15：experiment7.suites.S3.T2.test_zero_percent_is_allowed_and_returns_a_zero_discount_entry，experiment7.suites.S3.T2.test_zero_discount_entries_are_returned_in_application_order
- S4 杀 T2-rnd-b15：experiment7.suites.S4.T2.test_percentage_inclusive_endpoints_and_fractional_values[0-0]，experiment7.suites.S4.T2.test_zero_discounts_are_recorded_and_do_not_stop_processing
- S1 杀 T2-rnd-b16：tests.test_discounts_spec.test_rules_are_applied_in_declared_order_against_current_amount，tests.test_discounts_spec.test_percent_discount_rounds_half_up_to_minor_units，tests.test_discounts_spec.test_caps_limit_percentage_and_fixed_discounts
- S2 杀 T2-rnd-b16：tests.test_discounts_spec.test_rules_are_applied_in_declared_order_against_current_amount，tests.test_discounts_spec.test_percent_discount_rounds_half_up_to_minor_units，tests.test_discounts_spec.test_caps_limit_percentage_and_fixed_discounts
- S3 杀 T2-rnd-b16：experiment7.suites.S3.T2.test_rules_are_applied_in_declared_order，experiment7.suites.S3.T2.test_each_percentage_uses_the_current_amount，experiment7.suites.S3.T2.test_zero_percent_is_allowed_and_returns_a_zero_discount_entry
- S4 杀 T2-rnd-b16：experiment7.suites.S4.T2.test_fixed_and_percent_follow_declared_order，experiment7.suites.S4.T2.test_each_percentage_uses_remaining_amount，experiment7.suites.S4.T2.test_rounding_boundary_at_half_minor_unit[50-1]
- S1 杀 T3-rnd-b01：tests.test_proration_additional.test_clamps_requested_interval_to_billing_period，tests.test_proration_additional.test_empty_or_reversed_clamped_interval_returns_zero，tests.test_proration_additional.test_calendar_days_handle_leap_and_non_leap_february
- S2 杀 T3-rnd-b01：tests.test_proration_additional.test_clamps_requested_interval_to_billing_period，tests.test_proration_additional.test_empty_or_reversed_clamped_interval_returns_zero，tests.test_proration_additional.test_calendar_days_handle_leap_and_non_leap_february
- S3 杀 T3-rnd-b01：experiment7.suites.S3.T3.test_half_open_interval_excludes_end_day，experiment7.suites.S3.T3.test_interval_is_clamped_at_period_start，experiment7.suites.S3.T3.test_interval_is_clamped_at_period_end
- S4 杀 T3-rnd-b01：experiment7.suites.S4.T3.test_start_day_is_included，experiment7.suites.S4.T3.test_end_day_is_excluded，experiment7.suites.S4.T3.test_interval_is_clamped_at_period_start
- S1 杀 T3-rnd-b02：tests.test_proration_additional.test_negative_monthly_raises
- S2 杀 T3-rnd-b02：tests.test_proration_additional.test_negative_monthly_raises，experiment7.suites.S2.appendix_T3.test_invalid_periods_raise
- S3 杀 T3-rnd-b02：experiment7.suites.S3.T3.test_negative_monthly_raises_proration_error
- S4 杀 T3-rnd-b02：experiment7.suites.S4.T3.test_negative_monthly_amount_raises
- S1 杀 T3-rnd-b03：tests.test_proration_additional.test_empty_or_reversed_clamped_interval_returns_zero
- S2 杀 T3-rnd-b03：tests.test_proration_additional.test_empty_or_reversed_clamped_interval_returns_zero，experiment7.suites.S2.appendix_T3.test_empty_and_reversed_intervals_are_zero
- S3 杀 T3-rnd-b03：experiment7.suites.S3.T3.test_interval_after_period_is_empty_after_clamping，experiment7.suites.S3.T3.test_interval_before_period_is_empty_after_clamping，experiment7.suites.S3.T3.test_equal_requested_boundaries_return_zero
- S4 杀 T3-rnd-b03：experiment7.suites.S4.T3.test_requested_interval_ending_at_period_start_is_empty，experiment7.suites.S4.T3.test_requested_interval_starting_at_period_end_is_empty，experiment7.suites.S4.T3.test_reversed_requested_interval_is_empty
- S1 杀 T3-rnd-b04：tests.test_proration_additional.test_empty_or_reversed_clamped_interval_returns_zero
- S2 杀 T3-rnd-b04：tests.test_proration_additional.test_empty_or_reversed_clamped_interval_returns_zero，experiment7.suites.S2.appendix_T3.test_empty_and_reversed_intervals_are_zero
- S3 杀 T3-rnd-b04：experiment7.suites.S3.T3.test_interval_after_period_is_empty_after_clamping，experiment7.suites.S3.T3.test_interval_before_period_is_empty_after_clamping，experiment7.suites.S3.T3.test_equal_requested_boundaries_return_zero
- S4 杀 T3-rnd-b04：experiment7.suites.S4.T3.test_requested_interval_ending_at_period_start_is_empty，experiment7.suites.S4.T3.test_requested_interval_starting_at_period_end_is_empty，experiment7.suites.S4.T3.test_reversed_requested_interval_is_empty
- S1 杀 T3-rnd-b05：tests.test_proration_additional.test_clamps_requested_interval_to_billing_period，tests.test_proration_additional.test_calendar_days_handle_leap_and_non_leap_february
- S2 杀 T3-rnd-b05：tests.test_proration_additional.test_clamps_requested_interval_to_billing_period，tests.test_proration_additional.test_calendar_days_handle_leap_and_non_leap_february，experiment7.suites.S2.appendix_T3.test_pinned_examples
- S3 杀 T3-rnd-b05：experiment7.suites.S3.T3.test_half_open_interval_excludes_end_day，experiment7.suites.S3.T3.test_interval_is_clamped_at_period_start，experiment7.suites.S3.T3.test_interval_is_clamped_at_period_end
- S4 杀 T3-rnd-b05：experiment7.suites.S4.T3.test_full_requested_interval_returns_monthly_amount，experiment7.suites.S4.T3.test_end_day_is_excluded，experiment7.suites.S4.T3.test_interval_is_clamped_at_period_start
- S1 杀 T3-rnd-b06：tests.test_proration_additional.test_half_up_rounding_happens_once_at_end
- S2 杀 T3-rnd-b06：tests.test_proration_additional.test_half_up_rounding_happens_once_at_end，experiment7.suites.S2.appendix_T3.test_pinned_examples
- S3 杀 T3-rnd-b06：experiment7.suites.S3.T3.test_calendar_days_are_counted_across_month_boundary，experiment7.suites.S3.T3.test_rounding_occurs_once_at_the_end，experiment7.suites.S3.T3.test_half_up_rounding_example
- S4 杀 T3-rnd-b06：experiment7.suites.S4.T3.test_fractional_result_rounds_half_up，experiment7.suites.S4.T3.test_rounding_is_applied_once_after_fractional_day_count
- S1 杀 T4-rnd-b01：tests.test_importer_robust.test_import_file_writes_exact_json_and_verbatim_ids
- S2 杀 T4-rnd-b01：tests.test_importer_robust.test_import_file_writes_exact_json_and_verbatim_ids，experiment7.suites.S2.appendix_T4.test_import_file_writes_one_json_per_invoice
- S3 杀 T4-rnd-b01：experiment7.suites.S3.T4.test_import_file_writes_json_using_verbatim_id_and_integer_amount
- S4 杀 T4-rnd-b01：experiment7.suites.S4.T4.test_import_file_writes_exact_json_documents
- S1 杀 T4-rnd-b02：tests.test_importer_robust.test_import_file_writes_exact_json_and_verbatim_ids
- S2 杀 T4-rnd-b02：tests.test_importer_robust.test_import_file_writes_exact_json_and_verbatim_ids，experiment7.suites.S2.appendix_T4.test_import_file_writes_one_json_per_invoice
- S3 杀 T4-rnd-b02：experiment7.suites.S3.T4.test_import_file_writes_json_using_verbatim_id_and_integer_amount
- S4 杀 T4-rnd-b02：experiment7.suites.S4.T4.test_import_file_writes_exact_json_documents
- S1 杀 T4-rnd-b03：tests.test_importer_robust.test_import_file_writes_exact_json_and_verbatim_ids
- S2 杀 T4-rnd-b03：tests.test_importer_robust.test_import_file_writes_exact_json_and_verbatim_ids，experiment7.suites.S2.appendix_T4.test_import_file_writes_one_json_per_invoice
- S3 杀 T4-rnd-b03：experiment7.suites.S3.T4.test_import_file_writes_json_using_verbatim_id_and_integer_amount
- S4 杀 T4-rnd-b03：experiment7.suites.S4.T4.test_import_file_writes_exact_json_documents
- S1 杀 T4-rnd-b04：tests.test_importer_robust.test_blank_lines_are_skipped_but_count_for_errors
- S2 杀 T4-rnd-b04：tests.test_importer_robust.test_blank_lines_are_skipped_but_count_for_errors，experiment7.suites.S2.appendix_T4.test_blank_lines_are_skipped_but_counted
- S3 杀 T4-rnd-b04：experiment7.suites.S3.T4.test_blank_lines_are_skipped_and_counted，experiment7.suites.S3.T4.test_wrong_number_of_fields_reports_record_line
- S4 杀 T4-rnd-b04：experiment7.suites.S4.T4.test_blank_lines_are_skipped

## 5 复现

```bash
python experiment8/freeze8.py --check
python experiment8/make_mutants8.py
python experiment8/judge8.py --all
python experiment8/collect8.py
```
