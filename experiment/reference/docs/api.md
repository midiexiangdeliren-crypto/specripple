# orderflow API 契约

所有金额单位为人民币元，返回值一律四舍五入到两位小数。

## app.pricing

### `discount_rate(tier: str) -> float`

返回档位折扣率。当前支持的 tier：

| tier | 折扣率 |
| --- | --- |
| `regular` | 0.00 |
| `silver` | 0.05 |
| `gold` | 0.12 |
| `platinum` | 0.20 |

未知 tier 抛 `ValueError`，不做静默降级。

### `apply_discount(subtotal_yuan: float, tier: str) -> float`

返回折后金额。

## app.checkout

### `shipping_fee(amount_after_discount: float) -> float`

折后金额 ≥ 199 元返回 `0.0`，否则返回 `8.0`。

### `order_total(subtotal_yuan: float, tier: str) -> dict`

返回字典，键与含义：

| 键 | 含义 |
| --- | --- |
| `subtotal` | 商品金额 |
| `discount` | 折扣金额（正数） |
| `discounted` | 折后金额 |
| `shipping` | 运费 |
| `total` | 应付总额 |

## app.notify

### `render_receipt(subtotal_yuan: float, tier: str) -> str`

返回纯文本收据，行顺序固定为：

1. `orderflow 收据`
2. `商品金额：¥X.XX`
3. `会员折扣：-¥X.XX`
4. `折后金额：¥X.XX`
5. `运费：¥X.XX`
6. `已为您节省：¥X.XX`（仅当存在折扣时输出）
7. `应付总额：¥X.XX`

新增行只能追加在 `应付总额` 之前，且不得改变已有行的顺序与措辞。
