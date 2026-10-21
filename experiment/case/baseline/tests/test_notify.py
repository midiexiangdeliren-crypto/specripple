from app.notify import render_receipt


def test_receipt_starts_with_header():
    body = render_receipt(120, "regular")
    assert body.splitlines()[0] == "orderflow 收据"


def test_receipt_lists_money_lines_in_order():
    body = render_receipt(120, "regular")
    lines = body.splitlines()
    assert lines[1] == "商品金额：¥120.00"
    assert lines[2] == "会员折扣：-¥0.00"
    assert lines[3] == "折后金额：¥120.00"
    assert lines[4] == "运费：¥0.00"
    assert lines[5] == "应付总额：¥120.00"


def test_receipt_for_gold_member():
    body = render_receipt(200, "gold")
    assert "商品金额：¥200.00" in body
    assert "会员折扣：-¥20.00" in body
    assert "应付总额：¥180.00" in body


def test_receipt_formats_cents():
    body = render_receipt(99.99, "silver")
    assert "折后金额：¥94.99" in body
    assert "应付总额：¥102.99" in body
