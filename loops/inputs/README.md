월 합계만 저장하며 원자료는 두지 않는다. 한 줄 형식:
`{"month": "YYYY-MM", "income_krw": int, "expense_krw": int, "loan_repayment_krw": int, "loan_balance_krw": int|null, "unit_input": "만원", "recorded_at": ISO8601, "source": "..."}`
사용자가 만 원 단위로 준 금액을 원 단위 정수로 저장한다. `expense_krw`는 대출 상환을 포함한 지출 합계다.
같은 달의 줄이 다시 오면 나중 유효 줄이 이긴다(정정). `loan_balance_krw` 미확인은 null이다.
