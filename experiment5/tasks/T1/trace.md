# T1 隐藏验收 → 规格条款

| 隐藏测试 | 规格 |
| --- | --- |
| over_precision_is_rejected (5 cases) | R1 |
| trailing_zeros_are_not_over_precision | R1 |
| non_plain_decimal_text_is_rejected (8 cases) | R1 |
| allocate_three_equal_weights | R2 |
| allocate_uses_largest_remainder_and_earlier_ties | R2 |
| allocate_zero_amount | R2 |
| allocate_negative_amount | R2 |
| allocate_rejects_bad_weights | R2 |
| convert_same_currency_is_identity | R3 |
| convert_usd_to_jpy_rounds_half_even (4 cases) | R3 |
| convert_kwd_to_usd | R3 |
| convert_rejects_unusable_rates | R3 |
| format_is_unchanged | R1/R4（保持原契约） |

合计 24 个测试用例（pytest 参数化逐例计数）。
