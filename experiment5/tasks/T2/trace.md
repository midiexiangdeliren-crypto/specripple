# T2 隐藏验收 → 规格条款

| 隐藏测试 | 规格 |
| --- | --- |
| declared_order_matters_percent_then_fixed | R1 |
| declared_order_matters_fixed_then_percent | R1 |
| cap_limits_a_percentage | R2 |
| cap_limits_a_fixed_discount | R2 |
| zero_cap_allows_a_zero_discount | R2/R3 |
| stop_when_amount_reaches_zero | R3 |
| percentages_round_half_up | R2 |
| empty_rules | R4 |
| invalid_rules_raise (6 cases) | R4 |
| negative_starting_amount_raises | R4 |

合计 15 个测试用例。
